import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P71")
z=p/"p71-function.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="6e35cef1a540135c128997e0e54f58945926e17fa707c4c632dc8c1b62841feb"
assert z.stat().st_size==1092255 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))
    assert all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("reference/result.json"));b=json.loads(f.read("consumer/seed26061106_live/result.json"));c=json.loads(f.read("compare.json"))
    assert a==log["WORLD_FUNCTION_JSON"] and b==log["WORLD_HORIZON_R_RESTART_JSON"] and c==log["WORLD_HORIZON_R_COMPARE_JSON"]
    assert not a["failed_preregistered_gates"] and all(v["steps"]==480 for v in a["cases"].values())
    assert b["steps"]==240 and len(b["controls"])==7 and all(b["controls"].values()) and c["seed26061106_live"]["suffix_exact"]
    assert a["scientific_outcome"]=="negative_limited" and a["functional_pass_count"]==0 and len(a["cases"])==6
    for prefix,report in (("reference/",a),("consumer/seed26061106_live/",b)):
        for n,h in report["outputs"].items():assert members[prefix+n]["sha256"]==h,(prefix,n)
    m=json.loads(f.read("checkpoint/seed26061106_live/manifest.json"))
    assert m["step"]==240 and m["owner_sha"]==b["input_owner_sha"]
    assert members["checkpoint/seed26061106_live/owner.nc"]["sha256"]==m["sha256"]
    assert m["owner_sha"]==a["cases"]["seed26061106_live"]["snapshots"]["240"]["owner_sha"]
    assert b["final"]["owner_sha"]==a["cases"]["seed26061106_live"]["snapshots"]["480"]["owner_sha"]
    assert members["consumer/seed26061106_live/step0480.nc"]["sha256"]==b["final"]["sha256"]
manifest={"artifact_id":15152324701,"run_id":45894768946,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"checkpoint_verified":True,"output_paths_verified":True}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; reports, checkpoint and output paths")
