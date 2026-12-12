"""W6.1: retrospective local geometry/lineage screen, no physical solver."""
import gzip, hashlib, heapq, json, math, pathlib, statistics, sys, time, traceback, zipfile
import wl_w51_temporal as old
ROOT=pathlib.Path(__file__).resolve().parents[1]
req,read,sha,digest=old.req,old.read,old.sha,old.digest
EPS=1e-9
DEPTH=.001

def save(p,x):
    p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n")
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def topology(p):
    core=set(p["core"]);adj=[set() for _ in p["z0"]]
    for i,j,a in zip(p["tail"],p["head"],p["active_surface"]):
        if a:adj[i].add(j);adj[j].add(i)
    outs={j for i in core for j in adj[i] if j not in core}
    req(len(outs)==1,"unique outlet")
    return core,adj,next(iter(outs))
def depths(z,top):
    core,adj,o=top;e=[math.inf]*len(z);e[o]=z[o];q=[(z[o],o)]
    while q:
        v,i=heapq.heappop(q)
        if v!=e[i]:continue
        for j in adj[i]:
            w=max(v,z[j])
            if w<e[j]:e[j]=w;heapq.heappush(q,(w,j))
    req(all(math.isfinite(e[i]) for i in core),"connected")
    return {i:max(0.,e[i]-z[i]) for i in core}
def components(d,adj):
    pool={i for i,v in d.items() if v>EPS};out=[]
    while pool:
        i=min(pool);pool.remove(i);c={i};stack=[i]
        while stack:
            j=stack.pop()
            for k in adj[j]&pool:
                pool.remove(k);c.add(k);stack.append(k)
        out.append(c)
    return out
def metrics(c,d,h,a):
    cells=sorted(i for i in c if d[i]>=DEPTH)
    cap=math.fsum(a*d[i] for i in cells);occ=math.fsum(min(h[i],a*d[i]) for i in cells)
    return {"cells":sorted(c),"threshold_cells":cells,"capacity":cap,"occupancy":occ,
            "raw_capacity":math.fsum(a*d[i] for i in c),
            "raw_occupancy":math.fsum(min(h[i],a*d[i]) for i in c),
            "gate":len(cells)>=2 and cap>=.1 and occ>=.01}
class Tracker:
    def __init__(self,adj):
        self.adj=adj;self.prev=[];self.history=set();self.initial=set();self.serial=0;self.births=0;self.events={}
    def event(self,name):
        self.events[name]=self.events.get(name,0)+1
    def next(self,epoch,comps,d,h,a):
        req(epoch>=0,"epoch")
        prev=self.prev
        # All edges include overlap and active D4 neighbor contact, not just accepted continuations.
        owners={i:j for j,v in enumerate(prev) for i in v["set"]}
        incoming=[]
        for c in comps:
            near=c|set().union(*(self.adj[i] for i in c))
            incoming.append({owners[i] for i in near if i in owners})
        outgoing=[set() for _ in prev]
        for k,inc in enumerate(incoming):
            for j in inc:outgoing[j].add(k)
        if epoch==0:self.initial=set().union(*comps)
        out=[];deaths=[]
        for j,v in enumerate(prev):
            if not outgoing[j]:
                self.event("disappearance");deaths.append({"id":v["id"],"reason":"disappearance"})
            elif len(outgoing[j])>1:
                self.event("split");deaths.append({"id":v["id"],"reason":"split"})
            elif len(incoming[next(iter(outgoing[j]))])>1:
                deaths.append({"id":v["id"],"reason":"merge"})
        for k,c in enumerate(comps):
            inc=incoming[k];reasons=[];jac=None;overlap=0;birth=epoch;eligible=False;lid=None;strict=False
            if epoch==0:reasons=["initial"]
            elif not inc:
                if c&self.history:reasons=["historic_footprint"]
                else:eligible=True;strict=True;self.births+=1;self.event("strict_birth")
            elif len(inc)>1:reasons=["merge"]
            else:
                j=next(iter(inc));v=prev[j]
                overlap=len(c&v["set"]);jac=overlap/len(c|v["set"])
                if len(outgoing[j])>1:reasons=["split"]
                else:
                    lid=v["id"];birth=v["birth"];eligible=v["eligible"]
                    if not overlap:reasons.append("adjacent_only")
                    if jac<.5:reasons.append("low_jaccard")
                    if c&self.initial:reasons.append("initial_footprint")
                    if not v["eligible"]:reasons.append("prior_ineligible")
                    if c-v["set"]:self.event("expansion")
                    if reasons:eligible=False
            if lid is None:
                self.serial+=1;lid=self.serial
            for reason in reasons:self.event(reason)
            out.append({"id":lid,"birth":birth,"eligible":eligible,"strict_birth":strict,"reasons":reasons,
                        "jaccard":jac,"overlap":overlap,"set":c,**metrics(c,d,h,a)})
        self.history.update(set().union(*comps));self.prev=out
        return [{k:v for k,v in x.items() if k!="set"} for x in out],deaths
def frame(s,p,top,tracker):
    core,adj,o=top;z=p["z0"].copy();a=p["A_m2"]
    for i in core:z[i]=sum(s["Mu"][i]+s["Ms"][i])/((1-p["phi"])*a)
    d=depths(z,top);h=s["H"];req(all(math.isfinite(z[i]) and math.isfinite(h[i]) and h[i]>=0 for i in core),"finite geometry")
    c=math.fsum(a*v for v in d.values());b=math.fsum(min(h[i],a*v) for i,v in d.items())
    oc,ob=old.geom(s,p);req(abs(c-oc)<=1e-9 and abs(b-ob)<=1e-9,"historical geom disagreement")
    cs,deaths=tracker.next(s["epoch"],components(d,adj),d,h,a)
    return {"epoch":s["epoch"],"capacity":c,"subspill":b,"components":cs,"deaths":deaths}
class Window:
    def __init__(self,start):
        self.start=start;self.count=0;self.data={};self.out=[]
    def add(self,f,out):
        k=f["epoch"]
        if not self.start<=k<self.start+60:return
        req(k==self.start+self.count,"window sequence")
        self.count+=1;self.out.append(out)
        here={v["id"]:v for v in f["components"] if v["eligible"] and v["gate"]}
        if self.count==1:self.data={i:[v] for i,v in here.items()}
        else:self.data={i:rows+[here[i]] for i,rows in self.data.items() if i in here}
    def report(self):
        ids=[]
        if self.count==60:
            for i,rows in sorted(self.data.items()):
                req(len(rows)==60,"lineage window")
                m={}
                for key in ("capacity","occupancy","raw_capacity","raw_occupancy","overlap"):
                    v=[r[key] for r in rows];m[key]={"min":min(v),"max":max(v),"median":statistics.median(v)}
                j=[r["jaccard"] for r in rows if r["jaccard"] is not None]
                m["jaccard"]={"min":min(j),"max":max(j),"median":statistics.median(j)} if j else None
                ids.append({"id":i,"birth":rows[0]["birth"],"metrics":m})
        return {"start":self.start,"frames":self.count,"qualifying":ids,"export":math.fsum(self.out)}

def fixtures():
    old.fixtures()
    # Chain outlet + core. Independent Bellman-style minimax relaxation.
    p={"core":[1,2,3],"z0":[1.,0.,0.,0.],"tail":[0,1,2],"head":[1,2,3],"active_surface":[True]*3}
    top=topology(p)
    for z,expected in [([0.,0.,0.,0.],[0.,0.,0.]),([1.,1.,0.,0.],[0.,1.,1.])]:
        d=depths(z,top);req([d[i] for i in (1,2,3)]==expected,"analytic geometry")
        e=[math.inf]*len(z);e[0]=z[0]
        for _ in z:
            for i,ns in enumerate(top[1]):
                for j in ns:e[j]=min(e[j],max(e[i],z[j]))
        req(all(d[i]==max(0,e[i]-z[i]) for i in top[0]),"minimax oracle")
    req(components({1:EPS,2:EPS*2},top[1])==[{2}],"epsilon mask")
    req(0 not in depths([1.,1.,0.,0.],top),"halo exclusion")
    adj=[set() for _ in range(14)]
    for i in range(13):adj[i].add(i+1);adj[i+1].add(i)
    def step(t,k,cs,wet=True,weak=False):
        d={i:(.001 if weak else .1) for c in cs for i in c};h=[1. if wet else 0.]*14
        return t.next(k,[set(c) for c in cs],d,h,4.)[0]
    t=Tracker(adj);step(t,0,[[1]])
    step(t,1,[[1],[5,6]])
    w=Window(181)
    for k in range(2,241):
        c=step(t,k,[[1],[5,6]])
        w.add({"epoch":k,"components":c},0.)
    req(len(w.report()["qualifying"])==1 and t.births==1,"persistent strict birth")
    w2=Window(181)
    for k in range(181,240):w2.add({"epoch":k,"components":c},0.)
    req(not w2.report()["qualifying"],"59 frames")
    w3=Window(181)
    for k in range(181,241):
        v=[{**x,"gate":False} for x in c] if k==200 else c
        w3.add({"epoch":k,"components":v},0.)
    req(not w3.report()["qualifying"],"single failure")
    t=Tracker(adj);step(t,0,[[1]]);v=step(t,1,[[1,2]])
    req(not v[0]["eligible"] and t.births==0,"expansion")
    t=Tracker(adj);step(t,0,[[1,2]]);v=step(t,1,[[1],[3]])
    req(all(not x["eligible"] for x in v) and t.births==0,"near old ambiguous")
    t=Tracker(adj);step(t,0,[[1]]);v=step(t,1,[[2]])
    req(not v[0]["eligible"] and "adjacent_only" in v[0]["reasons"],"adjacent translation")
    t=Tracker(adj);step(t,0,[[1]]);step(t,1,[]);v=step(t,2,[[1]])
    req(not v[0]["eligible"] and "historic_footprint" in v[0]["reasons"],"reappearance")
    t=Tracker(adj);step(t,0,[]);step(t,1,[[3,4,5]]);v=step(t,2,[[3],[5]])
    req(all(not x["eligible"] and "split" in x["reasons"] for x in v),"split")
    t=Tracker(adj);step(t,0,[]);step(t,1,[[3],[5]]);v=step(t,2,[[3,4,5]])
    req(not v[0]["eligible"] and "merge" in v[0]["reasons"],"merge")
    t=Tracker(adj);step(t,0,[]);step(t,1,[[3,4,5]]);v=step(t,2,[[5]])
    req(not v[0]["eligible"] and "low_jaccard" in v[0]["reasons"],"Jaccard")
    t=Tracker(adj);step(t,0,[[1]]);step(t,1,[]);step(t,2,[[3,4]]);v=step(t,3,[[1,2,3,4]])
    req(not v[0]["eligible"] and "initial_footprint" in v[0]["reasons"],"initial contact")
    req(not metrics({3,4},{3:.1,4:.1},[0.]*14,4.)["gate"],"zero occupation")
    req(not metrics({3,4},{3:.001,4:.001},[1.]*14,4.)["gate"],"capacity threshold")
    req(components({4:.1,3:.1,8:.1},adj)==components({8:.1,3:.1,4:.1},adj),"deterministic components")
    req(metrics({2,3},{2:.1,3:.1},[.2]*14,4.)["raw_occupancy"]==.4,"analytic occupancy")
    return {"status":"passed","fixtures":"W5.1 fixtures plus analytic/oracle/epsilon/halo, strict birth, windows, expansion, translation, reappearance, split/merge, Jaccard, initial contact, dry, threshold, order, occupation"}

def case(spec,fo,prior_refs):
    name,pin,ini,folders,model,protocol,last,fixed,lawsha=spec
    ini=ROOT/"evidence"/ini;man=old.manifest(ROOT,ini.parent)
    ref=old.checked(ROOT,ini/"reference.json",man)
    req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference")
    cp=old.envelope(ROOT,ini/"checkpoint.json",man,ref)
    req(cp["state"]==ref["state"] and cp["epoch"]==0 and cp["law_sha256"]==lawsha,"initial law")
    law=cp["law"]
    req(law["model_sha256"]==sha(ROOT/"experiments"/model) and law["protocol_sha256"]==sha(ROOT/"research/P2"/protocol),"source law")
    if last==240:
        for key,f in (("adapter_sha256","wl_w43_cli.py"),("parent_cli_sha256","wl_w42_cli.py" if name.endswith("base") else "wl_w12_cli.py"),("flow_sha256","p6_horizon_r.py"),("limiter_sha256","p6_limiter.py")):
            req(law[key]==sha(ROOT/"experiments"/f),"large source "+key)
    if fixed:old.require_same_initial(prior_refs[name[0]+"-live"],ref)
    else:prior_refs[name]=ref
    p=ref["params"];top=topology(p);tr=Tracker(top[1]);prev=cp["state"];wins=[Window(181)]+([Window(421)] if last==480 else [])
    def write(f):fo.write(json.dumps(f,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    f=frame(prev,p,top,tr);write(f);initial=f["capacity"];initial_cells=len(tr.initial)
    n=0;zips=0;zipbytes=0
    for folder in folders:
        folder=ROOT/"evidence"/folder;man=old.manifest(ROOT,folder.parent)
        req(old.envelope(ROOT,folder/"parent.json",man,ref)==cp,"phase parent")
        idx=old.checked(ROOT,folder/"row-index.json",man)
        req(set(idx)=={f.name for f in folder.glob("rows-*.zip")},"zip population")
        for namezip,v in sorted(idx.items()):
            zp=folder/namezip;old.checked(ROOT,zp,man);req(sha(zp)==v["sha256"] and zp.stat().st_size==v["bytes"],"zip index")
            zips+=1;zipbytes+=v["bytes"]
            with zipfile.ZipFile(zp) as z:
                req(len(z.namelist())==len(v["members"]) and set(z.namelist())==set(v["members"]),"members")
                for member,hsh in sorted(v["members"].items()):
                    raw=z.read(member) # zipfile verifies CRC on complete read
                    req(hashlib.sha256(raw).hexdigest()==hsh,"member digest")
                    row=json.loads(raw);s=row["state"];k=prev["epoch"]+1
                    req(member==f"row{k:04d}.json" and row["step"]==s["epoch"]==k and row["before"]==digest(prev) and row["owner"]==digest(s),"row chain")
                    out=row["metrics"]["out_m3"]
                    req(math.isfinite(out) and out>=0 and abs(s["ledger"]["out"]-prev["ledger"]["out"]-out)<=1e-10,"ledger")
                    if (k-1)%240+1>=181:req(row["metrics"]["rain_m3"]==0.,"dry forcing")
                    if fixed:
                        req(row["metrics"]["solid_gross_m3"]==0 and all(v==0 for rr in row["accepted_class_m3"] for v in rr),"fixed sediment")
                        req(max(abs(s[key][i][g]-ref["state"][key][i][g]) for key in ("Mu","Ms") for i in p["core"] for g in range(2))<=1e-12,"fixed stock")
                    f=frame(s,p,top,tr);f["out"]=out;f["owner"]=row["owner"];write(f)
                    for w in wins:w.add(f,out)
                    prev=s;n+=1
        cp=old.envelope(ROOT,folder/"checkpoint.json",man,ref);req(cp["state"]==prev and cp["law"]==law,"phase final")
    req(n==last and prev["epoch"]==last,"complete population")
    return {"status":"complete","name":spec[0],"rows":n,"zip_count":zips,"zip_bytes":zipbytes,"initial_capacity":initial,"initial_cells":initial_cells,"final_capacity":f["capacity"],"strict_births":tr.births,"events":tr.events,"windows":[w.report() for w in wins],"control":fixed,"control_discriminates":not fixed or tr.births==0}

def main(out):
    t=time.monotonic();out.mkdir(exist_ok=True);save(out/"fixtures.json",fixtures())
    inv=read(ROOT/"research/P2/WL_W6_1_INPUTS.json");checks=[]
    for v in inv["files"]:
        p=ROOT/v["path"];req(p.stat().st_size==v["bytes"] and blob(p)==v["sha"],"input blob "+v["path"])
        checks.append({**v,"sha256":sha(p)})
    save(out/"inputs.json",checks)
    results=[];refs={}
    for spec in inv["cases"]:
        name=spec[0]
        try:
            with gzip.open(out/(name+".jsonl.gz"),"wt",encoding="utf8",compresslevel=3) as f:result=case(spec,f,refs)
        except Exception as exc:
            (out/(name+".error.log")).write_text(traceback.format_exc())
            result={"name":name,"status":"inconclusive","error":str(exc)}
        results.append(result);save(out/"partial.json",results)
    complete=all(v["status"]=="complete" for v in results)
    fixed_ok=complete and all(v["control_discriminates"] for v in results)
    rows=sum(v.get("rows",0) for v in results);zc=sum(v.get("zip_count",0) for v in results);zb=sum(v.get("zip_bytes",0) for v in results)
    if complete:req((rows,zc,zb)==(inv["rows"],inv["zip_count"],inv["zip_bytes"]),"total population")
    hits=[{"case":v["name"],"start":w["start"],"ids":[x["id"] for x in w["qualifying"]]} for v in results if v["status"]=="complete" and not v["control"] for w in v["windows"] if w["qualifying"]]
    status="inconclusive" if not fixed_ok else ("screen_positive" if hits else "screen_negative")
    save(out/"result.json",{"status":status,"cases":results,"hits":hits,"rows":rows,"zip_count":zc,"zip_bytes":zb,"physical_advances":0,"control_discriminates":fixed_ok,"wall_s":time.monotonic()-t})
    if not fixed_ok:raise ValueError("screen incomplete or controls invalid")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]).resolve())
