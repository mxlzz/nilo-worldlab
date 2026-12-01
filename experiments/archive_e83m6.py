import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M6");z=p/"e83m6-contact.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="9f90a2838c7db66b97d1ebac8ad257c73f0c9be7abe0685396cc41a781acd27f"
assert z.stat().st_size==667438 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==45 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m6-comparison.json"));a=json.loads(f.read("e83m6-producer/result.json"));b=json.loads(f.read("e83m6-consumer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["producer"]==a and r["consumer"]==b
    assert r["status"]==a["status"]=="passed_limited" and b["status"]=="passed"
    assert sum(len(c["gates"]) for c in a["cases"].values())+len(a["cross_gates"])==25 and all(all(c["gates"].values()) for c in a["cases"].values()) and all(a["cross_gates"].values())
    assert f.read("e83m6-env/head.txt").decode().strip()=="5d4f7a97afe965c0e4ec7673db4f2377d2056b98"
    assert f.read("e83m6-producer/contact/step1600.restart")==f.read("e83m6-input/step1600.restart")
    assert sha(f.read("e83m6-input/step1600.restart"))==a["checkpoint_sha256"]==b["sha256"] and b["corruption_rejected"] and b["steps"]==500
    assert r["restart"]["all_arrays_exact"] and r["restart"]["topology_identity_exact"] and r["restart"]["max_position_velocity_error"]==r["restart"]["max_force_error"]==0
manifest={"run_id":46641704953,"job_id":142622271821,"artifact_id":15485407966,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M6 reciprocal elastic contact in common provider; no deposition or rejoin","job_log_sha256":sha((p/"job-142622271821.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M6 reciprocal contact")
