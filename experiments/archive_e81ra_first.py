import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E81RA");z=p/"first.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
assert z.stat().st_size==2768 and sha(z.read_bytes())=="0dc2ec0c7914ebc9d49b634e756b90ef8effcd09058d98f91c24b5f6c22c57d2"
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    r=json.loads(f.read("e81ra/result.json"))
    assert r==json.loads((p/"first_readback.json").read_text()) and r["status"]=="instrument_or_runtime_failure" and r["cases"]=={} and r["new_physics_steps"]==0 and all(r["gates"].values())
    assert f.read("e81ra-env/head.txt").decode().strip()=="cfac7e19f391728af84e913a3086464bff994ddc"
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
m={"run_id":47195525856,"job_id":144572434728,"artifact_id":15769357046,"zip_bytes":2768,"zip_sha256":sha(z.read_bytes()),"members":members,"reports_equal":True,"scope":"original instrumental failure, no dynamics","job_log_sha256":sha((p/"job-144572434728.log").read_bytes())}
(p/"first_archive_manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n");print("VERIFIED",len(members))
