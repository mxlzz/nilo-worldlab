"""E8.1D: observe one hydraulic interval without changing operators."""
import io,json,pathlib,sys,time,traceback,zipfile,hashlib,resource
from fractions import Fraction
import numpy as np
import xarray as xr
import e81_scale as s
from p3_water import digest,sha
from p3_exner import req
ROOT=s.ROOT
P=ROOT/"evidence/E8/E81"
ZIP=P/"e81-scale.zip"
EXPECTED="202859590c7e79e0c0c5be7053a8e7e9bf8c164e3a8a248c28adbf5f7116098a"
def write(p,d):s.write(p,d)
def load():
    man=json.loads((P/"archive_manifest.json").read_text())
    req(ZIP.stat().st_size==1075826 and sha(ZIP)==EXPECTED==man["zip_sha256"],"archive identity")
    with zipfile.ZipFile(ZIP) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==55 and set(names)==set(man["members"]),"archive members")
        for n,m in man["members"].items():
            raw=z.read(n);req(len(raw)==m["bytes"] and hashlib.sha256(raw).hexdigest()==m["sha256"],"member "+n)
        r=json.loads(z.read("e81-scale/summary.json"))
        req(r==json.loads((P/"readback.json").read_text()),"readback")
        a=r["cases"]["scale47"];base="e81-scale/scale47/"
        req(a["steps"]==234 and a["error"]=="ValueError('hydraulic bounds')","prior failure")
        with np.load(io.BytesIO(z.read(base+"series.npz")),allow_pickle=False) as series:
            ref=str(series["owner_sha"][120])
        parents={}
        for step,name,sk in ((120,"step0120.nc","120"),(234,"last_valid.nc","last_valid")):
            raw=z.read(base+name);m=a["snapshots"][sk]
            req(hashlib.sha256(raw).hexdigest()==m["sha256"],"checkpoint bytes")
            with xr.open_dataset(io.BytesIO(raw),engine="scipy") as ds:d=ds.load()
            req(digest(d)==m["owner_sha"] and int(d.attrs["step"])==step,"checkpoint owner")
            parents[step]=d
        req(digest(parents[234])=="4cc8e3110c826a1a222e0659a828e9bcd271acb28fae1b748016ef1320196e8a","failure parent")
        return parents,ref
def attempt(k,b,RBD,parent,observe):
    model=k.Candidate(parent,RBD);start=digest(parent);snap={}
    target=k.f.Base.flow.__code__
    def copy_locals(frame,prefix):
        for n,v in frame.f_locals.items():
            if isinstance(v,np.ndarray):snap[prefix+n]=v.copy()
            elif n in ("rr","local","out","inc") and np.isscalar(v):snap[prefix+n]=np.asarray(v)
    def trace(frame,event,arg):
        if frame.f_code is not target:return None
        if event=="line" and "hh" in frame.f_locals and "proposed" not in frame.f_locals and "native_hh" not in snap:
            copy_locals(frame,"native_")
        if event in ("return","exception"):copy_locals(frame,"final_")
        return trace
    old=sys.gettrace();metrics=None;arrays=None;error=None
    try:
        if observe:sys.settrace(trace)
        metrics,arrays=model.advance(int(parent.attrs["step"])+1)
    except Exception as e:error={"type":type(e).__name__,"message":str(e)}
    finally:sys.settrace(old)
    req(digest(parent)==start,"input mutation")
    cache={"h":model.h.copy(),"q":model.q.copy(),"hl":model.of._h_links.copy()}
    return {"error":error,"owner":digest(model.ds),"metrics":metrics,"arrays":arrays,"cache":cache,"capture":snap}
def equal_arrays(a,b):
    if a is None or b is None:return a is b
    return set(a)==set(b) and all(np.array_equal(a[n],b[n],equal_nan=True) for n in a)
def exact(v):return Fraction(float(v))
def fracinfo(v):
    return {"rational":str(v),"approx":float(v),"sign":int(v>0)-int(v<0)}
def inspect(cap,ds,b):
    h,q,hl,c=(cap["final_"+n] for n in ("hh","q","hl","c"))
    active=ds["active"].values.astype(bool);t=ds["tail"].values;hd=ds["head"].values
    pred={"negative_h":np.flatnonzero(h<0),"halo_h":np.flatnonzero(h[~c]!=b.FILM),"inactive_q":np.flatnonzero((~active)&(q!=0)),"active_hl":np.flatnonzero(active&~(hl>0))}
    pred["halo_h"]=np.flatnonzero((~c)&(h!=b.FILM))
    pred["nonfinite_h"]=np.flatnonzero(~np.isfinite(h));pred["nonfinite_q"]=np.flatnonzero(~np.isfinite(q));pred["nonfinite_hl"]=np.flatnonzero(~np.isfinite(hl))
    report={"violations":{n:v.tolist() for n,v in pred.items()},"minimum_h_m":float(np.min(h)),"nodes":[]}
    for i in pred["negative_h"]:
        i=int(i);H=cap["final_H"][i];rain=exact(float(cap["final_rr"])*b.DT*b.A) if c[i] else Fraction(0)
        row={"node":i,"x_m":float(ds["x"].values[i]),"y_m":float(ds["y"].values[i]),"H_m3":float(H),"hh_m":float(h[i]),"native_h_m":float(cap["native_hh"][i]),"scale":float(cap["final_scale"][i]),"gross_m3":float(cap["final_gross"][i]),"incoming_m3":float(cap["final_incoming"][i]),"stages":{}}
        for label in ("f","accepted","ff"):
            f=cap["final_"+label];source=np.where(f>=0,t,hd);dest=np.where(f>=0,hd,t)
            outgoing=sum((exact(abs(x)) for x in f[source==i]),Fraction(0))
            incoming=sum((exact(abs(x)) for x in f[dest==i]),Fraction(0))
            row["stages"][label]={"outgoing":fracinfo(outgoing),"incoming":fracinfo(incoming),"stock_minus_outgoing":fracinfo(exact(H)-outgoing),"balance":fracinfo(exact(H)-outgoing+incoming+rain)}
        if "final_Hn" in cap:row["Hn_m3"]=float(cap["final_Hn"][i])
        report["nodes"].append(row)
    return report
def main(dest):
    start=time.monotonic();dest.mkdir();rep={"experiment":"E8.1D","cases":{},"failed_gates":[]}
    fail=rep["failed_gates"]
    try:
        parents,ref=load();k,b,mode,_=s.configure(47,26061111,"scale47")
        RBD=b.load_provider(dest)
        for step,parent in parents.items():
            k.validate(parent,step)
            a=attempt(k,b,RBD,parent,False);z=attempt(k,b,RBD,parent,True)
            exact_control=a["error"]==z["error"] and a["owner"]==z["owner"] and a["metrics"]==z["metrics"] and equal_arrays(a["arrays"],z["arrays"]) and equal_arrays(a["cache"],z["cache"])
            folder=dest/str(step+1);folder.mkdir()
            np.savez_compressed(folder/"hydraulic.npz",**z["capture"])
            np.savez_compressed(folder/"cache_plain.npz",**a["cache"])
            np.savez_compressed(folder/"cache_observed.npz",**z["cache"])
            r={"parent_owner":digest(parent),"plain_error":a["error"],"observed_error":z["error"],"plain_owner":a["owner"],"observed_owner":z["owner"],"instrumentation_exact":bool(exact_control)}
            rep["cases"][str(step+1)]=r
            if not exact_control:fail.append(str(step+1)+" instrumentation")
            if "final_hh" in z["capture"]:r["diagnostic"]=inspect(z["capture"],parent,b)
            else:fail.append(str(step+1)+" missing capture")
            if step==120:
                r["archive_owner121_exact"]=a["owner"]==ref
                if a["error"] is not None:fail.append("positive control")
            else:
                if a["error"]!={"type":"ValueError","message":"hydraulic bounds"} or a["owner"]!=digest(parent):fail.append("failure reproduction")
                if not any(r.get("diagnostic",{}).get("violations",{}).get(n,[]) for n in ("negative_h","halo_h","inactive_q","active_hl")):fail.append("guard decomposition")
            write(folder/"result.json",r)
    except Exception as e:traceback.print_exc();fail.append("instrument: "+repr(e))
    rep["wall_s"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["status"]="diagnosis_passed_limited" if not fail else "inconclusive"
    write(dest/"result.json",rep)
    print("WORLD_E81D_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    return int(bool(fail))
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
