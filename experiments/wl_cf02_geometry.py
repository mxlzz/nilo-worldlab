"""Read-only geometry and functional contrast from fully audited S-C rows."""
import hashlib,inspect,json,math,pathlib,sys
import numpy as np
import wl_sr02_geometry as geom
from wl_cf02_audit import digest,req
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
    for label in ("live","no_external"):
        rows={}
        for k in (0,120,240):
            st=read(out/label/"initial.json") if k==0 else read(out/label/f"row{k:03d}.json")["state"]
            owner=digest(st);z=np.where(c,(np.array(st["Mu"])+np.array(st["Ms"])).sum(axis=1)/((1-phi)*A),P["z0"])
            o={"shape":[17,17],"dx_m":dx,"z":z.tolist(),"H_m3":st["H"],"status":status.tolist()}
            x=geom.query(o);g=check(o,x);req(digest(st)==owner,"physical owner mutation")
            rows[str(k)]={"owner":owner,"input":o,"query":x,"geometry":g,"out_m3":st["ledger"]["out"]}
        results[label]=rows
    summary={}
    for label,rows in results.items():
        za=np.asarray(rows["0"]["input"]["z"]);zb=np.asarray(rows["240"]["input"]["z"])
        summary[label]={"max_abs_dz_m":float(np.max(np.abs(zb-za))),"capacity_delta_m3":rows["240"]["geometry"]["capacity_m3"]-rows["0"]["geometry"]["capacity_m3"],"out_m3":rows["240"]["out_m3"]}
    report={"status":"complete","physical_advances":0,"seed":P["seed"],"geometry":results,"summary":summary,"out_difference_m3":summary["live"]["out_m3"]-summary["no_external"]["out_m3"],"interpretation":"descriptive; no functional gate"}
    (out/"geometry.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
