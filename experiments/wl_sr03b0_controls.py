"""SR03B0: fixed material perturbation of archived terrain, no physical advances."""
import hashlib,inspect,json,math,pathlib,resource,sys,time,traceback
from importlib.metadata import version
import numpy as np
import wl_sr02_geometry as geom
import p3rq_geometry as q
E=1e-12; TOL=1e-9; A=4.; SOLID=2.4; MODES=("seed26061201_live","seed26061202_live")
def req(v,m):
    if not bool(v):raise ValueError(m)
def write(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def neigh(i):return geom.neighbors(i,17,17)
def query(r,o):
    r["calls"]+=1;req(r["calls"]<=14,"budget")
    return geom.query(o)
def fixtures(r):
    expected={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    for name in q.FIX:
        o=q.owner(name);g,d=q.make(o);x=q.snapshot(g,d,o);r["calls"]+=1
        req(x["owner_before"]==x["owner_after"]==q.digest(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"],"fixture immutable")
        if name=="closed":req("requires that there is at least one open boundary node" in x.get("error",""),"closed")
        else:
            x["oracle_depth"],x["oracle_escape"]=geom.oracle(o)
            req(np.max(np.abs(np.asarray(x["depth"])-x["oracle_depth"]))<=E and [(a["nodes"],a["sill"],a["capacity_m3"]) for a in x["groups"]]==expected[name],"fixture analytic")
        r["fixtures"][name]={"input":o,"query":x}
def plan(o,V,depth):
    z=np.asarray(o["z"]);s=np.asarray(o["status"]);M=sorted(i for i,d in enumerate(depth) if d>E);ms=set(M)
    halo={j for i in M for j in neigh(i)}-ms
    eligible=sorted(i for i in np.flatnonzero(s==0).tolist() if i not in ms|halo and not any(s[j]==1 for j in neigh(i)))
    volumes=[SOLID*depth[i]/2 for i in M];target=math.fsum(volumes);remain=target;donors=[];mix=np.zeros(2)
    for i in sorted(eligible,key=lambda i:(-z[i],i)):
        if remain<=0:break
        v=float(V[i].sum());low=min(z[j] for j in neigh(i) if s[j] in (0,1))
        lim=min(v/2,SOLID*max(0.,(z[i]-low)/2));take=min(lim,remain)
        if take<=0:continue
        vec=V[i]*(take/v);donors.append({"node":i,"capacity_m3":float(lim),"take_m3":float(take),"classes_m3":vec.tolist()});mix+=vec;remain-=take
    p={"mask":M,"halo":sorted(halo),"eligible":eligible,"target_m3":target,"unfilled_m3":remain,"donors":donors,"mix_m3":mix.tolist(),"deposits":[],"status":"planned"}
    if remain>TOL or not target>0:
        p["status"]="insufficient_donors";return p,None,None
    free=set(eligible)-{d["node"] for d in donors}
    if len(free)<len(M):p["status"]="insufficient_receivers";return p,None,None
    D=V.copy();S=V.copy()
    for d in donors:
        i=d["node"];D[i]-=d["classes_m3"];S[i]-=d["classes_m3"]
    for i,v in zip(M,volumes):
        yi,xi=divmod(i,17)
        def key(j):
            y,x=divmod(j,17);return (abs(yi-y)*2,abs(z[i]-z[j]),(abs(yi-y)+abs(xi-x))*2,j)
        j=min(free,key=key);free.remove(j)
        vec=mix*(v/target)
        D[i]+=vec;S[j]+=vec
        p["deposits"].append({"D_node":i,"S_node":j,"volume_m3":v,"classes_m3":vec.tolist(),"match_key":list(key(j))})
    return p,D,S
def owner_input(o,V,bed,z0):
    core=np.asarray(o["status"])==0
    return {**o,"H_m3":np.where(core,.04,0.).tolist(),"z":np.where(core,np.asarray(bed)+V.sum(axis=1)/SOLID,z0).tolist()}
def main(src,out):
    out.mkdir(parents=True,exist_ok=True);start=time.monotonic();cpu=time.process_time()
    r={"status":"running","physical_advances":0,"calls":0,"fixtures":{},"cases":{}}
    try:
        raw=pathlib.Path(inspect.getsourcefile(geom.DepressionFinderAndRouter)).read_bytes()
        blob=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        req(version("landlab")=="2.11.0" and blob=="3205fa8d9ace6de64f02d10f9537a00b98d48697","DFR source")
        r.update(version=version("landlab"),source_blob=blob)
        manifest={}
        for l in (src/"manifest.sha256").read_text().splitlines():
            h,p=l.split("  ",1);req(p.startswith("evidence/P2/WL_SR_03A/"),"manifest path")
            n=p.removeprefix("evidence/P2/WL_SR_03A/");req(n not in manifest and sha(src/n)==h,"archive member "+n);manifest[n]=h
        req(len(manifest)==39,"archive population");r["source_manifest"]=sha(src/"manifest.sha256")
        ar=json.loads((src/"audit.json").read_text());pr=json.loads((src/"reference/result.json").read_text());gr=json.loads((src/"geometry/result.json").read_text())
        req(ar["status"]=="passed_formation_limited" and ar["positive_seeds"]==2 and len(ar["checks"])==94 and all(ar["checks"].values()) and not pr["failed_preregistered_gates"],"A prerequisite")
        r["source_rehash_count"]=len(manifest);fixtures(r);write(out/"partial.json",r)
        for mode in MODES:
            t={"arms":{},"owners":{}};r["cases"][mode]=t
            arrays={};fixed=None
            for arm,k in (("I",0),("E",480)):
                path=f"reference/{mode}/step{k:04d}.nc";p=src/path;old=next(x for x in gr["trajectories"][mode]["rows"] if x["step"]==k)
                req(sha(p)==manifest[path]==old["sha256"]==pr["cases"][mode]["snapshots"][str(k)]["sha256"],"input hash")
                ds,before,o,z0,bed=geom.read_owner(p.read_bytes(),17,k);req(before==old["owner_before"]==old["owner_after"] and o==old["input"],"owner archived")
                V=ds.V_class.values.copy();arrays[arm]=V
                if fixed is None:fixed=(z0,bed,o["status"])
                req(fixed==(z0,bed,o["status"]),"fixed geometry")
                x=owner_input(o,V,bed,z0);req(x["z"]==o["z"],"geometry derive")
                y=query(r,x);req(geom.signature(ds)==before,"owner mutated")
                t["owners"][arm]={"sha256":sha(p),"signature_before":before,"signature_after":geom.signature(ds),"owner_sha":old["owner_sha"],"path":path}
                t["arms"][arm]={"input":x,"V_class":V.tolist(),"query":y}
            t.update(z0=z0,bedrock=bed)
            req(np.max(np.abs(arrays["I"].sum(axis=0)-arrays["E"].sum(axis=0)))<=TOL,"class I/E")
            o=t["arms"]["E"]["input"];V=arrays["E"];dep=t["arms"]["E"]["query"]["oracle_depth"]
            p,D,S=plan(o,V,dep);t["plan"]=p
            write(out/"partial.json",r)
            if p["status"]!="planned":continue
            for arm,v in (("D",D),("S",S)):
                req(np.isfinite(v).all() and (v>=0).all(),"stock "+arm)
                x=owner_input(o,v,bed,z0)
                t["arms"][arm]={"input":x,"V_class":v.tolist(),"query":query(r,x)}
            write(out/"partial.json",r)
        r["status"]="complete"
    except Exception as e:
        traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-start,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(out/"result.json",r);print(json.dumps({"status":r["status"],"calls":r["calls"],"error":r.get("error")}))
    return int(r["status"]!="complete")
if __name__=="__main__":sys.exit(main(*map(pathlib.Path,sys.argv[1:])))
