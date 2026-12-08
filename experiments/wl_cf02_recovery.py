"""CF02A recovery: only verify, reconstruct and audit existing bytes. Never advance physics."""
import json,pathlib,sys,time,traceback
import wl_cf02_archive as arc
from wl_cf02_run import req,read,save,copy,command,meta_files
from wl_cf02_retention_fixture import inventory

def main(fallback,parent,dest):
    start=time.monotonic();stages={"retention":None,"audit":None,"geometry":None}
    report={"physical_advances":0,"artifact_id":16179298253,"stages":stages}
    try:
        src=fallback/"cf-run/producer";cp=fallback/"cf-run/isolated/restart"
        original=fallback/parent
        # All original committed files must match the downloaded copies.
        for line in (parent/"manifest.sha256").read_text().splitlines():
            digest,name=line.split(None,1);p=pathlib.Path(name.strip())
            req(arc.sha(p.read_bytes())==digest and (fallback/p).read_bytes()==p.read_bytes(),"parent "+str(p))
        req((original/"manifest.sha256").read_bytes()==(parent/"manifest.sha256").read_bytes(),"manifest identity")
        counts={"attempts":511,"by_case":{"live":240,"no_external":240,"observed":1,"replay":30}}
        req(read(src/"attempts.json")==read(cp/"attempts.json")==counts,"attempts")
        prod=read(src/"producer.json");cons=read(src/"consumer.json")
        req(prod["status"]==cons["status"]=="passed" and prod["attempts"]==481 and cons["attempts"]==511,"producer consumer status")
        req(prod["cases"]["live"]["owner"]==cons["replay"]["owner"] and prod["cases"]["live"]["last"]==cons["replay"]["last"]==240,"restart owner")
        req((src/"live/checkpoint210.json").read_bytes()==(cp/"live/checkpoint210.json").read_bytes(),"checkpoint copy")
        req((src/"live/law.json").read_bytes()==(cp/"live/law.json").read_bytes(),"law copy")
        inv=inventory(src)
        req(inv==read(parent/"publication_inventory.json") and inv["members"]==1533 and len(inv["chunks"])==52 and not inv["orphans"],"original inventory")
        expected={f"{label}/{kind}{k:03d}.{ext}" for label,first,last in (("live",1,240),("no_external",1,240),("observed",121,121),("replay",211,240)) for k in range(first,last+1) for kind,ext in (("row","json"),("capture","npz"),("scalars","json"))}
        req(set(inv["member_sha256"])==expected,"fixed population")
        for name in inv["member_sha256"]:
            if name.startswith("replay/"):req((cp/name).read_bytes()==(src/name).read_bytes(),"replay copy")
        inputs=read(fallback/"cf-run/consumer-inputs.json")
        restart={n for n in inputs["files"] if n.startswith("restart/")}
        req(restart=={"restart/attempts.json","restart/live/checkpoint210.json","restart/live/law.json"},"consumer input population")
        for name,h in inputs["files"].items():
            if name=="restart/attempts.json":
                b=(json.dumps({"attempts":481,"by_case":{"live":240,"no_external":240,"observed":1}},sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            elif name.startswith("restart/"):b=(cp/name.removeprefix("restart/")).read_bytes()
            elif name.startswith("cf-preflight/"):b=(parent/"p0/initial-1"/pathlib.Path(name).name).read_bytes()
            else:b=pathlib.Path(name).read_bytes()
            req(arc.sha(b)==h,"consumer input hash "+name)
        copy(fallback/"cf-run/consumer-inputs.json",dest/"consumer-inputs.json")
        pub=dest/"retained";rest=fallback/"reconstructed"
        for name in inv["chunks"]:copy(src/"packed"/name,pub/"packed"/name)
        copy(src/"packed/index.json",pub/"packed/index.json")
        for p,r in meta_files(src):copy(p,pub/r)
        # Decode solely from the new publication candidate. Verify exact bytes against original inventory and raw spool.
        data=arc.verify(pub)
        req(set(data)==expected,"reconstruction population")
        for name,b in data.items():
            req(arc.sha(b)==inv["member_sha256"][name] and b==(src/name).read_bytes(),"restored "+name)
            p=rest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        del data
        for p,r in meta_files(pub):copy(p,rest/r)
        for p,r in meta_files(src):req(p.read_bytes()==(rest/r).read_bytes(),"metadata "+str(r))
        save(dest/"publication_inventory.json",inv);stages["retention"]=0
        report["attempts"]=counts;report["members"]=len(expected);report["chunks"]=len(inv["chunks"])
        report["retained_bytes"]=sum(v["bytes"] for v in arc.index(pub)["chunks"].values())
        stages["audit"]=command([sys.executable,"experiments/wl_cf02_audit.py",str(rest)],pathlib.Path.cwd(),dest/"audit.log")
        if (rest/"audit.json").exists():copy(rest/"audit.json",dest/"audit.json")
        if stages["audit"]==0:
            stages["geometry"]=command([sys.executable,"experiments/wl_cf02_geometry.py",str(rest)],pathlib.Path.cwd(),dest/"geometry.log")
            if (rest/"geometry.json").exists():copy(rest/"geometry.json",dest/"geometry.json")
    except Exception as e:
        report["error"]=repr(e);(dest/"error.log").write_text(traceback.format_exc())
    finally:
        report["wall_s"]=time.monotonic()-start
        report["status"]="complete" if all(v==0 for v in stages.values()) else "inconclusive"
        save(dest/"result.json",report);print(json.dumps(report),flush=True)
    return int(report["status"]!="complete")
if __name__=="__main__":raise SystemExit(main(*(pathlib.Path(x) for x in sys.argv[1:])))
