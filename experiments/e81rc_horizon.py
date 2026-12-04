"""E81RC dry-horizon continuation; same corrected operator and inherited guards."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile,shutil
import numpy as np
import xarray as xr
import e81rb_integration as rb
from p3_water import digest,sha,req
VERSION="E81RC-v1"
def write(p,r):rb.write(p,r)
def setup():
    rb.configure();rb.kernel.STEPS=480
def parent():
    p=pathlib.Path("evidence/E8/E81RB");z=p/"e81rb-integration.zip";m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==11024694 and sha(z)==m["zip_sha256"]=="10cb84b60aee2d1e6d69e062a334234de071a706719bc198763125cbb6e026ba","RB archive")
    req(json.loads((p/"supplemental_audit.json").read_text())["status"]=="passed","RB audit")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==60 and set(names)==set(m["members"]),"members")
        for n,v in m["members"].items():
            raw=f.read(n);req(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"member "+n)
        r=json.loads(f.read("e81rb-comparison.json"));req(r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"],"report")
        with xr.open_dataset(io.BytesIO(f.read("e81rb-producer/corrected/step240.nc")),engine="scipy") as x:d=x.load()
        req(digest(d)==r["producer"]["final_owner"]=="d8cac4da4cf820e6957c911878b7ee397d352d13496bb158d34521cfc01d9f54","parent digest")
        return d
def checkpoint(cp,source):
    cp.mkdir();(cp/"owner.nc").write_bytes(source.read_bytes())
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:d=digest(x)
    write(cp/"manifest.json",{"epoch":360,"version":VERSION,"sha256":sha(cp/"owner.nc"),"owner_sha":d})
def load(cp):
    m=json.loads((cp/"manifest.json").read_text());req(set(m)=={"epoch","version","sha256","owner_sha"} and m["epoch"]==360 and m["version"]==VERSION,"checkpoint version/epoch")
    req(sha(cp/"owner.nc")==m["sha256"],"checkpoint bytes")
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:d=x.load()
    req(digest(d)==m["owner_sha"] and d.attrs["step"]==360,"checkpoint owner");rb.kernel.validate(d,360);return d
def evolve(ds,RBD,out,start,end,budget,cp=None,fork=False):
    out.mkdir();b=rb.b;k=rb.kernel;wall=time.monotonic();cpu=time.process_time();r={"gates":{},"steps":0,"status":"running","attempted_step":None};g=r["gates"];rows=[];corr=[];dur=[];snaps={};m=None
    try:
        k.validate(ds,start-1);before=digest(ds);mode=ds.attrs["thermal_mode"];force=k.forcing_total(mode,240);rain=ds.attrs["rain"];sw=ds.attrs["shortwave_J"]
        req(all(k.rate(mode,n)==0 and not k.sun(mode,n) and k.forcing_total(mode,n)==force for n in range(start,end+1)),"forcing schedule")
        g["forcing_schedule"]=True;m=rb.Corrected(ds,RBD);snaps[str(start-1)]=b.snap(m.ds,out/f"step{start-1}.nc")
        for step in range(start,end+1):
            if time.monotonic()-wall>=budget:r["status"]="budget";break
            r["attempted_step"]=step;t=time.monotonic();row,tr=m.advance(step);dur.append(time.monotonic()-t)
            if fork and step==start:
                other=rb.Corrected(ds,RBD);b.observe(other.ds);rr,tt=other.advance(step);b.observe(other.ds)
                g["observation_fork_exact"]=row==rr and rb.d.equal_arrays(tr,tt) and digest(m.ds)==digest(other.ds) and m.correction==other.correction
                req(g["observation_fork_exact"],"observation fork")
                np.savez_compressed(out/"fork_plain.npz",**tr);np.savez_compressed(out/"fork_observed.npz",**tt)
            req(m.ds.attrs["rain"]==rain and m.ds.attrs["shortwave_J"]==sw and m.ds.attrs["time_s"]==step*.1 and np.all(m.ds["H"].values>=0),"forcing/clock/bounds")
            rows.append(row);corr.append(m.correction);r["steps"]=len(rows)
            if step%60==0:
                snaps[str(step)]=b.snap(m.ds,out/f"step{step}.nc")
                if step==360 and cp is not None:checkpoint(cp,out/f"step{step}.nc")
        g["source_immutable"]=digest(ds)==before;g["complete"]=len(rows)==end-start+1
        g["guards_and_forcing"]=len(rows)==end-start+1
        if g["complete"]:r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
        elif r["status"]!="budget":r["status"]="negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    if m is not None:
        try:
            if str(m.ds.attrs["step"]) not in snaps:snaps["last_valid"]=b.snap(m.ds,out/"last_valid.nc")
            r["last_owner"]=digest(m.ds);r["last_epoch"]=int(m.ds.attrs["step"]);r["max_dz_from_parent_m"]=float(np.max(np.abs(b.zphys(m.ds)-b.zphys(ds))));r["max_fine_change_from_parent"]=float(np.max(np.abs(b.fraction(m.ds)-b.fraction(ds))))
        except Exception as e:r["last_snapshot_error"]=repr(e)
    if rows:r.update(max_residuals={n:max(abs(x[n]) for x in rows) for n in ("class_res","solid_res","water_res","energy_res","max_energy_op","flow_local")},min_H_m3=min(x["min_H_m3"] for x in rows),corrected_steps=sum(bool(x["changes"]) for x in corr),corrected_nodes=sum(len(x["changes"]) for x in corr),correction_m3=sum(x["removed_m3"] for x in corr),last_row=rows[-1])
    if dur:r.update(step_median_s=float(np.median(dur)),step_p95_s=float(np.percentile(dur,95)))
    r.update(snapshots=snaps,wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(out/"rows.json",rows);write(out/"corrections.json",corr);write(out/"result.json",r)
    return r
def produce(out,cp):
    setup();ds=parent();out.mkdir();RBD=rb.b.load_provider(out)
    r=evolve(ds,RBD,out/"trajectory",241,480,120,cp,True);print("WORLD_E81RC_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    setup();ds=load(cp);out.mkdir();RBD=rb.b.load_provider(out);checks=[]
    for kind in ("bytes","epoch","version"):
        p=out/("bad-"+kind);shutil.copytree(cp,p)
        if kind=="bytes":
            raw=bytearray((p/"owner.nc").read_bytes());raw[-1]^=1;(p/"owner.nc").write_bytes(raw)
        else:
            m=json.loads((p/"manifest.json").read_text());m[kind]=0 if kind=="epoch" else "wrong";write(p/"manifest.json",m)
        try:load(p)
        except ValueError:checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);r=evolve(ds,RBD,out/"trajectory",361,480,90)
    return int(r["status"]!="passed_limited")
def compare(prod,cons,out):
    p=prod/"trajectory";c=cons/"trajectory";a=json.loads((p/"result.json").read_text());b=json.loads((c/"result.json").read_text());checks=json.loads((cons/"corruptions.json").read_text())
    exact=all(json.loads((p/n).read_text())[120:]==json.loads((c/n).read_text()) for n in ("rows.json","corrections.json")) and a["last_owner"]==b["last_owner"]
    for step in (360,420,480):
        with xr.open_dataset(p/f"step{step}.nc",engine="scipy") as x,xr.open_dataset(c/f"step{step}.nc",engine="scipy") as y:exact=exact and digest(x)==digest(y)
    r={"producer":a,"consumer":b,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if a["status"]==b["status"]=="passed_limited" and exact and checks==["bytes","epoch","version"] else "negative_or_inconclusive"}
    write(out,r);print("WORLD_E81RC_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
