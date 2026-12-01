import hashlib,json,pathlib,zipfile,io
import numpy as np
p=pathlib.Path("evidence/E8/E83M7D");z=p/"e83m7d-restart.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="ec1a6f153ca2c0e5b5560a5d108b9977280b94741f1f6b83f3a9510857996d95"
assert z.stat().st_size==13780771 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==56 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m7d/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="diagnostic_complete"
    assert f.read("e83m7d-env/head.txt").decode().strip()=="6c9bf917c13f60a320ead04b24705f0dbf410c44"
    assert set(r["cases"])==set("ABCDE")
    for k in ("A","D"):
        assert sha(f.read("e83m7d/"+k+"/step3000.restart"))==r["cases"][k]["checkpoint_sha256"]
    for k in ("B","C","E"):
        assert sha(f.read("e83m7d/"+k+"/input.restart"))==r["cases"][k]["input_sha256"]
    assert f.read("e83m7d/A/step3000.restart")==f.read("e83m7d/B/input.restart")==f.read("e83m7d/C/input.restart")==f.read("e83m7d/archived.restart")
    assert f.read("e83m7d/D/step3000.restart")==f.read("e83m7d/E/input.restart")
    assert all(x["topology_exact"] and x["max_posvel_error"]==0 for x in r["historical"].values())
    assert all(x["first_graph_difference"]==3238 for x in r["comparisons"].values())
    # Read exact geometric reference from original data file, not observations of postfracture geometry.
    xyz={};edges=[]
    lines=f.read("e83m7d/A/material.data").decode().splitlines()
    ia=lines.index("Atoms # bond")+2;ib=lines.index("Bonds")+2
    for line in lines[ia:ia+54]:
        a=line.split();xyz[int(a[0])]=np.array(list(map(float,a[3:6])))
    for line in lines[ib:ib+323]:
        a=line.split();edges.append((int(a[2]),int(a[3])))
    ref=np.array([np.linalg.norm(xyz[i]-xyz[j]) for i,j in edges])
    diagnostic={}
    for k in "ABCDE":
        with np.load(io.BytesIO(f.read("e83m7d/"+k+"/diagnostics.npz")),allow_pickle=False) as a:
            err=np.abs(a["r0"]-ref);bad=(err>1e-12)&a["edges"];steps=a["step"];inds=np.flatnonzero(bad.any(axis=1))
            def frame(i):
                return {"step":int(steps[i]),"wrong_count":int(bad[i].sum()),"wrong_edges":[{"edge":list(edges[j]),"r0_observed":float(a["r0"][i,j]),"r0_original":float(ref[j])} for j in np.flatnonzero(bad[i])],"max_force_formula_error":float(a["force_error"][i])}
            ii=sorted(set([0,237,238,300]+([int(inds[0])] if len(inds) else [])))
            diagnostic[k]={"first_reference_mismatch_step":None if not len(inds) else int(steps[inds[0]]),"max_wrong_count":int(bad.sum(axis=1).max()),"frames":[frame(i) for i in ii]}
            assert float(err[a["edges"]].max())==r["cases"][k]["reference_length_error"]
    (p/"reference_diagnostic.json").write_text(json.dumps(diagnostic,indent=2,sort_keys=True)+"\n")
    print("REFERENCE_DIAGNOSTIC",json.dumps({k:{"first":a["first_reference_mismatch_step"],"max_wrong":a["max_wrong_count"],"initial_wrong":a["frames"][0]["wrong_count"]} for k,a in diagnostic.items()},sort_keys=True))
manifest={"run_id":46666581012,"job_id":142710059048,"artifact_id":15498280393,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"scope":"M7D diagnosis, M7 negative preserved, no causal recovery","job_log_sha256":sha((p/"job-142710059048.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M7D")
