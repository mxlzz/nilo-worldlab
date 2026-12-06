"""Independent threshold flood oracle and fixed-screen evaluation; no Landlab."""
import collections,hashlib,json,math,pathlib,sys,time
P=pathlib.Path(sys.argv[1]);r=json.loads((P/"result.json").read_text());E=1e-12;A=4.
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
    ck("source_budget",r["version"]=="2.11.0" and r["source_blob"]=="3205fa8d9ace6de64f02d10f9537a00b98d48697" and r["calls"]==26 and r["physical_advances"]==0)
    ck("archives",set(r["archives"])=={"P72K","E81RC"} and all(x["all_members_rehashed"] for x in r["archives"].values()))
    exp={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    ck("fixture_population",set(r["fixtures"])==set(exp)|{"closed"})
    for name,f in r["fixtures"].items():
        o=f["input"];x=f["query"]
        if name=="closed":
            ck("closed_reject","requires that there is at least one open boundary node" in x.get("error","") and x["owner_before"]==x["owner_after"]==sha(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"]);continue
        c=check("fixture_"+name,o,x)
        ck("fixture_"+name+"_analytical",[(a["nodes"],a["sill"],a["capacity_m3"]) for a in x["groups"]]==exp[name])
    expected={"seed26061109":[0,240,480],"seed26061110":[0,240,480],"seed26061111_rc":[240,300,360,420,480]}
    ck("trajectory_population",set(r["trajectories"])==set(expected))
    for name,t in r["trajectories"].items():
        rows=t["rows"];ck(name+"_epochs",[x["step"] for x in rows]==expected[name])
        g0=check(name+"_z0",t["z0"]["input"],t["z0"]["query"])
        ck(name+"_fresh",rows[0]["query"]==t["fresh"])
        hz=check(name+"_hzero",t["hzero"]["input"],t["hzero"]["query"])
        geom=("groups","depth","oracle_depth","oracle_escape","lake_map","outlet_map","grid_z","grid_status")
        ck(name+"_water_control",all(rows[0]["query"][k]==t["hzero"]["query"][k] for k in geom) and not any(t["hzero"]["input"]["H_m3"]))
        data=[]
        for row in rows:
            key=name+"_"+str(row["step"])
            ck(key+"_owner",row["owner_before"]==row["owner_after"])
            d=check(key,row["input"],row["query"]);d["step"]=row["step"];d["valid"]=all(v for k,v in checks.items() if k.startswith(key+"_"));data.append(d)
        comparisons=[]
        for i,b in enumerate(data):
            c=contrast(g0,b,"z0->"+str(b["step"]),False);c["context_only"]=True;comparisons.append(c)
            for j in sorted({0,i-1}):
                if 0<=j<i:
                    a=data[j];comparisons.append(contrast(a,b,str(a["step"])+"->"+str(b["step"]),a["valid"] and b["valid"]))
        details[name]={"snapshots":data,"z0":g0,"comparisons":comparisons}
except Exception as e:
    checks["exception"]=False;details["error"]=repr(e)
passed=bool(checks) and all(checks.values());signal=any(x["signal"] for d in details.values() if isinstance(d,dict) for x in d.get("comparisons",[])) if passed else None
out={"status":"passed_screen" if passed else "failed_gate_review_required","checks":checks,"signal":signal,"details":details,"wall_s":time.monotonic()-start}
(P/"audit.json").write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n")
print(json.dumps({"status":out["status"],"signal":signal,"failed":[k for k,v in checks.items() if not v]}));sys.exit(not passed)
