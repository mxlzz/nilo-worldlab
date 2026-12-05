"""P4RH: reversible local air graph, source-derived P4RC territorial advance."""
import copy,hashlib,io,json,math,pathlib,resource,shutil,sys,time,traceback
import numpy as np
import xarray as xr
import p72k_integration as kernel
from p72k_integration import *
import p4rg_local as local
import p4rb_interface as ix
import p4rc_reference as refc
from p3_water import digest,req
VENDOR=pathlib.Path(__file__).resolve().parent/"p4rc_vendor"
PINS={"e81rb_integration.py":"74cb68e73b9fdd1c453f4deb3482cf88215dd4dc","e81ra_discharge.py":"8e1a0b7cd73133045696feb034a780b3e915b0d0"}
def gitblob(raw):return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
for n,h in PINS.items():req(gitblob((VENDOR/n).read_bytes())==h,"pin "+n)
req(gitblob(pathlib.Path(kernel.__file__).read_bytes())=="e724c7fb1d4f6c2ecd1ea7070f5c60526377eb71","G pin")
sys.path.insert(0,str(VENDOR))
req(gitblob((VENDOR.parent/"p4rc_reference.py").read_bytes())=="7cd460f249fab696be55336b851634514b367f4c","C source pin")
req(gitblob((VENDOR.parent/"p4rg_local.py").read_bytes())=="19e0c47260718ca5a113eb7f6ed1a4bba4afa88a","G interface pin")
import e81rb_integration as rb
VERSION="P4RH-v1";FROZEN=("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J");MODE="seed26061109_live";ORIGIN="e9eb975439cee0dc77662f13580b58db3692dc411c58b0d6ef1dc0f32ae961fa"
def write(p,r):ix.write(p,r)
def read(p):return json.loads(p.read_text())
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def filehash(p):return sha_bytes(p.read_bytes())
def combined(ds,side):return sha_bytes(json.dumps({"territory":digest(ds),"sidecar":side},sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def setup():
    kernel.configure();rb.kernel=kernel;rb.b=kernel.b
def parent():
    p=pathlib.Path("evidence/P4/P4RG")
    with ix.verified(p,"p4rg-local.zip","c8a00888c9c5bb72e36a8e0fdabcce176038ece21b73e0fe4ebb6c7b24f7b569",192627,15) as f:
        r=json.loads(f.read("p4rg/result.json"));req(r==read(p/"readback.json") and r["status"]=="passed_limited" and all(r["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","RG archive")
    p=pathlib.Path("p4rc-source/evidence/P4/P4RC")
    with ix.verified(p,"p4rc-coupled.zip","e93d50f8fa4abcd14e3def1910f9b3e92fd369240618b28bf971669faa62f7dc",7196254,416) as f:
        r=json.loads(f.read("p4rc-comparison.json"));req(r==read(p/"readback.json") and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","RC archive")
    ds,_,_=local.sources();req(digest(ds)==ORIGIN,"origin");return ds
def physical_total(ds,air):
    c=ds.core.values.astype(bool);return local.totals(ds.W.values[c],ds.H.values[c],ds.E_sensible_J.values[c],np.asarray(air["v"]),np.asarray(air["U"]))
def expected_geometry(ds,kind):
    _,ids,edges=local.mapping(ds)
    return ids.tolist(),[[min(i,j),max(i,j),0. if kind=="no_mix" else F] for i,j,F in sorted((min(i,j),max(i,j),F) for i,j,F in edges)]
def transition(ds,kind):
    before=digest(ds);s=refc.transition(ds,"dry" if kind=="no_mix" else kind);old=s["air"]
    ids,edges=expected_geometry(ds,kind);D=np.full(len(ids),.6)
    ar={"ids":ids,"edges":edges,"D":D.tolist(),"v":(D/135.*old["vapor_kg"]).tolist(),"U":(D/135.*old["enthalpy_J"]).tolist()}
    req(abs(math.fsum(ar["v"])-old["vapor_kg"])<=1e-10 and abs(math.fsum(ar["U"])-old["enthalpy_J"])<=.001,"transition split")
    s.update(version=VERSION,case=kind,air=ar,air_initial=copy.deepcopy(ar))
    s["base_water_kg"],s["base_enthalpy_J"]=physical_total(ds,ar)
    req(digest(ds)==before,"transition mutated");validate_comp(ds,s,240);return s
def budget_delta(a,z):
    d=lambda n:float(a[n])-float(z[n])
    return 1000.*(d("out")-d("inc")-d("rain")),math.fsum([d("water_out_J"),d("solid_out_J"),d("longwave_out_J"),-d("longwave_in_J"),-d("shortwave_J"),-d("rain_J")])
def validate_comp(ds,side,expected=None):
    a=ds.attrs;mode=a["thermal_mode"];req(mode in MODES,"mode");ref=initial(mode)
    req(set(ds.variables)==set(ref.variables) and set(a)==set(ref.attrs),"schema/duplicate")
    req(all(np.array_equal(ds[k].values,ref[k].values) for k in ref.variables if k not in DYNAMIC),"fixed geometry")
    req(all(ds[k].dims==ref[k].dims and ds[k].shape==ref[k].shape and ds[k].attrs==ref[k].attrs for k in ref.variables),"dimensions/units")
    req(all(a[n]==ref.attrs[n] for n in ref.attrs if n not in LEDGERS+("step","time_s")),"metadata")
    c=ds.core.values.astype(bool);act=ds.active.values.astype(bool)
    M,W,H,q,hl,E=(ds[n].values for n in DYNAMIC);V=M.sum(axis=1)
    req(M.shape==(len(c),2) and np.isfinite(M).all() and np.all(M>=0) and np.all(M[~c]==0),"class stocks")
    req(np.max(np.abs(M.sum(axis=0)-ref.V_class.values.sum(axis=0)))<=1e-9,"class balance")
    req(all(np.isfinite(v).all() for v in (V,W,H,q,hl,E)) and all(np.all(v>=0) and np.all(v[~c]==0) for v in (V,W,H)),"stock bounds")
    req(np.all(V[c]>0) and np.all(W<=geometry(V,A)[1]),"positive solid/capacity G")
    req(np.all(q[~act]==0) and np.all(hl[act]>0) and np.all(hl[~act]==FILM),"hydro cache")
    T=temp(E,capacity(V,W,H),c)
    k=int(a["step"]);req(a["step"]==k and 0<=k<=(481 if mode in ARCH_MODES else STEPS) and a["time_s"]==k*DT and (expected is None or k==expected),"clock")
    req(all(np.isfinite(a[n]) and a[n]>=0 for n in LEDGERS),"ledger")
    rr,sw_expected=forcing_total(mode,k)
    req(abs(a["rain"]-rr)<=1e-10 and a["solid_out"]==a["solid_out_J"]==a["inc"]==0,"boundary/forcing")
    req(abs(a["rain_J"]-rr*CW*(300.-TR))<=.001,"rain energy")
    req(abs(a["shortwave_J"]-sw_expected)<=1e-6,"pulse")
    req(abs(a["vapor_latent_J"]-a["vapor_kg"]*L)<=.001,"latent ledger")

    req(set(side)=={"version","origin","epoch","case","ce","hs","air","air_initial","base_water_kg","base_enthalpy_J","base_ledger","internal"} and side["version"]==VERSION and side["origin"]==ORIGIN and side["epoch"]==k and 240<=k<=260,"compound identity")
    case=side["case"];req(case in ("dry","no_mix","mixed","sham") and side["ce"]==(0. if case=="sham" else ix.a.CE) and side["hs"]==(0. if case=="sham" else 10.),"active coefficients")
    base=side["base_ledger"];req(set(base)==set(LEDGERS) and all(math.isfinite(v) and v>=0 for v in base.values()) and all(a[n]>=base[n] for n in LEDGERS) and all(a[n]==base[n] for n in FROZEN),"ledger history")
    req(all(math.isfinite(side[n]) and side[n]>0 for n in ("base_water_kg","base_enthalpy_J")),"baseline")
    ar=side["air"];ini=side["air_initial"];ids,edges=expected_geometry(ds,case)
    for x in (ar,ini):
        req(set(x)=={"ids","edges","D","v","U"} and x["ids"]==ids and x["edges"]==edges and x["D"]==[.6]*225,"air graph identity")
        local.graph.fields(*[np.asarray(x[n]) for n in ("D","v","U")])
    req(len(ini["v"])==225 and len(ini["U"])==225 and len(set(ini["v"]))==len(set(ini["U"]))==1 and (case not in ("dry","no_mix") or ini["v"]==[0.]*225),"initial air identity")
    internal=side["internal"];req(set(internal)=={"evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"} and all(math.isfinite(v) for v in internal.values()) and internal["evaporated_kg"]>=0 and internal["condensed_kg"]>=0,"internal ledger")
    req(abs(math.fsum(ar["v"])-math.fsum(ini["v"])-internal["evaporated_kg"]+internal["condensed_kg"])<=1e-10 and abs(math.fsum(ar["U"])-math.fsum(ini["U"])-internal["mass_enthalpy_J"]-internal["sensible_J"])<=.001,"internal balance")
    if case=="sham":req(ar==ini and all(v==0 for v in internal.values()),"sham exchange")
    sr=float(V.sum()+a["solid_out"]-total(ref).sum());water,enthalpy=physical_total(ds,ar);bw,be=budget_delta(a,base)
    wr=math.fsum([water,-side["base_water_kg"],bw]);er=math.fsum([enthalpy,-side["base_enthalpy_J"],be])
    req(abs(sr)<=1e-9 and abs(wr)<=1e-5 and abs(er)<=.01,"compound global budget")
    return sr,wr,er
class Coupled(rb.Corrected):
    def __init__(self,ds,side,RBD):
        validate_comp(ds,side);super().__init__(ds,RBD);self.side=copy.deepcopy(side)
    def advance(self,k):
        ds=self.ds;c=self.c;mode=ds.attrs["thermal_mode"]
        M=ds.V_class.values;V=total(ds);W,H,E=(ds[n].values for n in ("W","H","E_sensible_J"))
        T=temp(E,capacity(V,W,H),c)
        h,q,hl,u,prev,rr,out,inc,flowlocal=self.flow(k,False)
        req(inc==0,"undeclared liquid inflow")
        Hflow=np.where(c,h*A,0.);rv=np.where(c,rr*DT*A,0.);re=rv*CW*(300.-TR)
        ew,dw,ewout,wout,linkw,_=transfer(H,T,q*DX*DT,self.t,self.hd,c,self.act,CW)
        req(np.max(np.abs(H+rv+dw-Hflow))<=1e-10 and abs(wout-out)<=1e-10,"water material transfer")
        Eflow=E+re+ew;op1=abs(float(Eflow.sum()+ewout-re.sum()-E.sum()))
        Tf=temp(Eflow,capacity(V,W,Hflow),c)
        z=zphys(ds);fine=fraction(ds);used=fine
        qb,p,nativez=proposal(self.RBD,ds,h,hl,u,prev,used)
        fs=qb*DX*DT;frac=np.column_stack((1.-fine,fine))
        chosen=p
        Mn,dc,amount,gross,classres=move(M,fs,chosen,self.t,self.hd,c,self.act)
        fs=qb*DX*DT;es,dv,esout,sout,links,_=transfer(V,Tf,fs,self.t,self.hd,c,self.act,CS)
        rem,a=remap(V,W,Hflow,fs,self.t,self.hd,c,self.act,A)
        Vn=Mn.sum(axis=1);req(np.max(np.abs(Vn-a["V_after"]))<=1e-10,"aggregate class/remap")
        dV=Vn-V;newz=np.where(c,ds.bedrock.values+Vn/((1-PHI)*A),ds.z0.values)
        exlocal=float(np.max(np.abs(((nativez-z)*(1-PHI)*A-dV)[c])))
        req(exlocal<=1e-10 and np.max(np.abs(newz-nativez))<=1e-12 and np.max(np.abs(V+dv-Vn))<=1e-12,"Exner/geometry")
        req(rem["solid_out_m3"]==sout==esout==0,"solid boundary");req(np.all(Vn[c]>0),"positive solid G")
        gr,ga_a=ga_candidate(a,h,1e-6);Wn=ga_a["GA_W_after"];Hp=ga_a["GA_H_after"]
        Eadv=Eflow+es;op2=abs(float(Eadv.sum()+esout-Eflow.sum()));Cp=capacity(Vn,Wn,Hp);Ta=temp(Eadv,Cp,c)
        sw=np.zeros_like(E);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy()
        if sun(mode,k):sw[c]=.8*600.*A*DT
        li[c]=.95*SIGMA*285.**4*A*DT;lo[c]=.95*SIGMA*Ta[c]**4*A*DT

        Ep=Eadv+sw+li-lo;op3=abs(float(Ep.sum()-Eadv.sum()-(sw+li-lo).sum()))
        # Diagnostic reconstruction of the old pre-evaporation input, never applied.
        sensible_old=10.*(AIR-Ta[c])*A*DT;si[c]=np.maximum(sensible_old,0.);so[c]=np.maximum(-sensible_old,0.)
        legacy_E_before_evap=Eadv+sw+li-lo+si-so
        ar=self.side["air"]
        D,v,U=(np.asarray(ar[n]) for n in ("D","v","U"))
        ixtr,ev=local.stage(Vn[c],Wn[c],Hp[c],Ep[c],D,v,U,ar["edges"],self.side["ce"],self.side["hs"])
        mass=ixtr["mass"];ef=ixtr["sensible"]+ixtr["mass_enthalpy"]
        req(np.max(np.abs(1000.*(ixtr["H_new"]-Hp[c])+mass))<=1e-10 and np.max(np.abs(ixtr["E_new"]-Ep[c]+ef))<=.001,"surface incidence")
        req(np.max(np.abs(ixtr["v_before_mix"]-v-mass))<=1e-10 and np.max(np.abs(ixtr["U_before_mix"]-U-ef))<=.001,"air surface incidence")
        dv=[[] for _ in D];du=[[] for _ in D]
        for i,j,w,e in ixtr["edge_flux"]:
            i,j=int(i),int(j);dv[i].append(-w);dv[j].append(w);du[i].append(-e);du[j].append(e)
        req(max(abs(y-x-math.fsum(d)) for x,y,d in zip(ixtr["v_before_mix"],ixtr["v_new"],dv))<=1e-12 and max(abs(y-x-math.fsum(d)) for x,y,d in zip(ixtr["U_before_mix"],ixtr["U_new"],du))<=1e-8,"air mix incidence")
        ev["air_final"]={**ar,"v":ixtr["v_new"].tolist(),"U":ixtr["U_new"].tolist()}
        Hn=Hp.copy();En=Ep.copy();Hn[c]=ixtr["H_new"];En[c]=ixtr["E_new"]
        req(max(op1,op2,op3,ev["signed_enthalpy_J"],ev["enthalpy_residual_J"])<=.001,"operator energy")
        nxt=ds.copy(deep=True)
        for name,val in (("V_class",Mn),("W",Wn),("H",Hn),("q",q),("hl",hl),("E_sensible_J",En)):np.copyto(nxt[name].values,val)
        at=nxt.attrs;at["step"]=k;at["time_s"]=k*DT
        add={"rain":float(rv.sum()),"out":out,"inc":inc,"solid_out":sout,"erosion":float(-dV[dV<0].sum()),"deposition":float(dV[dV>0].sum()),"release":rem["released_water_m3"],"infiltration":gr["infiltration_m3"],"rain_J":float(re.sum()),"water_out_J":ewout,"solid_out_J":esout,"shortwave_J":float(sw.sum()),"longwave_in_J":float(li.sum()),"longwave_out_J":float(lo.sum())}
        for name,val in add.items():at[name]+=val
        side=copy.deepcopy(self.side);side["epoch"]=k;side["air"]=ev["air_final"]
        internal=side["internal"];internal["evaporated_kg"]+=ev["evaporated_kg"];internal["condensed_kg"]+=ev["condensed_kg"];internal["mass_enthalpy_J"]+=math.fsum(ixtr["mass_enthalpy"].tolist());internal["sensible_J"]+=math.fsum(ixtr["sensible"].tolist())
        sr,wr,er=validate_comp(nxt,side,k)
        bw,be=budget_delta(at,ds.attrs)
        localw=abs(math.fsum([*(1000.*((Wn-W)+(Hn-H))).tolist(),math.fsum(side["air"]["v"])-math.fsum(self.side["air"]["v"]),bw]))
        locale=abs(math.fsum([*(En-E).tolist(),math.fsum(side["air"]["U"])-math.fsum(self.side["air"]["U"]),be]))
        req(localw<=1e-5 and locale<=.01,"signed step budget")
        self.ds=nxt;self.side=side
        Tn=temp(En,capacity(Vn,Wn,Hn),c)
        metrics={**self.limiter,"step":k,"owner":combined(nxt,side),"territory":digest(nxt),"solid_res_m3":sr,"water_res_kg":wr,"enthalpy_res_J":er,"signed_step_water_kg":localw,"signed_step_enthalpy_J":locale,"flow_local":flowlocal,"exner_local":exlocal,"pore_local":rem["max_local_water_residual_m3"],"ga_local":gr["max_local_water_residual_m3"],"max_energy_op":max(op1,op2,op3,ev["signed_enthalpy_J"]),"min_H_m3":float(Hn[c].min()),"T_min_K":float(Tn[c].min()),"T_max_K":float(Tn[c].max()),"exchange":ev,"correction":self.correction,"internal":copy.deepcopy(internal)}
        trace={"V":Vn.copy(),"V_class":Mn.copy(),"p":p.copy(),"chosen_p":chosen.copy(),"W":Wn.copy(),"H":Hn.copy(),"q":q,"hl":hl,"flow_h":h,"qb":qb,"z":newz,"E":En.copy(),"T":Tn,"H_before_evap":Hp.copy(),"legacy_E_before_evap":legacy_E_before_evap,"E_before_exchange":Ep.copy(),"water_link_energy":linkw,"solid_link_energy":links,**{"exchange_"+n:v for n,v in ixtr.items()}}
        return metrics,trace
def observe(ds,side):
    before=combined(ds,side);kernel.b.observe(ds);physical_total(ds,side["air"]);req(combined(ds,side)==before,"observation")
def save(ds,side,folder):
    folder.mkdir();validate_comp(ds,side)
    ds.to_netcdf(folder/"territory.nc",engine="scipy");write(folder/"sidecar.json",side)
    with xr.open_dataset(folder/"territory.nc",engine="scipy") as d:req(digest(d)==digest(ds),"roundtrip territory")
    req(read(folder/"sidecar.json")==side,"roundtrip sidecar")
    m={"version":VERSION,"epoch":side["epoch"],"territory_sha256":filehash(folder/"territory.nc"),"sidecar_sha256":filehash(folder/"sidecar.json"),"owner":combined(ds,side)}
    write(folder/"manifest.json",m);return m
def load(folder,epoch):
    m=read(folder/"manifest.json");req(set(m)=={"version","epoch","territory_sha256","sidecar_sha256","owner"} and m["version"]==VERSION and m["epoch"]==epoch,"manifest identity")
    req(filehash(folder/"territory.nc")==m["territory_sha256"] and filehash(folder/"sidecar.json")==m["sidecar_sha256"],"manifest bytes")
    with xr.open_dataset(folder/"territory.nc",engine="scipy") as x:ds=x.load()
    side=read(folder/"sidecar.json");validate_comp(ds,side,epoch);req(combined(ds,side)==m["owner"],"compound digest");return ds,side
def run(ds,side,RBD,out,last,deadline,observed=False):
    out.mkdir();t=time.monotonic();cpu=time.process_time();r={"status":"running","attempted_step":None};rows=[];snaps={};m=Coupled(ds,side,RBD);before=combined(ds,side)
    try:
        first=side["epoch"]+1;snaps[str(first-1)]=save(m.ds,m.side,out/f"step{first-1}")
        for step in range(first,last+1):
            if time.monotonic()>=deadline:r["status"]="budget";break
            r["attempted_step"]=step
            if observed:observe(m.ds,m.side)
            row,tr=m.advance(step)
            if observed:observe(m.ds,m.side)
            rows.append(row);np.savez_compressed(out/f"step{step}.npz",**tr);snaps[str(step)]=save(m.ds,m.side,out/f"step{step}")
            write(out/"rows.json",rows)
        req(combined(ds,side)==before,"source mutation")
        if len(rows)==last-first+1:r["status"]="passed"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    if str(m.side["epoch"]) not in snaps:
        try:snaps["last_valid"]=save(m.ds,m.side,out/"last_valid")
        except Exception as e:r["snapshot_error"]=repr(e)
    r.update(steps=len(rows),last_owner=combined(m.ds,m.side),last_epoch=m.side["epoch"],snapshots=snaps,last_sidecar=m.side,wall_s=time.monotonic()-t,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:r["max_residuals"]={n:max(abs(x[n]) for x in rows) for n in ("solid_res_m3","water_res_kg","enthalpy_res_J","signed_step_water_kg","signed_step_enthalpy_J","max_energy_op")}
    write(out/"rows.json",rows);write(out/"result.json",r)
    return m.ds,m.side,r
def compare_runs(a,z,first,last):
    for step in range(first,last+1):
        ds,s=load(a/f"step{step}",step);dt,u=load(z/f"step{step}",step);req(combined(ds,s)==combined(dt,u),"state identity")
        if step>first:
            with np.load(a/f"step{step}.npz",allow_pickle=False) as x,np.load(z/f"step{step}.npz",allow_pickle=False) as y:req(set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files),"trace identity")
    return True
def compact(r):
    z=copy.deepcopy(r)
    for x in list(z.get("producer",z).get("cases",{}).values())+([z["consumer"]] if "consumer" in z else []):
        x.pop("last_sidecar",None)
    return z
def produce(out,cp):
    out.mkdir();started=time.monotonic();deadline=started+120;r={"experiment":"P4RH","gates":{},"cases":{},"status":"running","pins":PINS};g=r["gates"]
    try:
        setup();refc.setup();ds=parent();before=digest(ds);RBD=kernel.b.load_provider(out);g["parent_verified"]=True
        refs={}
        for kind in ("dry","mixed","sham"):
            model=refc.Coupled(ds,refc.transition(ds,kind),RBD);row,tr=model.advance(241)
            refs[kind]=(row,tr,model.side["air"]);np.savez_compressed(out/f"reference-{kind}-241.npz",**tr);write(out/f"reference-{kind}-241.json",row)
        finals={}
        for name,kind in (("dry","dry"),("no_mix","no_mix"),("mixed","mixed"),("sham","sham"),("observed","dry")):
            side=transition(ds,kind);d,s,res=run(ds,side,RBD,out/name,260,deadline,name=="observed");r["cases"][name]=res
            write(out/"result.json",r);req(res["status"]=="passed","case "+name+" "+res["status"]);finals[name]=(d,s)
        g["complete"]=all(v["steps"]==20 for v in r["cases"].values())
        r["reference_differences"]={}
        for name in finals:
            kind="dry" if name in ("dry","no_mix","observed") else name;_,tr,ar=refs[kind]
            with np.load(out/name/"step241.npz",allow_pickle=False) as x:
                req(all(np.array_equal(x[n],tr[n]) for n in ("q","hl","flow_h","qb","p","chosen_p","V_class","W","H_before_evap","E_before_exchange","water_link_energy","solid_link_energy","legacy_E_before_evap")),"C pre-exchange exact")
                diffs={n:float(np.max(np.abs(x[n]-tr[n]))) for n in ("H","E","exchange_mass","exchange_sensible","exchange_mass_enthalpy")}
                diffs["air_v"]=abs(math.fsum(x["exchange_v_before_mix"])-ar["vapor_kg"]);diffs["air_U"]=abs(math.fsum(x["exchange_U_before_mix"])-ar["enthalpy_J"])
                tol={"H":1e-12,"E":1e-6,"exchange_mass":1e-12,"exchange_sensible":1e-9,"exchange_mass_enthalpy":1e-9,"air_v":1e-10,"air_U":.001}
                req(all(v<=tol[n] for n,v in diffs.items()),"C first surface reduction");r["reference_differences"][name]=diffs
        g["C_first_stage_and_surface"]=True
        with np.load(out/"dry/step241.npz",allow_pickle=False) as a,np.load(out/"no_mix/step241.npz",allow_pickle=False) as b:
            g["same_first_surface"]=all(np.array_equal(a[n],b[n]) for n in ("H","E","exchange_mass","exchange_sensible","exchange_mass_enthalpy","exchange_v_before_mix","exchange_U_before_mix"))
            qrange=float(np.ptp(a["exchange_air_q"]));edge=float(np.max(np.abs(a["exchange_edge_flux"][:,2])))
        with np.load(out/"dry/step242.npz",allow_pickle=False) as a,np.load(out/"no_mix/step242.npz",allow_pickle=False) as b:
            dif=float(np.max(np.abs(a["exchange_mass"]-b["exchange_mass"])))
            g["local_feedback"]=dif>1e-12 and bool(np.any((a["exchange_mass"]>0)&(b["exchange_mass"]>0))) and qrange>1e-8 and edge>1e-12
        r["feedback"]={"max_mass_difference_kg":dif,"first_q_range":qrange,"first_edge_vapor_kg":edge}
        g["observed_exact"]=compare_runs(out/"dry",out/"observed",240,260) and read(out/"dry/rows.json")==read(out/"observed/rows.json")
        dry=finals["dry"][1]["internal"];mixed=finals["mixed"][1]["internal"];sham=finals["sham"][1]
        g["active_exchange"]=dry["evaporated_kg"]>1e-12 and mixed["evaporated_kg"]>1e-12 and mixed["condensed_kg"]>1e-12
        g["sham"]=sham["air"]==sham["air_initial"] and all(v==0 for v in sham["internal"].values())
        g["source_immutable"]=digest(ds)==before
        r["effects"]={}
        for name,control in (("dry","no_mix"),("dry","sham"),("mixed","sham")):
            a,b=finals[name][0],finals[control][0]
            r["effects"][name+"_vs_"+control]={"max_relief_m":float(np.max(np.abs(zphys(a)-zphys(b)))),"max_H_m3":float(np.max(np.abs(a.H.values-b.H.values))),"max_E_J":float(np.max(np.abs(a.E_sensible_J.values-b.E_sensible_J.values)))}
        shutil.copytree(out/"dry/step250",cp)
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-started;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;write(out/"result.json",r);print("WORLD_P4RH_PRODUCER "+json.dumps(compact(r),sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    setup();started=time.monotonic();ds,side=load(cp,250);out.mkdir();RBD=kernel.b.load_provider(out);checks=[]
    for kind in ("territory","sidecar","graph","epoch","version"):
        p=out/("bad-"+kind);shutil.copytree(cp,p)
        if kind in ("territory","sidecar"):
            file=p/("territory.nc" if kind=="territory" else "sidecar.json");raw=bytearray(file.read_bytes());raw[-1]^=1;file.write_bytes(raw)
        elif kind=="graph":
            s=read(p/"sidecar.json");s["air"]["edges"][0][2]+=.001;write(p/"sidecar.json",s)
            m=read(p/"manifest.json");m["sidecar_sha256"]=filehash(p/"sidecar.json");m["owner"]=combined(ds,s);write(p/"manifest.json",m)
        else:
            m=read(p/"manifest.json");m[kind]=249 if kind=="epoch" else "wrong";write(p/"manifest.json",m)
        try:load(p,250)
        except ValueError as e:
            if kind=="graph":req(str(e)=="air graph identity","semantic rejection reason")
            checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);_,_,r=run(ds,side,RBD,out/"suffix",260,started+60);return int(r["status"]!="passed")
def check(prod,cons,out):
    setup();a=read(prod/"result.json");b=read(cons/"suffix/result.json");checks=read(cons/"corruptions.json")
    exact=compare_runs(prod/"dry",cons/"suffix",250,260) and read(prod/"dry/rows.json")[10:]==read(cons/"suffix/rows.json") and a["cases"]["dry"]["last_owner"]==b["last_owner"]
    r={"producer":a,"consumer":b,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if a["status"]=="passed_limited" and b["status"]=="passed" and exact and checks==["territory","sidecar","graph","epoch","version"] else "negative_or_inconclusive"}
    write(out,r);print("WORLD_P4RH_JSON "+json.dumps(compact(r),sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":check}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
