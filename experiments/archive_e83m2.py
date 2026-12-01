import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M2");z=p/"e83m2-interface.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="8e3c9d717c959bb9df02cdc05fd6a8caf9d233adbb405e7bf022aa2c6fe72d05"
assert z.stat().st_size==1324501 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==9 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m2/result.json"))
    assert r==json.loads((p/"readback.json").read_text())
    assert r["status"]=="passed_limited"
    assert f.read("e83m2-env/head.txt").decode().strip()=="b31280caa5723111df1b221299b7a481416e330f"
    assert set(r["cases"])=={"nested","nonnested","patch","disconnected"}
    assert sum(len(a["gates"]) for a in r["cases"].values())==45
    for n,a in r["cases"].items():
        assert members["e83m2/"+n+".npz"]["bytes"]==a["file_bytes"]
        assert all(a["gates"].values())
manifest={"run_id":46559954453,"job_id":142344567609,"artifact_id":15444393326,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M2 isolated static elastic nonmatching interface; no dynamic adaptivity or fracture","job_log_sha256":sha((p/"job-142344567609.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M2 interface")
