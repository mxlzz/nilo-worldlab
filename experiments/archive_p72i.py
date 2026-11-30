import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/P7/P72I")
z=p/"p72i-closures.zip"
sha=lambda x:hashlib.sha256(x).hexdigest()
expected="ad3fb372318026fe48402aa0b5087f5ad9fc69cb116136c9ba00d4b25a50ff8a"
assert z.stat().st_size==170925 and sha(z.read_bytes())==expected
log=json.loads((p/"readback.json").read_text())
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    a=json.loads(f.read("result.json"))
    assert a==log and a["candidate_pass"]=={"B":True,"G":True} and not a["instrument_errors"] and not any(a["candidate_failures"].values())
    assert len(a["cases"])==6 and len(a["outputs"])==12
    assert set(names)==set(a["outputs"])|{"result.json"}
    for n,h in a["outputs"].items():assert members[n]["sha256"]==h,n
    for k in ("B","G"):
        assert len([n for n,v in a["fixtures"][k].items() if n.startswith("reject_") and v is True])==6
        for mode,c in a["cases"].items():
            assert mode+"-"+k+".npz" in members
            assert c[k]["reference_error_m"]<=1e-11 and c[k]["local_res"]<=1e-12 and c[k]["global_res"]<=1e-10
            if not c["legacy_domain_valid"]:assert c[k]["previously_invalid_eligible_nodes"]>0 and c[k]["infiltration_invalid_nodes_m3"]>0
manifest={"artifact_id":15387201941,"run_id":46435337786,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"candidate_pass":{"B":True,"G":True},"scope":"isolated_numerical_operator"}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; both isolated closures pass")
