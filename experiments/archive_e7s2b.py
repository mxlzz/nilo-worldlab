import hashlib,json,pathlib,zipfile,io,sys,traceback,math
import numpy as np
import xarray as xr
from p3_water import digest
p=pathlib.Path("evidence/E7/E7S2B");z=p/"e7s2b-function.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
expected="adf0813d6b4ea70e7f5af990559741655ac37f2caaf06b51048c69095a7ead61"
assert z.stat().st_size==2443227 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n))
    r=read("e7s2b-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="completed" and r["scientific_decision"]=="negative_under_metric" and r["restart_exact"]
    assert r["producer"]==read("e7s2b-producer/result.json") and r["consumer"]==read("e7s2b-consumer/suffix/result.json")
    assert f.read("e7s2b-env/head.txt").decode().strip()=="3e70443fdc4a8da9c603c05a04bfd8485e2fba60"
manifest={"run_id":47391934587,"job_id":145247443891,"artifact_id":15870461863,"zip_bytes":2443227,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145247443891.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def state(f,n):
    with xr.open_dataset(io.BytesIO(f.read(n)),engine="scipy") as x:return x.load()
def relief(ds):
    V=ds["V_class"].values.sum(axis=1);c=ds["core"].values.astype(bool)
    return np.where(c,ds["bedrock"].values+V/((1-.4)*4.),ds["z0"].values)
diagnostics={}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n))
        total_valid=0;total_pass=0
        for seed,case in r["producer"]["cases"].items():
            root=f"e7s2b-producer/{seed}/";orig=root+"original/";sham=root+"sham/"
            assert len(read(root+"prefix/rows.json"))==240 and case["sham_exact"]
            rows=read(orig+"rows.json");cor=read(orig+"corrections.json")
            assert [x["step"] for x in rows]==list(range(241,301)) and rows==read(sham+"rows.json") and cor==read(sham+"corrections.json")
            for step in (240,270,300):
                a=state(f,orig+f"step{step}.nc");b=state(f,sham+f"step{step}.nc")
                assert digest(a)==digest(b) and a.attrs["step"]==step and a.attrs["terrain_seed"]==seed
            with np.load(io.BytesIO(f.read(orig+"transport.npz")),allow_pickle=False) as a,np.load(io.BytesIO(f.read(sham+"transport.npz")),allow_pickle=False) as b:
                assert set(a.files)==set(b.files) and all(np.array_equal(a[n],b[n]) for n in a.files);L=a["gross"].copy()
            za=relief(state(f,orig+"step300.nc"));items=[]
            for fx in case["effects"]:
                c=root+f"control-{fx['control']}/"
                assert len(read(c+"rows.json"))==60
                with np.load(io.BytesIO(f.read(c+"transport.npz")),allow_pickle=False) as a:M=a["gross"].copy()
                tv=.5*math.fsum(abs(float(x)/math.fsum(L)-float(y)/math.fsum(M)) for x,y in zip(L,M))
                dz=float(np.max(np.abs(za-relief(state(f,c+"step300.nc")))))
                with np.load(io.BytesIO(f.read(orig+"first.npz")),allow_pickle=False) as a,np.load(io.BytesIO(f.read(c+"first.npz")),allow_pickle=False) as b:
                    hd={n:float(np.max(np.abs(a[n]-b[n]))) for n in ("q","flow_h","hl")}
                assert abs(tv-fx["TV"])<=1e-12 and abs(dz-fx["max_relief_difference_m"])<=1e-12 and hd==fx["hydraulic_first_step_diffs"]
                passed=all(v<=1e-12 for v in hd.values()) and tv>=.01 and dz>=1e-4
                assert passed==fx["effect_gate"]
                total_valid+=int(fx["instrument_valid"]);total_pass+=int(fx["instrument_valid"] and passed)
                items.append({"control":fx["control"],"valid":fx["instrument_valid"],"TV":tv,"max_relief_difference_m":dz,"effect_gate":passed})
            diagnostics[seed]=items
        assert total_valid==7 and total_pass==0
        a="e7s2b-producer/2606120403/original/";b="e7s2b-consumer/suffix/"
        assert all(read(a+n)[30:]==read(b+n) for n in ("rows.json","corrections.json"))
        with np.load(io.BytesIO(f.read(a+"transport.npz")),allow_pickle=False) as x,np.load(io.BytesIO(f.read(b+"transport.npz")),allow_pickle=False) as y:
            assert np.array_equal(x["suffix_gross"],y["gross"]) and np.array_equal(x["suffix_classes"],y["classes"])
        for step in (270,300):assert digest(state(f,a+f"step{step}.nc"))==digest(state(f,b+f"step{step}.nc"))
        cp=read("e7s2b-checkpoint/manifest.json");raw=f.read("e7s2b-checkpoint/owner.nc")
        assert cp["epoch"]==270 and cp["version"]=="E7S2B-v1" and cp["sha256"]==sha(raw) and raw==f.read(a+"step270.nc")
        assert read("e7s2b-consumer/corruptions.json")==["bytes","epoch","version"]
    result={"status":"passed","valid_controls":total_valid,"effect_passed":total_pass,"diagnostics":diagnostics,"restart_exact":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"diagnostics":diagnostics,"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_E7S2B_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
