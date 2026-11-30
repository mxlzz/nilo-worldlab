"""Retain E8.1 mixed outcome, not a new simulation."""
import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E81");z=p/"e81-scale.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="202859590c7e79e0c0c5be7053a8e7e9bf8c164e3a8a248c28adbf5f7116098a"
assert z.stat().st_size==1075826 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==55 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e81-scale/summary.json"))
    assert r==json.loads((p/"readback.json").read_text())
    assert r["archive_verified"] and r["archive_full_prefix_exact"] and r["archive_owner_prefix_exact"] and r["same_host_regression_exact"]
    assert r["status"]=="guard_or_runtime_failure"
    assert f.read("e81-env/head.txt").decode().strip()=="20ede0a712cd09a8c1fcd949458f09c28cad2103"
    for kind in ("legacy","adapter","scale17","scale32","scale47"):
        a=r["cases"][kind];folder="e81-scale/"+kind+"/"
        b=json.loads(f.read(folder+"result.json"))
        assert {k:v for k,v in a.items() if k!="process_wall_s"}==b
        assert a["steps"]==(234 if kind=="scale47" else 240)
        assert a["status"]==("guard_or_runtime_failure" if kind=="scale47" else "passed")
        for n,m in a["outputs"].items():assert members[folder+n]==m,(kind,n)
        for k,m in a["snapshots"].items():
            n="last_valid.nc" if k=="last_valid" else f"step{int(k):04d}.nc"
            assert members[folder+n]["sha256"]==m["sha256"]
        for k,lim in {"class_res":1e-9,"solid_res":1e-9,"water_res":1e-8,"energy_res":.01,"max_energy_op":.001}.items():assert a["max_residuals"][k]<=lim
    a=r["cases"]["scale47"]
    assert a["attempted_step"]==235 and a["error"]=="ValueError('hydraulic bounds')" and a["snapshots"]["last_valid"]["owner_sha"]==a["last"]["owner_sha"]
    assert "hydraulic bounds" in f.read("e81-scale/scale47.log").decode()
log=p/"job-142111897089.log"
manifest={"run_id":46493452608,"job_id":142111897089,"artifact_id":15413173080,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"same_host_regression_exact":True,"scale47_last_valid_step":234,"scope":"E8.1 mixed outcome; hydraulic guard failure at 235","job_log_sha256":sha(log.read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; E8.1 mixed result")
