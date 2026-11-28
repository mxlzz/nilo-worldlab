import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72-original")
z=p/"p72-retention.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="cb9a53430913fbb25e2b864425682dde10e349318f01c99bd4a6378932dea8fd"
assert z.stat().st_size==550774 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("reference/result.json"))
    assert a==log and a["scientific_outcome"]=="invalid_or_incomplete" and not a["pairs"]
    for n,h in a["outputs"].items():assert members["reference/"+n]["sha256"]==h,n
    for mode in ("seed26061107_live","seed26061108_live"):
        c=a["cases"][mode]
        assert c["steps"]==480 and c["last"]["step"]==480 and not c["cuts"]
        for k in ("0","240","480"):
            assert members[f"reference/{mode}/step{int(k):04d}.nc"]["sha256"]==c["snapshots"][k]["sha256"]
        assert c["snapshots"]["480"]["owner_sha"]==c["snapshots"]["last_valid"]["owner_sha"]
    m=json.loads(f.read("checkpoint/seed26061108_live/manifest.json"))
    assert m["step"]==480 and m["owner_sha"]==a["cases"]["seed26061108_live"]["snapshots"]["480"]["owner_sha"]
    assert members["checkpoint/seed26061108_live/owner.nc"]["sha256"]==m["sha256"]
manifest={"artifact_id":15284236136,"run_id":46196581058,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"parent_paths_verified":True,"checkpoint_verified":True,"outcome":"invalid_or_incomplete"}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; both parents and checkpoint")
