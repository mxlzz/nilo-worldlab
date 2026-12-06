import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
p=pathlib.Path("evidence/P4/P4RI");z=p/"p4ri-horizon.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="7a70e054704d993fa0da2c895948e4a20b57e49bb1f7551ee7ce132031fa4867"
assert z.stat().st_size==5799256 and sha(z.read_bytes())==expected
def put(n,x):(p/n).write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def read(f,n):return json.loads(f.read(n))
def arr(f,n):
    with np.load(io.BytesIO(f.read(n)),allow_pickle=False) as x:return {k:x[k].copy() for k in x.files}
def tracehash(tr):
    h=hashlib.sha256()
    for n in sorted(tr):
        a=np.ascontiguousarray(tr[n]);header=json.dumps([n,a.dtype.str,list(a.shape)],separators=(",",":")).encode()
        h.update(len(header).to_bytes(8,"little"));h.update(header);h.update(a.tobytes())
    return h.hexdigest()
def snap(f,folder,k,expected):
    path=f"{folder}/step{k}/";m=read(f,path+"manifest.json");s=read(f,path+"sidecar.json")
    assert m==expected and m["epoch"]==s["epoch"]==k and m["version"]==s["version"]=="P4RH-v1"
    for key,n in (("territory_sha256","territory.nc"),("sidecar_sha256","sidecar.json")):assert sha(f.read(path+n))==m[key]
    assert len(s["air"]["D"])==225 and len(s["air"]["edges"])==420
    return m,s
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    assert f.read("p4ri-env/head.txt").decode().strip()=="b808e9388daa6d6a5aa17bfa61c7aed594478cc8"
    report=read(f,"p4ri-comparison.json")
put("archive_manifest.json",{"run_id":47637737381,"job_id":146044722716,"artifact_id":15982920986,"zip_bytes":5799256,"zip_sha256":expected,"members":members,"job_log_sha256":sha((p/"job-146044722716.log").read_bytes())})
put("readback.json",report)
def audit_case(f,folder,first,last,rep):
    rows=read(f,folder+"/rows.json");assert [x["step"] for x in rows]==list(range(first+1,last+1)) and rep["steps"]==len(rows) and rep["status"]=="passed" and rep["last_epoch"]==last
    feedback=[x["feedback"] for x in rows];evap=math.fsum(x["evap_real_kg"] for x in feedback);cond=math.fsum(x["condensed_kg"] for x in feedback)
    assert evap==rep["evap_kg"] and cond==rep["cond_kg"]
    streak=maximum=0
    for row,x in zip(rows,feedback):
        assert len(row["trace_sha256"])==64 and all(abs(row[n])<=t for n,t in {"water_res_kg":1e-5,"enthalpy_res_J":.01,"solid_res_m3":1e-9,"signed_step_water_kg":1e-5,"signed_step_enthalpy_J":.01}.items())
        assert x["evap_real_kg"]>=0 and x["condensed_kg"]>=0 and x["q_max"]>=0
        ref=x["evap_dry_same_state_kg"]
        assert x["suppression"]==(1-x["evap_real_kg"]/ref if ref>1e-12 else None)
        streak=streak+1 if x["suppression"] is not None and x["suppression"]>=.01 and x["q_max"]>0 and x["evap_real_kg"]>0 else 0;maximum=max(streak,maximum)
    assert maximum==rep["max_feedback_streak"]
    samples=[k for k in (260,261,315,370,425,480) if first<=k<=last]
    for k in samples:
        m,s=snap(f,folder,k,rep["snapshots"][str(k)])
        if k>first:
            row=rows[k-first-1];tr=arr(f,f"{folder}/step{k}.npz")
            assert m["owner"]==row["owner"] and tracehash(tr)==row["trace_sha256"]
            mass=tr["exchange_mass"];x=row["feedback"]
            assert math.fsum(np.maximum(mass,0.).tolist())==x["evap_real_kg"] and math.fsum(np.maximum(-mass,0.).tolist())==x["condensed_kg"]
            assert np.array_equal(tr["exchange_v_new"],s["air"]["v"]) and np.array_equal(tr["exchange_U_new"],s["air"]["U"])
    assert m["owner"]==rep["last_owner"]
    return rows,{"evap_kg":evap,"cond_kg":cond,"max_feedback_streak":maximum,"steps":len(rows),"samples":samples,"q_max":max(x["q_max"] for x in feedback),"gross_transport_kg":math.fsum(x["gross_edge_vapor_kg"] for x in feedback),"suppression_range":[min(x["suppression"] for x in feedback if x["suppression"] is not None),max(x["suppression"] for x in feedback if x["suppression"] is not None)]}
try:
    with zipfile.ZipFile(z) as f:
        pr=report["producer"];co=report["consumer"]
        assert report["status"]==pr["status"]=="completed_limited" and all(pr["gates"].values()) and set(pr["gates"])=={"parents","complete","observation"}
        assert report["restart_exact"] and report["corruptions_rejected"]==read(f,"p4ri-consumer/corruptions.json")==["territory","sidecar","graph","epoch","version"]
        assert pr==read(f,"p4ri-producer/result.json") and co==read(f,"p4ri-consumer/suffix/result.json")
        a="p4ri-producer/dry";b="p4ri-consumer/suffix";rows={};diag={}
        for name,folder,first,rep in (("dry",a,260,pr["cases"]["dry"]),("no_mix","p4ri-producer/no_mix",260,pr["cases"]["no_mix"]),("restart",b,370,co)):
            rows[name],diag[name]=audit_case(f,folder,first,480,rep)
        assert rows["dry"][110:]==rows["restart"] and co["last_owner"]==pr["cases"]["dry"]["last_owner"]
        for k in (370,425,480):
            assert read(f,f"{a}/step{k}/manifest.json")["owner"]==read(f,f"{b}/step{k}/manifest.json")["owner"]
            if k>370:assert tracehash(arr(f,f"{a}/step{k}.npz"))==tracehash(arr(f,f"{b}/step{k}.npz"))
        assert tracehash(arr(f,a+"/fork_observed.npz"))==rows["dry"][0]["trace_sha256"]
        for n in ("dry","no_mix"):
            for name in ("territory.nc","sidecar.json","manifest.json"):assert f.read(f"p4ri-producer/parents/{n}/{name}")==f.read(f"p4ri-producer/{n}/step260/{name}")
        delta=abs(diag["dry"]["evap_kg"]-diag["no_mix"]["evap_kg"])/diag["no_mix"]["evap_kg"]
        assert diag["no_mix"]["evap_kg"]>1e-12 and pr["hypotheses"]["relative_evap_difference"]==delta
        assert pr["hypotheses"]["F"]==("supported" if delta>=.01 else "not_supported") and pr["hypotheses"]["R"]==("supported" if diag["dry"]["cond_kg"]>1e-8 else "not_supported")
    result={"status":"passed","steps_audited":550,"relative_evap_difference":delta,"diagnostics":diag,"scope":"all retained rows, sampled trace hashes, checkpoint bytes, observation fork, restart suffix, outcomes; no physical rerun; not all step arrays retained"}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e)}
put("supplemental_audit.json",result)
print("WORLD_P4RI_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
