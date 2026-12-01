import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M5");z=p/"e83m5-split.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="0447a5d1089d2bab5471f6b7afaae7d8ffd773693669065f0b90cb574a200d82"
assert z.stat().st_size==116081 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==68 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m5-comparison.json"));a=json.loads(f.read("e83m5-producer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["producer"]==a
    assert r["status"]==a["status"]=="passed_limited" and len(a["gates"])==6 and all(a["gates"].values())
    assert f.read("e83m5-env/head.txt").decode().strip()=="79736934374a1c3b999e4876f78bab348800de14"
    m=json.loads(f.read("e83m5-producer/committed/manifest.json"));assert m==a["manifest"] and m["parent_active"] is False
    assert m["owners"]["source"]["ids"]==[1] and m["owners"]["destination"]["ids"]==[2,3,4]
    assert sha(f.read("e83m5-producer/parent/step1100.restart"))==m["parent_sha256"]
    for role,folder in (("source","e83m5-source"),("destination","e83m5-destination")):
        b=json.loads(f.read(folder+"/result.json"));assert b==r["consumers"][role] and b["status"]=="passed" and b["steps"]==300 and b["invalid_manifest_rejected"] and b["missing_manifest_rejected"]
        prefix="e83m5-producer/committed/"+role+"/"
        assert sha(f.read(prefix+"owner.restart"))==m["owners"][role]["sha256"]==b["digest"]
        for n in ("owner.restart","manifest.json"):assert f.read(prefix+n)==f.read("e83m5-input/"+role+"/"+n)
    c=r["comparison"];assert c["all_arrays_exact"] and c["historical_topology_exact"] and c["historical_position_velocity_error"]==c["max_energy_error"]==c["max_momentum_error"]==0 and c["max_position_velocity_force_error"]==[0,0,0]
manifest={"run_id":46639879896,"job_id":142615934303,"artifact_id":15485065659,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M5 same-provider disconnected component partition, no interaction or cross-representation transfer","job_log_sha256":sha((p/"job-142615934303.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M5 exclusive owner split")
