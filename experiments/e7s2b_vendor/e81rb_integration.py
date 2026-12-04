"""E81RB: bounded integration in isolated branch, historical operators unchanged."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile,shutil
import numpy as np
import xarray as xr
import e81d_diagnose as d
import e81_scale as s
import p72k_integration as kernel
from p6_horizon_r import DX,DT,A,FILM,zphys,limit,req
from e81ra_discharge import correct
from p3_water import digest,sha
VERSION="E81RB-v1"
class Corrected(kernel.Candidate):
    def flow(self,k,freeze=False):
        ds=self.ds;c=self.c;g=self.g
        req(k==ds.attrs["step"]+1,"step")
        z=ds.z0.values if freeze else zphys(ds)
        np.copyto(g.at_node["topographic__elevation"],z)
        np.copyto(self.h,np.where(c,ds.H.values/A,FILM));req(np.array_equal(self.q,ds.q.values) and np.array_equal(self.of._h_links,ds.hl.values),"hydraulic cache")
        old=self.h.copy();prev=np.zeros_like(self.q);prev[self.act]=self.q[self.act]/ds.hl.values[self.act]
        rr=kernel.rate(ds.attrs["thermal_mode"],k);self.of.rainfall_intensity=rr
        req(DT<=self.of.calc_time_step(),"CFL");req(self.of.run_one_step(DT)==DT,"duration")
        q=self.q.copy();hl=np.asarray(self.of._h_links).copy();hh=self.h.copy()
        proposed=q.copy();H=ds.H.values;f=q*DX*DT
        accepted,scale,G=limit(H,f,self.t,self.hd,c,self.act)
        src=np.where(f>=0,self.t,self.hd);affected=scale[src]<1
        q[affected]=accepted[affected]/(DX*DT)
        q,_,_,_,changes,removed=correct(H,q,scale,self.t,self.hd,self.act)
        self.correction={"changes":changes,"removed_m3":removed}
        ff=q*DX*DT;mag=np.abs(ff);src2=np.where(ff>=0,self.t,self.hd);dst2=np.where(ff>=0,self.hd,self.t)
        gross=np.zeros_like(H);incoming=np.zeros_like(H)
        np.add.at(gross,src2,mag);np.add.at(incoming,dst2,mag)
        if np.any(affected):
            Hn=H-gross+incoming+np.where(c,rr*DT*A,0.);hh=np.where(c,Hn/A,FILM)
            np.copyto(self.q,q);np.copyto(self.h,hh)
        req(np.all(gross<=H+1e-12) and np.array_equal(q[~affected],proposed[~affected]),"accepted flux overdraw/identity")
        self.limiter={"limited_nodes":int(np.count_nonzero(scale<1)),"limited_links":int(np.count_nonzero(affected)),"proposal_removed_m3":float(np.abs(ff-f).sum()),"max_overdraw_m3":float(max(0,np.max(gross-H)))}
        div=g.calc_flux_div_at_node(q);local=float(np.max(np.abs((hh-old-(rr-div)*DT)[c])))
        bf=q*self.b*DX*DT;out=float(bf[bf>0].sum());inc=float(-bf[bf<0].sum())
        req(local<=1e-10 and abs(float(div[c].sum()*A*DT)-(out-inc))<=1e-10,"hydraulic local")
        req(np.all(hh>=0) and np.all(hh[~c]==FILM) and np.all(q[~self.act]==0) and np.all(hl[self.act]>0),"hydraulic bounds")
        u=np.zeros_like(q);u[self.act]=q[self.act]/hl[self.act]
        req(np.isfinite(u).all(),"velocity")
        return hh,q,hl,u,prev,rr,out,inc,local

def write(p,x):s.write(p,x)
def configure():
    global kernel,b
    kernel,b,_,_=s.configure(47,26061111,"scale47")
def evidence():
    p=pathlib.Path("evidence/E8/E81RA");z=p/"retry.zip";m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==320572 and sha(z)==m["zip_sha256"]=="7e9ac4ac02aa51adcba1369959e7b0c75fcf593be691dfd0702943e00f7eb385","RA archive")
    req(json.loads((p/"supplemental_audit.json").read_text())["status"]=="passed","RA audit")
    with zipfile.ZipFile(z) as f:
        names=[x.filename for x in f.infolist() if not x.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==7 and set(names)==set(m["members"]),"RA members")
        for n,v in m["members"].items():
            raw=f.read(n);req(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"RA member")
        r=json.loads(f.read("e81ra/result.json"));req(r==json.loads((p/"retry_readback.json").read_text()) and len(r["gates"])==10 and all(r["gates"].values()),"RA report")
        with np.load(io.BytesIO(f.read("e81ra/235.npz")),allow_pickle=False) as a:return {n:a[n].copy() for n in ("h","q","ff")}
def run(model,first,last,out,observed=False):
    out.mkdir();rows=[];corr=[]
    for step in range(first,last+1):
        if observed:b.observe(model.ds)
        row,tr=model.advance(step)
        if observed:b.observe(model.ds)
        rows.append(row);corr.append(model.correction)
        np.savez_compressed(out/f"step{step}.npz",**tr)
        b.snap(model.ds,out/f"step{step}.nc")
        write(out/"rows.json",rows);write(out/"corrections.json",corr)
    return rows,corr
def compare(a,z,steps):
    for step in steps:
        with np.load(a/f"step{step}.npz",allow_pickle=False) as x,np.load(z/f"step{step}.npz",allow_pickle=False) as y:
            req(set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files),"trace identity")
        with xr.open_dataset(a/f"step{step}.nc",engine="scipy") as x,xr.open_dataset(z/f"step{step}.nc",engine="scipy") as y:
            req(digest(x)==digest(y),"owner identity")
def make_checkpoint(cp,source):
    cp.mkdir();(cp/"owner.nc").write_bytes(source.read_bytes())
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:owner=digest(x)
    write(cp/"manifest.json",{"version":VERSION,"epoch":237,"sha256":sha(cp/"owner.nc"),"owner_sha":owner})
def load_checkpoint(cp):
    m=json.loads((cp/"manifest.json").read_text());req(set(m)=={"version","epoch","sha256","owner_sha"} and m["version"]==VERSION and m["epoch"]==237,"checkpoint version/epoch")
    req(sha(cp/"owner.nc")==m["sha256"],"checkpoint bytes")
    with xr.open_dataset(cp/"owner.nc",engine="scipy") as x:ds=x.load()
    req(digest(ds)==m["owner_sha"] and ds.attrs["step"]==237,"checkpoint owner");kernel.validate(ds,237);return ds
def produce(out,cp):
    out.mkdir();t=time.monotonic();r={"experiment":"E81RB","gates":{},"attempts_completed":0};g=r["gates"]
    try:
        expected=evidence();parents,ref=d.load();configure();RBD=b.load_provider(out)
        before={j:digest(x) for j,x in parents.items()}
        for j,p in parents.items():kernel.validate(p,j)
        g["parents"]=True
        a=kernel.Candidate(parents[120],RBD);row,tr=a.advance(121);r["attempts_completed"]+=1
        b.snap(a.ds,out/"legacy121.nc");np.savez_compressed(out/"legacy121.npz",**tr);write(out/"legacy121.json",row)
        r["owner121_archive_exact"]=digest(a.ds)==ref
        ctrl=[]
        for i in range(2):
            m=Corrected(parents[120],RBD);rr,tt=m.advance(121);r["attempts_completed"]+=1
            ctrl.append(m.correction);req(rr==row and d.equal_arrays(tt,tr) and digest(m.ds)==digest(a.ds) and np.array_equal(m.h,a.h) and np.array_equal(m.q,a.q) and np.array_equal(m.of._h_links,a.of._h_links),"control identity")
        g["control_exact"]=all(not q["changes"] for q in ctrl)
        bad=kernel.Candidate(parents[234],RBD)
        try:bad.advance(235)
        except ValueError as e:req(str(e)=="hydraulic bounds" and digest(bad.ds)==before[234],"negative reproduction")
        else:raise ValueError("legacy unexpectedly valid")
        r["attempts_completed"]+=1;g["negative_reproduced"]=True
        a=Corrected(parents[234],RBD);r1,c1=run(a,235,240,out/"corrected");r["attempts_completed"]+=6
        with np.load(out/"corrected/step235.npz",allow_pickle=False) as x:
            g["archived_correction_exact"]=np.array_equal(x["q"],expected["q"]) and np.array_equal(x["flow_h"],expected["h"]) and np.array_equal(x["q"]*2.*.1,expected["ff"]) and c1[0]["changes"]==[{"node":609,"decrements":1,"old_excess_m3":1.7686873200833423e-74}]
        z=Corrected(parents[234],RBD);r2,c2=run(z,235,240,out/"observed",True);r["attempts_completed"]+=6
        compare(out/"corrected",out/"observed",range(235,241));g["observed_exact"]=r1==r2 and c1==c2 and digest(a.ds)==digest(z.ds)
        g["source_immutable"]=before=={j:digest(x) for j,x in parents.items()}
        g["complete"]=a.ds.attrs["step"]==240 and z.ds.attrs["step"]==240
        make_checkpoint(cp,out/"corrected/step237.nc")
        r["corrections"]=c1;r["final_owner"]=digest(a.ds);r["max_residuals"]={n:max(abs(x[n]) for x in r1) for n in ("class_res","solid_res","water_res","energy_res","max_energy_op","flow_local")}
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_E81RB_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir();configure();ds=load_checkpoint(cp);RBD=b.load_provider(out);t=time.monotonic();checks=[]
    for kind in ("bytes","epoch","version"):
        p=out/("bad-"+kind);shutil.copytree(cp,p)
        if kind=="bytes":
            raw=bytearray((p/"owner.nc").read_bytes());raw[-1]^=1;(p/"owner.nc").write_bytes(raw)
        else:
            m=json.loads((p/"manifest.json").read_text());m[kind]=0 if kind=="epoch" else "wrong";write(p/"manifest.json",m)
        try:load_checkpoint(p)
        except ValueError:checks.append(kind)
        else:raise ValueError("corruption accepted")
    model=Corrected(ds,RBD);rows,corr=run(model,238,240,out/"suffix")
    r={"status":"passed","steps":3,"corruptions_rejected":checks,"final_owner":digest(model.ds),"wall_s":time.monotonic()-t,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss};write(out/"result.json",r);return 0
def check(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b0=json.loads((cons/"result.json").read_text())
    compare(prod/"corrected",cons/"suffix",range(238,241))
    exact=all(json.loads((prod/"corrected"/n).read_text())[3:]==json.loads((cons/"suffix"/n).read_text()) for n in ("rows.json","corrections.json")) and a["final_owner"]==b0["final_owner"]
    r={"producer":a,"consumer":b0,"restart_exact":exact,"status":"passed_limited" if a["status"]=="passed_limited" and exact and len(b0["corruptions_rejected"])==3 else "negative_or_inconclusive"}
    write(out,r);print("WORLD_E81RB_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":check}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
