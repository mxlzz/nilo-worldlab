import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M4B-first");z=p/"e83m4b-network.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="d50a333478dd388b53147ba3980ee0d29d0027cedb76032742b260480d0357ee"
assert z.stat().st_size==2678 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==6 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    assert all(n.startswith("e83m4b-env/") for n in names)
    assert f.read("e83m4b-env/head.txt").decode().strip()=="e0593216e2dae66df728df6359456a50eb5d7deb"
    assert b"mpich==5.0.2" in f.read("e83m4b-env/pip-freeze.txt")
log=(p/"job-142603835764.log").read_bytes()
assert b"MPIDI_UCX_init_worker" in log and b"Input/output error" in log
manifest={"run_id":46636378638,"job_id":142603835764,"artifact_id":15481254673,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"scope":"M4b MPI initialization failure before any physical solve","job_log_sha256":sha(log)}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M4b initial environment failure")
