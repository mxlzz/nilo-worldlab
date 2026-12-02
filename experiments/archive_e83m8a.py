import hashlib,json,pathlib,zipfile,math
p=pathlib.Path("evidence/E8/E83M8A");z=p/"e83m8a-sufficiency.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="b244da32470e8ca18e2b8ffa87189975705f4929b343e0c73374f6e12dda6673"
assert z.stat().st_size==85888 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m8a/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited"
    assert len(r["gates"])==15 and all(r["gates"].values()) and r["new_physics_steps"]==0
    assert f.read("e83m8a-env/head.txt").decode().strip()=="7fbce45ba9eae4d71f9a2efd162cae8e1a413332"
    assert sha(f.read("e83m8a/source_owner.nc"))=="f1b6e24673d574473298cebb8383904d5a85acfe026a286bcd43066fd8321d23"
    h=r["hydraulic"];s=h["source"]
    for name in ("upper","lower","uniform"):
        a=h[name]
        assert all(abs(sum(row[k] for row in a["classes"])-s["V_class"][k])<=1e-12 for k in (0,1))
        assert abs(sum(a["pore_water"])-s["W"])<=1e-12 and a["surface_water"]==s["H"]
        assert all(-1e-12<=x<=s["cap"]/2+1e-12 for x in a["pore_water"])
        assert abs(sum(a["sensible_energy"])+a["surface_energy"]-s["E"])<=.001
    assert abs(h["upper"]["upper_free_capacity"]-h["lower"]["upper_free_capacity"])>1e-6
    m=r["mechanical"]
    assert m["coarse_A"]==m["coarse_B"] and m["edges"][0]!=m["edges"][1]
    assert abs(m["forces"][0]-.01)<=1e-12 and m["forces"][1]==0
    assert max(abs(a-b) for a,b in zip(m["forces"],m["finite_difference"]))<=1e-8
    assert all(r["preflight"].values())
manifest={"run_id":46904372114,"job_id":143542382045,"artifact_id":15616626625,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M8A analytic witnesses and real owner read-only; no new physical integration","job_log_sha256":sha((p/"job-143542382045.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M8A")
