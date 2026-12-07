"""SR08A bounded experiment, source operators unchanged."""
import hashlib,inspect,io,json,pathlib,resource,shutil,subprocess,sys,time,traceback,zipfile
import numpy as np
import xarray as xr
import e81rc_horizon as rc
import e81rb_integration as rb
import e81d_diagnose as d
from p3_water import digest,sha
from p3_exner import req
from landlab.components import OverlandFlow
BASE="925ab40a433a80acc1bd78325494f31031848f67"
PROTO=pathlib.Path("research/P2/WL_SR_08A_PROTOCOLO_THETA_G.md")
WINDOWS={120:121,234:240,240:246,360:366}
ARCHIVES={"E81":("e81-scale.zip",1075826,"202859590c7e79e0c0c5be7053a8e7e9bf8c164e3a8a248c28adbf5f7116098a",55,"e81-scale/summary.json"),"E81RB":("e81rb-integration.zip",11024694,"10cb84b60aee2d1e6d69e062a334234de071a706719bc198763125cbb6e026ba",60,"e81rb-comparison.json"),"E81RC":("e81rc-horizon.zip",3224632,"70e84f49270c35b4f7fea3da37e5de81a831bd9b141cfa1cb79188d680131cf3",36,"e81rc-comparison.json")}
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,allow_nan=False,indent=2)+"\n")
def read(p):return json.loads(p.read_text())
def archive(name):
    root=pathlib.Path("evidence/E8")/name;fn,size,h,n,report=ARCHIVES[name];p=root/fn;m=read(root/"archive_manifest.json")
    req(p.stat().st_size==size and sha(p)==m["zip_sha256"]==h,"archive identity "+name)
    with zipfile.ZipFile(p) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==n and set(names)==set(m["members"]),"members "+name)
        for k,v in m["members"].items():
            raw=z.read(k);req(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"member "+k)
        req(json.loads(z.read(report))==read(root/"readback.json"),"readback "+name)
    return p
def dataset(raw):
    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:return x.load()
def arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as x:return {k:x[k].copy() for k in x.files}
def config(out):
    req(subprocess.check_output(["git","hash-object",str(PROTO)],text=True).strip()=="2740471abb228e51f1c4314049b5b5bbeff34ad8","protocol identity")
    req(not subprocess.check_output(["git","diff","--name-only",BASE,"HEAD","--","experiments","evidence/E8","evidence/P3/RBD_SOURCE","research/P3/RBD_SOURCE_MANIFEST.json"],text=True).strip().replace("experiments/wl_sr08a.py","").replace("experiments/wl_sr08a_audit.py","").strip(),"inherited files changed")
    for name in ARCHIVES:archive(name)
    src=inspect.getsource(OverlandFlow);(out/"landlab-source.py").write_text(src)
    uses=[x.strip() for x in src.splitlines() if "self._theta" in x]
    write(out/"theta-source.json",uses)
    req(sum("self._theta =" in x for x in uses)==1 and len(uses)>1,"native theta source")
    rc.setup()
    req(rb.b.DX==2. and rb.b.DT==.1 and rb.b.PHI==.4,"profile")
    shutil.rmtree("rbd-upstream",ignore_errors=True)
    return rb.b.load_provider(out)
def parents():
    a,ref=d.load();a[240]=rc.parent()
    with zipfile.ZipFile(archive("E81RC")) as z:
        a[360]=dataset(z.read("e81rc-producer/trajectory/step360.nc"))
        req(digest(a[360])=="dc3ca6c006eb2678efcc1acac989e7021d6d4f148bf6e9057af1cb09f96cc53e","360 digest")
    for k,v in a.items():rb.kernel.validate(v,k)
    return a
class Variant(rb.Corrected):
    def __init__(self,ds,RBD,theta):
        super().__init__(ds,RBD);req(self.of._theta==.8,"inherited theta")
        self.of._theta=theta;self.theta=theta
def law(parent,k,theta):
    return {"base":BASE,"parent_owner":digest(parent),"fork_epoch":k,"theta":theta,"protocol_sha256":sha(PROTO),"source_sha256":sha(pathlib.Path(__file__)),"profile":"47x47-DX2-DT.1-Landlab2.11"}
def snapshot(ds,path):
    rb.b.snap(ds,path)
def capture_step(model,k,folder,count,observe=False,capture=True):
    count["attempts"]+=1;req(count["attempts"]<=48,"attempt budget");write(folder.parent.parent/"attempts.json",count)
    before=digest(model.ds);req(model.of._theta==model.theta,"theta pre")
    cap={}
    targets={rb.Corrected.flow.__code__:"flow",rb.kernel.Candidate.advance.__code__:"advance"}
    def tracer(frame,event,arg):
        prefix=targets.get(frame.f_code)
        if prefix is None:return None
        if event in ("return","exception"):
            for n,v in frame.f_locals.items():
                if isinstance(v,np.ndarray):cap[prefix+"_"+n]=v.copy()
            if prefix=="advance" and isinstance(frame.f_locals.get("a"),dict):
                for n,v in frame.f_locals["a"].items():
                    if isinstance(v,np.ndarray):cap["remap_"+n]=v.copy()
        return tracer
    old=sys.gettrace()
    try:
        if observe:rb.b.observe(model.ds)
        if capture:sys.settrace(tracer)
        row,tr=model.advance(k)
        if observe:rb.b.observe(model.ds)
        req(model.of._theta==model.theta and model.ds.attrs["step"]==k,"theta/epoch")
        if capture:np.savez_compressed(folder/f"capture{k}.npz",**cap)
        snapshot(model.ds,folder/f"step{k}.nc")
        np.savez_compressed(folder/f"step{k}.npz",**tr)
        write(folder/f"row{k}.json",row);write(folder/f"correction{k}.json",model.correction)
        return row,tr,model.correction
    except Exception:
        np.savez_compressed(folder/f"failed{k}.npz",**cap);(folder/f"error{k}.log").write_text(traceback.format_exc());raise
    finally:sys.settrace(old)
def expected(k,row,tr,corr,ds):
    if k==121 or 235<=k<=240:
        with zipfile.ZipFile(archive("E81RB")) as z:
            if k==121:
                p="e81rb-producer/legacy121";r=json.loads(z.read(p+".json"));c={"changes":[],"removed_m3":0}
            else:
                p=f"e81rb-producer/corrected/step{k}"
                r=json.loads(z.read("e81rb-producer/corrected/rows.json"))[k-235]
                c=json.loads(z.read("e81rb-producer/corrected/corrections.json"))[k-235]
            req(digest(ds)==digest(dataset(z.read(p+".nc"))) and d.equal_arrays(tr,arrays(z.read(p+".npz"))),"baseline owner/trace")
    else:
        with zipfile.ZipFile(archive("E81RC")) as z:
            p="e81rc-producer/trajectory/"
            r=json.loads(z.read(p+"rows.json"))[k-241];c=json.loads(z.read(p+"corrections.json"))[k-241]
    req(row==r and corr==c,"baseline row/correction "+str(k))
def checkpoint(folder,k,manifest):
    cp=folder/"checkpoint";cp.mkdir()
    shutil.copyfile(folder/f"step{k}.nc",cp/"owner.nc")
    write(cp/"manifest.json",{**manifest,"epoch":k,"sha256":sha(cp/"owner.nc"),"owner_sha":digest(dataset((cp/"owner.nc").read_bytes()))})
def load(cp,manifest,k):
    m=read(cp/"manifest.json");req(set(m)==set(manifest)|{"epoch","sha256","owner_sha"} and all(m[n]==v for n,v in manifest.items()) and m["epoch"]==k,"checkpoint law")
    req(sha(cp/"owner.nc")==m["sha256"],"checkpoint bytes");ds=dataset((cp/"owner.nc").read_bytes())
    req(digest(ds)==m["owner_sha"],"checkpoint owner");rb.kernel.validate(ds,k);return ds
def produce(out):
    start=time.monotonic();count={"attempts":0};report={"windows":{},"baseline":False,"status":"inconclusive"}
    try:
        RBD=config(out);ps=parents()
        for theta,label in [(.8,"baseline"),(1.,"candidate")]:
            for p,end in WINDOWS.items():
                folder=out/label/str(p);folder.mkdir(parents=True);parent=ps[p];h=digest(parent);m=Variant(parent,RBD,theta);manifest=law(parent,p,theta);write(folder/"law.json",manifest);snapshot(parent,folder/f"step{p}.nc")
                result={"completed":0,"status":"failed"};report["windows"][label+str(p)]=result
                try:
                    for k in range(p+1,end+1):
                        row,tr,corr=capture_step(m,k,folder,count)
                        if theta==.8:expected(k,row,tr,corr,m.ds)
                        elif k==p+1:
                            obs=out/"observed"/str(p);obs.mkdir(parents=True);other=Variant(parent,RBD,theta)
                            rr,tt,cc=capture_step(other,k,obs,count,True,False)
                            req(rr==row and d.equal_arrays(tt,tr) and cc==corr and digest(other.ds)==digest(m.ds),"observation exact")
                        result["completed"]+=1
                        if theta==1 and p in (234,360) and k==p+3:checkpoint(folder,k,manifest)
                    req(digest(parent)==h,"parent mutation");result["status"]="passed"
                except Exception as e:
                    result["error"]=repr(e);(folder/"failure.log").write_text(traceback.format_exc())
                    if theta==.8:raise
            if theta==.8:report["baseline"]=True
        report["status"]="producer_passed" if all(x["status"]=="passed" for x in report["windows"].values()) else "candidate_failed"
    except Exception as e:report["error"]=repr(e);(out/"producer-error.log").write_text(traceback.format_exc())
    finally:
        report.update(attempts=count["attempts"],wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"producer.json",report);write(out/"attempts.json",count)
    return int(report["status"]!="producer_passed")
def consume(out):
    start=time.monotonic();rep={"windows":{},"status":"inconclusive"};count=read(out/"attempts.json")
    try:
        req(read(out/"producer.json")["baseline"],"baseline prerequisite")
        env=out/"consumer-env";env.mkdir();RBD=config(env)
        for p in (234,360):
            folder=out/"candidate"/str(p);cp=folder/"checkpoint"
            if not cp.exists():continue
            k=p+3;manifest=read(folder/"law.json");req(manifest==law(dataset((folder/f"step{p}.nc").read_bytes()),p,1.),"law identity")
            dest=out/"consumer"/str(p);dest.mkdir(parents=True)
            ds=load(cp,manifest,k);rejected=[]
            for kind in ("bytes","epoch","theta","parent_owner"):
                bad=dest/"bad";shutil.copytree(cp,bad)
                if kind=="bytes":
                    raw=bytearray((bad/"owner.nc").read_bytes());raw[-1]^=1;(bad/"owner.nc").write_bytes(raw)
                else:
                    q=read(bad/"manifest.json");q[kind]="wrong";write(bad/"manifest.json",q)
                try:load(bad,manifest,k)
                except ValueError:rejected.append(kind)
                else:raise ValueError("corruption accepted")
                finally:shutil.rmtree(bad)
            m=Variant(ds,RBD,1.);snapshot(ds,dest/f"step{k}.nc")
            for n in range(k+1,WINDOWS[p]+1):
                if not (folder/f"row{n}.json").exists():break
                row,tr,corr=capture_step(m,n,dest,count)
                req(row==read(folder/f"row{n}.json") and corr==read(folder/f"correction{n}.json") and d.equal_arrays(tr,arrays((folder/f"step{n}.npz").read_bytes())) and digest(m.ds)==digest(dataset((folder/f"step{n}.nc").read_bytes())),"replay equality")
            req(m.ds.attrs["step"]==WINDOWS[p],"incomplete replay");rep["windows"][str(p)]=rejected
        req(len(rep["windows"])==2,"missing replay");rep["status"]="passed"
    except Exception as e:rep["error"]=repr(e);(out/"consumer-error.log").write_text(traceback.format_exc())
    finally:
        for name in ARCHIVES:archive(name)
        rep.update(attempts=count["attempts"],wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"consumer.json",rep);write(out/"attempts.json",count)
    return int(rep["status"]!="passed")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume}[sys.argv[1]](pathlib.Path(sys.argv[2])))
