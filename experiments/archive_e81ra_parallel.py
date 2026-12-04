import hashlib,json,pathlib,zipfile,io,traceback,sys
import numpy as np
p=pathlib.Path("evidence/E8/E81RA");z=p/"retry.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
expected="7e9ac4ac02aa51adcba1369959e7b0c75fcf593be691dfd0702943e00f7eb385"
assert z.stat().st_size==320572 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    r=json.loads(f.read("e81ra/result.json"))
    assert r==json.loads((p/"retry_readback.json").read_text()) and r["status"]=="passed_limited" and len(r["gates"])==10 and all(r["gates"].values()) and r["new_physics_steps"]==0
    assert f.read("e81ra-env/head.txt").decode().strip()=="88cb17475fd8ba13aa033434ddd251acddf8bd45"
manifest={"run_id":47320199800,"job_id":144997647668,"artifact_id":15832674391,"zip_bytes":320572,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-144997647668.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
diagnostics={}
try:
 with zipfile.ZipFile(z) as f:
    # Independent signed incidence sum per node with exact rational arithmetic.
    from fractions import Fraction
    F=lambda v:Fraction(float(v))
    for step in (121,235):
        with np.load(io.BytesIO(f.read(f"e81ra/{step}.npz")),allow_pickle=False) as x:
            H=x["H"];q=x["q"];q0=x["q_old"];ff=x["ff"];t=x["tail"];h=x["head"];c=x["core"];act=x["active"];rain=x["rain"];hh=x["h"]
            assert np.array_equal(q*2.*.1,ff)
            net=[Fraction(0) for _ in H];gross=[Fraction(0) for _ in H]
            for i,j,v in zip(t,h,ff):
                v=F(v);net[int(i)]-=v;net[int(j)]+=v
                gross[int(i if v>=0 else j)]+=abs(v)
            assert all(g<=F(v) for g,v in zip(gross,H))
            errors=[abs(F(hh[i])- (F(H[i])+net[i]+F(rain[i]))/4) for i in np.flatnonzero(c)]
            delta=float(max(errors));assert delta<=1e-10
            assert np.all(hh>=0) and np.all(hh[~c]==1e-8) and np.all(q[~act]==0)
            assert np.all(np.abs(q)<=np.abs(q0))
            changed=np.flatnonzero(q.view(np.uint64)!=q0.view(np.uint64))
            if step==121:
                assert len(changed)==0 and np.array_equal(hh,x["h_old"])
            else:
                assert len(changed)==1 and x["h_old"][609]<0<=hh[609]
                assert q[changed[0]]==np.nextafter(q0[changed[0]],0.)
            diagnostics[str(step)]={"independent_local_residual_m":delta,"rational_overdraw_nodes":0,"changed_links":changed.tolist()}
 result={"status":"passed","diagnostics":diagnostics,"new_physics_steps":0}
except Exception as ex:
 traceback.print_exc();result={"status":"failed","diagnostics":diagnostics,"error":repr(ex),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
print("WORLD_E81RA_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
