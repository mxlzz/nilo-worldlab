import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72J")
z=p/"p72j-transient.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="0c3a7d628d553955b16ca43919a050bbceab00606c1ff49e8deb48f92ed0f15d"
assert z.stat().st_size==85685 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("result.json"))
    assert a==log and a["passed"] and not a["failed_gates"] and not a["instrument_errors"]
    assert len(a["cases"])==5 and len(a["outputs"])==22
    assert set(names)==set(a["outputs"])|{"result.json"}
    for n,h in a["outputs"].items():assert members[n]["sha256"]==h,n
    assert a["history"]["B_same_stock_exact"] and a["history"]["G_same_stock_exact"] and a["history"]["ratio"]>2
    assert a["cases"]["ponded"]["0.025"]["native"]["relative_error"]<=.05
manifest={"artifact_id":15389001242,"run_id":46438561891,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"passed":True,"scope":"nominal_transient_operator_not_empirical"}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; transient benchmark passed")
