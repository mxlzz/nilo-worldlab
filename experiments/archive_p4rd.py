import hashlib,json,pathlib,zipfile,math,sys,traceback
p=pathlib.Path("evidence/P4/P4RD");z=p/"p4rd-mixing.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
assert z.stat().st_size==810139 and sha(z.read_bytes())=="cc3d6b62e4b4b358ca554fda04144ed204b3117a1384dd944d7908022b29a93b"
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n));r=read("p4rd-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"] and len(r["producer"]["gates"])==6 and all(r["producer"]["gates"].values())
    assert r["producer"]==read("p4rd-producer/result.json") and r["consumer"]==read("p4rd-consumer/suffix/result.json")
    assert f.read("p4rd-env/head.txt").decode().strip()=="6b952907facc76b6f77d82b45d8782d60ab1296b"
manifest={"run_id":47529253029,"job_id":145702541493,"artifact_id":15936596998,"zip_bytes":z.stat().st_size,"zip_sha256":sha(z.read_bytes()),"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145702541493.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def digest(s):return sha(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def total(s):return math.fsum(s["liquid_kg"]+s["vapor_kg"]),math.fsum(s["surface_enthalpy_J"]+s["air_enthalpy_J"])
def audit(t,alpha,first,last):
    states=t["states"];rows=t["rows"];assert [s["step"] for s in states]==list(range(first,last+1)) and len(rows)==last-first
    M,H=total(states[0]);wm=em=0.;net=[];cond=[];qdiff=[]
    for s,n,row in zip(states,states[1:],rows):
        assert n["dry_air_kg"]==s["dry_air_kg"]==[.6,.6] and row["owner"]==digest(n) and row["step"]==n["step"]
        m=row["accepted_kg"];h=[x+y for x,y in zip(row["mass_enthalpy_J"],row["sensible_J"])]
        v=[x+y for x,y in zip(s["vapor_kg"],m)];e=[x+y for x,y in zip(s["air_enthalpy_J"],h)]
        dv=alpha*(v[0]-v[1]);de=alpha*(e[0]-e[1])
        assert abs(dv-row["vapor_to_cold_kg"])<=1e-12 and abs(de-row["enthalpy_to_cold_J"])<=1e-9
        assert max(abs(x-y) for x,y in zip(n["vapor_kg"],[v[0]-dv,v[1]+dv]))<=1e-12
        assert max(abs(x-y) for x,y in zip(n["air_enthalpy_J"],[e[0]-de,e[1]+de]))<=1e-9
        assert max(abs(x-y+z) for x,y,z in zip(n["liquid_kg"],s["liquid_kg"],m))<=1e-10
        assert max(abs(x-y+z) for x,y,z in zip(n["surface_enthalpy_J"],s["surface_enthalpy_J"],h))<=.001
        assert all(x>=0 and math.isfinite(x) for x in n["vapor_kg"]+n["liquid_kg"])
        q=[x/(d+x) for x,d in zip(n["vapor_kg"],n["dry_air_kg"])]
        qdiff.append(abs(q[0]-q[1]));assert max(abs(x-y) for x,y in zip(q,row["postmix_q"]))<=1e-14
        w,u=total(n);wm=max(wm,abs(w-M));em=max(em,abs(u-H));assert wm<=1e-10 and em<=.001
        net.append(dv);cond.append(max(0.,-m[1]))
    return {"water_residual_kg":wm,"enthalpy_residual_J":em,"net_vapor_to_cold_kg":math.fsum(net),"cold_condensed_kg":math.fsum(cond),"max_q_difference":max(qdiff),"first_condensation":next((x["step"] for x in rows if x["accepted_kg"][1]<0),None)}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n));d={};diag={}
        for n,alpha in (("separate",0.),("shared_limit",.5),("finite",.01),("observed",.01)):
            d[n]=read(f"p4rd-producer/{n}/trajectory.json");diag[n]=audit(d[n],alpha,0,600)
            assert digest(d[n]["states"][-1])==r["producer"]["cases"][n]["last_owner"]
        assert d["finite"]==d["observed"]
        assert diag["finite"]["first_condensation"]==454 and diag["shared_limit"]["first_condensation"]==386 and diag["separate"]["first_condensation"] is None
        assert diag["finite"]["net_vapor_to_cold_kg"]>1e-5 and diag["finite"]["cold_condensed_kg"]>1e-5 and diag["finite"]["max_q_difference"]>1e-5
        cp=read("p4rd-checkpoint/checkpoint.json");assert cp["epoch"]==300 and cp["version"]=="P4RD-v1" and cp["alpha"]==.01 and cp["state"]==d["finite"]["states"][300] and cp["digest"]==digest(cp["state"])
        suffix=read("p4rd-consumer/suffix/trajectory.json");diag["restart"]=audit(suffix,.01,300,600)
        def phy(row):return {k:v for k,v in row.items() if k not in ("mass_residual_kg","enthalpy_residual_J")}
        assert d["finite"]["states"][300:]==suffix["states"] and [phy(x) for x in d["finite"]["rows"][300:]]==[phy(x) for x in suffix["rows"]]
        assert read("p4rd-consumer/corruptions.json")==["mass","epoch","version"]
    result={"status":"passed","diagnostics":diag,"restart_exact":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RD_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
