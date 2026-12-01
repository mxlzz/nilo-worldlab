import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M1-first");z=p/"e83m1-roof.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="8136784ff107caf4fa6021b23516572caeb98e0d7d5f9b7b48de2affe11dcb93"
assert z.stat().st_size==156737 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==5 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    assert f.read("e83m1-env/head.txt").decode().strip()=="4459774dbff40cb0099c3ce07d1fc4ea34c3ff4e"
    assert "e83m1/coarse.npz" in members and "e83m1/result.json" not in members
log=(p/"job-142311921426.log").read_bytes()
assert b"TypeError: Object of type int32 is not JSON serializable" in log
manifest={"run_id":46550392104,"job_id":142311921426,"artifact_id":15441385633,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"scope":"M1 first instrumental failure, coarse NPZ only, no gates evaluated","job_log_sha256":sha(log)}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M1 incomplete first attempt")
