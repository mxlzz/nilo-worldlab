import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
p=pathlib.Path("evidence/P4/P4RG");z=p/"p4rg-local.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="c8a00888c9c5bb72e36a8e0fdabcce176038ece21b73e0fe4ebb6c7b24f7b569"
assert z.stat().st_size==192627 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    r=json.loads(f.read("p4rg/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["G_steps"]==0 and len(r["gates"])==7 and all(r["gates"].values())
    assert f.read("p4rg-env/head.txt").decode().strip()=="5e02e74510bcbf5c655bfd5170d390a64c4bfa3e"
    assert f.read("p4rg-env/p4rb-head.txt").decode().strip()=="a3eefd26677aa203bdc5d9381d1f1825f31f681d"
m={"run_id":47537768960,"job_id":145728935897,"artifact_id":15940236282,"zip_bytes":192627,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145728935897.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n")
def load(f,n):
    with np.load(io.BytesIO(f.read("p4rg/"+n+".npz")),allow_pickle=False) as x:return {k:x[k].copy() for k in x.files}
try:
    with zipfile.ZipFile(z) as f:
        parent=load(f,"parent");D=parent["D"];edges=parent["edges"];assert len(D)==225 and len(edges)==420
        diag={};data={}
        for name in ("dry","no_mix","mixed","sham"):
            diag[name]=[];data[name]=[]
            for step in (1,2):
                x=load(f,f"{name}-{step}");rep=r["cases"][name][step-1];data[name].append(x)
                for old,new in (("H_old","H_new"),("E_old","E_new"),("v_old","v_new"),("U_old","U_new")):
                    if step==2:assert np.array_equal(x[old],data[name][0][new])
                if step==1:assert np.array_equal(x["H_old"],parent["H"]) and np.array_equal(x["E_old"],parent["E"])
                mass=x["mass"];energy=x["sensible"]+x["mass_enthalpy"]
                assert np.all(x["H_new"]>=0) and np.all(x["v_new"]>=0) and np.all(np.abs(mass)<=np.abs(x["proposal"])) and np.all((mass==0)|(mass*x["proposal"]>0))
                assert np.max(np.abs(1000*(x["H_new"]-x["H_old"])+mass))<=1e-10 and np.max(np.abs(x["E_new"]-x["E_old"]+energy))<=.001
                assert np.max(np.abs(x["v_before_mix"]-x["v_old"]-mass))<=1e-10 and np.max(np.abs(x["U_before_mix"]-x["U_old"]-energy))<=.001
                dv=[[] for _ in D];du=[[] for _ in D];F=0. if name=="no_mix" else .006
                expected_edges=sorted((min(int(i),int(j)),max(int(i),int(j))) for i,j,_ in edges)
                assert len(x["edge_flux"])==len(expected_edges)
                for (i,j),(ii,jj,v,U) in zip(expected_edges,x["edge_flux"]):
                    assert (i,j)==(ii,jj)
                    assert abs(v-F*(x["v_before_mix"][i]/D[i]-x["v_before_mix"][j]/D[j]))<=1e-12
                    assert abs(U-F*(x["U_before_mix"][i]/D[i]-x["U_before_mix"][j]/D[j]))<=1e-8
                    dv[i].append(-v);dv[j].append(v);du[i].append(-U);du[j].append(U)
                assert max(abs(y-x0-math.fsum(d)) for x0,y,d in zip(x["v_before_mix"],x["v_new"],dv))<=1e-12
                assert max(abs(y-x0-math.fsum(d)) for x0,y,d in zip(x["U_before_mix"],x["U_new"],du))<=1e-8
                w=abs(math.fsum([*(1000*(x["H_new"]-x["H_old"])).tolist(),*(x["v_new"]-x["v_old"]).tolist()]))
                e=abs(math.fsum([*(x["E_new"]-x["E_old"]).tolist(),*(x["U_new"]-x["U_old"]).tolist()]))
                assert w<=1e-7 and e<=.001
                assert abs(math.fsum(max(float(v),0.) for v in mass)-rep["evaporated_kg"])<=1e-12 and abs(math.fsum(max(-float(v),0.) for v in mass)-rep["condensed_kg"])<=1e-12
                diag[name].append({"signed_water_kg":w,"signed_enthalpy_J":e})
        a,b=data["dry"],data["no_mix"]
        assert all(np.array_equal(a[0][n],b[0][n]) for n in ("H_new","E_new","mass","sensible","mass_enthalpy","v_before_mix","U_before_mix"))
        dif=float(np.max(np.abs(a[1]["mass"]-b[1]["mass"])));assert dif==r["feedback_max_mass_kg"] and dif>1e-12
        assert all(np.array_equal(data["sham"][-1][n],parent[k]) for n,k in (("H_new","H"),("E_new","E")))
    result={"status":"passed","diagnostics":diag,"feedback_max_mass_kg":dif,"G_steps":0,"scope":"all saved incidence and budgets; source and B reference gates readback"}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"G_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RG_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
