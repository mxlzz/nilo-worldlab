"""Preserve first E8.1D instrument failure without reinterpretation."""
import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E81D-first");z=p/"e81d-diagnosis.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="075cf359145fa9a63fc4ec23d13a53a2c39bcabe633d60394023adbb3e60da7a"
assert z.stat().st_size==614791 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==11 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e81d/result.json"))
    assert r==json.loads((p/"readback.json").read_text())
    assert r["status"]=="inconclusive" and len(r["failed_gates"])==1 and "AttributeError" in r["failed_gates"][0]
    assert set(r["cases"])=={"121"} and r["cases"]["121"]["instrumentation_exact"] and r["cases"]["121"]["plain_error"] is None
    assert f.read("e81d-env/head.txt").decode().strip()=="a7a4fe1dc3c2cceecf9aeaed1556720296deabd2"
    for n in ("hydraulic.npz","cache_plain.npz","cache_observed.npz"):assert "e81d/121/"+n in members
manifest={"run_id":46497451336,"job_id":142126050378,"artifact_id":15413649227,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"instrument failure after control121; step235 not attempted","job_log_sha256":sha((p/"job-142126050378.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; instrumentation failure preserved")
