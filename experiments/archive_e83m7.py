import hashlib,json,pathlib,zipfile,io
import numpy as np
p=pathlib.Path("evidence/E8/E83M7");z=p/"e83m7-roof.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="4ff62a421655f0b3f2195b4c5635850e30199264be7b05c17c2627ec9516edc4"
assert z.stat().st_size==17671222 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==53 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m7-comparison.json"));a=json.loads(f.read("e83m7-producer/result.json"));b=json.loads(f.read("e83m7-consumer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["producer"]==a and r["consumer"]==b
    assert r["status"]=="negative_or_inconclusive" and a["status"]=="passed_limited" and b["status"]=="passed"
    assert sum(len(c["gates"]) for c in a["cases"].values())==47 and all(all(c["gates"].values()) for c in a["cases"].values())
    assert f.read("e83m7-env/head.txt").decode().strip()=="1b2cde24f84dcdaf75f620898831c13e4de381b9"
    assert f.read("e83m7-producer/weak/step3000.restart")==f.read("e83m7-input/step3000.restart")
    assert sha(f.read("e83m7-input/step3000.restart"))==a["checkpoint_sha256"]==b["sha256"] and b["corruption_rejected"] and b["steps"]==3000
    assert not r["restart"]["topology_identity_exact"] and r["restart"]["max_position_velocity_error"]>1e-10
    # Retrospective diagnosis only, no new integration or modified gates.
    with np.load(io.BytesIO(f.read("e83m7-producer/weak/series.npz")),allow_pickle=False) as x,np.load(io.BytesIO(f.read("e83m7-consumer/series.npz")),allow_pickle=False) as y:
        old=x["atoms"][300:];new=y["atoms"];s=x["step"][300:];assert np.array_equal(s,y["step"])
        ed=x["edges"][300:];ne=y["edges"];ids=x["edge_ids"]
        err=np.max(np.abs(old-new),axis=1)
        diffs={"position":np.max(err[:,2:5],axis=1),"velocity":np.max(err[:,5:8],axis=1),"force":np.max(err[:,8:11],axis=1),"degree":err[:,11],"id_mass":np.max(err[:,:2],axis=1),"edge_count":np.count_nonzero(ed!=ne,axis=1)}
        def first(v,threshold):
            q=np.flatnonzero(v>threshold);return None if not len(q) else int(s[q[0]])
        def frame(i):
            return {"step":int(s[i]),"max_errors":{k:float(v[i]) for k,v in diffs.items()},"producer_bonds":int(ed[i].sum()),"consumer_bonds":int(ne[i].sum()),"only_producer_edges":ids[ed[i]&~ne[i]].tolist(),"only_consumer_edges":ids[ne[i]&~ed[i]].tolist(),"different_degree_ids":old[i,old[i,:,11]!=new[i,:,11],0].astype(int).tolist()}
        firstdiff={k:first(v,0) for k,v in diffs.items()}
        indices=sorted(set([0,1,len(s)-1]+[int(np.flatnonzero(s==v)[0]) for v in firstdiff.values() if v is not None]))
        d={"scope":"retrospective archived observation, no causal root proof","first_nonzero":firstdiff,"first_position_velocity_over_gate":first(np.maximum(diffs["position"],diffs["velocity"]),1e-10),"frames":[frame(i) for i in indices],"max_position_velocity_error":float(max(diffs["position"].max(),diffs["velocity"].max())),"max_force_error":float(diffs["force"].max())}
        assert d["max_position_velocity_error"]==r["restart"]["max_position_velocity_error"] and d["max_force_error"]==r["restart"]["max_force_error"]
        (p/"restart_diagnostic.json").write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
        print("RESTART_DIAGNOSTIC",json.dumps(d,sort_keys=True))
    for n,out in [("e83m7-producer/weak/log.lammps","producer-weak-lammps.log"),("e83m7-consumer/log.lammps","consumer-lammps.log"),("e83m7-consumer/in.lmp","consumer-in.lmp")]:
        (p/out).write_bytes(f.read(n))
manifest={"run_id":46643258869,"job_id":142627682516,"artifact_id":15486296588,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":False,"scope":"M7 physical controls passed; causal restart negative, retained intact","job_log_sha256":sha((p/"job-142627682516.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M7 negative restart")
