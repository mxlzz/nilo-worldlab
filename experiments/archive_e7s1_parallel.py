import hashlib,json,pathlib,zipfile,io,traceback,sys
import numpy as np
p=pathlib.Path("evidence/E7/E7S1");z=p/"e7s1-composition.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
expected="7b6f71de75506d1fe7fbf5dc443e1628d5986a29ca9ac66a10b1c6e88d5b4b39"
assert z.stat().st_size==63318 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    r=json.loads(f.read("e7s1/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="completed_retrospective" and len(r["gates"])==6 and all(r["gates"].values()) and r["new_physics_steps"]==0
    assert f.read("e7s1-env/head.txt").decode().strip()=="275fe279fd2abf800c5688ae8365964cfda518de"
manifest={"run_id":47320205128,"job_id":144997451032,"artifact_id":15833131534,"zip_bytes":63318,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-144997451032.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
diagnostics={}
try:
 with zipfile.ZipFile(z) as f:
    import math
    candidate=[]
    for seed in (26061109,26061110):
        residuals=[]
        for k,step in enumerate((240,480)):
            with np.load(io.BytesIO(f.read(f"e7s1/{seed}-{step}.npz")),allow_pickle=False) as x:
                a=x["residual"];delta=x["fine_current"]-x["fine_initial"];s=x["strata"];i=x["tail"];j=x["head"];null=x["null"]
                assert np.array_equal(delta,x["delta"]) and len(a)==225 and len(i)==420 and len(null)==999
                # Separate scalar implementation: symmetric directed weights.
                for group in np.unique(s):
                    ids=np.flatnonzero(s==group);mu=math.fsum(map(float,delta[ids]))/len(ids)
                    assert max(abs(float(a[z])-(float(delta[z])-mu)) for z in ids)<=1e-15
                I=len(a)/(2*len(i))*math.fsum(2*float(a[u])*float(a[v]) for u,v in zip(i,j))/math.fsum(float(v)**2 for v in a)
                p95=float(np.percentile(null,95,method="linear"))
                old=r["cases"][str(seed)]["cuts"][str(step)]
                assert abs(I-old["I"])<=1e-12 and abs(p95-old["null_p95"])<=1e-12
                candidate.append(I>0 and I>p95);residuals.append(a.copy())
                diagnostics[f"{seed}-{step}"]={"independent_I":I,"null_p95":p95}
        corr=float(np.corrcoef(*residuals)[0,1]);assert abs(corr-r["cases"][str(seed)]["temporal_Pearson"])<=1e-12
        candidate.append(corr>=.5);diagnostics[str(seed)]={"temporal_Pearson":corr}
    assert all(candidate)==r["candidate"]
 result={"status":"passed","diagnostics":diagnostics,"new_physics_steps":0}
except Exception as ex:
 traceback.print_exc();result={"status":"failed","diagnostics":diagnostics,"error":repr(ex),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
print("WORLD_E7S1_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
