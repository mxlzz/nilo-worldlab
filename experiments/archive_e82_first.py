import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E82-first");z=p/"e82-contract.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="7731676ec5b14fe148228f55d9c98ed5933fa682f41f29bf93d2c1a8c2e8ed70"
assert z.stat().st_size==7008380 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==31 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads((p/"readback.json").read_text())
    a=json.loads(f.read("e82-producer/result.json"));b=json.loads(f.read("e82-consumer/result.json"))
    assert r=={"producer":a,"consumer":b}
    assert a["status"]=="passed" and all(a["gates"].values()) and a["archive_reference_exact"]
    assert b["status"]=="failed_or_inconclusive" and "FileExistsError" in b["error"]
    assert f.read("e82-env/head.txt").decode().strip()=="f0408b0a3538cbce098a5de2be010f62a46253c1"
    for n in ("owner.nc","events.json","manifest.json"):assert f.read("e82-producer/A/checkpoint/"+n)==f.read("e82-input/"+n)
    assert sha(f.read("e82-input/owner.nc"))==a["checkpoint"]["sha256"] and sha(f.read("e82-input/events.json"))==a["checkpoint"]["events_sha256"]
manifest={"run_id":46512261006,"job_id":142178409187,"artifact_id":15422623548,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"E8.2 producer passes; consumer failed before evolution due to cwd collision","job_log_sha256":sha((p/"job-142178409187.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; partial contract result")
