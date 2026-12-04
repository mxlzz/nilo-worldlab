import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
p=pathlib.Path("evidence/P4/P4RB");z=p/"p4rb-interface.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="a7c3720d1df70b9210d5d8f7d995c727fae95752de4c5e34db5ac1b5f7512ebf"
assert z.stat().st_size==61182 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    r=json.loads(f.read("p4rb/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["G_steps"]==0 and len(r["gates"])==9 and all(r["gates"].values())
    assert f.read("p4rb-env/head.txt").decode().strip()=="9332485aacb78162f5a56ac5faf3ae7e1df37d16"
manifest={"run_id":47432069791,"job_id":145387643444,"artifact_id":15893099613,"zip_bytes":61182,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145387643444.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def audit(x,rep):
    H=x["H"];W=x["W"];E=x["E"];M=x["mass"];F=x["sensible"]+x["mass_enthalpy"];Hn=x["H_new"];En=x["E_new"];proposal=x["proposal"]
    old=rep["air_initial"];new=rep["air_final"]
    assert np.all(Hn>=0) and np.isfinite(En).all() and np.all(np.abs(M)<=np.abs(proposal)) and np.all((M==0)|(M*proposal>0))
    add=math.fsum(float(v) for v in M if v>0);sub=math.fsum(-float(v) for v in M if v<0)
    assert sub<=old["vapor_kg"] and abs(add-rep["evaporated_kg"])<=1e-12 and abs(sub-rep["condensed_kg"])<=1e-12
    assert old["dry_kg"]==new["dry_kg"]
    # Signed differences are summed independently, avoiding cancellation against a large baseline.
    water=abs(math.fsum([*(1000.*(Hn-H)).tolist(),new["vapor_kg"]-old["vapor_kg"]]))
    energy=abs(math.fsum([*(En-E).tolist(),new["enthalpy_J"]-old["enthalpy_J"]]))
    localw=max(float(np.max(np.abs(1000.*(Hn-H)+M))),abs(new["vapor_kg"]-old["vapor_kg"]-math.fsum(M.tolist())))
    locale=max(float(np.max(np.abs(En-E+F))),abs(new["enthalpy_J"]-old["enthalpy_J"]-math.fsum(F.tolist())))
    assert water<=1e-7 and energy<=.001 and localw<=1e-10 and locale<=.001
    return {"signed_water_residual_kg":water,"signed_enthalpy_residual_J":energy,"local_water_residual_kg":localw,"local_enthalpy_residual_J":locale,"evaporated_kg":add,"condensed_kg":sub}
diagnostics={}
try:
    with zipfile.ZipFile(z) as f:
        for n in ("dry","mixed","sham","reference-0","reference-385"):
            rep=r["references"][n.split("-")[1]]["exchange"] if n.startswith("reference-") else r["cases"][n]
            with np.load(io.BytesIO(f.read("p4rb/"+n+".npz")),allow_pickle=False) as x:
                diagnostics[n]=audit(x,rep)
                if n=="sham":assert np.array_equal(x["H"],x["H_new"]) and np.array_equal(x["E"],x["E_new"]) and rep["air_initial"]==rep["air_final"]
        assert diagnostics["dry"]["condensed_kg"]==0 and diagnostics["mixed"]["evaporated_kg"]>1e-12 and diagnostics["mixed"]["condensed_kg"]>1e-12
    result={"status":"passed","diagnostics":diagnostics,"G_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"diagnostics":diagnostics,"G_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RB_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
