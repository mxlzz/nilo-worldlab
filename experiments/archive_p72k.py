import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72K")
z=p/"p72k-integration.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe"
assert z.stat().st_size==925119 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("reference/result.json"));mode="seed26061110_live";prefix="consumer/"+mode+"/"
    b=json.loads(f.read(prefix+"result.json"));c=json.loads(f.read("compare.json"))
    assert a==json.loads((p/"readback.json").read_text()) and b==json.loads((p/"restart.json").read_text()) and c==json.loads((p/"comparison.json").read_text())
    assert not a["failed_preregistered_gates"] and len(a["cases"])==2 and len(a["regression"])==4
    assert all(x["steps"]==480 for x in a["cases"].values()) and all(x["pre_infiltration_exact"] for x in a["regression"].values())
    assert sum(x["legacy_invalid_steps"] for x in a["cases"].values())==423
    assert len(a["schema_controls"])==3 and all(a["schema_controls"].values())
    assert a["fork"]["live_exact"] and a["fork"]["q_diff"]>1e-7 and a["fork"]["h_diff"]>1e-8
    for folder,report in (("reference/",a),(prefix,b)):
        for n,h in report["outputs"].items():assert members[folder+n]["sha256"]==h,n
    cp=json.loads(f.read("checkpoint/"+mode+"/manifest.json"))
    assert cp["step"]==240 and cp["mode"]==mode and cp["owner_sha"]==a["cases"][mode]["snapshots"]["240"]["owner_sha"]==b["input_owner_sha"]
    assert members["checkpoint/"+mode+"/owner.nc"]["sha256"]==cp["sha256"]
    assert b["steps"]==240 and b["first_step"]==241 and len(b["controls"])==7 and all(b["controls"].values())
    assert c[mode]["suffix_exact"] and c[mode]["owner_sha"]==b["final"]["owner_sha"]==a["cases"][mode]["snapshots"]["480"]["owner_sha"]
    # Compare archived evidence to exact parents and old diagnostic arrays, not a new replay.
    prior=pathlib.Path("evidence/P7/P72D/p72d-diagnosis.zip")
    assert sha(prior.read_bytes())=="83015cf7451ac746771616c3f1e8db6150f72bf6e375286ae2fac0c9621fda20"
    with zipfile.ZipFile(prior) as d:
        for seed in ("seed26061107","seed26061108"):
            n=seed+"-parent.nc";assert f.read("reference/"+n)==d.read(n)
            for kind in ("live","frozen"):
                name=seed+"_"+kind
                for ext in ("json","npz"):
                    n=name+"/diagnostic."+ext
                    assert f.read("reference/legacy-"+n)==d.read(n)
manifest={"artifact_id":15409307143,"run_id":46484213915,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"old_parents_and_diagnostics_exact":True,"suffix_exact":True,"scope":"integrated_G_nominal_limited"}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; G integrated and restart exact")
