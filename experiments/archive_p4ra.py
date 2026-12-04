import hashlib,json,pathlib,zipfile,math,sys,traceback
p=pathlib.Path("evidence/P4/P4RA");z=p/"p4ra-moisture.zip";sha=lambda b:hashlib.sha256(b).hexdigest()
expected="e046d4bfa0a273a14d0283124eb7810ae08fd1521d6544fc7914e6cce4264faa"
assert z.stat().st_size==542584 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n))
    r=read("p4ra-comparison.json")
    assert r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and len(r["producer"]["gates"])==6
    assert r["producer"]==read("p4ra-producer/result.json") and r["consumer"]==read("p4ra-consumer/suffix/result.json")
    assert f.read("p4ra-env/head.txt").decode().strip()=="b0e2a29a43c359f82bec8d8874199c8587eaec68"
manifest={"run_id":47392419229,"job_id":145249017324,"artifact_id":15870104585,"zip_bytes":542584,"zip_sha256":expected,"members":members,"reports_equal":True,"job_log_sha256":sha((p/"job-145249017324.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def digest(s):return sha(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def total(s):return math.fsum(s["liquid_kg"]+s["vapor_kg"]),math.fsum(s["surface_enthalpy_J"]+s["air_enthalpy_J"])
def qsat(T):
    d=T-273.15;e=.6108*math.exp(17.27*d/(d+237.3));return .622*e/(101.325-.378*e)
def check_trajectory(t,first,last):
    states=t["states"];rows=t["rows"];assert [x["step"] for x in states]==list(range(first,last+1)) and len(rows)==last-first
    refM,refH=total(states[0]);Mmax=Hmax=localmax=0.
    for s,n,row in zip(states,states[1:],rows):
        assert row["owner"]==digest(n) and row["step"]==n["step"]
        a=[0,1] if s["mode"]=="separate" else [0,0]
        assert all(x>=0 and math.isfinite(x) for x in n["liquid_kg"]+n["vapor_kg"])
        assert n["dry_air_kg"]==s["dry_air_kg"]
        M,H=total(n);Mmax=max(Mmax,abs(M-refM));Hmax=max(Hmax,abs(H-refH))
        assert Mmax<=1e-10 and Hmax<=.001
        m=row["accepted_kg"];q=row["proposal_kg"];flow=[x+y for x,y in zip(row["mass_enthalpy_J"],row["sensible_J"])]
        T=[273.15+x/(1686400.+4180.*v) for x,v in zip(s["surface_enthalpy_J"],s["liquid_kg"])]
        Ta=[273.15+(x-v*2.5e6)/(d*1005.+v*1850.) for x,v,d in zip(s["air_enthalpy_J"],s["vapor_kg"],s["dry_air_kg"])]
        qa=[v/(d+v) for d,v in zip(s["dry_air_kg"],s["vapor_kg"])]
        ce=0. if s["mode"]=="ce0" else .0013
        for i,j in enumerate(a):
            assert abs(q[i]-1.2*ce*2.*4.*.1*(qsat(T[i])-qa[j]))<=1e-14
            assert abs(m[i])<=abs(q[i]) and (m[i]==0 or m[i]*q[i]>0)
            assert abs(n["liquid_kg"][i]-s["liquid_kg"][i]+m[i])<=1e-10
            assert abs(row["mass_enthalpy_J"][i]-m[i]*(2.5e6+1850.*((T[i] if m[i]>=0 else Ta[j])-273.15)))<=1e-7
            assert abs(row["sensible_J"][i]-10.*4.*.1*(T[i]-Ta[j]))<=1e-7
            if m[i]>0:assert m[i]<=max(s["liquid_kg"][i]-4e-5,0.)
            localmax=max(localmax,abs(n["surface_enthalpy_J"][i]-s["surface_enthalpy_J"][i]+flow[i]))
        for j,v in enumerate(s["vapor_kg"]):
            idx=[i for i,x in enumerate(a) if x==j]
            assert math.fsum(-m[i] for i in idx if m[i]<0)<=v
            assert abs(n["vapor_kg"][j]-v-math.fsum(m[i] for i in idx))<=1e-10
            localmax=max(localmax,abs(n["air_enthalpy_J"][j]-s["air_enthalpy_J"][j]-math.fsum(flow[i] for i in idx)))
        assert localmax<=.001
    return {"max_mass_residual_kg":Mmax,"max_enthalpy_residual_J":Hmax,"max_local_enthalpy_residual_J":localmax}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n));cases={};diagnostics={}
        for mode in ("shared","separate","ce0","observed"):
            t=read(f"p4ra-producer/{mode}/trajectory.json");cases[mode]=t;diagnostics[mode]=check_trajectory(t,0,600)
            assert digest(t["states"][-1])==r["producer"]["cases"][mode]["last_owner"]
        assert cases["shared"]==cases["observed"]
        s=cases["shared"];d=cases["separate"];c=cases["ce0"]
        assert total(s["states"][0])==total(d["states"][0])==total(c["states"][0])
        assert s["states"][0]["vapor_kg"]==[0.] and s["states"][0]["liquid_kg"][1]==0.
        assert s["states"][-1]["liquid_kg"][1]>1e-5 and 160.-s["states"][-1]["liquid_kg"][0]>1e-5
        assert d["states"][-1]["liquid_kg"][1]==c["states"][-1]["liquid_kg"][1]==0. and c["states"][-1]["vapor_kg"]==[0.]
        first=next(x["step"] for x in s["rows"] if x["accepted_kg"][1]<0);assert first==386
        cp=read("p4ra-checkpoint/checkpoint.json");assert cp["epoch"]==300 and cp["version"]=="P4RA-v1" and cp["state"]==s["states"][300] and cp["digest"]==digest(cp["state"])
        suffix=read("p4ra-consumer/suffix/trajectory.json");diagnostics["restart"]=check_trajectory(suffix,300,600)
        def physical(row):return {k:v for k,v in row.items() if k not in ("mass_residual_kg","enthalpy_residual_J")}
        assert s["states"][300:]==suffix["states"] and [physical(x) for x in s["rows"][300:]]==[physical(x) for x in suffix["rows"]]
        assert read("p4ra-consumer/corruptions.json")==["mass","epoch","version"]
    result={"status":"passed","diagnostics":diagnostics,"first_cold_condensation":first,"restart_exact_physical":True,"new_physics_steps":0}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RA_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
