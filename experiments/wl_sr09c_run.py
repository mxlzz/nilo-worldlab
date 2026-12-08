"""SR09C E integration: preserve frozen producer/auditor, isolate restart and restore before readback."""
import json,pathlib,shutil,subprocess,sys,time,traceback
import numpy as np
import wl_sr09c_archive as arc
from wl_sr09c_p0_retention_fixture import inventory,PATTERN,LABELS

def req(v,m):
    if not bool(v):raise ValueError(m)
def read(p):return json.loads(p.read_text())
def save(p,v):arc.save(p,v)
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)
    req(src.read_bytes()==dst.read_bytes(),"copy identity "+str(src))
def command(args,cwd,log):
    with log.open("wb") as f:
        return subprocess.run(args,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=False).returncode
def prepare(seed,work):
    src=work/"producer";box=work/"isolated";box.mkdir()
    # No producer directory, future state, or future arrays are copied into the consumer's workspace.
    for p in sorted(pathlib.Path("experiments").glob("*.py")):copy(p,box/p)
    for p in (pathlib.Path("research/P2/WL_SR_09C_A_PROTOCOLO.md"),pathlib.Path("research/P3/RBD_SOURCE_MANIFEST.json"),pathlib.Path("evidence/P3/RBD_SOURCE/source.zip"),pathlib.Path("evidence/P3/RBD_SOURCE/archive_manifest.json")):
        copy(p,box/p)
    for name in ("initial.json","result.json"):
        p=pathlib.Path("sc-preflight")/str(seed)/name;copy(p,box/p)
    cp=box/"restart"
    for name in ("live/checkpoint210.json","live/law.json","attempts.json"):copy(src/name,cp/name)
    counts=read(cp/"attempts.json")
    req(counts=={"attempts":481,"by_case":{"live":240,"no_sediment":240,"observed":1}},"producer population")
    supplied=sorted(str(p.relative_to(box)) for p in box.rglob("*") if p.is_file())
    req(sorted(str(p.relative_to(cp)) for p in cp.rglob("*") if p.is_file())==["attempts.json","live/checkpoint210.json","live/law.json"],"consumer input population")
    save(work/"consumer-inputs.json",{"cwd":str(box),"argv":["experiments/wl_sr09c_driver.py","consume",str(seed),"restart"],"files":{name:arc.sha((box/name).read_bytes()) for name in supplied},"scope":"separate process/workspace, no future delivered; not a security sandbox"})
def collect(work):
    src=work/"producer";cp=work/"isolated/restart"
    if not (cp/"consumer.json").exists():return
    for name in ("live/checkpoint210.json","live/law.json"):req((src/name).read_bytes()==(cp/name).read_bytes(),"consumer input mutation")
    old=read(src/"attempts.json");new=read(cp/"attempts.json")
    req(old["attempts"]==481 and new["attempts"]==481+new["by_case"].get("replay",0) and new["attempts"]<=511 and all(new["by_case"].get(k)==v for k,v in old["by_case"].items()),"consumer count")
    if (cp/"replay").exists():
        req(not (src/"replay").exists(),"duplicate replay")
        shutil.copytree(cp/"replay",src/"replay")
        # Reuse already encoded replay chunks; no second encoding of complete data.
        idx=arc.index(src);other=arc.index(cp)
        req(set(idx["chunks"]).isdisjoint(other["chunks"]),"chunk collision")
        for name,r in other["chunks"].items():
            req(all(n.startswith("replay/") for n in r["members"]),"consumer chunk population")
            copy(cp/"packed"/name,src/"packed"/name)
        idx["chunks"].update(other["chunks"]);arc.save(src/"packed/index.json",idx)
    for name in ("consumer.json","consumer-error.log"):
        if (cp/name).exists():copy(cp/name,src/name)
    if (cp/"consumer-env").exists():shutil.copytree(cp/"consumer-env",src/"consumer-env")
    copy(cp/"attempts.json",src/"attempts.json")
def meta_files(src):
    for p in sorted(src.rglob("*")):
        if not p.is_file():continue
        r=p.relative_to(src)
        if r.parts[0]=="packed" or (len(r.parts)==2 and r.parts[0] in LABELS and PATTERN.fullmatch(p.name)):continue
        yield p,r
def seal(work,d):
    src=work/"producer";rest=work/"restored";publication=d/"retained";publication.mkdir(parents=True,exist_ok=True)
    # Commit prefix only from indexed chunks. Spool remains in work for fallback.
    for label in LABELS:
        if (src/label).is_dir():arc.pack_pending(src,label)
    inv=inventory(src);save(d/"publication_inventory.json",inv)
    for name in inv["chunks"]:copy(src/"packed"/name,publication/"packed"/name)
    if (src/"packed/index.json").exists():copy(src/"packed/index.json",publication/"packed/index.json")
    for p,r in meta_files(src):copy(p,publication/r)
    # Restore from exactly the publication candidate, not from producer spool.
    req(arc.restore(publication,rest)==inv["members"],"restore population")
    for p,r in meta_files(publication):copy(p,rest/r)
    # Prove restored dynamic bytes and metadata match authoritative spool.
    for name,h in inv["member_sha256"].items():req(arc.sha((rest/name).read_bytes())==h,"restored hash "+name)
    for p,r in meta_files(src):req(p.read_bytes()==(rest/r).read_bytes(),"restored metadata "+str(r))
    return rest
def mask_balance(rest):
    # Protocol G-G already requires local mask closure. Check step-by-step, not only cumulative total.
    g=read(rest/"geometry.json");p=read(rest/"preflight.json")["params"];mask=np.zeros(len(p["z0"]),bool)
    mask[g["geometry"]["live"]["240"]["geometry"]["mask"]]=True
    t=np.array(p["tail"]);h=np.array(p["head"]);sg=mask[t].astype(int)-mask[h].astype(int);dx=p["dx_m"];dt=p["dt_s"];A=p["A_m2"];N=int(mask.sum());tol=N*1e-10
    result={}
    for label in ("live","no_sediment"):
        prev=read(rest/label/"initial.json");mx=0.
        for k in range(1,241):
            row=read(rest/label/f"row{k:03d}.json");st=row["state"]
            delta=float(np.sum((np.asarray(st["H"])-np.asarray(prev["H"]))[mask]))
            net=float(np.sum(np.asarray(st["q"])*dx*dt*sg))
            rain=(72. if k<=60 else 36. if 121<=k<=180 else 0.)/3.6e6*dt*A*N
            source=rain+float(np.sum((np.asarray(row["release_m3"])-np.asarray(row["I_m3"])+np.asarray(row["O_m3"]))[mask]))
            res=abs(delta+net-source);mx=max(mx,res);req(res<=tol,"mask local closure "+label+" "+str(k)+" "+str(res))
            prev=st
        residual=g["common_final_mask"][label]["residual_m3"];req(abs(residual)<=240*tol,"mask cumulative closure")
        result[label]={"max_step_residual_m3":mx,"step_bound_m3":tol,"cumulative_residual_m3":residual,"cumulative_bound_m3":240*tol}
    save(rest/"mask_balance.json",result)
def run(seed,work,d):
    work.mkdir();d.mkdir(parents=True,exist_ok=True);start=time.monotonic()
    stages={"producer":None,"consumer":None,"seal":None,"audit":None,"geometry":None,"mask":None}
    root=pathlib.Path.cwd();work=work.resolve();d=d.resolve()
    try:
        stages["producer"]=command([sys.executable,"experiments/wl_sr09c_driver.py","produce",str(seed),str(work/"producer")],root,d/"producer.log")
        if stages["producer"]==0:
            prepare(seed,work)
            stages["consumer"]=command([sys.executable,"experiments/wl_sr09c_driver.py","consume",str(seed),"restart"],work/"isolated",d/"consumer.log")
            collect(work)
        rest=seal(work,d);stages["seal"]=0
        if stages["producer"]==stages["consumer"]==0:
            stages["audit"]=command([sys.executable,"experiments/wl_sr09c_audit.py",str(rest)],root,d/"audit.log")
            if stages["audit"]==0:
                stages["geometry"]=command([sys.executable,"experiments/wl_sr09c_geometry.py",str(rest)],root,d/"geometry.log")
                if stages["geometry"]==0:mask_balance(rest);stages["mask"]=0
            for name in ("audit.json","geometry.json","mask_balance.json"):
                if (rest/name).exists():copy(rest/name,d/name)
    except Exception:
        (d/"orchestration-error.log").write_text(traceback.format_exc())
    finally:
        if (work/"consumer-inputs.json").exists():copy(work/"consumer-inputs.json",d/"consumer-inputs.json")
        save(d/"stages.json",{"seed":seed,"stages":stages,"wall_s":time.monotonic()-start,"status":"complete" if all(v==0 for v in stages.values()) else "inconclusive"})
    return int(not all(v==0 for v in stages.values()))
if __name__=="__main__":raise SystemExit(run(int(sys.argv[1]),pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3])))
