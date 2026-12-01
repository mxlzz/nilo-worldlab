import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M4A");z=p/"e83m4a-bpm.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="f2d4c3d46028b2f9d276f0e8731fcd1c86760bf5ef18a1baa5ebc1fdffac986f"
assert z.stat().st_size==177206 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==48 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m4a-comparison.json"));a=json.loads(f.read("e83m4a-producer/result.json"));b=json.loads(f.read("e83m4a-consumer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["producer"]==a and r["consumer"]==b
    assert r["status"]==a["status"]=="passed_limited" and b["status"]=="passed"
    assert sum(len(c["gates"]) for c in a["cases"].values())==28 and all(all(c["gates"].values()) for c in a["cases"].values())
    assert a["cases"]["weak_high"]["first_break_step"]==133 and all(a["cases"][n]["first_break_step"] is None for n in ("weak_low","strong_high"))
    assert f.read("e83m4a-env/head.txt").decode().strip()=="6b83175a45ff1a62faf5eecf2b3e34ba0eb6a556"
    for i in ("100","300"):
        n=f"step{i}.restart"
        assert sha(f.read("e83m4a-input/"+n))==a["checkpoints"][i]==b["cases"][i]["digest"]
        assert f.read("e83m4a-input/"+n)==f.read("e83m4a-producer/weak_high/"+n)
        assert r["restart"][i]["all_arrays_exact"] and r["restart"][i]["passed"] and b["cases"][i]["corruption_rejected"]
manifest={"run_id":46634823838,"job_id":142598437630,"artifact_id":15481565678,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M4a two-mass native bond failure, nominal LJ; no material calibration or network","job_log_sha256":sha((p/"job-142598437630.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M4a bond failure")
