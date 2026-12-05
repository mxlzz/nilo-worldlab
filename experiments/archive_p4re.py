import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
import xarray as xr
from p3_water import digest
import p4ra_moisture as a
p=pathlib.Path("evidence/P4/P4RE");z=p/"p4re-feedback.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="042782f9c309adcbfb5b97956f4a68e9357ad601dd63740eefe23fe3ab4f2b8e"
assert z.stat().st_size==1922895 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n));r=read("p4re-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"] and len(r["producer"]["gates"])==5 and all(r["producer"]["gates"].values())
    assert r["producer"]==read("p4re-producer/result.json") and r["consumer"]==read("p4re-consumer/suffix/result.json")
    assert f.read("p4re-env/head.txt").decode().strip()=="f6183f788f8ca0536aedf6997d22088b5067a41a"
manifest={"run_id":47529673486,"job_id":145703826285,"artifact_id":15937045357,"zip_bytes":z.stat().st_size,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145703826285.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def load(f,loc,step):
    raw=f.read(loc+"territory.nc");sraw=f.read(loc+"sidecar.json");s=json.loads(sraw);m=json.loads(f.read(loc+"manifest.json"))
    assert m["territory_sha256"]==sha(raw) and m["sidecar_sha256"]==sha(sraw) and m["epoch"]==s["epoch"]==step and m["version"]==s["version"]=="P4RC-v1"
    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:ds=x.load()
    h=sha(json.dumps({"territory":digest(ds),"sidecar":s},sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    assert m["owner"]==h and ds.attrs["step"]==step and ds.attrs["time_s"]==step*.1
    return ds,s,h
def tracehash(x):
    h=hashlib.sha256()
    for n in sorted(x.files):
        v=np.ascontiguousarray(x[n]);b=json.dumps([n,v.dtype.str,list(v.shape)],separators=(",",":")).encode()
        h.update(len(b).to_bytes(8,"little"));h.update(b);h.update(v.tobytes())
    return h.hexdigest()
def audit(f,root,first,samples,rep):
    read=lambda n:json.loads(f.read(n));rows=read(root+"rows.json")
    assert [x["step"] for x in rows]==list(range(first+1,481))
    initial,side,owner=load(f,root+f"step{first}/",first)
    base=side["base_ledger"];oldair=side["air"];oldint=side["internal"]
    streak=mx=0;sup=[];sample_checks=[]
    for row in rows:
        fb=row["feedback"];ex=row["exchange"];step=row["step"]
        assert ex["air_initial"]==oldair and fb["air_q"]==ex["initial_q"]
        assert 0<=fb["evap_real_kg"]<=fb["evap_dry_same_state_kg"]+1e-12 and abs(fb["evap_real_kg"]-ex["evaporated_kg"])<=1e-12
        expected=1-fb["evap_real_kg"]/fb["evap_dry_same_state_kg"] if fb["evap_dry_same_state_kg"]>1e-12 else None
        assert expected==fb["suppression"]
        ok=expected is not None and expected>=.01 and fb["air_q"]>0 and fb["evap_real_kg"]>0
        streak=streak+1 if ok else 0;mx=max(mx,streak)
        if expected is not None:sup.append(expected)
        assert abs(row["water_res_kg"])<=1e-5 and abs(row["enthalpy_res_J"])<=.01 and abs(row["solid_res_m3"])<=1e-9 and row["signed_step_water_kg"]<=1e-5 and row["signed_step_enthalpy_J"]<=.01
        newair=ex["air_final"];internal=row["internal"]
        assert abs(newair["vapor_kg"]-oldair["vapor_kg"]-ex["evaporated_kg"]+ex["condensed_kg"])<=1e-10
        assert abs(internal["evaporated_kg"]-oldint["evaporated_kg"]-ex["evaporated_kg"])<=1e-10 and abs(internal["condensed_kg"]-oldint["condensed_kg"]-ex["condensed_kg"])<=1e-10
        if step in samples:
            ds,s,h=load(f,root+f"step{step}/",step)
            assert h==row["owner"] and s["air"]==newair and s["internal"]==internal and s["base_ledger"]==base
            assert all(ds.attrs[n]==base[n] for n in ("rain","rain_J","shortwave_J","sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J"))
            core=ds.core.values.astype(bool)
            with np.load(io.BytesIO(f.read(root+f"step{step}.npz")),allow_pickle=False) as x:
                assert tracehash(x)==row["trace_sha256"]
                # Recompute dry accepted flux without using the experiment's limiter.
                dry=math.fsum(min(1.2*s["ce"]*2.*4.*.1*a.qsat(float(T)),max(1000.*float(H)-a.FILM,0.)) for T,H in zip(x["exchange_surface_T"],x["H_before_evap"][core]))
                real=math.fsum(max(float(v),0.) for v in x["exchange_mass"])
                assert abs(dry-fb["evap_dry_same_state_kg"])<=1e-12 and abs(real-fb["evap_real_kg"])<=1e-12
            sample_checks.append(step)
        oldair,oldint=newair,internal
    assert mx==rep["max_feedback_streak"] and (max(sup) if sup else None)==rep["max_suppression"]
    assert rows[-1]["owner"]==rep["last_owner"]
    return {"steps":len(rows),"streak":mx,"max_suppression":max(sup) if sup else None,"samples_checked":sample_checks}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n));pr="p4re-producer/";co="p4re-consumer/suffix/";diag={}
        for n in ("dry","mixed","sham"):
            diag[n]=audit(f,pr+n+"/",260,(261,315,370,425,480),r["producer"]["cases"][n])
        diag["restart"]=audit(f,co,370,(425,480),r["consumer"])
        assert diag["dry"]["streak"]==220 and diag["dry"]["max_suppression"]>=.01
        assert read(pr+"dry/rows.json")[110:]==read(co+"rows.json")
        for step in (370,425,480):
            assert load(f,pr+f"dry/step{step}/",step)[2]==load(f,co+f"step{step}/",step)[2]
        with np.load(io.BytesIO(f.read(pr+"dry/step261.npz")),allow_pickle=False) as x,np.load(io.BytesIO(f.read(pr+"dry/fork_observed.npz")),allow_pickle=False) as y:assert tracehash(x)==tracehash(y) and all(np.array_equal(x[n],y[n]) for n in x.files)
        for n in ("territory.nc","sidecar.json","manifest.json"):assert f.read("p4re-checkpoint/"+n)==f.read(pr+"dry/step370/"+n)
        assert read("p4re-consumer/corruptions.json")==["territory","sidecar","epoch","version"]
    result={"status":"passed","diagnostics":diag,"restart_exact":True,"new_physics_steps":0,"scope":"all rows, sampled raw traces; not independent reconstruction of every unsaved array"}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RE_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
