import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P4/P4RC");z=p/"first.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
assert z.stat().st_size==2696 and sha(z.read_bytes())=="ad02fbf3dc788951774152675180b87787b594a976ffa42b7cf5094f5dd92235"
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    r=json.loads(f.read("p4rc-producer/result.json"))
    assert r==json.loads((p/"first_readback.json").read_text()) and r["status"]=="guard_or_runtime_failure" and r["cases"]=={} and r["gates"]=={}
    assert f.read("p4rc-env/head.txt").decode().strip()=="9ad8a0ea4c9a58f837eae8de8ca5b29a0f4b68e5"
    assert not any(n.startswith("p4rc-producer/legacy") for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
m={"run_id":47434306874,"job_id":145395407487,"artifact_id":15894001182,"zip_bytes":2696,"zip_sha256":sha(z.read_bytes()),"members":members,"reports_equal":True,"physical_steps":0,"job_log_sha256":sha((p/"job-145395407487.log").read_bytes())}
(p/"first_archive_manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n");print("VERIFIED",len(members))
