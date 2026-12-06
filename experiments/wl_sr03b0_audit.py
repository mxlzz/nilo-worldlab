"""Independent audit of deterministic transfer and SR02 threshold flood."""
import collections,hashlib,json,math,pathlib,sys,time
import numpy as np
P=pathlib.Path(sys.argv[1]);source=pathlib.Path(sys.argv[2]);r=json.loads((P/"result.json").read_text());E=1e-12;A=4.;TOL=1e-9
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

def adj(i):
    y,x=divmod(i,17)
    return [j for j in (i-17 if y else -1,i+17 if y<16 else -1,i-1 if x else -1,i+1 if x<16 else -1) if j>=0]
def reconstruct(z,s,V,depth):
    M=[i for i,d in enumerate(depth) if d>E];halo={j for i in M for j in adj(i)}-set(M)
    elig=[i for i in range(len(z)) if s[i]==0 and i not in set(M)|halo and all(s[j]!=1 for j in adj(i))]
    volumes=[1.2*depth[i] for i in M];T=math.fsum(volumes);remaining=T;donors=[]
    for i in sorted(elig,key=lambda i:(-z[i],i)):
        if remaining<=0:break
        v=sum(V[i]);lim=min(v/2,2.4*max(0.,(z[i]-min(z[j] for j in adj(i) if s[j] in (0,1)))/2))
        take=min(remaining,lim)
        if take<=0:continue
        donors.append((i,lim,take,[x*(take/v) for x in V[i]]));remaining-=take
    mix=[math.fsum(d[3][k] for d in donors) for k in range(2)]
    free=set(elig)-{d[0] for d in donors};deps=[]
    status="insufficient_donors" if remaining>TOL or not T>0 else "insufficient_receivers" if len(free)<len(M) else "planned"
    D=[list(v) for v in V];S=[list(v) for v in V]
    if status=="planned":
        for i,_,_,vec in donors:
            for k in range(2):D[i][k]-=vec[k];S[i][k]-=vec[k]
        for i,v in zip(M,volumes):
            y,x=divmod(i,17)
            def key(j):
                yy,xx=divmod(j,17);return (abs(y-yy)*2,abs(z[i]-z[j]),(abs(y-yy)+abs(x-xx))*2,j)
            j=sorted(free,key=key)[0];free.remove(j);vec=[a*(v/T) for a in mix]
            for k in range(2):D[i][k]+=vec[k];S[j][k]+=vec[k]
            deps.append((i,j,v,vec,list(key(j))))
    return M,sorted(halo),elig,T,remaining,donors,mix,status,deps,D,S
start=time.monotonic()
try:
    a=json.loads((source/"audit.json").read_text());ag=json.loads((source/"geometry/result.json").read_text());p=json.loads((source/"reference/result.json").read_text())
    modes={"seed26061201_live","seed26061202_live"}
    ck("source",r["status"]=="complete" and r["version"]=="2.11.0" and r["source_blob"]=="3205fa8d9ace6de64f02d10f9537a00b98d48697" and r["source_rehash_count"]==39 and r["source_manifest"]==hashlib.sha256((source/"manifest.sha256").read_bytes()).hexdigest())
    ck("budget",r["physical_advances"]==0 and r["calls"]==6+sum(len(t["arms"]) for t in r["cases"].values()) and r["calls"]<=14)
    ck("population",set(r["cases"])==modes and a["positive_seeds"]==2 and a["status"]=="passed_formation_limited" and all(a["checks"].values()))
    exp={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    ck("fixture_population",set(r["fixtures"])==set(exp)|{"closed"})
    for name,f in r["fixtures"].items():
        o=f["input"];x=f["query"]
        if name=="closed":
            ck("closed_reject","requires that there is at least one open boundary node" in x.get("error","") and x["owner_before"]==x["owner_after"]==sha(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"]);continue
        check("fixture_"+name,o,x);ck("fixture_"+name+"_analytic",[(v["nodes"],v["sill"],v["capacity_m3"]) for v in x["groups"]]==exp[name])
    for name,t in r["cases"].items():
        arms=t["arms"];data={};s=arms["E"]["input"]["status"];z=arms["E"]["input"]["z"];V=arms["E"]["V_class"];core=np.asarray(s)==0;bed=np.asarray(t["bedrock"]);z0=np.asarray(t["z0"])
        for arm,x in arms.items():
            o=x["input"];v=np.array(x["V_class"]);zz=np.asarray(o["z"])
            ck(name+"_"+arm+"_material",v.shape==(289,2) and np.isfinite(v).all() and (v>=0).all() and (v[~core]==0).all() and np.max(np.abs(v.sum(axis=0)-np.asarray(V).sum(axis=0)))<=TOL and abs(math.fsum(zz[core])-math.fsum(np.asarray(z)[core]))<=TOL)
            ck(name+"_"+arm+"_geometry",o["status"]==s and o["shape"]==[17,17] and o["dx_m"]==2. and np.array_equal(zz,np.where(core,bed+v.sum(axis=1)/2.4,z0)) and np.array_equal(zz[~core],np.asarray(z)[~core]))
            ck(name+"_"+arm+"_water",o["H_m3"]==[.04 if x==0 else 0. for x in s] and near(math.fsum(o["H_m3"]),9.))
            data[arm]=check(name+"_"+arm,o,x["query"])
        for arm,k in (("I",0),("E",480)):
            own=t["owners"][arm];old=next(x for x in ag["trajectories"][name]["rows"] if x["step"]==k)
            ck(name+"_"+arm+"_archive",own["signature_before"]==own["signature_after"]==old["owner_before"]==old["owner_after"] and own["owner_sha"]==old["owner_sha"] and own["sha256"]==old["sha256"]==hashlib.sha256((source/own["path"]).read_bytes()).hexdigest() and arms[arm]["input"]["z"]==old["input"]["z"] and near(data[arm]["capacity_m3"],a["details"][name]["snapshots"][0 if arm=="I" else 2]["capacity_m3"]))
        M,halo,elig,T,remaining,donors,mix,status,deps,D,S=reconstruct(z,s,V,data["E"]["depth"]);plan=t["plan"]
        ck(name+"_plan",plan["mask"]==M and plan["halo"]==halo and plan["eligible"]==elig and plan["status"]==status and near(plan["target_m3"],T) and abs(plan["unfilled_m3"]-remaining)<=TOL and maxerr(plan["mix_m3"],mix)<=TOL)
        ck(name+"_donors",len(donors)==len(plan["donors"]) and all(d[0]==p["node"] and near(d[1],p["capacity_m3"]) and near(d[2],p["take_m3"]) and maxerr(d[3],p["classes_m3"])<=TOL for d,p in zip(donors,plan["donors"])))
        details[name]={"status":status,"arms":data,"G_CTRL":{}}
        if status!="planned":
            ck(name+"_infeasible_coverage",set(arms)=={"I","E"} and not plan["deposits"]);continue
        ck(name+"_deposits",len(deps)==len(plan["deposits"]) and all(d[0]==p["D_node"] and d[1]==p["S_node"] and near(d[2],p["volume_m3"]) and maxerr(d[3],p["classes_m3"])<=TOL and maxerr(d[4],p["match_key"])<=TOL for d,p in zip(deps,plan["deposits"])))
        ck(name+"_transfer",set(arms)=={"I","E","D","S"} and np.max(np.abs(np.asarray(D)-arms["D"]["V_class"]))<=TOL and np.max(np.abs(np.asarray(S)-arms["S"]["V_class"]))<=TOL and abs(math.fsum(d[2] for d in donors)-T)<=TOL and abs(math.fsum(d[2] for d in deps)-T)<=TOL)
        ck(name+"_outside_zones",all(np.array_equal(np.asarray(arms[arm]["V_class"])[i],V[i]) for arm,receivers in (("D",{d[0] for d in deps}),("S",{d[1] for d in deps})) for i in range(289) if i not in receivers|{d[0] for d in donors}))
        cap={k:v["capacity_m3"] for k,v in data.items()};fixed={k:A*math.fsum(v["depth"][i] for i in M) for k,v in data.items()};inc=cap["E"]-cap["I"]
        retain=len(set(data["S"]["mask"])&set(M))/len(M);new={k:[i for i,d in enumerate(data[k]["depth"]) if i not in set(M) and d>=.001] for k in ("D","S")}
        gc={"increment_positive":inc>=max(.004,.01*cap["E"]),"D_global_reduction":cap["E"]-cap["D"]>=.5*inc,"D_mask_reduction":fixed["E"]-fixed["D"]>=.5*inc,"S_global_preserve":abs(cap["S"]-cap["E"])<=.1*inc,"S_mask_preserve":abs(fixed["S"]-fixed["E"])<=.1*inc,"S_member_preserve":retain>=.9,"D_no_new":not new["D"],"S_no_new":not new["S"]}
        details[name].update(G_CTRL=gc,cap=cap,fixed_mask_capacity=fixed,increment=inc,retained_fraction=retain,new_robust_members=new,transfer_m3=T,donor_count=len(donors),receiver_count=len(deps),passed=all(gc.values()))
except Exception as e:
    checks["exception"]=False;details["error"]=repr(e)
passed=bool(checks) and all(checks.values());n=sum(bool(d.get("passed")) for d in details.values() if isinstance(d,dict)) if passed else None
out={"status":("passed_controls_limited" if n==2 else "inconclusive_controls") if passed else "failed_integrity_review_required","checks":checks,"valid_seeds":n,"details":details,"wall_s":time.monotonic()-start}
(P/"audit.json").write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n");print(json.dumps({"status":out["status"],"valid_seeds":n,"failed":[k for k,v in checks.items() if not v]}));sys.exit(not passed)
