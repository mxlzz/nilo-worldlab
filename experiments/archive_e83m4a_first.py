import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M4A-first");z=p/"e83m4a-bpm.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="7fcf6e756e83d752311f5018948ad521756532afd1d084ef8b4911a4981b72d5"
assert z.stat().st_size==13112 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==11 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    assert f.read("e83m4a-env/head.txt").decode().strip()=="e9c7d74a6a89ee448c678536413d08d20e326e6f"
    r=json.loads(f.read("e83m4a-producer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="instrument_or_runtime_failure" and not r["cases"]
    # Keep and expose original provider error, not guessed diagnosis.
    screen=f.read("e83m4a-producer/weak_high/screen.log").decode()
    (p/"screen.log").write_text(screen)
    print("PROVIDER_SCREEN_BEGIN",screen,"PROVIDER_SCREEN_END",sep="\n")
manifest={"run_id":46577117814,"job_id":142402279292,"artifact_id":15453166668,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M4a initial external runtime failure, no completed physical cases","job_log_sha256":sha((p/"job-142402279292.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M4a first attempt")
