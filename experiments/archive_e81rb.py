import hashlib,json,pathlib,zipfile,io,sys,traceback
import numpy as np
import xarray as xr
from p3_water import digest
p=pathlib.Path("evidence/E8/E81RB");z=p/"e81rb-integration.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="10cb84b60aee2d1e6d69e062a334234de071a706719bc198763125cbb6e026ba"
assert z.stat().st_size==11024694 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n))
    r=read("e81rb-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"]
    a=r["producer"];b=r["consumer"]
    assert a==read("e81rb-producer/result.json") and b==read("e81rb-consumer/result.json") and len(a["gates"])==7 and all(a["gates"].values()) and a["attempts_completed"]==16 and b["steps"]==3
    assert b["corruptions_rejected"]==["bytes","epoch","version"] and b["final_owner"]==a["final_owner"]
    assert f.read("e81rb-env/head.txt").decode().strip()=="74764e4c51ef355ab4338d4e60b61b8f4089186e"
manifest={"run_id":47327984330,"job_id":145023998241,"artifact_id":15838585323,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145023998241.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n))
        prefix="e81rb-producer/corrected/";obs="e81rb-producer/observed/";suffix="e81rb-consumer/suffix/"
        rows=read(prefix+"rows.json");cor=read(prefix+"corrections.json")
        assert [x["step"] for x in rows]==list(range(235,241)) and rows==read(obs+"rows.json") and cor==read(obs+"corrections.json") and rows[3:]==read(suffix+"rows.json") and cor[3:]==read(suffix+"corrections.json")
        assert len(cor[0]["changes"])==1 and cor[0]["changes"][0]["node"]==609 and cor[0]["changes"][0]["decrements"]==1 and all(not x["changes"] for x in cor[1:])
        owners=[]
        for step in range(235,241):
            locations=[prefix,obs]+([suffix] if step>=238 else [])
            arrays=[];digests=[]
            for loc in locations:
                with np.load(io.BytesIO(f.read(loc+f"step{step}.npz")),allow_pickle=False) as x:arrays.append({n:x[n].copy() for n in x.files})
                with xr.open_dataset(io.BytesIO(f.read(loc+f"step{step}.nc")),engine="scipy") as x:
                    assert x.attrs["step"]==step;digests.append(digest(x))
            assert all(set(x)==set(arrays[0]) and all(np.array_equal(x[n],arrays[0][n]) for n in x) for x in arrays)
            assert all(v==digests[0] for v in digests);owners.append(digests[0])
            assert digests[0]==rows[step-235]["owner_sha"]
        cp=read("e81rb-checkpoint/manifest.json");raw=f.read("e81rb-checkpoint/owner.nc")
        assert cp["epoch"]==237 and cp["version"]=="E81RB-v1" and cp["sha256"]==sha(raw) and cp["owner_sha"]==owners[2]
        assert raw==f.read(prefix+"step237.nc")
        assert owners[-1]==r["producer"]["final_owner"]
    result={"status":"passed","owners":owners,"restart_exact":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_E81RB_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
