import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72D")
z=p/"p72d-diagnosis.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="83015cf7451ac746771616c3f1e8db6150f72bf6e375286ae2fac0c9621fda20"
assert z.stat().st_size==364965 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
original=pathlib.Path("evidence/P7/P72F/p72f-retention.zip")
assert sha(original.read_bytes())=="d669054f69aeade531f3611bd93d7ccf7b2cdf58badab1db5d0056aaa2ee2a7f"
with zipfile.ZipFile(z) as f,zipfile.ZipFile(original) as o:
    assert f.testzip() is None and o.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("result.json"))
    assert a==log and a["D1_confirmed_limited"] and a["D2_remap_domain_counterexample"] and not a["failed_instrument_gates"]
    assert len(a["cases"])==6 and len(a["fixtures"])==3 and all(a["D1_gates"].values())
    for n,h in a["outputs"].items():assert members[n]["sha256"]==h,n
    for seed in ("seed26061107","seed26061108"):
        assert f.read(seed+"-parent.nc")==o.read("reference/"+seed+"_live/step0480.nc")
        for kind in ("live","frozen","outlet"):
            mode=seed+"_"+kind;c=a["cases"][mode]
            assert c["instrumentation_exact"] and json.loads(f.read(mode+"/diagnostic.json"))==c["diagnostic"]
            assert mode+"/diagnostic.npz" in members
            assert c["diagnostic"]["last_valid_step"]==(480 if kind=="frozen" else 481)
manifest={"artifact_id":15384713497,"run_id":46431004348,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"original_parent_bytes_verified":True,"D1_confirmed_limited":True,"D2_remap_domain_counterexample":True}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; D1/D2 and original parents")
