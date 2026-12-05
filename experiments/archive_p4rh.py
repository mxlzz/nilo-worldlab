import hashlib,json,pathlib,zipfile,io,math,sys,traceback
import numpy as np
p=pathlib.Path("evidence/P4/P4RH"); z=p/"p4rh-coupled.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="80852ea987d4fe91d6aef6dc01922ca5bc08f42673ededbec77bf57002c504c5"
assert z.stat().st_size==11986230 and sha(z.read_bytes())==expected
def put(name,x): (p/name).write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    assert f.read("p4rh-env/head.txt").decode().strip()=="b32d2c0c85f774b9aab5ff31ed765104552dc5a3"
    report=json.loads(f.read("p4rh-comparison.json"))
put("archive_manifest.json",{"run_id":47559235533,"job_id":145796386549,"artifact_id":15949835296,"zip_bytes":11986230,"zip_sha256":expected,"members":members,"job_log_sha256":sha((p/"job-145796386549.log").read_bytes())})
put("readback.json",report)
def read(f,n):return json.loads(f.read(n))
def arr(f,n):
    with np.load(io.BytesIO(f.read(n)),allow_pickle=False) as x:return {k:x[k].copy() for k in x.files}
def exact(a,b):return a.keys()==b.keys() and all(np.array_equal(a[n],b[n]) for n in a)
def verify_snap(f,folder,k):
    path=f"{folder}/step{k}/"
    m=read(f,path+"manifest.json"); s=read(f,path+"sidecar.json")
    assert m["epoch"]==s["epoch"]==k and m["version"]==s["version"]=="P4RH-v1"
    for key,file in (("territory_sha256","territory.nc"),("sidecar_sha256","sidecar.json")):assert sha(f.read(path+file))==m[key]
    return m,s
def case_audit(f,folder,first,last,rep):
    rows=read(f,folder+"/rows.json")
    assert len(rows)==last-first and rep["steps"]==len(rows) and rep["last_epoch"]==last and rep["status"]=="passed"
    m,old=verify_snap(f,folder,first); assert m==rep["snapshots"][str(first)]
    diag={"surface_water_kg":0.,"surface_energy_J":0.,"mix_water_kg":0.,"mix_energy_J":0.,"stage_water_kg":0.,"stage_energy_J":0.}
    for k,row in zip(range(first+1,last+1),rows):
        m,new=verify_snap(f,folder,k);assert m==rep["snapshots"][str(k)] and row["owner"]==m["owner"] and row["step"]==k
        x=arr(f,f"{folder}/step{k}.npz"); a=old["air"]; b=new["air"]; ids=a["ids"]; D=np.asarray(a["D"]); v=np.asarray(a["v"]); U=np.asarray(a["U"])
        assert len(ids)==len(D)==225 and len(a["edges"])==420 and a["ids"]==b["ids"] and a["edges"]==b["edges"] and a["D"]==b["D"]==[.6]*225
        h=x["H_before_evap"][ids]; e=x["E_before_exchange"][ids]; hn=x["exchange_H_new"]; en=x["exchange_E_new"]; mass=x["exchange_mass"]; energy=x["exchange_sensible"]+x["exchange_mass_enthalpy"]
        vm=x["exchange_v_before_mix"]; um=x["exchange_U_before_mix"]; vn=x["exchange_v_new"]; un=x["exchange_U_new"]
        assert np.array_equal(vn,b["v"]) and np.array_equal(un,b["U"]) and np.array_equal(hn,x["H"][ids]) and np.array_equal(en,x["E"][ids])
        assert np.all(hn>=0) and np.all(vn>=0) and np.all(np.abs(mass)<=np.abs(x["exchange_proposal"])) and np.all((mass==0)|(mass*x["exchange_proposal"]>0))
        w=max(float(np.max(np.abs(1000*(hn-h)+mass))),float(np.max(np.abs(vm-v-mass))))
        e0=max(float(np.max(np.abs(en-e+energy))),float(np.max(np.abs(um-U-energy))))
        dv=[[] for _ in D];du=[[] for _ in D];edges=sorted((min(i,j),max(i,j),F) for i,j,F in a["edges"])
        assert len(x["exchange_edge_flux"])==len(edges)
        for (i,j,F),(ii,jj,mv,mu) in zip(edges,x["exchange_edge_flux"]):
            assert (i,j)==(ii,jj)
            dv[i].append(-mv);dv[j].append(mv);du[i].append(-mu);du[j].append(mu)
        mw=max(abs(y-x0-math.fsum(d)) for x0,y,d in zip(vm,vn,dv));me=max(abs(y-x0-math.fsum(d)) for x0,y,d in zip(um,un,du))
        sw=abs(math.fsum([*(1000*(hn-h)).tolist(),*(vn-v).tolist()]));se=abs(math.fsum([*(en-e).tolist(),*(un-U).tolist()]))
        assert w<=1e-10 and e0<=.001 and mw<=1e-12 and me<=1e-8 and sw<=1e-7 and se<=.001
        assert all(abs(row[n])<=t for n,t in {"water_res_kg":1e-5,"enthalpy_res_J":.01,"solid_res_m3":1e-9,"signed_step_water_kg":1e-5,"signed_step_enthalpy_J":.01}.items())
        assert abs(math.fsum(max(float(i),0.) for i in mass)-row["exchange"]["evaporated_kg"])<=1e-12
        assert abs(math.fsum(max(-float(i),0.) for i in mass)-row["exchange"]["condensed_kg"])<=1e-12
        for n,y in zip(diag,(w,e0,mw,me,sw,se)):diag[n]=max(diag[n],y)
        old=new
    assert m["owner"]==rep["last_owner"]
    return diag,old
try:
    with zipfile.ZipFile(z) as f:
        r=report;pr=r["producer"];co=r["consumer"]
        assert r["status"]==pr["status"]=="passed_limited" and len(pr["gates"])==9 and all(pr["gates"].values()) and r["restart_exact"] and r["corruptions_rejected"]==["territory","sidecar","graph","epoch","version"]
        assert pr==read(f,"p4rh-producer/result.json") and co==read(f,"p4rh-consumer/suffix/result.json")
        assert r["corruptions_rejected"]==read(f,"p4rh-consumer/corruptions.json")
        diag={};final={}
        for name in ("dry","no_mix","mixed","sham","observed"):
            folder="p4rh-producer/"+name
            diag[name],final[name]=case_audit(f,folder,240,260,pr["cases"][name])
            ref="dry" if name in ("dry","no_mix","observed") else name
            x=arr(f,folder+"/step241.npz");y=arr(f,"p4rh-producer/reference-"+ref+"-241.npz")
            assert all(np.array_equal(x[n],y[n]) for n in ("q","hl","flow_h","qb","p","chosen_p","V_class","W","H_before_evap","E_before_exchange","water_link_energy","solid_link_energy","legacy_E_before_evap"))
            assert all(np.max(np.abs(x[n]-y[n]))<=t for n,t in {"H":1e-12,"E":1e-6,"exchange_mass":1e-12,"exchange_sensible":1e-9,"exchange_mass_enthalpy":1e-9}.items())
        diag["restart"],_=case_audit(f,"p4rh-consumer/suffix",250,260,co)
        for name,folder,first in (("observed","p4rh-producer/observed",240),("restart","p4rh-consumer/suffix",250)):
            a="p4rh-producer/dry";b=folder
            assert read(f,a+"/rows.json")[first-240:]==read(f,b+"/rows.json")
            for k in range(first,261):
                assert read(f,f"{a}/step{k}/manifest.json")["owner"]==read(f,f"{b}/step{k}/manifest.json")["owner"]
                if k>first:assert exact(arr(f,f"{a}/step{k}.npz"),arr(f,f"{b}/step{k}.npz"))
        a=arr(f,"p4rh-producer/dry/step241.npz");b=arr(f,"p4rh-producer/no_mix/step241.npz")
        assert all(np.array_equal(a[n],b[n]) for n in ("H","E","exchange_mass","exchange_sensible","exchange_mass_enthalpy","exchange_v_before_mix","exchange_U_before_mix"))
        a2=arr(f,"p4rh-producer/dry/step242.npz");b2=arr(f,"p4rh-producer/no_mix/step242.npz");d=float(np.max(np.abs(a2["exchange_mass"]-b2["exchange_mass"])))
        assert d==pr["feedback"]["max_mass_difference_kg"] and d>1e-12 and np.any((a2["exchange_mass"]>0)&(b2["exchange_mass"]>0)) and np.ptp(a["exchange_air_q"])>1e-8 and np.max(np.abs(a["exchange_edge_flux"][:,2]))>1e-12
        assert final["dry"]["internal"]["evaporated_kg"]>1e-12 and min(final["mixed"]["internal"][n] for n in ("evaporated_kg","condensed_kg"))>1e-12
        assert final["sham"]["air"]==final["sham"]["air_initial"] and all(v==0 for v in final["sham"]["internal"].values())
    result={"status":"passed","diagnostics":diag,"steps_audited":110,"feedback_kg":d,"scope":"all retained surface and mixing incidence, snapshot bytes, reported global gates, first-stage arrays, observation and suffix; no new physical execution; semantic corruption and source/guards by readback","final_internal":{k:v["internal"] for k,v in final.items()}}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e)}
put("supplemental_audit.json",result)
print("WORLD_P4RH_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
