"""E7S2B prospective composition-arrangement effect; isolated branch, fixed operator."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile,shutil
import numpy as np
import xarray as xr
from p3_water import digest,sha,req
from e7s2a_control import transform,variance_gate,verified
from e7s1_composition import moran
VENDOR=pathlib.Path(__file__).resolve().parent/"e7s2b_vendor"
PINS={"e81rb_integration.py":"74cb68e73b9fdd1c453f4deb3482cf88215dd4dc","e81ra_discharge.py":"8e1a0b7cd73133045696feb034a780b3e915b0d0"}
def gitblob(raw):return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
for n,h in PINS.items():req(gitblob((VENDOR/n).read_bytes())==h,"pinned operator "+n)
sys.path.insert(0,str(VENDOR))
import e81rb_integration as rb
import e81_scale as scale
SEEDS=(2606120402,2606120403);VERSION="E7S2B-v1"
def write(p,x):scale.write(p,x)
def setup(seed):
    k,b,mode,_=scale.configure(17,seed,"scale17");rb.kernel=k;rb.b=b;k.STEPS=480
    # NetCDF3 cannot encode terrain_seed > int32; retain the same numeric seed and encode only its metadata.
    native_initial=k.initial
    def initial(m):
        ds=native_initial(m);req(int(ds.attrs["terrain_seed"])==seed,"seed identity")
        ds.attrs["terrain_seed"]=str(seed);return ds
    k.initial=b.initial=initial
    req(b.DX==2. and b.DT==.1 and b.A==4.,"profile")
    return k,b,mode
def check_control_archive():
    p=pathlib.Path("evidence/E7/E7S2A")
    with verified(p,"e7s2a-control.zip","82d151a83c862bbacab3d8bb5173c06e59fd6dd4851ffa255ab67d9c525257b9",9) as f:
        r=json.loads(f.read("e7s2a/result.json"));req(r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and all(r["gates"].values()) and all(v["valid_count"]==4 for v in r["cases"].values()),"control evidence")
    req(json.loads((p/"supplemental_audit.json").read_text())["status"]=="passed","control audit")
def geometry(ds,initial):
    core=ds["core"].values.astype(bool);ids=np.flatnonzero(core);x=ds["x"].values[ids];y=ds["y"].values[ids]
    st=(x>16).astype(int)*3+np.digitize(y,[10.,20.],right=True);groups=[np.flatnonzero(st==j) for j in range(6)]
    t=ds["tail"].values;h=ds["head"].values;edges=ds["active"].values.astype(bool)&core[t]&core[h];ix=np.full(len(core),-1,dtype=int);ix[ids]=np.arange(len(ids));i=ix[t[edges]];j=ix[h[edges]]
    M0=initial["V_class"].values[ids];f0=M0[:,1]/M0.sum(axis=1)
    req(len(ids)==225 and len(i)==420 and all(len(q)>0 and np.ptp(f0[q])<=1e-12 for q in groups),"geometry/initial strata")
    return core,ids,st,groups,i,j,f0
def residual(f,f0,groups):
    a=f-f0
    for q in groups:a[q]-=a[q].mean()
    return a
def controls(ds,initial,seedindex,out):
    k,b=rb.kernel,rb.b;before=digest(ds)
    core,ids,st,groups,i,j,f0=geometry(ds,initial)
    M=ds["V_class"].values[ids].copy();V=M.sum(axis=1);f=M[:,1]/V;a=residual(f,f0,groups);I=moran(a,i,j)
    z0=b.zphys(ds);T0=b.temp(ds["E_sensible_J"].values,b.capacity(b.total(ds),ds["W"].values,ds["H"].values),core)
    sham=ds.copy(deep=True);sham["V_class"].values[ids]=transform(M,groups,groups)[0];req(digest(sham)==before,"sham identity")
    arrays={"original":M,"initial_fine":f0,"strata":st,"tail":i,"head":j,"ids":ids,"original_residual":a}
    results=[];states={}
    for n in range(4):
        rng=np.random.Generator(np.random.PCG64(26061204100+4*seedindex+n));perms=[rng.permutation(g) for g in groups];arrays[f"permutation_{n}"]=np.concatenate(perms)
        try:C,off=transform(M,groups,perms)
        except ValueError as e:results.append({"control":n,"valid":False,"physical_valid":False,"error":str(e)});continue
        C2,off2=transform(M,groups,perms)
        x=ds.copy(deep=True);x["V_class"].values[ids]=C;z=b.zphys(x);T=b.temp(x["E_sensible_J"].values,b.capacity(b.total(x),x["W"].values,x["H"].values),core)
        rr=residual(C[:,1]/C.sum(axis=1),f0,groups);J=moran(rr,i,j);vr=float(np.var(rr)/np.var(a)) if np.var(a)>0 else None
        v=float(np.max(np.abs(C.sum(axis=1)-V)));ce=float(np.max(np.abs(C.sum(axis=0)-M.sum(axis=0))));se=max(float(np.max(np.abs(C[g].sum(axis=0)-M[g].sum(axis=0)))) for g in groups)
        physical={"bounds":np.isfinite(C).all() and np.all(C>=0),"local_volume":v<=1e-14,"global_stock":ce<=1e-10,"stratum_stock":se<=1e-10,"other_fields":x.attrs==ds.attrs and np.array_equal(x["V_class"].values[~core],ds["V_class"].values[~core]) and all(x[z].identical(ds[z]) for z in ds.variables if z!="V_class"),"relief":float(np.max(np.abs(z-z0)))<=1e-12,"temperature":float(np.max(np.abs(T-T0)))<=1e-10}
        try:k.validate(x,240);physical["G_validate"]=True
        except ValueError as e:physical["G_validate"]=False
        gates={**physical,"repeat":np.array_equal(C,C2) and np.array_equal(off,off2),"variance_strata":all(variance_gate(a[g],rr[g]) for g in groups),"variance_global":vr is not None and .95<=vr<=1.05,"offset":float(np.max(np.abs(off)))<=.005,"spatial_discrimination":J is not None and I is not None and J<=I-.15}
        gates={z:bool(vv) for z,vv in gates.items()};pv=all(physical.values())
        results.append({"control":n,"valid":all(gates.values()),"physical_valid":bool(pv),"gates":gates,"I":J,"variance_ratio":vr,"local_V_error_m3":v,"class_error_m3":ce,"stratum_error_m3":se,"max_offset":float(np.max(np.abs(off))),"relocated_fine_m3":float(.5*np.abs(C[:,1]-M[:,1]).sum())})
        arrays[f"control_{n}"]=C;arrays[f"residual_{n}"]=rr;arrays[f"offsets_{n}"]=off
        if pv:states[n]=x
    req(digest(ds)==before,"control source mutation")
    np.savez_compressed(out/"controls.npz",**arrays)
    report={"original_I":I,"controls":results,"structural_gate":I is not None and I>=.15 and sum(z["valid"] for z in results)>=3}
    write(out/"controls.json",report);return sham,states,report
def accepted(old,tr,model):
    f=tr["qb"]*rb.b.DX*rb.b.DT;p=tr["chosen_p"];mag=np.abs(f)
    amount=mag[:,None]*p
    req(np.isfinite(amount).all() and np.all(amount>=0),"accepted transport")
    src=np.where(f>=0,model.t,model.hd);dst=np.where(f>=0,model.hd,model.t)
    delta=np.zeros_like(old);np.add.at(delta,src,-amount);np.add.at(delta,dst,amount)
    err=float(np.max(np.abs(old+delta-tr["V_class"])))
    req(err<=1e-10,"accepted incidence")
    return mag,amount,err
def evolve(ds,RBD,out,first,last,deadline):
    k,b=rb.kernel,rb.b;out.mkdir();before=digest(ds);m=rb.Corrected(ds,RBD);rows=[];cor=[];snaps={};N=len(ds.link);L=np.zeros(N);C=np.zeros((N,2));L2=L.copy();C2=C.copy();err=0.;started=time.monotonic();cpu=time.process_time();r={"status":"running","attempted_step":None}
    try:
        snaps[str(first-1)]=b.snap(m.ds,out/f"step{first-1}.nc")
        for step in range(first,last+1):
            if time.monotonic()>=deadline:r["status"]="budget";break
            r["attempted_step"]=step;old=m.ds["V_class"].values.copy();row,tr=m.advance(step);v,c,e=accepted(old,tr,m);err=max(err,e);L+=v;C+=c
            if step>=271:L2+=v;C2+=c
            rows.append(row);cor.append(m.correction)
            if step==first:np.savez_compressed(out/"first.npz",**tr)
            if step in (120,240,270,300):snaps[str(step)]=b.snap(m.ds,out/f"step{step}.nc")
        req(digest(ds)==before,"source mutation")
        if len(rows)==last-first+1:r["status"]="passed"
    except Exception as ex:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(ex))
    if str(m.ds.attrs["step"]) not in snaps:
        try:snaps["last_valid"]=b.snap(m.ds,out/"last_valid.nc")
        except Exception as ex:r["snapshot_error"]=repr(ex)
    r.update(steps=len(rows),last_owner=digest(m.ds),last_epoch=int(m.ds.attrs["step"]),incidence_max_m3=err,transport_m3=float(L.sum()),snapshots=snaps,wall_s=time.monotonic()-started,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(out/"rows.json",rows);write(out/"corrections.json",cor);write(out/"result.json",r)
    np.savez_compressed(out/"transport.npz",gross=L,classes=C,suffix_gross=L2,suffix_classes=C2)
    return m.ds,r
def compare_sham(a,z):
    for n in ("rows.json","corrections.json"):
        req(json.loads((a/n).read_text())==json.loads((z/n).read_text()),"sham rows")
    with np.load(a/"transport.npz",allow_pickle=False) as x,np.load(z/"transport.npz",allow_pickle=False) as y:
        req(set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files),"sham transport")
    for step in (240,270,300):
        with xr.open_dataset(a/f"step{step}.nc",engine="scipy") as x,xr.open_dataset(z/f"step{step}.nc",engine="scipy") as y:req(digest(x)==digest(y),"sham owner")
def effects(original,control,a,z):
    b=rb.b
    with np.load(a/"first.npz",allow_pickle=False) as x,np.load(z/"first.npz",allow_pickle=False) as y:
        hydro={n:float(np.max(np.abs(x[n]-y[n]))) for n in ("q","flow_h","hl")}
    with np.load(a/"transport.npz",allow_pickle=False) as x,np.load(z/"transport.npz",allow_pickle=False) as y:
        L=x["gross"];M=y["gross"];tot=float(L.sum());tc=float(M.sum());tv=float(.5*np.abs(L/tot-M/tc).sum()) if tot>0 and tc>0 else None
    dz=float(np.max(np.abs(b.zphys(original)-b.zphys(control))));df=float(np.max(np.abs(b.fraction(original)-b.fraction(control))))
    hr=all(v<=1e-12 for v in hydro.values());ok=hr and tv is not None and tv>=.01 and dz>=1e-4
    return {"hydraulic_first_step_diffs":hydro,"hydraulic_comparable":hr,"transport_live_m3":tot,"transport_control_m3":tc,"TV":tv,"max_relief_difference_m":dz,"max_fine_difference":df,"effect_gate":ok}
def checkpoint(cp,source):
    cp.mkdir();(cp/"owner.nc").write_bytes(source.read_bytes())
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:d=digest(x)
    write(cp/"manifest.json",{"epoch":270,"version":VERSION,"seed":SEEDS[1],"sha256":sha(cp/"owner.nc"),"owner_sha":d})
def load(cp):
    m=json.loads((cp/"manifest.json").read_text());req(set(m)=={"epoch","version","seed","sha256","owner_sha"} and m["epoch"]==270 and m["version"]==VERSION and m["seed"]==SEEDS[1],"checkpoint identity")
    req(sha(cp/"owner.nc")==m["sha256"],"checkpoint bytes")
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:ds=x.load()
    req(digest(ds)==m["owner_sha"] and ds.attrs["step"]==270,"checkpoint owner");rb.kernel.validate(ds,270);return ds
def produce(out,cp):
    out.mkdir();started=time.monotonic();deadline=started+180;r={"experiment":"E7S2B","pins":PINS,"cases":{},"status":"running"}
    try:
        check_control_archive();setup(SEEDS[0]);RBD=rb.b.load_provider(out)
        for n,seed in enumerate(SEEDS):
            k,b,mode=setup(seed);folder=out/str(seed);folder.mkdir()
            initial=k.initial(mode);req(digest(initial)==digest(k.initial(mode)),"generation")
            parent,pre=evolve(initial,RBD,folder/"prefix",1,240,deadline);req(pre["status"]=="passed","prefix "+pre["status"])
            sham,states,c=controls(parent,initial,n,folder)
            a,ar=evolve(parent,RBD,folder/"original",241,300,deadline);req(ar["status"]=="passed","original "+ar["status"])
            z,zr=evolve(sham,RBD,folder/"sham",241,300,deadline);req(zr["status"]=="passed","sham "+zr["status"])
            compare_sham(folder/"original",folder/"sham")
            effects0=[]
            for j,ds in states.items():
                path=folder/f"control-{j}";x,xr0=evolve(ds,RBD,path,241,300,deadline)
                req(xr0["status"]=="passed","control "+str(j)+" "+xr0["status"])
                fx=effects(a,x,folder/"original",path);fx["control"]=j;fx["instrument_valid"]=c["controls"][j]["valid"]
                effects0.append(fx)
            structural=c["structural_gate"];comparable=all(x["hydraulic_comparable"] and x["TV"] is not None for x in effects0 if x["instrument_valid"])
            n_effect=sum(x["effect_gate"] and x["instrument_valid"] for x in effects0)
            decision="candidate" if structural and comparable and n_effect>=3 else "negative_under_metric" if structural and comparable else "inconclusive_control"
            r["cases"][str(seed)]={"control_report":c,"effects":effects0,"effects_passed":n_effect,"sham_exact":True,"decision":decision,"prefix":pre,"original":ar}
            if n==1:checkpoint(cp,folder/"original/step270.nc")
            write(out/"result.json",r)
        decisions=[v["decision"] for v in r["cases"].values()]
        r["scientific_decision"]="candidate_limited" if all(x=="candidate" for x in decisions) else "inconclusive_control" if "inconclusive_control" in decisions else "negative_under_metric"
        r["status"]="completed"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-started;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_E7S2B_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="completed")
def consume(cp,out):
    started=time.monotonic();setup(SEEDS[1]);ds=load(cp);out.mkdir();RBD=rb.b.load_provider(out);checks=[]
    for kind in ("bytes","epoch","version"):
        p=out/("bad-"+kind);shutil.copytree(cp,p)
        if kind=="bytes":
            raw=bytearray((p/"owner.nc").read_bytes());raw[-1]^=1;(p/"owner.nc").write_bytes(raw)
        else:
            m=json.loads((p/"manifest.json").read_text());m[kind]=0 if kind=="epoch" else "wrong";write(p/"manifest.json",m)
        try:load(p)
        except ValueError:checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);_,r=evolve(ds,RBD,out/"suffix",271,300,started+60);return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"suffix/result.json").read_text());p=prod/str(SEEDS[1])/"original";c=cons/"suffix";checks=json.loads((cons/"corruptions.json").read_text())
    exact=all(json.loads((p/n).read_text())[30:]==json.loads((c/n).read_text()) for n in ("rows.json","corrections.json"))
    with np.load(p/"transport.npz",allow_pickle=False) as x,np.load(c/"transport.npz",allow_pickle=False) as y:
        exact=exact and np.array_equal(x["suffix_gross"],y["gross"]) and np.array_equal(x["suffix_classes"],y["classes"])
    for step in (270,300):
        with xr.open_dataset(p/f"step{step}.nc",engine="scipy") as x,xr.open_dataset(c/f"step{step}.nc",engine="scipy") as y:exact=exact and digest(x)==digest(y)
    r={"producer":a,"consumer":b,"restart_exact":exact,"corruptions_rejected":checks,"scientific_decision":a["scientific_decision"],"status":"completed" if exact and checks==["bytes","epoch","version"] and b["status"]=="passed" else "inconclusive_restart"}
    write(out,r);print("WORLD_E7S2B_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="completed")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
