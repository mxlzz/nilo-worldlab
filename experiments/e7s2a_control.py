"""E7S2A: retrospective instrument, no dynamics."""
import io,json,pathlib,hashlib,zipfile,sys,time,traceback,resource
import numpy as np
import xarray as xr
from p3_water import digest
from e7s1_composition import moran
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def verified(p,name,expected,n):
    z=p/name;m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==m["zip_bytes"] and sha(z.read_bytes())==expected==m["zip_sha256"],"archive")
    f=zipfile.ZipFile(z);names=[x.filename for x in f.infolist() if not x.is_dir()]
    req(f.testzip() is None and len(names)==len(set(names))==n and set(names)==set(m["members"]),"members")
    for k,v in m["members"].items():
        raw=f.read(k);req(len(raw)==v["bytes"] and sha(raw)==v["sha256"],"member "+k)
    return f
def transform(M,groups,perms):
    V=M.sum(axis=1);f=M[:,1]/V;new=M.copy();offsets=[]
    for g,p in zip(groups,perms):
        req(np.array_equal(np.sort(p),np.sort(g)),"permutation")
        if np.array_equal(p,g):offsets.append(0.);continue
        v=V[g];u=f[p];a=float((np.dot(v,f[g])-np.dot(v,u))/v.sum());x=u+a
        req(np.isfinite(x).all() and np.all((x>=0)&(x<=1)),"out_of_bounds")
        new[g,1]=v*x;new[g,0]=v-new[g,1];offsets.append(a)
    return new,np.array(offsets)
def variance_gate(a,b):
    v=float(np.var(a));w=float(np.var(b));return abs(w-v)<=1e-8*v if v>1e-20 else abs(w-v)<=1e-20
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def main(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E7S2A","gates":{},"cases":{},"new_physics_steps":0};g=r["gates"]
    try:
        V=np.array([1.,2.,3.,4.]);f=np.array([.2,.3,.4,.5]);M=np.column_stack((V*(1-f),V*f));ids=np.arange(4)
        x,a=transform(M,[ids],[ids[::-1]])
        g["fixture"]=bool(abs(a[0])>1e-3 and np.max(np.abs(x.sum(axis=0)-M.sum(axis=0)))<=1e-10 and variance_gate(f,x[:,1]/x.sum(axis=1)))
        g["sham"]=np.array_equal(transform(M,[ids],[ids])[0],M)
        bad=np.array([[100.,0.],[0.,1.]])
        try:transform(bad,[np.arange(2)],[np.array([1,0])])
        except ValueError as e:g["reject_bounds"]=str(e)=="out_of_bounds"
        else:g["reject_bounds"]=False
        pp=pathlib.Path("evidence/P7/P72K");ss=pathlib.Path("evidence/E7/E7S1")
        with verified(pp,"p72k-integration.zip","87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe",43) as P,verified(ss,"e7s1-composition.zip","7b6f71de75506d1fe7fbf5dc443e1628d5986a29ca9ac66a10b1c6e88d5b4b39",9) as S:
            old=json.loads(P.read("reference/result.json"));screen=json.loads(S.read("e7s1/result.json"))
            req(old==json.loads((pp/"readback.json").read_text()) and not old["failed_preregistered_gates"],"P report")
            req(screen==json.loads((ss/"readback.json").read_text()) and screen["candidate"] and all(screen["gates"].values()) and json.loads((ss/"supplemental_audit.json").read_text())["status"]=="passed","S report")
            g["archives"]=True;cut=0
            for seed in (26061109,26061110):
                mode=f"seed{seed}_live";states=[]
                for step in (0,240,480):
                    raw=P.read(f"reference/{mode}/step{step:04d}.nc");m=old["cases"][mode]["snapshots"][str(step)]
                    req(sha(raw)==m["sha256"],"snapshot hash")
                    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as d:ds=d.load()
                    req(digest(ds)==m["owner_sha"],"owner");states.append(ds)
                before=[digest(d) for d in states];base=states[0];core=base["core"].values.astype(bool);ids=np.flatnonzero(core)
                X=base["x"].values[ids];Y=base["y"].values[ids];strata=(X>16).astype(int)*3+np.digitize(Y,[10.,20.],right=True);groups=[np.flatnonzero(strata==k) for k in range(6)]
                t0=base["tail"].values;h0=base["head"].values;edges=base["active"].values.astype(bool)&core[t0]&core[h0];ix=np.full(len(core),-1,dtype=int);ix[ids]=np.arange(len(ids));i=ix[t0[edges]];j=ix[h0[edges]]
                req(len(ids)==225 and len(i)==420 and all(len(q)>0 for q in groups),"geometry")
                M0=base["V_class"].values[ids];f0=M0[:,1]/M0.sum(axis=1)
                req(all(np.ptp(f0[q])<=1e-12 for q in groups),"initial strata constant")
                def residual(f):
                    x=f-f0
                    for q in groups:x[q]-=x[q].mean()
                    return x
                for step,ds in zip((240,480),states[1:]):
                    req(all(np.array_equal(ds[n].values,base[n].values) for n in ("core","x","y","tail","head","active")),"fixed geometry")
                    M=ds["V_class"].values[ids].copy();V=M.sum(axis=1);f=M[:,1]/V;res=residual(f);I=moran(res,i,j)
                    req(abs(I-screen["cases"][str(seed)]["cuts"][str(step)]["I"])<=1e-12,"historical I")
                    result=[];arrays={"ids":ids,"strata":strata,"tail":i,"head":j,"original":M,"initial_fine":f0,"original_residual":res}
                    for z in range(4):
                        rng=np.random.Generator(np.random.PCG64(26061204010+4*cut+z));perms=[rng.permutation(q) for q in groups]
                        try:new,off=transform(M,groups,perms)
                        except ValueError as e:
                            result.append({"valid":False,"error":str(e)});continue
                        new2,off2=transform(M,groups,perms);test=ds.copy(deep=True);test["V_class"].values[ids]=new
                        req(np.array_equal(test["V_class"].values[~core],ds["V_class"].values[~core]) and test.attrs==ds.attrs and all(test[n].identical(ds[n]) for n in ds.variables if n!="V_class"),"other field mutation")
                        fnew=new[:,1]/new.sum(axis=1);resnew=residual(fnew);In=moran(resnew,i,j);vr=float(np.var(resnew)/np.var(res));local=float(np.max(np.abs(new.sum(axis=1)-V)));globalerr=float(np.max(np.abs(new.sum(axis=0)-M.sum(axis=0))));strerr=max(float(np.max(np.abs(new[q].sum(axis=0)-M[q].sum(axis=0)))) for q in groups)
                        gates={"repeat":np.array_equal(new,new2) and np.array_equal(off,off2),"bounds":np.isfinite(new).all() and np.all(new>=0),"local_volume":local<=1e-14,"global_stock":globalerr<=1e-10,"stratum_stock":strerr<=1e-10,"variance_strata":all(variance_gate(res[q],resnew[q]) for q in groups),"variance_global":.95<=vr<=1.05,"offset":float(np.max(np.abs(off)))<=.005,"spatial_discrimination":In is not None and In<=I-.15}
                        gates={k:bool(v) for k,v in gates.items()}
                        result.append({"valid":all(gates.values()),"gates":gates,"I":In,"variance_ratio":vr,"local_V_error_m3":local,"global_class_error_m3":globalerr,"stratum_class_error_m3":strerr,"max_offset":float(np.max(np.abs(off))),"relocated_fine_m3":float(.5*np.abs(new[:,1]-M[:,1]).sum())})
                        arrays[f"control_{z}"]=new;arrays[f"residual_{z}"]=resnew;arrays[f"offsets_{z}"]=off;arrays[f"permutation_{z}"]=np.concatenate(perms)
                    name=f"{seed}-{step}";r["cases"][name]={"original_I":I,"controls":result,"valid_count":sum(x["valid"] for x in result)};np.savez_compressed(out/(name+".npz"),**arrays);cut+=1
                req(before==[digest(x) for x in states],"source mutation")
            g["source_immutable"]=True;g["four_cuts"]=len(r["cases"])==4 and all(x["valid_count"]>=3 for x in r["cases"].values())
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["gates"]={k:bool(v) for k,v in g.items()};r["wall_s"]=time.perf_counter()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_E7S2A_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
