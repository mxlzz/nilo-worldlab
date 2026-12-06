"""Independent threshold-connectivity oracle; no Landlab import."""
import hashlib,json,math,pathlib,sys
p=pathlib.Path(sys.argv[1]);r=json.loads((p/"result.json").read_text())
K=1/128;A=4.;LEVELS=[1+K*u for u in (0,.5,1,1.5,2,2.5,3,4)]
FIX={"slope":[0,1,2,3,4,5,6,7,8],"single":[0,2,1,3,4,5,6,7,8],"raised":[0,2.5,1,3,4,5,6,7,8],"separate":[0,2,1,1.5,4,1.5,1,3,0],"connected":[0,2,1,1.5,.5,1.5,1,3,0],"closed":[0,2,1,3,4,5,6,7,8]}
EXPECTED={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def neigh(i):
    y,x=divmod(i,9)
    return [yy*9+xx for yy,xx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)) if 0<=yy<5 and 0<=xx<9]
def flood(seed,allowed):
    seen=set(seed)&allowed;queue=list(seen)
    while queue:
        i=queue.pop()
        for j in neigh(i):
            if j in allowed and j not in seen:seen.add(j);queue.append(j)
    return seen
def oracle(o):
    z=o["z"];core={i for i in range(45) if 0<i%9<8 and 0<i//9<4};active=core|{18,26}
    escape={}
    for level in sorted({z[i] for i in active}):
        allowed={i for i in active if z[i]<=level}
        for i in flood({18,26},allowed):escape.setdefault(i,level)
    depth=[escape[i]-z[i] if i in core else 0. for i in range(45)]
    wet={i for i in core if depth[i]>0};groups=[]
    while wet:
        i=min(wet);mem=sorted(flood({i},wet));wet-=set(mem)
        lev=escape[i];assert all(escape[j]==lev for j in mem)
        groups.append((mem,lev,sum(A*depth[j] for j in mem)))
    return depth,groups
checks={};details={}
try:
    checks["source_budget"]=r["version"]=="2.11.0" and r["source_blob"]=="3205fa8d9ace6de64f02d10f9537a00b98d48697" and r["calls"]==16 and r["physical_advances"]==0 and set(r["cases"])==set(FIX)
    for name,case in r["cases"].items():
        o=case["input"];rows=case["queries"];z=o["z"];d=sha(o)
        checks[name+"_input"]=o["name"]==name and o["shape"]==[5,9] and o["dx_m"]==2. and z==[1+K*(FIX[name][x] if y==2 else 12+x/4+abs(y-2)) for y in range(5) for x in range(9)] and o["H_m3"]==[.04 if i==20 else 0. for i in range(45)] and o["status"]==[0 if 0<i%9<8 and 0<i//9<4 else 1 if name!="closed" and i in (18,26) else 4 for i in range(45)]
        checks[name+"_immutable"]=all(x["owner_before"]==x["owner_after"]==d and x["grid_z"]==z and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"] for x in rows)
        if name=="closed":
            checks["closed_reject"]=len(rows)==1 and "requires that there is at least one open boundary node" in rows[0].get("error","")
            continue
        checks[name+"_repeat"]=len(rows)==3 and rows[0]==rows[1]==rows[2] and "error" not in rows[0]
        x=rows[0];exp=EXPECTED[name];dep,groups=oracle(o);actual=x["groups"]
        checks[name+"_geometry"]=x["number"]==len(exp)==len(actual)==len(groups) and all(abs(a-b)<=1e-12 for a,b in zip(x["depth"],dep)) and len(x["depth"])==45 and all(a["nodes"]==e[0]==g[0] and a["sill"]==e[1] and a["sill_z"]==z[e[1]]==g[1] and abs(a["capacity_m3"]-e[2])<=1e-12 and abs(a["capacity_m3"]-g[2])<=1e-12 and a["area_m2"]==A*len(e[0]) for a,e,g in zip(actual,exp,groups))
        members={i for a in actual for i in a["nodes"]}
        checks[name+"_map"]=all(x["outlet_map"][i]==a["sill"] and x["lake_map"][i]==x["lake_map"][a["nodes"][0]] and x["lake_map"][i]>=0 for a in actual for i in a["nodes"]) and all(x["lake_map"][i]==-1 and x["outlet_map"][i]==-1 and x["depth"][i]==0 for i in range(45) if i not in members) and len({x["lake_map"][a["nodes"][0]] for a in actual})==len(actual)
        curves=True
        for a in actual:
            for q,lev in zip(a["curve"],LEVELS):
                depths=[max(0,min(lev,a["sill_z"])-z[i]) for i in a["nodes"]]
                curves &= q["level"]==lev and abs(q["volume_m3"]-A*sum(depths))<=1e-12 and q["wet_area_m2"]==A*sum(v>0 for v in depths)
            curves &= len(a["curve"])==len(LEVELS) and abs(A*sum(a["sill_z"]-z[i] for i in a["nodes"])-a["capacity_m3"])<=1e-12
        checks[name+"_curves"]=curves
        details[name]={"capacity_m3":sum(a["capacity_m3"] for a in actual),"groups":actual}
    c=r["cases"]
    def changed(a,b):return [i for i,(x,y) in enumerate(zip(c[a]["input"]["z"],c[b]["input"]["z"])) if x!=y]
    checks["sill_controls"]=changed("single","raised")==[19] and changed("separate","connected")==[22] and len(details["separate"]["groups"])==2 and len(details["connected"]["groups"])==1
    H=.04;ex={k:max(0,H-details[k]["capacity_m3"]) for k in ("single","raised")}
    checks["stock_contrast"]=abs(ex["single"]-.00875)<=1e-12 and ex["raised"]==0 and all(abs(min(H,details[k]["capacity_m3"])+ex[k]-H)<=1e-12 for k in ex)
    details["geometric_excess_m3"]=ex
except Exception as e:checks["audit_exception"]=False;details["error"]=repr(e)
out={"status":"passed_limited" if all(checks.values()) else "negative_or_instrument_failure","checks":checks,"details":details}
(p/"audit.json").write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
print(json.dumps({"status":out["status"],"checks":checks,"error":details.get("error")}));sys.exit(out["status"]!="passed_limited")
