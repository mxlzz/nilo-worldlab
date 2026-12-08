"""Read-only geometry and functional contrast from fully audited S-C rows."""
import hashlib,inspect,json,math,pathlib,sys
import numpy as np
import wl_sr02_geometry as geom
from wl_sr09c_audit import digest,req
def read(p):return json.loads(p.read_text())
def bfs(o):
    z=o["z"];s=o["status"];ny,nx=o["shape"];a={i for i,x in enumerate(s) if x in (0,1)};sources={i for i in a if s[i]==1};escape={}
    edges={i:[j for j in (i-nx if i>=nx else -1,i+nx if i+nx<len(z) else -1,i-1 if i%nx else -1,i+1 if i%nx<nx-1 else -1) if j in a] for i in a}
    for level in sorted({z[i] for i in a}):
        seen={i for i in sources if z[i]<=level};q=list(seen)
        while q:
            i=q.pop()
            for j in edges[i]:
                if j not in seen and z[j]<=level:seen.add(j);q.append(j)
        for i in seen:escape.setdefault(i,level)
        if len(escape)==len(a):break
    req(len(escape)==len(a),"unreachable")
    return np.array([escape[i]-z[i] if s[i]==0 else 0. for i in range(len(z))])
def check(o,x):
    e=1e-12;A=4.;d=bfs(o);z=o["z"];h=o["H_m3"];s=o["status"];dep=np.asarray(x["depth"]);groups=x["groups"];mask=set(np.flatnonzero(d>e).tolist());members=[i for g in groups for i in g["nodes"]]
    near=lambda a,b:abs(a-b)<=max(e,e*max(abs(a),abs(b)))
    req(x["owner_before"]==x["owner_after"]==digest(o) and x["grid_z"]==z and x["grid_H_m3"]==h and x["grid_status"]==s and not x["flow_fields"],"immutable")
    req(np.max(np.abs(d-dep))<=e and np.max(np.abs(d-x["oracle_depth"]))<=e and set(np.flatnonzero(dep>e).tolist())==mask,"depth/mask")
    req(near(A*math.fsum(dep),A*math.fsum(d)),"capacity")
    req(len(members)==len(set(members)) and mask<=set(members) and all(s[i]==0 for i in members),"groups")
    for g in groups:
        req(g["sill_z"]==z[g["sill"]] and all(abs(z[i]+d[i]-g["sill_z"])<=e for i in g["nodes"]) and near(g["capacity_m3"],A*math.fsum(d[i] for i in g["nodes"])) and g["area_m2"]==A*len(g["nodes"]),"group geometry")
    left=set(mask);comps=[]
    while left:
        i=min(left);left.remove(i);seen={i};q=[i]
        while q:
            j=q.pop()
            for k in geom.neighbors(j,o["shape"][1],o["shape"][0]):
                if k in left:left.remove(k);seen.add(k);q.append(k)
        comps.append(sorted(seen))
    return {"capacity_m3":A*math.fsum(d),"depth":d.tolist(),"mask":sorted(mask),"components":comps,"groups":groups,"H_in_m3":math.fsum(h[i] for i in mask),"depth_max_m":float(d.max())}
def verify_source():
    raw=pathlib.Path(inspect.getsourcefile(geom.DepressionFinderAndRouter)).read_bytes()
    req(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="3205fa8d9ace6de64f02d10f9537a00b98d48697","DFR source")
def main(out):
    verify_source();req(read(out/"audit.json")["status"]=="complete","arithmetic prerequisite")
    ref=read(out/"preflight.json");P=ref["params"];c=np.zeros(len(P["z0"]),bool);c[P["core"]]=True;status=np.where(c,0,4);status[8]=1
    t=np.array(P["tail"]);h=np.array(P["head"]);A=P["A_m2"];phi=P["phi"];dt=P["dt_s"];dx=P["dx_m"]
    results={}
    for label in ("live","no_sediment"):
        rows={}
        for k in (0,120,240):
            st=read(out/label/"initial.json") if k==0 else read(out/label/f"row{k:03d}.json")["state"]
            owner=digest(st);z=np.where(c,(np.array(st["Mu"])+np.array(st["Ms"])).sum(axis=1)/((1-phi)*A),P["z0"])
            o={"shape":[17,17],"dx_m":dx,"z":z.tolist(),"H_m3":st["H"],"status":status.tolist()}
            x=geom.query(o);g=check(o,x);req(digest(st)==owner,"physical owner mutation")
            rows[str(k)]={"owner":owner,"input":o,"query":x,"geometry":g,"out_m3":st["ledger"]["out"]}
        results[label]=rows
    L=results["live"];C=results["no_sediment"];a=L["0"]["geometry"];b=L["240"]["geometry"];d0=np.array(a["depth"]);d1=np.array(b["depth"])
    req(all(C[k]["input"]["z"]==L["0"]["input"]["z"] and C[k]["geometry"]["capacity_m3"]==a["capacity_m3"] for k in ("0","120","240")),"control geometry")
    new=np.flatnonzero((d0<=1e-12)&(d1>=.001)).tolist();deep=np.flatnonzero((d0>1e-12)&(d1-d0>=.001)).tolist()
    # Preregistered deepening requires a final group overlapping initial positive-depth nodes.
    initial_mask=set(a["mask"]);overlap_groups=[g for g in b["groups"] if initial_mask.intersection(g["nodes"])]
    overlap_nodes={i for g in overlap_groups for i in g["nodes"]}
    deep=[i for i in deep if i in overlap_nodes]
    delta=b["capacity_m3"]-a["capacity_m3"];threshold=max(.004,.01*b["capacity_m3"])
    form=delta>=threshold and bool(new or deep)
    diff=L["240"]["out_m3"]-C["240"]["out_m3"];function=form and abs(diff)>=.72
    mask=np.zeros(len(c),bool);mask[b["mask"]]=True;sign=mask[t].astype(int)-mask[h].astype(int);budget={}
    for label in ("live","no_sediment"):
        ini=read(out/label/"initial.json");H0=math.fsum(np.asarray(ini["H"])[mask]);net=source=0.;totals={k:0. for k in ("I_m3","D_m3","R_m3","O_m3","release_m3","solid_gross_m3","gw_gross_m3","rain_m3","out_m3","erosion_m3","deposition_m3")}
        prev=np.asarray(ini["Mu"]).sum(axis=1);max_local=0.
        for k in range(1,241):
            row=read(out/label/f"row{k:03d}.json");st=row["state"]
            net+=math.fsum(np.asarray(st["q"])*dx*dt*sign)
            rain=(72. if k<=60 else 36. if 121<=k<=180 else 0.)/3.6e6*dt*A
            source+=rain*int(mask.sum())+math.fsum((np.asarray(row["release_m3"])-np.asarray(row["I_m3"])+np.asarray(row["O_m3"]))[mask])
            for key in totals:
                if key not in ("erosion_m3","deposition_m3"):totals[key]+=row["metrics"][key]
            cur=np.asarray(st["Mu"]).sum(axis=1);totals["erosion_m3"]+=float(np.maximum(prev-cur,0).sum());totals["deposition_m3"]+=float(np.maximum(cur-prev,0).sum());prev=cur
        H1=math.fsum(np.asarray(st["H"])[mask]);budget[label]={"H0_m3":H0,"H240_m3":H1,"net_out_mask_m3":net,"source_mask_m3":source,"residual_m3":H1-H0+net-source,"totals":totals}
    report={"status":"complete","physical_advances":0,"seed":P["seed"],"geometry":results,"formation":bool(form),"function":bool(function),"capacity_delta_m3":delta,"capacity_threshold_m3":threshold,"new_robust_nodes":new,"deepened_robust_nodes":deep,"out_difference_m3":diff,"out_difference120_m3":L["120"]["out_m3"]-C["120"]["out_m3"],"common_final_mask":budget}
    (out/"geometry.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="geometry"}),flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
