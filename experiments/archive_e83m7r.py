import hashlib,json,pathlib,zipfile,tempfile,sys,io
import numpy as np
sys.path.insert(0,str(pathlib.Path("experiments").resolve()))
from e83_m7_roof3d import analyze
p=pathlib.Path("evidence/E8/E83M7R");z=p/"e83m7r-restart.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="e4b55f08111173cb63b1e39cf16d8b6890ed12cff51a4620b2538c5df148f8b2"
assert z.stat().st_size==9775113 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==39 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m7r/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="negative_or_inconclusive"
    assert f.read("e83m7r-env/head.txt").decode().strip()=="a7b05d869a445115e89c4055f0879c01eda5af52"
    assert len(r["gates"])==12 and [k for k,v in r["gates"].items() if not v]==["A_physics"]
    assert all(x["topology_exact"] and x["max_posvel_error"]==0 for x in r["historical"].values())
    ac=r["comparisons"]["AC"];assert ac["topology_exact"] and ac["max_position_velocity_error"]==ac["max_energy_error"]==ac["max_momentum_error"]==0
    for n in ("A/step3000.restart","B/input.restart","C/input.restart"):
        assert f.read("e83m7r/"+n)==f.read("e83m7r/archived.restart")
    manifest={"run_id":46697887814,"job_id":142822914542,"artifact_id":15514103750,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M7R original evaluation failure retained; corrected weak evaluator separately","job_log_sha256":sha((p/"job-142822914542.log").read_bytes())}
    (p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    print("VERIFIED",len(members),"members; M7R original")
    
    # Correct only the instrumental case selector by using the ORIGINAL evaluator,
    # its original weak folder name, archived input and unchanged parameters.
    with tempfile.TemporaryDirectory() as td:
        d=pathlib.Path(td)/"weak";d.mkdir()
        for n in ("state.dump","bonds.dump"):(d/n).write_bytes(f.read("e83m7r/A/"+n))
        q=analyze(d,.2,.005,True,r["A_physics"]["wall_s"])
        historical=json.loads(pathlib.Path("evidence/E8/E83M7/readback.json").read_text())["producer"]["cases"]["weak"]
        assert q["gates"]==historical["gates"] and len(q["gates"])==12 and all(q["gates"].values())
        with np.load(d/"series.npz",allow_pickle=False) as a,np.load(io.BytesIO(f.read("e83m7r/A/series.npz")),allow_pickle=False) as b:
            assert np.array_equal(a["atoms"],b["atoms"]) and np.array_equal(a["edges"],b["edges"]) and np.array_equal(a["step"],b["step"])
        # All measured physical values, not just pass labels, unchanged.
        actual={k:v for k,v in q.items() if k!="gates"}
        prior={k:v for k,v in r["A_physics"].items() if k!="gates"}
        differences={k:{"recomputed":actual.get(k),"original":prior.get(k)} for k in sorted(set(actual)|set(prior)) if actual.get(k)!=prior.get(k)}
        diagnostic={"original_weak_gates":historical["gates"],"recomputed_weak_gates":q["gates"],"raw_arrays_equal":True,"metric_differences":differences,"strict_metrics_equal":actual==prior,"new_physics_steps":0}
        (p/"archive_retry_diagnostic.json").write_text(json.dumps(diagnostic,indent=2,sort_keys=True)+"\n")
        print("METRIC_DIFFERENCES",json.dumps(differences,sort_keys=True),flush=True)
        assert actual==prior, "strict retrospective metric equality failed; original evidence retained"
    gates=dict(r["gates"],A_physics=all(q["gates"].values()))
    result={"status":"passed_limited" if all(gates.values()) else "negative_or_inconclusive","original_status":r["status"],"gates":gates,"A_physics_corrected":q,"comparisons":r["comparisons"],"scope":"retrospective correction of case selection, no new physical integration; M7 original negative preserved"}
    (p/"corrected_evaluation.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("M7R_CORRECTED",json.dumps(result,sort_keys=True))