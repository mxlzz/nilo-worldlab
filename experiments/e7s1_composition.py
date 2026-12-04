"""E7S1: retrospective conditional spatial screen, no dynamics or confirmatory claim."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
import xarray as xr
from p3_water import digest
from p3_exner import req
P=pathlib.Path("evidence/P7/P72K")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def moran(r,i,j):
    den=float(r@r)
    return None if den==0 else len(r)/len(i)*float(np.sum(r[i]*r[j]))/den
def permute(r,groups,i,j,seed):
    rng=np.random.Generator(np.random.PCG64(seed));a=np.empty(999)
    for k in range(999):
        z=r.copy()
        for g in groups:
            z[g]=rng.permutation(r[g]);req(np.array_equal(np.sort(z[g]),np.sort(r[g])),"permutation multiset")
        a[k]=moran(z,i,j)
    return a
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def main(out):
    out.mkdir();start=time.perf_counter();r={"experiment":"E7S1","gates":{},"cases":{},"new_physics_steps":0,"scope":"retrospective screen only"};g=r["gates"]
    try:
        z=P/"p72k-integration.zip";m=json.loads((P/"archive_manifest.json").read_text())
        req(z.stat().st_size==m["zip_bytes"]==925119 and sha(z.read_bytes())==m["zip_sha256"]=="87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe","archive")
        i=np.array([0,1,2]);j=i+1;g["analytic"]=abs(moran(np.array([-1.,-1.,1.,1.]),i,j)-1/3)<=1e-15
        g["constant_control"]=moran(np.zeros(4),i,j) is None
        with zipfile.ZipFile(z) as f:
            names=[x.filename for x in f.infolist() if not x.is_dir()]
            req(f.testzip() is None and len(names)==len(set(names))==43 and set(names)==set(m["members"]),"members")
            for k,v in m["members"].items():
                raw=f.read(k);req(len(raw)==v["bytes"] and sha(raw)==v["sha256"],"member "+k)
            old=json.loads(f.read("reference/result.json"))
            req(old==json.loads((P/"readback.json").read_text()) and not old["failed_preregistered_gates"],"report")
            g["archive"]=True;idx=0;eligible=[]
            for seed in (26061109,26061110):
                mode=f"seed{seed}_live";ds=[]
                for step in (0,240,480):
                    raw=f.read(f"reference/{mode}/step{step:04d}.nc");meta=old["cases"][mode]["snapshots"][str(step)]
                    req(sha(raw)==meta["sha256"],"snapshot bytes")
                    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as p:d=p.load()
                    req(digest(d)==meta["owner_sha"] and d.attrs["step"]==step,"snapshot owner");ds.append(d)
                before=[digest(d) for d in ds];base=ds[0];core=base["core"].values.astype(bool);ids=np.flatnonzero(core);req(len(ids)==225,"core")
                x=base["x"].values[ids];y=base["y"].values[ids];strata=(x>16).astype(int)*3+np.digitize(y,[10.,20.],right=True)
                groups=[np.flatnonzero(strata==k) for k in range(6)];req(all(len(q)>0 for q in groups),"strata")
                t=base["tail"].values;h=base["head"].values;active=base["active"].values.astype(bool);edges=active&core[t]&core[h]
                ix=np.full(len(core),-1,dtype=int);ix[ids]=np.arange(len(ids));ii=ix[t[edges]];jj=ix[h[edges]]
                req(len(ii)==420 and np.all((abs(x[ii]-x[jj])+abs(y[ii]-y[jj]))==2),"4-neighbor geometry")
                values=[]
                for d in ds:
                    req(all(np.array_equal(d[k].values,base[k].values) for k in ("core","x","y","tail","head","active")),"fixed geometry")
                    V=d["V_class"].values[ids];req(np.isfinite(V).all() and np.all(V>=0) and np.all(V.sum(axis=1)>0),"stock")
                    values.append(V[:,1]/V.sum(axis=1))
                rows={};res=[]
                for k,step in enumerate((240,480),1):
                    delta=values[k]-values[0];a=delta.copy()
                    for group in groups:a[group]-=a[group].mean()
                    req(np.isfinite(a).all(),"residual");obs=moran(a,ii,jj)
                    if obs is None:
                        null=np.zeros(999);p95=None;repeat=True;candidate=False
                    else:
                        null=permute(a,groups,ii,jj,2606120401+idx);repeat=np.array_equal(null,permute(a,groups,ii,jj,2606120401+idx))
                        p95=float(np.percentile(null,95,method="linear"));candidate=obs>0 and obs>p95
                    req(repeat,"permutation repeat");idx+=1;res.append(a);eligible.append(candidate)
                    rows[str(step)]={"I":obs,"null_p95":p95,"variance":float(np.var(a)),"candidate_cut":bool(candidate),"repeat_exact":bool(repeat),"edges":len(ii),"strata_counts":[len(q) for q in groups]}
                    np.savez_compressed(out/f"{seed}-{step}.npz",ids=ids,x=x,y=y,strata=strata,tail=ii,head=jj,fine_initial=values[0],fine_current=values[k],delta=delta,residual=a,null=null)
                corr=float(np.corrcoef(res[0],res[1])[0,1]) if np.std(res[0])>0 and np.std(res[1])>0 else None
                eligible.append(corr is not None and corr>=.5);r["cases"][str(seed)]={"cuts":rows,"temporal_Pearson":corr,"owner_digests":before}
                req(before==[digest(d) for d in ds],"source mutation")
            g["sources_geometry_stock"]=True;g["permutation_invariants_repeat"]=True;g["source_immutable"]=True
            r["candidate"]=bool(all(eligible));r["screen_decision"]="candidate_for_prospective_test" if r["candidate"] else "not_candidate_under_screen"
        r["status"]="completed_retrospective" if all(g.values()) else "instrument_or_runtime_failure"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    r["gates"]={k:bool(v) for k,v in g.items()};write(out/"result.json",r);print("WORLD_E7S1_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="completed_retrospective")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
