import hashlib,json,pathlib,zipfile,io
import numpy as np
p=pathlib.Path("evidence/E8/E83M7V");z=p/"e83m7v-checkpoints.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="c0368ddf24d01ea851bb16f49532aa482b97be76c582cc806d4ff2c7d4b9bb3f"
assert z.stat().st_size==24355040 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m7v/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited"
    assert len(r["gates"])==16 and all(r["gates"].values()) and len(r["producer"]["gates"])==12 and all(r["producer"]["gates"].values())
    assert f.read("e83m7v-env/head.txt").decode().strip()=="3e9d87515b690ae63e287a82aaf26b6c1ed9b3f2"
    with np.load(io.BytesIO(f.read("e83m7v/weak/suffix.npz")),allow_pickle=False) as a:
        assert np.array_equal(a["step"],np.arange(0,6001,10))
        for step in (200,350):
            row=r["cases"][str(step)];raw=f.read(f"e83m7v/weak/step{step}.restart")
            assert sha(raw)==row["checkpoint_sha256"] and sha(f.read(f"e83m7v/corrupt{step}.restart"))!=sha(raw)
            off=step//10
            assert int(a["edges"][off].sum())==row["initial_bonds"] and int(a["edges"][-1].sum())==251
            for name in ("B","C"):
                assert f.read(f"e83m7v/{name}{step}/input.restart")==raw
                with np.load(io.BytesIO(f.read(f"e83m7v/{name}{step}/suffix.npz")),allow_pickle=False) as b:
                    assert np.array_equal(a["step"][off:],b["step"])
                    delta=row[name]["comparison"]
                    assert bool(np.array_equal(a["edges"][off:],b["edges"]))==delta["topology_exact"]
                    err=float(np.max(np.abs(a["atoms"][off:,:,2:8]-b["atoms"][:,:,2:8])))
                    assert err==delta["max_position_velocity_error"]
                    assert int(b["edges"][-1].sum())==row[name]["summary"]["final_bonds"]
                    if name=="C":
                        assert delta["topology_exact"] and err<=1e-10
                        assert np.max(np.abs(a["energy"][off:]-b["energy"]))<=1e-9 and np.max(np.abs(a["momentum"][off:]-b["momentum"]))<=1e-9
                    else:
                        assert not delta["topology_exact"]
manifest={"run_id":46885941951,"job_id":143477017522,"artifact_id":15604543431,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M7V phase checkpoints, negative controls and corrected consumers; no new dynamics","job_log_sha256":sha((p/"job-143477017522.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M7V")
