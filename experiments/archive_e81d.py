"""Archive E8.1D causal diagnosis and verify readback without new simulation."""
import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E81D");z=p/"e81d-diagnosis.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="105051dd48072308759d04dc887b6f5e007053ad357ac5691c8341c72bad3a88"
assert z.stat().st_size==1243265 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==16 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e81d/result.json"))
    assert r==json.loads((p/"readback.json").read_text())
    assert r["status"]=="diagnosis_passed_limited" and not r["failed_gates"]
    assert f.read("e81d-env/head.txt").decode().strip()=="91e616e5e8c988d6e2873764ca5781636335529b"
    for n,a in r["cases"].items():
        assert json.loads(f.read("e81d/"+n+"/result.json"))==a and a["instrumentation_exact"]
        for name in ("hydraulic.npz","cache_plain.npz","cache_observed.npz"):assert "e81d/"+n+"/"+name in members
    a=r["cases"]["121"];b=r["cases"]["235"]
    assert a["archive_owner121_exact"] and a["plain_error"] is None
    assert b["plain_error"]==b["observed_error"]=={"type":"ValueError","message":"hydraulic bounds"}
    assert b["parent_owner"]==b["plain_owner"]==b["observed_owner"]
    d=b["diagnostic"];assert d["violations"]["negative_h"]==[609] and all(not v for k,v in d["violations"].items() if k!="negative_h")
    n=d["nodes"][0];assert n["stages"]["accepted"]["balance"]["sign"]==0 and n["stages"]["ff"]["balance"]["sign"]==-1
manifest={"run_id":46504945207,"job_id":142152588710,"artifact_id":15420331132,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"E8.1D diagnosis limited; roundtrip volume-discharge overshoot","job_log_sha256":sha((p/"job-142152588710.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; localized diagnosis")
