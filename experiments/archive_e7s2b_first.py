import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E7/E7S2B");z=p/"first.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
assert z.stat().st_size==8221 and sha(z.read_bytes())=="cc18fbb1402fe089dafd2c968ca4b12c1a11717fc0ba4d7adef9b29b194a6343"
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    r=json.loads(f.read("e7s2b-producer/result.json"))
    assert r==json.loads((p/"first_readback.json").read_text()) and r["status"]=="guard_or_runtime_failure" and r["cases"]=={}
    prefix=json.loads(f.read("e7s2b-producer/2606120402/prefix/result.json"))
    assert prefix["steps"]==0 and prefix["attempted_step"] is None and "int32" in prefix["error"]
    assert f.read("e7s2b-env/head.txt").decode().strip()=="02bac98ff0969d137283871cb5293d249a60189b"
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
m={"run_id":47391383974,"job_id":145245378172,"artifact_id":15870578120,"zip_bytes":8221,"zip_sha256":sha(z.read_bytes()),"members":members,"reports_equal":True,"physical_steps":0,"job_log_sha256":sha((p/"job-145245378172.log").read_bytes())}
(p/"first_archive_manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n");print("VERIFIED",len(members))
