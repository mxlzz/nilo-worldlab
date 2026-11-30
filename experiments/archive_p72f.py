import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72F")
z=p/"p72f-retention.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="d669054f69aeade531f3611bd93d7ccf7b2cdf58badab1db5d0056aaa2ee2a7f"
assert z.stat().st_size==908718 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
cmp=json.loads((p/"comparison.json").read_text())
old=pathlib.Path("evidence/P7/P72R/p72r-retention.zip")
assert sha(old.read_bytes())=="265bb026384e4e582d8887130f46a55704587bc757b7d66de6f77a058383481b"
with zipfile.ZipFile(z) as f,zipfile.ZipFile(old) as o:
    assert f.testzip() is None and o.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("reference/result.json"));b=json.loads(o.read("reference/result.json"))
    assert a==log and a["scientific_outcome"]=="invalid_or_incomplete" and not a["pairs"] and not a["stops"]
    assert a["failed_preregistered_gates"]==b["failed_preregistered_gates"]
    assert len(a["cases"])==6
    for n,h in a["outputs"].items():assert members["reference/"+n]["sha256"]==h,n
    for seed in ("seed26061107","seed26061108"):
        assert a["cases"][seed+"_live"]["steps"]==720
        assert a["cases"][seed+"_outlet"]["steps"]==240
        assert a["cases"][seed+"_frozen"]["steps"]==0
    for row in cmp["snapshots"]:
        case=row["case"];k=row["step"];name="last_valid.nc" if k=="last_valid" else f"step{int(k):04d}.nc"
        path=f"reference/{case}/{name}"
        assert row["owner_equal"]==(a["cases"][case]["snapshots"][k]["owner_sha"]==b["cases"][case]["snapshots"][k]["owner_sha"])
        assert row["file_equal"]==(f.read(path)==o.read(path))
    for row in cmp["series"]+cmp["maps"]:
        path="reference/"+row["path"]
        assert row["sha_equal"]==(sha(f.read(path))==sha(o.read(path)))
    assert cmp["cuts_equal"]==all(a["cases"][k]["cuts"]==b["cases"][k]["cuts"] for k in a["cases"])
    for n in ("owner.nc","manifest.json"):
        path="checkpoint/seed26061108_live/"+n
        assert f.read(path)==o.read(path)
    assert "compare.json" not in names and not any(n.startswith("consumer/") for n in names)
manifest={"artifact_id":15376572869,"run_id":46417070492,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"retrospective_comparison_verified":True,"outcome":"invalid_or_incomplete","restart_executed":False}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; regenerated states and retrospective comparison; inconclusive")
