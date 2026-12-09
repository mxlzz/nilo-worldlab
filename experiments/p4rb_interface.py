"""P4RB: frozen territorial boundary interface; no G advance or valid G checkpoint."""
import copy,hashlib,io,json,math,pathlib,resource,sys,time,traceback,zipfile
import numpy as np
import xarray as xr
import p4ra_moisture as a
import p72k_integration as k
from p3_water import digest,req
from p4_energy import CS,CW,TR
A=4.;DT=.1;RHO=1000.
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,r):p.write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
def verified(p,name,h,size,count):
    z=p/name;m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==size==m["zip_bytes"] and sha(z.read_bytes())==h==m["zip_sha256"],"archive")
    f=zipfile.ZipFile(z);names=[x.filename for x in f.infolist() if not x.is_dir()]
    req(f.testzip() is None and len(names)==len(set(names))==count and set(names)==set(m["members"]),"members")
    for n,v in m["members"].items():
        raw=f.read(n);req(len(raw)==v["bytes"] and sha(raw)==v["sha256"],"member "+n)
    return f
def air(D,v,T):
    return {"dry_kg":D,"vapor_kg":v,"enthalpy_J":a.hair(D,v,T)}
def fields(V,W,H,E,air0):
    req(all(x.ndim==1 and x.shape==V.shape and np.isfinite(x).all() for x in (V,W,H,E)) and len(V)>0,"surface shape/finiteness")
    req(np.all(V>0) and np.all(W>=0) and np.all(H>=0) and np.all(E>0),"surface bounds")
    req(set(air0)=={"dry_kg","vapor_kg","enthalpy_J"} and all(math.isfinite(x) for x in air0.values()),"air finiteness")
    D,v,U=(air0[n] for n in ("dry_kg","vapor_kg","enthalpy_J"))
    req(D>0 and v>=0 and U>0,"air bounds")
    T=TR+E/(CS*V+CW*W+a.CPW*RHO*H);Ta=TR+(U-v*a.L)/(D*a.CPD+v*a.CPV);q=v/(D+v)
    req(np.all((T>TR)&(T<373.15)) and TR<Ta<373.15,"temperature domain")
    req(q<=a.qsat(Ta)+1e-12,"air supersaturation domain")
    return T,Ta,q
def total(W,H,E,air0):
    return math.fsum([*(RHO*(W+H)).tolist(),air0["vapor_kg"]]),math.fsum([*E.tolist(),air0["enthalpy_J"]])
def exchange(V,W,H,E,air0,ce=a.CE,hs=10.):
    original=[x.copy() for x in (V,W,H,E)];oldair=copy.deepcopy(air0)
    T,Ta,q=fields(V,W,H,E,air0)
    req(math.isfinite(ce) and ce>=0 and math.isfinite(hs) and hs>=0,"coefficients")
    proposal=np.array([a.DENS*ce*a.WIND*A*DT*(a.qsat(float(t))-q) for t in T])
    mass=np.array(a.limit(proposal.tolist(),(H*RHO).tolist(),[air0["vapor_kg"]],[0]*len(H)))
    sensible=np.array([hs*A*DT*(float(t)-Ta) for t in T])
    latent=np.array([float(m)*a.hv(float(t) if m>=0 else Ta) for m,t in zip(mass,T)])
    flow=latent+sensible
    Hn=H-mass/RHO;En=E-flow
    n=copy.deepcopy(air0);consumed=math.fsum(-float(m) for m in mass if m<0);added=math.fsum(float(m) for m in mass if m>0)
    n["vapor_kg"]=air0["vapor_kg"]-consumed+added;n["enthalpy_J"]=air0["enthalpy_J"]+math.fsum(flow.tolist())
    fields(V,W,Hn,En,n);before=total(W,H,E,air0);after=total(W,Hn,En,n)
    wr=abs(after[0]-before[0]);er=abs(after[1]-before[1])
    localw=max(float(np.max(np.abs((Hn-H)*RHO+mass))),abs(n["vapor_kg"]-air0["vapor_kg"]-math.fsum(mass.tolist())))
    locale=max(float(np.max(np.abs(En-E+flow))),abs(n["enthalpy_J"]-air0["enthalpy_J"]-math.fsum(flow.tolist())))
    req(wr<=1e-7 and er<=.001 and localw<=1e-10 and locale<=.001,"combined/local budget")
    req(consumed<=air0["vapor_kg"] and np.all(np.abs(mass)<=np.abs(proposal)) and np.all((mass==0)|(mass*proposal>0)) and np.all(sensible*(T-Ta)>=0),"direction/limits")
    req(all(np.array_equal(x,y) for x,y in zip(original,(V,W,H,E))) and air0==oldair,"source mutation")
    tr={"H_new":Hn,"E_new":En,"proposal":proposal,"mass":mass,"sensible":sensible,"mass_enthalpy":latent,"surface_T":T}
    r={"air_initial":oldair,"air_final":n,"baseline_water_kg":before[0],"baseline_enthalpy_J":before[1],"final_water_kg":after[0],"final_enthalpy_J":after[1],"mass_residual_kg":wr,"enthalpy_residual_J":er,"local_mass_residual_kg":localw,"local_enthalpy_residual_J":locale,"evaporated_kg":added,"condensed_kg":consumed,"initial_air_T_K":Ta,"initial_q":q}
    return tr,r
def reference(f,out):
    t=json.loads(f.read("p4ra-producer/shared/trajectory.json"));rep={}
    for step in (0,385):
        s=t["states"][step];expected=t["states"][step+1];row=t["rows"][step]
        V=np.full(2,.48);W=np.full(2,.16);H=np.array(s["liquid_kg"])/RHO;E=np.array(s["surface_enthalpy_J"])
        air0={"dry_kg":s["dry_air_kg"][0],"vapor_kg":s["vapor_kg"][0],"enthalpy_J":s["air_enthalpy_J"][0]}
        tr,r=exchange(V,W,H,E,air0)
        af=r["air_final"];diff={"liquid_kg":float(np.max(np.abs(tr["H_new"]*RHO-expected["liquid_kg"]))),"surface_J":float(np.max(np.abs(tr["E_new"]-expected["surface_enthalpy_J"]))),"air_kg":abs(af["vapor_kg"]-expected["vapor_kg"][0]),"air_J":abs(af["enthalpy_J"]-expected["air_enthalpy_J"][0]),"mass_flux_kg":float(np.max(np.abs(tr["mass"]-row["accepted_kg"]))),"mass_enthalpy_J":float(np.max(np.abs(tr["mass_enthalpy"]-row["mass_enthalpy_J"]))),"sensible_J":float(np.max(np.abs(tr["sensible"]-row["sensible_J"])))}
        ok=all(v<=({"liquid_kg":1e-12,"surface_J":1e-6,"air_kg":1e-12,"air_J":1e-6,"mass_flux_kg":1e-12,"mass_enthalpy_J":1e-9,"sensible_J":1e-9}[n]) for n,v in diff.items())
        rep[str(step)]={"passed":ok,"differences":diff,"exchange":r}
        np.savez_compressed(out/f"reference-{step}.npz",V=V,W=W,H=H,E=E,**tr)
    return rep
def main(out):
    out.mkdir();wall=time.monotonic();cpu=time.process_time();r={"experiment":"P4RB","G_steps":0,"gates":{},"cases":{},"scope":"hypothetical frozen boundary, not G checkpoint"};g=r["gates"]
    try:
        pa=pathlib.Path("evidence/P4/P4RA");pg=pathlib.Path("evidence/P7/P72K")
        with verified(pa,"p4ra-moisture.zip","e046d4bfa0a273a14d0283124eb7810ae08fd1521d6544fc7914e6cce4264faa",542584,21) as f:
            old=json.loads(f.read("p4ra-comparison.json"));req(old==json.loads((pa/"readback.json").read_text()) and old["status"]=="passed_limited" and old["restart_exact"] and all(old["producer"]["gates"].values()) and json.loads((pa/"supplemental_audit.json").read_text())["status"]=="passed","RA report/audit")
            r["references"]=reference(f,out);g["references"]=all(x["passed"] for x in r["references"].values())
        with verified(pg,"p72k-integration.zip","87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe",925119,43) as f:
            old=json.loads(f.read("reference/result.json"));req(old==json.loads((pg/"readback.json").read_text()) and not old["failed_preregistered_gates"],"G report")
            raw=f.read("reference/seed26061109_live/step0240.nc");meta=old["cases"]["seed26061109_live"]["snapshots"]["240"]
            req(sha(raw)==meta["sha256"]=="5cedfeff62605994f65e85d437e7f7b7f9c5893f5eb9cca368ffac7a229f957f","parent bytes")
            with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:ds=x.load()
        before=digest(ds);req(before==meta["owner_sha"]=="e9eb975439cee0dc77662f13580b58db3692dc411c58b0d6ef1dc0f32ae961fa","parent owner")
        k.configure();k.validate(ds,240);g["archives_and_G_validation"]=True
        c=ds["core"].values.astype(bool);ids=np.flatnonzero(c);req(len(ids)==225,"core")
        M=ds["V_class"].values[c].copy();V=M.sum(axis=1);W,H,E=(ds[n].values[c].copy() for n in ("W","H","E_sensible_J"))
        T=TR+E/(CS*V+CW*W+a.CPW*RHO*H)
        wet=H*RHO>a.FILM;req(np.any(wet) and float(T[wet].max())>float(T.min()),"temperature gradient wet/cold")
        Ta=float(T.max())+1.;D=135.;q=.5*(a.qsat(float(T.min()))+a.qsat(float(T[wet].max())))
        dry=air(D,0.,Ta);mixed=air(D,D*q/(1-q),Ta)
        for name,aa,ce,hs in (("dry",dry,a.CE,10.),("mixed",mixed,a.CE,10.),("sham",mixed,0.,0.)):
            tr,rep=exchange(V,W,H,E,aa,ce,hs);again,rep2=exchange(V,W,H,E,aa,ce,hs)
            reverse,rep3=exchange(V[::-1],W[::-1],H[::-1],E[::-1],aa,ce,hs)
            req(all(np.array_equal(tr[n],again[n]) and np.array_equal(tr[n],reverse[n][::-1]) for n in tr) and rep==rep2 and rep["air_final"]==rep3["air_final"],"repeat/order")
            rep["repeat_and_reverse_exact"]=True
            x=ds.copy(deep=True);x["H"].values[c]=tr["H_new"];x["E_sensible_J"].values[c]=tr["E_new"]
            req(x.attrs==ds.attrs and all(x[n].identical(ds[n]) for n in ds.variables if n not in ("H","E_sensible_J")) and np.array_equal(x["H"].values[~c],ds["H"].values[~c]) and np.array_equal(x["E_sensible_J"].values[~c],ds["E_sensible_J"].values[~c]),"untouched fields")
            if name=="sham":g["sham"]=np.array_equal(tr["H_new"],H) and np.array_equal(tr["E_new"],E) and rep["air_final"]==aa
            if name=="dry":g["dry"]=rep["evaporated_kg"]>1e-12 and rep["condensed_kg"]==0.
            if name=="mixed":g["mixed"]=rep["evaporated_kg"]>1e-12 and rep["condensed_kg"]>1e-12
            r["cases"][name]=rep;np.savez_compressed(out/(name+".npz"),ids=ids,V_class=M,V=V,W=W,H=H,E=E,**tr)
        g["source_and_fixed_fields"]=digest(ds)==before and sha(raw)==meta["sha256"]
        m=float(ds.attrs["vapor_kg"]);historical=float(ds.attrs["vapor_latent_J"]+ds.attrs["vapor_sensible_J"])
        r["historical_ledger"]={"vapor_export_kg":m,"vapor_export_enthalpy_legacy_J":historical,"would_add_water_kg":m,"not_a_stock":True,"source_owner":before,"source_epoch":240}
        g["separate_history"]=m>1e-7 and historical>0
        x=a.limit([-.8,-.7],[0.,0.],[1.],[0,0]);g["competition"]=math.fsum(-v for v in x)<=1. and abs(x[0]+8/15)<=1e-12 and abs(x[1]+7/15)<=1e-12
        rejected=[]
        for name,aa,reason in (("negative",air(D,-.01,Ta),"air bounds"),("supersaturated",air(D,D,Ta),"air supersaturation domain"),("nonfinite",{"dry_kg":D,"vapor_kg":0.,"enthalpy_J":float("nan")},"air finiteness")):
            try:exchange(V,W,H,E,aa)
            except ValueError as e:
                if str(e)==reason:rejected.append(name)
        r["rejected"]=rejected;g["rejections"]=len(rejected)==3
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    r["gates"]={n:bool(v) for n,v in g.items()};r["wall_s"]=time.monotonic()-wall;r["cpu_s"]=time.process_time()-cpu;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_P4RB_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
