import hashlib,json,pathlib,zipfile,io,sys,traceback
import numpy as np
import xarray as xr
from p3_water import digest
p=pathlib.Path("evidence/E8/E81RC");z=p/"e81rc-horizon.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
expected="70e84f49270c35b4f7fea3da37e5de81a831bd9b141cfa1cb79188d680131cf3"
assert z.stat().st_size==3224632 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n))
    r=read("e81rc-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"]
    a=r["producer"];b=r["consumer"]
    assert a==read("e81rc-producer/trajectory/result.json") and b==read("e81rc-consumer/trajectory/result.json")
    assert a["steps"]==240 and b["steps"]==120 and all(a["gates"].values()) and all(b["gates"].values())
    assert f.read("e81rc-env/head.txt").decode().strip()=="414e4d87ccdd1a87a7dc713bcfbf5c24b2e35b41"
manifest={"run_id":47389667130,"job_id":145239316116,"artifact_id":15867704959,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145239316116.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n))
        pr="e81rc-producer/trajectory/";co="e81rc-consumer/trajectory/"
        rows=read(pr+"rows.json");cor=read(pr+"corrections.json")
        assert [x["step"] for x in rows]==list(range(241,481)) and len(cor)==240 and rows[120:]==read(co+"rows.json") and cor[120:]==read(co+"corrections.json")
        assert read("e81rc-consumer/corruptions.json")==["bytes","epoch","version"]
        assert all(x["rain"]==rows[0]["rain"] and x["shortwave_J"]==rows[0]["shortwave_J"] and x["min_H_m3"]>=0 and abs(x["water_res"])<=1e-8 and abs(x["energy_res"])<=.01 and abs(x["class_res"])<=1e-9 for x in rows)
        changed=[241+i for i,x in enumerate(cor) if x["changes"]];assert len(changed)==4
        assert all(0<=x["removed_m3"]<=1e-12 and all(0<j["decrements"]<=64 for j in x["changes"]) for x in cor)
        owners={}
        for step in (240,300,360,420,480):
            for loc,rep in [(pr,a)]+([(co,b)] if step>=360 else []):
                raw=f.read(loc+f"step{step}.nc");meta=rep["snapshots"][str(step)]
                assert sha(raw)==meta["sha256"]
                with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:
                    assert x.attrs["step"]==step and digest(x)==meta["owner_sha"]
                if loc==pr:owners[str(step)]=meta["owner_sha"]
                else:assert owners[str(step)]==meta["owner_sha"]
        cp=read("e81rc-checkpoint/manifest.json");raw=f.read("e81rc-checkpoint/owner.nc")
        assert cp["epoch"]==360 and cp["version"]=="E81RC-v1" and cp["sha256"]==sha(raw) and cp["owner_sha"]==owners["360"] and raw==f.read(pr+"step360.nc")
        with np.load(io.BytesIO(f.read(pr+"fork_plain.npz")),allow_pickle=False) as x,np.load(io.BytesIO(f.read(pr+"fork_observed.npz")),allow_pickle=False) as y:
            assert set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files)
    result={"status":"passed","owners":owners,"corrected_steps":changed,"restart_exact":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_E81RC_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
