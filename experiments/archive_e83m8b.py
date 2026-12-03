import hashlib,json,pathlib,zipfile,math
p=pathlib.Path("evidence/E8/E83M8B");z=p/"e83m8b-thermal-transfer.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="572f24b745d26e29b60389858ffbea6a0de908ed6d11bfc94bc3fcd512b80883"
def digest(q):return sha(json.dumps(q,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
assert z.stat().st_size==213891 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n))
    r=read("e83m8b-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"]
    a=r["producer"];b=r["consumer"]
    assert a==read("e83m8b-producer/result.json") and b==read("e83m8b-consumer/result.json")
    assert len(a["gates"])==15 and all(a["gates"].values()) and b["corruption_rejected"] and b["steps"]==10
    assert f.read("e83m8b-env/head.txt").decode().strip()=="2aa227ba3fe5169164a955f60e49a1301e3c4093"
    ck=read("e83m8b-input.json")
    assert ck==read("e83m8b-producer/checkpoint.json") and ck["digest"]==digest(ck["state"])==a["checkpoint_digest"]==b["checkpoint_digest"] and ck["state"]["step"]==30
    corrupt=read("e83m8b-consumer/corrupt.json");assert corrupt["digest"]==ck["digest"]!=digest(corrupt["state"])
    mix=read("e83m8b-producer/mixed.json");obs=read("e83m8b-producer/observed.json");sham=read("e83m8b-producer/sham.json");fine=read("e83m8b-producer/fine.json");suffix=read("e83m8b-consumer/suffix.json")
    assert mix==obs and mix["states"][10]==ck["state"] and mix["states"][10:]==suffix["states"] and mix["rows"][10:]==suffix["rows"]
    for case in (mix,obs,sham,fine):
        assert [s["step"] for s in case["states"]]==list(range(20,41))
        for i,s in enumerate(case["states"]):
            assert set(s["coarse"])|set(s["local"])=={"A","B"} and not(set(s["coarse"])&set(s["local"]))
            if i:assert digest(s)==case["rows"][i-1]["digest"]
    assert "B" in mix["states"][0]["coarse"] and "B" in mix["states"][1]["local"] and "B" not in mix["states"][1]["coarse"]
    assert mix["states"][-1]["events"]==a["events"] and len(a["events"])==1 and a["events"][0]["projection_error_K"]==a["events"][0]["stock_relative"]==0
    assert sum(x["lateral_abs_J"] for x in mix["rows"])==a["cases"]["mixed"]["lateral_abs_J"]>1 and all(x["lateral_abs_J"]==0 for x in sham["rows"])
    assert all(x["local_J"]<=1e-6 and x["column_J"]<=1e-5 for case in (mix,obs,sham,fine) for x in case["rows"])
    for k in ("A","B"):
        j=0 if k=="A" else 1
        mae=[math.fsum(abs(u-v) for u,v in zip(x["T"][j],y["T"][j]))/64 for x,y in zip(mix["rows"],fine["rows"])]
        assert max(mae)<=2 and mae[-1]<=1
manifest={"run_id":46936392637,"job_id":143659087593,"artifact_id":15638940028,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M8B limited thermal transfer and reciprocal conduction, no G/BPM integration","job_log_sha256":sha((p/"job-143659087593.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M8B")
