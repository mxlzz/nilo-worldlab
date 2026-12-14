"""Independent regional incidence accounting on archived native rows; never advances physics."""
import json,math,pathlib
req=lambda ok,msg: None if ok else (_ for _ in ()).throw(ValueError(msg))
def sumf(xs):return math.fsum(xs)
def topology(p):
    nx=p["shape"][1];D={i for i in p["core"] if i//nx<=4};U=set(p["core"])-D
    r={i:name for name,ids in (("D",D),("U",U)) for i in ids}
    req(len(D)==60 and len(U)==165 and len(r)==225,"regional partition")
    req(len(set(zip(p["tail"],p["head"])))==len(p["tail"]),"duplicate edges")
    return r
def flux(reg,t,h,active,signed,T,cp,outer=False):
    req(len(t)==len(h)==len(active)==len(signed) and len(t)==len({frozenset((x,y)) for x,y in zip(t,h)}),"flux topology")
    net={"D":0.,"U":0.};energy=net.copy();brute={"D_to_U":0.,"U_to_D":0.};out=outE=0.
    for a,b,on,v in zip(t,h,active,signed):
        req(math.isfinite(v) and (on or v==0),"inactive/nonfinite flux")
        if v==0:continue
        src,dst=(a,b) if v>0 else (b,a);m=abs(v)
        req(src in reg,"halo donor")
        rs=reg[src];rd=reg.get(dst);e=m*cp*T[src]
        req(math.isfinite(e) and e>=0,"flux enthalpy")
        if rs==rd:continue
        net[rs]-=m;energy[rs]-=e
        if rd is None:
            req(outer and rs=="D","unexpected export");out+=m;outE+=e
        else:
            net[rd]+=m;energy[rd]+=e;brute[rs+"_to_"+rd]+=m
    req(abs(sumf(net.values())+out)<=1e-10 and abs(sumf(energy.values())+outE)<=.001,"incidence cancellation")
    return {"net":net,"energy":energy,"gross":brute,"out":out,"out_J":outE}
def fixtures():
    reg={0:"U",1:"D"};T=[10.,20.,0.]
    a=flux(reg,[0,1],[1,2],[True,True],[.5,.25],T,2,True)
    req(a=={"net":{"D":.25,"U":-.5},"energy":{"D":0.,"U":-10.},"gross":{"D_to_U":0.,"U_to_D":.5},"out":.25,"out_J":10.},"forward fixture")
    b=flux(reg,[0,1],[1,2],[True,True],[-.5,0.],T,2,True)
    req(b["net"]=={"D":-.5,"U":.5} and b["energy"]=={"D":-20.,"U":20.} and b["gross"]["D_to_U"]==.5,"reverse fixture")
    c=flux(reg,[0,1],[1,2],[True,True],[0.,0.],T,2,True)
    req(not any(c["net"].values()) and not any(c["energy"].values()) and c["out"]==0,"zero fixture")
    req(abs(a["net"]["D"]+a["out"]-.5)<=1e-12 and abs(a["energy"]["D"]+a["out_J"]-10.)<=1e-12,"internal/export separation")
    n=0
    for t,h,a,v,outer,reason in (([0,0],[1,1],[1,1],[.1,.1],True,"flux topology"),([0,1],[1,2],[1,1],[0.,-.1],True,"halo donor"),([0,1],[1,2],[1,1],[0.,.1],False,"unexpected export"),([0,1],[1,2],[0,1],[.1,0.],True,"inactive/nonfinite flux")):
        try:flux(reg,t,h,a,v,T,2,outer)
        except ValueError as ex:req(str(ex)==reason,"fixture reason");n+=1
        else:raise ValueError("invalid fixture accepted")
    return {"status":"passed","valid":3,"rejected":n}
def stocks(s,ids):
    return {"H":sumf(s["H"][i] for i in ids),"U":sumf(s["U"][i] for i in ids),"S":sumf(s["S"][i] for i in ids),"water":sumf(s[k][i] for k in ("H","U","S") for i in ids),"class0":sumf(s[k][i][0] for k in ("Mu","Ms") for i in ids),"class1":sumf(s[k][i][1] for k in ("Mu","Ms") for i in ids),"E":sumf(s["E"][i] for i in ids)}
def audit(ref,folders):
    p=ref["params"];reg=topology(p);ids={r:[i for i in p["core"] if reg[i]==r] for r in ("D","U")};core=p["core"]
    req(p["regional"]["D"]==ids["D"] and p["regional"]["U"]==ids["U"],"regional metadata")
    t,h=p["tail"],p["head"];a,g=p["active_surface"],p["active_gw"];dxdt=p["dx_m"]*p["dt_s"];tr=p["TR"]
    old=ref["state"];initial={r:stocks(old,ids[r]) for r in ids}
    names=("water","class0","class1","E");tol={"water":1e-8,"class0":1e-9,"class1":1e-9,"E":.01}
    maxima={r:{k:0. for k in names} for r in ids};cumulative={r:{k:0. for k in names} for r in ids}
    gross={k:{"D_to_U":0.,"U_to_D":0.} for k in ("surface","groundwater","class0","class1")}
    totals={r:{k:0. for k in ("surface","groundwater","surface_J","groundwater_J","solid_J","rain","evap_net","air_J","radiation_J","export","export_J","class0","class1")} for r in ids}
    frames=[];first=None;epoch=0
    for folder in folders:
        for file in sorted(folder.glob("row*.json")):
            row=json.loads(file.read_text());s=row["state"];epoch+=1;req(row["step"]==s["epoch"]==epoch,"regional epochs")
            q=[x*dxdt for x in s["q"]];gw=[x*dxdt for x in row["gw_q_m2s"]]
            T=lambda key:[x-tr for x in row[key]]
            f=flux(reg,t,h,a,q,T("T_surface_K"),p["CW"],True)
            b=flux(reg,t,h,g,gw,T("T_gw_K"),p["CW"])
            classes=[]
            for j in range(2):
                signed=[]
                for raw,v in zip(row["raw_fs_m3"],row["accepted_class_m3"]):
                    req(v[j]>=0 and (raw!=0 or v[j]==0),"accepted class sign")
                    signed.append(math.copysign(v[j],raw) if raw!=0 else 0.)
                classes.append(flux(reg,t,h,a,signed,T("T_solid_K"),p["CS"]))
            for key,v in zip(gross,(f,b,*classes)):
                for k in gross[key]:gross[key][k]+=v["gross"][k]
            if first is None:
                first={str(l):q[l]*(1 if reg[t[l]]=="D" else -1) for l in (151,152)} # positive toward U
            l=s["ledger"];ol=old["ledger"]
            req(abs(f["out"]-(l["out"]-ol["out"]))<=1e-10 and abs(f["out"]-row["metrics"]["out_m3"])<=1e-10 and abs(f["out_J"]-(l["out_J"]-ol["out_J"]))<=.001,"export ledger")
            ex=row["air_exchange"];ext=row["external"]
            mass=dict(zip(core,ex["mass_kg"]));air=dict(zip(core,[u+v for u,v in zip(ex["mass_enthalpy_J"],ex["sensible_J"])]))
            req(len(ex["mass_kg"])==len(ex["mass_enthalpy_J"])==len(ex["sensible_J"])==len(core),"air population")
            report={}
            for r,v in ids.items():
                before=stocks(old,v);after=stocks(s,v)
                rad=sumf(ext["shortwave_J"][i]+ext["longwave_in_J"][i]-ext["longwave_out_J"][i] for i in v)
                evap=sumf(mass[i] for i in v)/1000;airJ=sumf(air[i] for i in v)
                export=f["out"] if r=="D" else 0.;exportJ=f["out_J"] if r=="D" else 0.
                solidJ=sumf(c["energy"][r] for c in classes)
                # flux() includes outer losses in net; remove them from internal terms.
                surface=f["net"][r]+export;surfaceJ=f["energy"][r]+exportJ
                expected={"water":surface+b["net"][r]-evap-export,"class0":classes[0]["net"][r],"class1":classes[1]["net"][r],"E":surfaceJ+b["energy"][r]+solidJ+rad-airJ-exportJ}
                residual={k:after[k]-before[k]-expected[k] for k in names}
                for k in names:
                    req(abs(residual[k])<=tol[k],f"regional {r} {k} at {epoch}: {residual[k]}")
                    maxima[r][k]=max(maxima[r][k],abs(residual[k]));cumulative[r][k]+=expected[k]
                    req(abs(after[k]-initial[r][k]-cumulative[r][k])<=epoch*tol[k],f"cumulative {r} {k} at {epoch}")
                terms={"surface":surface,"groundwater":b["net"][r],"surface_J":surfaceJ,"groundwater_J":b["energy"][r],"solid_J":solidJ,"rain":0.,"evap_net":evap,"air_J":airJ,"radiation_J":rad,"export":export,"export_J":exportJ,"class0":classes[0]["net"][r],"class1":classes[1]["net"][r]}
                for k,val in terms.items():totals[r][k]+=val
                report[r]={"stocks":after,"terms":terms,"residual":residual}
            req(abs(l["rain"]-ol["rain"])<=1e-10 and abs(l["rain_J"]-ol["rain_J"])<=.001,"regional dry forcing")
            req(abs(sum(report[r]["terms"]["evap_net"] for r in ids)-(s["air"]["vapor_kg"]-old["air"]["vapor_kg"])/1000)<=1e-10,"regional air mass")
            req(abs(sum(report[r]["terms"]["air_J"] for r in ids)-(s["air"]["enthalpy_J"]-old["air"]["enthalpy_J"]))<=.001,"regional air energy")
            req(abs(sum(report[r]["terms"]["radiation_J"] for r in ids)-((l["shortwave_J"]-ol["shortwave_J"])+(l["longwave_in_J"]-ol["longwave_in_J"])-(l["longwave_out_J"]-ol["longwave_out_J"])))<=.001,"radiation ledger")
            frames.append({"epoch":epoch,"regions":report,"gross":{"surface":f["gross"],"groundwater":b["gross"],"class0":classes[0]["gross"],"class1":classes[1]["gross"]}});old=s
    req(epoch==240,"regional population")
    final={r:stocks(old,ids[r]) for r in ids}
    residual={r:{k:final[r][k]-initial[r][k]-cumulative[r][k] for k in names} for r in ids}
    relief={r:max(abs(sumf(old[k][i][j]-ref["state"][k][i][j] for k in ("Mu","Ms") for j in (0,1))/((1-p["phi"])*p["A_m2"])) for i in v) for r,v in ids.items()}
    return {"epochs":epoch,"initial":initial,"final":final,"totals":totals,"gross":gross,"first_signed_toward_U_m3":first,"max_residual":maxima,"cumulative_residual":residual,"max_relief_change_m":relief},frames
