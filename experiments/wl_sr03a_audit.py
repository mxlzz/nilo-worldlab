"""Independent readback of prospective formation and geometry; reuse SR02 threshold flood."""
import collections,hashlib,json,math,pathlib,sys,time
import numpy as np
import xarray as xr
P=pathlib.Path(sys.argv[1]);r=json.loads((P/"geometry/result.json").read_text());E=1e-12;A=4.
checks={};details={}
def ck(k,v):checks[k]=bool(v)
def sha(o):return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def ref(o):
    z=o["z"];s=o["status"];ny,nx=o["shape"];a={i for i,x in enumerate(s) if x in (0,1)};sources={i for i in a if s[i]==1};escape={}
    edges={i:[j for j in (i-nx if i>=nx else -1,i+nx if i+nx<len(z) else -1,i-1 if i%nx else -1,i+1 if i%nx<nx-1 else -1) if j in a] for i in a}
    for level in sorted({z[i] for i in a}):
        seen={i for i in sources if z[i]<=level};queue=list(seen)
        while queue:
            i=queue.pop()
            for j in edges[i]:
                if j not in seen and z[j]<=level:seen.add(j);queue.append(j)
        for i in seen:escape.setdefault(i,level)
        if len(escape)==len(a):break
    return [escape[i]-z[i] if s[i]==0 else 0. for i in range(len(z))]
def near(a,b):return abs(a-b)<=max(E,E*max(abs(a),abs(b)))
def maxerr(a,b):
    assert len(a)==len(b)
    return max((abs(x-y) for x,y in zip(a,b)),default=0.)
def check(name,o,x):
    d=ref(o);z=o["z"];h=o["H_m3"];s=o["status"];dep=x["depth"];g=x["groups"];members=[i for a in g for i in a["nodes"]]
    mask={i for i,v in enumerate(d) if v>E}
    ck(name+"_immutable",x["owner_before"]==x["owner_after"]==sha(o) and x["grid_z"]==z and x["grid_H_m3"]==h and x["grid_status"]==s and not x["flow_fields"])
    ck(name+"_depth",maxerr(d,dep)<=E and maxerr(d,x["oracle_depth"])<=E and {i for i,v in enumerate(dep) if v>E}==mask)
    ck(name+"_capacity",near(A*math.fsum(dep),A*math.fsum(d)))
    ck(name+"_groups",len(members)==len(set(members)) and all(s[i]==0 for i in members) and mask<=set(members) and all(a["sill_z"]==z[a["sill"]] and all(abs((z[i]+d[i])-a["sill_z"])<=E for i in a["nodes"]) and near(a["capacity_m3"],A*math.fsum(d[i] for i in a["nodes"])) and a["area_m2"]==A*len(a["nodes"]) for a in g))
    # Positive-depth connected components independent of DFR labels.
    ny,nx=o["shape"];left=set(mask);comps=[]
    while left:
        first=min(left);seen={first};stack=[first];left.remove(first)
        while stack:
            i=stack.pop()
            for j in (i-nx if i>=nx else -1,i+nx if i+nx<len(z) else -1,i-1 if i%nx else -1,i+1 if i%nx<nx-1 else -1):
                if j in left:left.remove(j);seen.add(j);stack.append(j)
        comps.append(sorted(seen))
    return {"capacity_m3":A*math.fsum(d),"depth":d,"mask":sorted(mask),"area_m2":A*len(mask),"depth_max_m":max(d),"H_in_m3":math.fsum(h[i] for i in mask),"H_out_m3":math.fsum(h[i] for i in range(len(h)) if i not in mask),"groups":g,"components_D4":sorted(comps),"partition_equal":sorted(sorted(set(a["nodes"])&mask) for a in g if set(a["nodes"])&mask)==sorted(comps),"max_depth_error_m":maxerr(d,dep)}
def contrast(a,b,label,valid):
    aa=set(a["mask"]);bb=set(b["mask"]);ca=a["capacity_m3"];cb=b["capacity_m3"]
    dc=abs(cb-ca);changed=[i for i,(x,y) in enumerate(zip(a["depth"],b["depth"])) if (x<=E and y>=.001) or (y<=E and x>=.001)]
    signal=valid and ((dc>=.004 and dc>=.01*max(ca,cb)) or bool(changed))
    return {"comparison":label,"delta_capacity_m3":cb-ca,"relative_abs_capacity":dc/max(ca,cb) if max(ca,cb)>0 else 0.,"new_members":sorted(bb-aa),"lost_members":sorted(aa-bb),"robust_changed_nodes":changed,"group_overlaps":[{"before_sill":x["sill"],"after_sill":y["sill"],"before_sill_z":x["sill_z"],"after_sill_z":y["sill_z"],"before_capacity_m3":x["capacity_m3"],"after_capacity_m3":y["capacity_m3"],"shared_nodes":len(set(x["nodes"])&set(y["nodes"]))} for x in a["groups"] for y in b["groups"] if set(x["nodes"])&set(y["nodes"])],"valid":valid,"signal":bool(signal)}

start=time.monotonic()
try:
    m=json.loads((P/"reference/result.json").read_text());reserved="seed26061202_live";modes={"seed26061201_live","seed26061202_live"}
    c=json.loads((P/"consumer"/reserved/"result.json").read_text());comp=json.loads((P/"compare.json").read_text())
    ck("physical_budget",m["attempted_advances"]==960 and all(v["steps"]==480 for v in m["cases"].values()) and c["steps"]==240 and not m["failed_preregistered_gates"])
    ck("producer_controls",len(m["schema_controls"])==3 and all(m["schema_controls"].values()))
    ck("restart",len(c["controls"])==7 and all(c["controls"].values()) and comp[reserved]["suffix_exact"] and c["final"]["owner_sha"]==m["cases"][reserved]["snapshots"]["480"]["owner_sha"])
    ck("prior_archive",m["prior_archive"]["members"]==43 and m["prior_archive"]["zip_sha256"]=="87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe")
    ck("source_budget",r["version"]=="2.11.0" and r["source_blob"]=="3205fa8d9ace6de64f02d10f9537a00b98d48697" and r["calls"]==16 and r["physical_advances"]==0)
    exp={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    ck("fixture_population",set(r["fixtures"])==set(exp)|{"closed"})
    for name,f in r["fixtures"].items():
        o=f["input"];x=f["query"]
        if name=="closed":
            ck("closed_reject","requires that there is at least one open boundary node" in x.get("error","") and x["owner_before"]==x["owner_after"]==sha(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"]);continue
        check("fixture_"+name,o,x)
        ck("fixture_"+name+"_analytical",[(a["nodes"],a["sill"],a["capacity_m3"]) for a in x["groups"]]==exp[name])
    ck("population",set(r["trajectories"])==modes==set(m["cases"]))
    for name,t in r["trajectories"].items():
        rows=t["rows"];ck(name+"_epochs",[x["step"] for x in rows]==[0,240,480])
        ck(name+"_fresh",rows[0]["query"]==t["fresh"])
        check(name+"_hzero",t["hzero"]["input"],t["hzero"]["query"])
        geometry=("groups","depth","oracle_depth","oracle_escape","lake_map","outlet_map","grid_z","grid_status")
        ck(name+"_water_control",all(rows[0]["query"][k]==t["hzero"]["query"][k] for k in geometry) and not any(t["hzero"]["input"]["H_m3"]))
        data=[]
        with np.load(P/"reference"/name/"series.npz",allow_pickle=False) as a:
            ck(name+"_series",np.array_equal(a["step"],np.arange(1,481)) and all(np.isfinite(a[k]).all() and np.max(np.abs(a[k]))<=tol for k,tol in (("class_res",1e-9),("solid_res",1e-9),("water_res",1e-8),("energy_res",.01),("max_energy_op",.001),("flow_local",1e-10),("exner_local",1e-10),("ga_local",1e-10))))
            ck(name+"_final_series_owner",str(a["owner_sha"][-1])==m["cases"][name]["snapshots"]["480"]["owner_sha"])
            if name==reserved:
                with np.load(P/"consumer"/name/"series.npz",allow_pickle=False) as b:
                    ck(name+"_suffix_arrays",set(a.files)==set(b.files) and all(np.array_equal(a[k][240:],b[k]) for k in a.files))
        for row in rows:
            step=row["step"];key=name+"_"+str(step);path=P/"reference"/name/f"step{step:04d}.nc";meta=m["cases"][name]["snapshots"][str(step)]
            ck(key+"_hash",hashlib.sha256(path.read_bytes()).hexdigest()==row["sha256"]==meta["sha256"] and row["owner_sha"]==meta["owner_sha"])
            ck(key+"_owner",row["owner_before"]==row["owner_after"])
            with xr.open_dataset(path,engine="scipy") as ds:
                core=ds.core.values.astype(bool);z=np.where(core,ds.bedrock.values+ds.V_class.values.sum(axis=1)/2.4,ds.z0.values)
                ck(key+"_input",np.array_equal(z,row["input"]["z"]) and np.array_equal(ds.H.values,row["input"]["H_m3"]) and np.array_equal(ds.status.values,row["input"]["status"]) and ds.attrs["step"]==step and (step!=0 or np.max(np.abs(z-ds.z0.values))<=E))
            d=check(key,row["input"],row["query"]);d["step"]=step;d["valid"]=all(v for k,v in checks.items() if k.startswith(key+"_"));data.append(d)
        pairs=[contrast(data[i],data[j],str(data[i]["step"])+"->"+str(data[j]["step"]),data[i]["valid"] and data[j]["valid"]) for i,j in ((0,1),(1,2),(0,2))]
        main=pairs[-1];direction=main["delta_capacity_m3"]>=max(.004,.01*data[-1]["capacity_m3"])
        details[name]={"snapshots":data,"comparisons":pairs,"directional_increase":direction,"formation_signal":main["signal"] and direction}
except Exception as e:
    checks["exception"]=False;details["error"]=repr(e)
passed=bool(checks) and all(checks.values());count=sum(bool(d.get("formation_signal")) for d in details.values() if isinstance(d,dict)) if passed else None
out={"status":("passed_formation_limited" if count==2 else "inconclusive_formation" if count==1 else "negative_formation") if passed else "failed_gate_review_required","checks":checks,"positive_seeds":count,"details":details,"wall_s":time.monotonic()-start}
(P/"audit.json").write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n");print(json.dumps({"status":out["status"],"positive_seeds":count,"failed":[k for k,v in checks.items() if not v]}));sys.exit(not passed)
