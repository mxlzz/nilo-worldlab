import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E82");z=p/"e82-contract.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="73a3310cb9d3f1d369d02738580aad42f64963d8abd4da6897496d2e6af78370"
assert z.stat().st_size==8140699 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==48 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads((p/"readback.json").read_text())
    a=json.loads(f.read("e82-producer/result.json"));b=json.loads(f.read("e82-consumer/result.json"));c=json.loads(f.read("e82-comparison.json"))
    assert r==c=={"producer":a,"consumer":b,"status":"passed","suffix_exact":True}
    assert a["status"]==b["status"]=="passed" and all(a["gates"].values()) and all(b["gates"].values()) and a["archive_reference_exact"]
    assert a["checkpoint"]==b["checkpoint"]
    assert a["cases"]["A"]["event"]==a["cases"]["B"]["event"]
    assert f.read("e82-env/head.txt").decode().strip()=="37b2361d99a939799b879c2c7d0ce7451aaf9af7"
    for n in ("owner.nc","events.json","manifest.json"):assert f.read("e82-producer/A/checkpoint/"+n)==f.read("e82-input/"+n)
    assert sha(f.read("e82-input/owner.nc"))==a["checkpoint"]["sha256"] and sha(f.read("e82-input/events.json"))==a["checkpoint"]["events_sha256"]
    assert f.read("e82-producer/A/events.json")==f.read("e82-consumer/suffix/events.json")
manifest={"run_id":46518523066,"job_id":142200621473,"artifact_id":15424814944,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"suffix_exact":True,"scope":"E8.2 limited sequential physical contract and same-host restart","job_log_sha256":sha((p/"job-142200621473.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; E8.2 contract")
