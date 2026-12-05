import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
import xarray as xr
from p3_water import digest
p=pathlib.Path("evidence/P4/P4RC");z=p/"p4rc-coupled.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="e93d50f8fa4abcd14e3def1910f9b3e92fd369240618b28bf971669faa62f7dc"
assert z.stat().st_size==7196254 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n));r=read("p4rc-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"] and len(r["producer"]["gates"])==7 and all(r["producer"]["gates"].values())
    assert r["producer"]==read("p4rc-producer/result.json") and r["consumer"]==read("p4rc-consumer/suffix/result.json")
    assert f.read("p4rc-env/head.txt").decode().strip()=="e672251604429cf903eb00777af7ff86fac62586"
manifest={"run_id":47451380303,"job_id":145453860175,"artifact_id":15902880495,"zip_bytes":7196254,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145453860175.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
FROZEN=("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")
def load(f,loc,step):
    raw=f.read(loc+"territory.nc");sraw=f.read(loc+"sidecar.json");s=json.loads(sraw);m=json.loads(f.read(loc+"manifest.json"))
    assert m["territory_sha256"]==sha(raw) and m["sidecar_sha256"]==sha(sraw) and m["epoch"]==s["epoch"]==step and m["version"]==s["version"]=="P4RC-v1"
    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:ds=x.load()
    h=sha(json.dumps({"territory":digest(ds),"sidecar":s},sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    assert m["owner"]==h and ds.attrs["step"]==step and ds.attrs["time_s"]==step*.1
    return ds,s,h
def audit(f,root,first,last):
    read=lambda n:json.loads(f.read(n));rows=read(root+"rows.json")
    assert [x["step"] for x in rows]==list(range(first+1,last+1))
    old,os,oh=load(f,root+f"step{first}/",first);base=os["base_ledger"]
    mxw=mxe=mxclass=0.;evap=[];cond=[];energy=[];sensible=[];owners={str(first):oh}
    for step,row in zip(range(first+1,last+1),rows):
        ds,s,h=load(f,root+f"step{step}/",step);owners[str(step)]=h
        assert h==row["owner"] and digest(ds)==row["territory"] and s["internal"]==row["internal"]
        assert all(ds.attrs[n]==base[n] for n in FROZEN) and s["base_ledger"]==base and s["air_initial"]==os["air_initial"]
        assert all(ds.attrs[n]==base[n] for n in ("rain","rain_J","shortwave_J")) and ds.attrs["inc"]==ds.attrs["solid_out"]==0
        d=lambda n:float(ds.attrs[n])-float(old.attrs[n])
        w=abs(math.fsum([*(1000.*(ds.W.values-old.W.values)).tolist(),*(1000.*(ds.H.values-old.H.values)).tolist(),s["air"]["vapor_kg"]-os["air"]["vapor_kg"],1000.*(d("out")-d("inc")-d("rain"))]))
        e=abs(math.fsum([*(ds.E_sensible_J.values-old.E_sensible_J.values).tolist(),s["air"]["enthalpy_J"]-os["air"]["enthalpy_J"],d("water_out_J"),d("solid_out_J"),d("longwave_out_J"),-d("longwave_in_J"),-d("shortwave_J"),-d("rain_J")]))
        cl=float(np.max(np.abs(ds.V_class.values.sum(axis=0)-old.V_class.values.sum(axis=0))))
        assert w<=1e-5 and e<=.01 and cl<=1e-9 and np.all(ds.H.values>=0) and np.all(ds.W.values>=0) and np.all(ds.V_class.values>=0)
        mxw=max(mxw,w);mxe=max(mxe,e);mxclass=max(mxclass,cl)
        with np.load(io.BytesIO(f.read(root+f"step{step}.npz")),allow_pickle=False) as x:
            m=x["exchange_mass"];en=x["exchange_mass_enthalpy"];se=x["exchange_sensible"];core=ds.core.values.astype(bool)
            assert np.array_equal(x["H"],ds.H.values) and np.array_equal(x["E"],ds.E_sensible_J.values)
            assert np.array_equal(x["exchange_H_new"],ds.H.values[core]) and np.array_equal(x["exchange_E_new"],ds.E_sensible_J.values[core])
            assert np.max(np.abs(1000.*(ds.H.values[core]-x["H_before_evap"][core])+m))<=1e-10
            assert np.max(np.abs(ds.E_sensible_J.values[core]-x["E_before_exchange"][core]+en+se))<=.001
            ep=math.fsum(float(v) for v in m if v>0);co=math.fsum(-float(v) for v in m if v<0);he=math.fsum(en.tolist());hs=math.fsum(se.tolist())
            assert co<=os["air"]["vapor_kg"] and abs(s["air"]["vapor_kg"]-os["air"]["vapor_kg"]-ep+co)<=1e-10
            assert abs(s["air"]["enthalpy_J"]-os["air"]["enthalpy_J"]-he-hs)<=.001
            evap.append(ep);cond.append(co);energy.append(he);sensible.append(hs)
        for n,val in zip(("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"),(ep,co,he,hs)):
            assert abs(s["internal"][n]-os["internal"][n]-val)<=(1e-10 if n.endswith("_kg") else .001)
        old,os=ds,s
    return {"owners":owners,"max_signed_water_kg":mxw,"max_signed_enthalpy_J":mxe,"max_step_class_m3":mxclass,"evaporated_kg":math.fsum(evap),"condensed_kg":math.fsum(cond)}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n));pr="p4rc-producer/";co="p4rc-consumer/suffix/";diagnostics={}
        for n in ("dry","mixed","sham","observed"):
            diagnostics[n]=audit(f,pr+n+"/",240,260)
            assert diagnostics[n]["owners"]["260"]==r["producer"]["cases"][n]["last_owner"]
        diagnostics["restart"]=audit(f,co,250,260)
        assert diagnostics["dry"]["evaporated_kg"]>1e-12 and diagnostics["mixed"]["evaporated_kg"]>1e-12 and diagnostics["mixed"]["condensed_kg"]>1e-12
        assert diagnostics["sham"]["evaporated_kg"]==diagnostics["sham"]["condensed_kg"]==0
        assert diagnostics["mixed"]["owners"]==diagnostics["observed"]["owners"] and {k:v for k,v in diagnostics["mixed"]["owners"].items() if int(k)>=250}==diagnostics["restart"]["owners"]
        assert read(pr+"mixed/rows.json")==read(pr+"observed/rows.json") and read(pr+"mixed/rows.json")[10:]==read(co+"rows.json")
        for step in range(241,261):
            with np.load(io.BytesIO(f.read(pr+f"mixed/step{step}.npz")),allow_pickle=False) as a,np.load(io.BytesIO(f.read(pr+f"observed/step{step}.npz")),allow_pickle=False) as b:
                assert set(a.files)==set(b.files) and all(np.array_equal(a[n],b[n]) for n in a.files)
                if step>250:
                    with np.load(io.BytesIO(f.read(co+f"step{step}.npz")),allow_pickle=False) as c:assert set(a.files)==set(c.files) and all(np.array_equal(a[n],c[n]) for n in a.files)
        for n in ("territory.nc","sidecar.json","manifest.json"):assert f.read("p4rc-checkpoint/"+n)==f.read(pr+"mixed/step250/"+n)
        with np.load(io.BytesIO(f.read(pr+"legacy241.npz")),allow_pickle=False) as a:
            for n in ("dry","mixed","sham","observed"):
                with np.load(io.BytesIO(f.read(pr+n+"/step241.npz")),allow_pickle=False) as b:
                    assert all(np.array_equal(a[k],b[k]) for k in ("q","hl","flow_h","qb","p","chosen_p","V_class","W","H_before_evap","water_link_energy","solid_link_energy")) and np.array_equal(a["E_before_evap"],b["legacy_E_before_evap"])
        assert read("p4rc-consumer/corruptions.json")==["territory","sidecar","epoch","version"]
    result={"status":"passed","diagnostics":diagnostics,"restart_exact":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RC_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
