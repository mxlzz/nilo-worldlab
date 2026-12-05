import copy,hashlib,json,pathlib,zipfile,math,sys,traceback
p=pathlib.Path("evidence/P4/P4RF");z=p/"p4rf-graph.zip";sha=lambda x:hashlib.sha256(x).hexdigest()
expected="3e96ba6447fa2f4e47b7f1904a5a605ffad29c74e877282b8a4adc3bff96c941"
assert z.stat().st_size==2460025 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert f.testzip() is None and len(names)==len(set(names)) and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"bytes":len(f.read(n)),"sha256":sha(f.read(n))} for n in names}
    read=lambda n:json.loads(f.read(n));r=read("p4rf-comparison.json")
    assert r["status"]=="passed_limited" and r["restart_exact"] and len(r["producer"]["gates"])==6 and all(r["producer"]["gates"].values())
    assert r["producer"]==read("p4rf-producer/result.json") and r["consumer"]==read("p4rf-consumer/suffix/result.json")
    compact=copy.deepcopy(r)
    for x in list(compact["producer"]["cases"].values())+[compact["consumer"]]:x.pop("last_state")
    assert compact==json.loads((p/"readback.json").read_text())
    assert f.read("p4rf-env/head.txt").decode().strip()=="1b6444c05630d3b1a7a98e194a92629e93499647"
manifest={"run_id":47537266417,"job_id":145727372172,"artifact_id":15939742673,"zip_bytes":z.stat().st_size,"zip_sha256":expected,"members":members,"reports_equal_after_omitting_last_state":True,"job_log_sha256":sha((p/"job-145727372172.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def digest(s):return sha(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def audit(t,first,last):
    states=t["states"];rows=t["rows"];assert [s["epoch"] for s in states]==list(range(first,last+1)) and len(rows)==last-first
    base=states[0];D=base["D"];M=math.fsum(base["v"]);H=math.fsum(base["U"]);mw=me=lw=le=0.
    edges=sorted((min(i,j),max(i,j),F) for i,j,F in base["edges"])
    assert len(D)==225 and len(edges)==(405 if base["case"]=="cut" else 420)
    budget=[[] for _ in D]
    for i,j,F in edges:budget[i].append(F);budget[j].append(F)
    assert all(math.fsum(x)<=d for x,d in zip(budget,D))
    for s,n,row in zip(states,states[1:],rows):
        assert n["D"]==D and n["edges"]==base["edges"] and n["case"]==base["case"] and n["version"]=="P4RF-v1"
        assert row["owner"]==digest(n) and row["step"]==n["epoch"] and len(row["flux"])==len(edges)
        dv=[[] for _ in D];du=[[] for _ in D]
        for (i,j,F),(ii,jj,v,U) in zip(edges,row["flux"]):
            assert (i,j)==(ii,jj) and abs(v-F*(s["v"][i]/D[i]-s["v"][j]/D[j]))<=1e-12 and abs(U-F*(s["U"][i]/D[i]-s["U"][j]/D[j]))<=1e-8
            dv[i].append(-v);dv[j].append(v);du[i].append(-U);du[j].append(U)
        lw=max(lw,max(abs(y-x-math.fsum(d)) for x,y,d in zip(s["v"],n["v"],dv)))
        le=max(le,max(abs(y-x-math.fsum(d)) for x,y,d in zip(s["U"],n["U"],du)))
        mw=max(mw,abs(math.fsum(n["v"])-M));me=max(me,abs(math.fsum(n["U"])-H))
        assert lw<=1e-12 and le<=1e-8 and mw<=1e-10 and me<=.001
        for d,v,U in zip(D,n["v"],n["U"]):
            assert d>0 and v>=0 and U>0 and all(math.isfinite(x) for x in (d,v,U))
            T=273.15+(U-v*2.5e6)/(d*1005.+v*1850.)
            assert 273.15<T<373.15
        if n["case"]=="connected":assert all(v==0 for i,v in enumerate(n["v"]) if abs(i//15-7)+abs(i%15-3)>n["epoch"])
        if n["case"]=="cut":assert all(v==0 for i,v in enumerate(n["v"]) if i%15>=7)
        assert abs(row["right_vapor_kg"]-math.fsum(v for i,v in enumerate(n["v"]) if i%15>=7))<=1e-12
    return {"water_residual_kg":mw,"enthalpy_residual_J":me,"local_water_kg":lw,"local_enthalpy_J":le,"last_owner":digest(states[-1]),"right_vapor_kg":rows[-1]["right_vapor_kg"]}
try:
    with zipfile.ZipFile(z) as f:
        read=lambda n:json.loads(f.read(n));data={};diag={}
        for n in ("connected","cut","uniform","observed"):
            data[n]=read("p4rf-producer/"+n+"/trajectory.json");diag[n]=audit(data[n],0,60)
            assert diag[n]["last_owner"]==r["producer"]["cases"][n]["last_owner"] and data[n]["states"][-1]==r["producer"]["cases"][n]["last_state"]
        assert data["connected"]==data["observed"] and diag["connected"]["right_vapor_kg"]>1e-8 and diag["cut"]["right_vapor_kg"]==0
        u=data["uniform"]["states"];assert max(abs(x-y) for x,y in zip(u[0]["v"],u[-1]["v"]))<=1e-12 and max(abs(x-y) for x,y in zip(u[0]["U"],u[-1]["U"]))<=1e-8
        cp=read("p4rf-checkpoint/checkpoint.json");assert cp["epoch"]==30 and cp["version"]=="P4RF-v1" and cp["state"]==data["connected"]["states"][30] and cp["digest"]==digest(cp["state"])
        suffix=read("p4rf-consumer/suffix/trajectory.json");diag["restart"]=audit(suffix,30,60)
        def phy(row):return {k:v for k,v in row.items() if k not in ("water_residual_kg","enthalpy_residual_J")}
        assert data["connected"]["states"][30:]==suffix["states"] and [phy(x) for x in data["connected"]["rows"][30:]]==[phy(x) for x in suffix["rows"]]
        assert read("p4rf-consumer/corruptions.json")==["stock","graph","epoch","version"]
    result={"status":"passed","diagnostics":diag,"restart_exact":True,"new_physics_steps":0,"scope":"all graph incidence and states; reference and saturation gates readback"}
except Exception as e:
    traceback.print_exc();result={"status":"failed","error":repr(e),"new_physics_steps":0}
(p/"supplemental_audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("WORLD_P4RF_AUDIT "+json.dumps(result,sort_keys=True),flush=True)
sys.exit(result["status"]!="passed")
