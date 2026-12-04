import hashlib,json,pathlib,zipfile,io,sys,traceback,math
import numpy as np
p=pathlib.Path("evidence/E7/E7S2A");z=p/"e7s2a-control.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="82d151a83c862bbacab3d8bb5173c06e59fd6dd4851ffa255ab67d9c525257b9"
assert z.stat().st_size==123490 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    r=json.loads(f.read("e7s2a/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and len(r["gates"])==6 and all(r["gates"].values()) and r["new_physics_steps"]==0
    assert f.read("e7s2a-env/head.txt").decode().strip()=="1cb621c1fb9ff1c0c2adb22ae23192a880048243"
manifest={"run_id":47389283219,"job_id":145237968428,"artifact_id":15868648688,"zip_bytes":123490,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145237968428.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def moran(a,i,j):
    return len(a)/len(i)*math.fsum(float(a[x])*float(a[y]) for x,y in zip(i,j))/math.fsum(float(v)**2 for v in a)
diagnostics={}
try:
    with zipfile.ZipFile(z) as f:
        for name,case in r["cases"].items():
            with np.load(io.BytesIO(f.read("e7s2a/"+name+".npz")),allow_pickle=False) as a:
                M=a["original"];V=M.sum(axis=1);groups=[np.flatnonzero(a["strata"]==k) for k in range(6)];i=a["tail"];j=a["head"];base=a["original_residual"]
                assert abs(moran(base,i,j)-case["original_I"])<=1e-12 and case["valid_count"]==4
                records=[]
                for n,old in enumerate(case["controls"]):
                    C=a[f"control_{n}"];res=a[f"residual_{n}"];perm=a[f"permutation_{n}"];offset=a[f"offsets_{n}"]
                    err=float(np.max(np.abs(C.sum(axis=1)-V)));classerr=float(np.max(np.abs(C.sum(axis=0)-M.sum(axis=0))))
                    assert np.all(np.isfinite(C)) and np.all(C>=0) and err<=1e-14 and classerr<=1e-10 and old["valid"] and all(old["gates"].values())
                    assert np.max(np.abs(offset))<=.005
                    cur=C[:,1]/C.sum(axis=1)-a["initial_fine"]
                    q=0
                    for g,off in zip(groups,offset):
                        assert np.array_equal(np.sort(perm[q:q+len(g)]),g)
                        assert np.max(np.abs(C[g].sum(axis=0)-M[g].sum(axis=0)))<=1e-10
                        cur[g]-=math.fsum(float(v) for v in cur[g])/len(g)
                        q+=len(g)
                    assert np.max(np.abs(cur-res))<=1e-14
                    I=moran(cur,i,j);vr=float(np.var(cur)/np.var(base))
                    assert abs(I-old["I"])<=1e-12 and I<=case["original_I"]-.15 and .95<=vr<=1.05
                    records.append({"I":I,"variance_ratio":vr,"local_volume_error_m3":err,"class_error_m3":classerr})
                diagnostics[name]=records
    audit={"status":"passed","controls":sum(len(x) for x in diagnostics.values()),"diagnostics":diagnostics,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();audit={"status":"failed","error":repr(e),"diagnostics":diagnostics,"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(audit,indent=2,sort_keys=True,allow_nan=False)+"\n")
print("WORLD_E7S2A_AUDIT "+json.dumps(audit,sort_keys=True),flush=True)
sys.exit(audit["status"]!="passed")
