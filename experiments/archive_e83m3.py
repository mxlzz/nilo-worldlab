import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M3");z=p/"e83m3-adapt.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="103622cf658c267c0593fc95778d296698cf71a928d4f283b08e4649794661fe"
assert z.stat().st_size==123110 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==16 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m3-comparison.json"));a=json.loads(f.read("e83m3-producer/result.json"));b=json.loads(f.read("e83m3-consumer/result.json"))
    assert r==json.loads((p/"readback.json").read_text())=={"status":"passed_limited","restart_exact":True,"producer":a,"consumer":b}
    assert len(a["gates"])==19 and all(a["gates"].values()) and b["corruption_rejected"] and b["steps"]==20
    assert f.read("e83m3-env/head.txt").decode().strip()=="071b75aa8a9122196cd8608ab83e585a920c4394"
    assert f.read("e83m3-producer/checkpoint.json")==f.read("e83m3-input.json")
    ck=json.loads(f.read("e83m3-input.json"))
    assert ck["digest"]==a["checkpoint_digest"]==b["checkpoint_digest"]==sha(json.dumps(ck["state"],sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    x=json.loads(f.read("e83m3-producer/adaptive.json"));y=json.loads(f.read("e83m3-consumer/suffix.json"))
    assert x["rows"][20:]==y["rows"] and x["states"][20:]==y["states"]
    assert x==json.loads(f.read("e83m3-producer/observed.json"))
manifest={"run_id":46564031722,"job_id":142358374199,"artifact_id":15447231920,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M3 limited 1D thermal adaptation; no mechanical adaptivity or general coarsening","job_log_sha256":sha((p/"job-142358374199.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M3 adaptation")
