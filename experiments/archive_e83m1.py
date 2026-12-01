import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M1");z=p/"e83m1-roof.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="72bdd5e390f9026e95f613004c0f98052798faa053dd15cf1da1a8122d7362c1"
assert z.stat().st_size==2231325 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==11 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m1/result.json"))
    assert r==json.loads((p/"readback.json").read_text())
    assert r["status"]=="passed_limited" and len(r["gates"])==14 and all(r["gates"].values())
    assert f.read("e83m1-env/head.txt").decode().strip()=="cfe084d6bfaac4afa6cf8f2a4d53cc3d1034dd68"
    assert set(r["cases"])=={"coarse","fine","graded","zero","double_E","one_support"}
    for n,a in r["cases"].items():
        assert members["e83m1/"+n+".npz"]["bytes"]==a["file_bytes"]
        assert a["equilibrium_pass"]
manifest={"run_id":46559177660,"job_id":142341899384,"artifact_id":15444079919,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M1 isolated nominal linear-elastic reference; not fracture or integrated mechanics","job_log_sha256":sha((p/"job-142341899384.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M1 reference")
