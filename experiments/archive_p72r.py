import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72R")
z=p/"p72r-retention.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="265bb026384e4e582d8887130f46a55704587bc757b7d66de6f77a058383481b"
assert z.stat().st_size==1329250 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
original=pathlib.Path("evidence/P7/P72-original/p72-retention.zip")
assert sha(original.read_bytes())=="cb9a53430913fbb25e2b864425682dde10e349318f01c99bd4a6378932dea8fd"
with zipfile.ZipFile(z) as f,zipfile.ZipFile(original) as o:
    assert f.testzip() is None and o.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("reference/result.json"))
    assert a==log and a["scientific_outcome"]=="invalid_or_incomplete" and not a["pairs"]
    assert len(a["cases"])==6 and len(a["recovered"])==2
    for n,h in a["outputs"].items():assert members["reference/"+n]["sha256"]==h,n
    for seed in ("seed26061107","seed26061108"):
        live=seed+"_live";c=a["cases"][live];prefix="reference/"+live+"/"
        assert c["steps"]==720 and a["recovered"][live]["prefix_exact"] and a["recovered"][live]["roi_nodes"]==120
        assert a["cases"][seed+"_outlet"]["steps"]==240 and a["cases"][seed+"_frozen"]["steps"]==0
        for k in ("0","240","480","600","720"):
            n=prefix+f"step{int(k):04d}.nc"
            assert members[n]["sha256"]==c["snapshots"][k]["sha256"]
            if int(k)<=480:assert f.read(n)==o.read(n)
        assert f.read(prefix+"prefix-original.npz")==o.read(prefix+"series.npz")
    for n in ("owner.nc","manifest.json"):
        path="checkpoint/seed26061108_live/"+n
        assert f.read(path)==o.read(path)
    assert "compare.json" not in names and not any(n.startswith("consumer/") for n in names)
manifest={"artifact_id":15286327243,"run_id":46203208110,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"original_parent_bytes_verified":True,"original_checkpoint_bytes_verified":True,"outcome":"invalid_or_incomplete","restart_executed":False}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; original parents, prefix and checkpoint; inconclusive")
