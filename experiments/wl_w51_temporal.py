"""W5.1 archived row integrity and temporal metric; standard library, no solver."""
import hashlib, heapq, json, math, statistics, zipfile
from pathlib import Path

def req(ok,msg):
    if not ok: raise ValueError(msg)
def read(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v): return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def geom(s,p):
    core=set(p["core"]); z=p["z0"].copy(); A=p["A_m2"]
    for i in core: z[i]=sum(s["Mu"][i]+s["Ms"][i])/((1-p["phi"])*A)
    adj=[[] for _ in z]
    for t,h,a in zip(p["tail"],p["head"],p["active_surface"]):
        if a: adj[t].append(h); adj[h].append(t)
    outs={j for i in core for j in adj[i] if j not in core}
    req(len(outs)==1,"outlet")
    o=next(iter(outs)); e=[math.inf]*len(z);e[o]=z[o];heap=[(z[o],o)]
    while heap:
        v,i=heapq.heappop(heap)
        if v!=e[i]:continue
        for j in adj[i]:
            w=max(v,z[j])
            if w<e[j]: e[j]=w;heapq.heappush(heap,(w,j))
    req(all(math.isfinite(e[i]) for i in core),"connected")
    c=[A*max(e[i]-z[i],0.) for i in sorted(core)]
    return math.fsum(c),math.fsum(min(s["H"][i],v) for i,v in zip(sorted(core),c))
def checkpoint(row,prior,p,control=False):
    s=row["state"];k=prior["epoch"]+1
    req(row["step"]==s["epoch"]==k and row["before"]==digest(prior) and row["owner"]==digest(s),"row chain")
    out=row["metrics"]["out_m3"]
    req(math.isfinite(out) and out>=0 and abs(s["ledger"]["out"]-prior["ledger"]["out"]-out)<=1e-10,"outflow ledger")
    if (k-1)%240+1>=181: req(row["metrics"]["rain_m3"]==0.,"dry forcing")
    if control: req(row["metrics"]["solid_gross_m3"]==0 and all(v==0 for rr in row["accepted_class_m3"] for v in rr),"fixed sediment")
    c,b=geom(s,p)
    return {"capacity":c,"subspill":b,"out":out,"owner":row["owner"]}
def manifest(root,d):
    f=d/"manifest.sha256"; vals={}
    for line in f.read_text().splitlines():
        h,name=line.split(maxsplit=1);q=root/name
        req(name not in vals,"duplicate manifest")
        vals[name]=h
    return vals
def checked(root,p,man):
    k=str(p.relative_to(root));req(k in man and sha(p)==man[k],"manifest "+k)
    return read(p) if p.suffix==".json" else None
def envelope(root,path,man,ref):
    v=checked(root,path,man)
    req(v["epoch"]==v["state"]["epoch"] and v["owner"]==digest(v["state"]) and v["law_sha256"]==digest(v["law"]) and v["law"]["params_sha256"]==ref["params_sha256"] and v["law"]["parent_owner"]==ref["owner"] and v["law"]["seed"]==ref["params"]["seed"],"CP integrity/law")
    return v
def require_same_initial(ref,cref):
    req({**cref["state"],"schema":ref["state"]["schema"]}==ref["state"],"common initial state")
    req({**cref["params"],"schema":ref["params"]["schema"]}==ref["params"],"common params")
def archived(root,seed):
    a=root/"evidence/W2/W2_1"; b=root/f"evidence/W2/W2_2_{seed}"
    ma,mb=manifest(root,a),manifest(root,b)
    ref=checked(root,b/"init/reference.json",mb)
    req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference")
    if seed==2606120901: req(ref==checked(root,a/"init/reference.json",ma),"A original init")
    ini=envelope(root,b/"init/checkpoint.json",mb,ref)
    req(ini["state"]==ref["state"],"initial CP")
    first={};proof={"inputs":{}}
    model="wl_w2_stratified.py" if seed==2606120901 else "wl_w22_stratified.py"
    proto="WL_W2_1_PROTOCOLO.md" if seed==2606120901 else "WL_W2_2_PROTOCOLO.md"
    req(ini["law"]["model_sha256"]==sha(root/"experiments"/model) and ini["law"]["protocol_sha256"]==sha(root/"research/P2"/proto),"active source law")
    def track(path):proof["inputs"][str(path.relative_to(root))]=sha(path)
    for f in (a/"manifest.sha256",b/"manifest.sha256",b/"init/reference.json",b/"init/checkpoint.json"):
        track(f)
    if seed==2606120901: track(a/"init/reference.json");track(a/"init/checkpoint.json")
    def scan(ref,ini,spec,control=False):
        prior=ini["state"]; law=ini["law"]; data={}; parent=ini
        for folder,man,last in spec:
            pp=folder/"parent.json"; ep=folder/"checkpoint.json"; ip=folder/"row-index.json"
            pv=envelope(root,pp,man,ref);req(pv==parent,"archived parent")
            idx=checked(root,ip,man);track(ip);track(pp);track(ep)
            req(set(idx)=={p.name for p in folder.glob("rows-*.zip")},"zip population")
            for name,v in sorted(idx.items()):
                zp=folder/name;checked(root,zp,man);track(zp)
                req(sha(zp)==v["sha256"] and zp.stat().st_size==v["bytes"],"zip index")
                with zipfile.ZipFile(zp) as z:
                    req(z.testzip() is None and len(z.namelist())==len(v["members"]) and set(z.namelist())==set(v["members"]),"CRC/member set")
                    for n,h in sorted(v["members"].items()):
                        raw=z.read(n);req(hashlib.sha256(raw).hexdigest()==h,"member hash")
                        row=json.loads(raw); k=prior["epoch"]+1
                        req(n==f"row{k:04d}.json" and k not in data,"unique epoch")
                        data[k]=checkpoint(row,prior,ref["params"],control)
                        if k==1 and not control:first.update(first_raw_fs_m3=row["raw_fs_m3"],first_raw_p=row["raw_p"])
                        if control:
                            req(max(abs(row["state"][key][i][g]-ref["state"][key][i][g]) for key in ("Mu","Ms") for i in ref["params"]["core"] for g in range(2))<=1e-12,"historic fixed stocks")
                            if k==1: req(row["raw_fs_m3"]==first["first_raw_fs_m3"] and row["raw_p"]==first["first_raw_p"],"historic first proposal")
                        prior=row["state"]
            parent=envelope(root,ep,man,ref);req(parent["state"]==prior and parent["law"]==law and prior["epoch"]==last,"archived CP suffix")
        return data
    spec=[(a/"phase210",ma,210),(a/"phase240",ma,240)] if seed==2606120901 else [(b/"phase240",mb,240)]
    spec.extend([(b/"phase450",mb,450),(b/"phase480",mb,480)])
    active=scan(ref,ini,spec);req(set(active)==set(range(1,481)),"active population")
    control={}
    if seed==2606120902:
        cr=checked(root,b/"control-init/reference.json",mb);require_same_initial(ref,cr)
        ci=envelope(root,b/"control-init/checkpoint.json",mb,cr)
        req(ci["law"]["model_sha256"]==sha(root/"experiments/wl_w22_nos.py") and ci["law"]["protocol_sha256"]==sha(root/"research/P2/WL_W2_2_PROTOCOLO.md"),"B historical law")
        track(b/"control-init/reference.json");track(b/"control-init/checkpoint.json")
        control=scan(cr,ci,[(b/"control",mb,240)],True)
        req(set(control)==set(range(1,241)),"historical control population")
    proof.update(first);proof["active_rows"]=len(active);proof["control_rows"]=len(control)
    return active,control,ref,proof
def compare(active,control):
    req(set(active)==set(control)==set(range(1,481)),"complete population")
    result=[]
    for start in (181,421):
        rows=[]
        for k in range(start,start+60):
            a,c=active[k],control[k]
            rows.append({"epoch":k,"capacity_delta":a["capacity"]-c["capacity"],"subspill_delta":a["subspill"]-c["subspill"],"live_out":a["out"],"control_out":c["out"]})
        ca=[r["capacity_delta"] for r in rows];su=[r["subspill_delta"] for r in rows]
        lo=math.fsum(r["live_out"] for r in rows);co=math.fsum(r["control_out"] for r in rows)
        gates={"capacity":min(ca)>=.1,"subspill":min(su)>=.01,"out":co-lo>=max(.01,.01*co)}
        result.append({"start":start,"end":start+59,"min_capacity":min(ca),"median_capacity":statistics.median(ca),"min_subspill":min(su),"median_subspill":statistics.median(su),"capacity_count":sum(x>=.1 for x in ca),"subspill_count":sum(x>=.01 for x in su),"live_out":lo,"control_out":co,"out_reduction":co-lo,"gates":gates,"pass":all(gates.values()),"rows":rows})
    return result
def fixtures():
    p={"core":[1,2],"z0":[1.,0.,0.],"A_m2":1.,"phi":0.,"tail":[0,1],"head":[1,2],"active_surface":[True,True]}
    s={"Mu":[[0.],[1.],[1.]],"Ms":[[0.],[0.],[0.]],"H":[0.,.5,.5]}
    req(geom(s,p)==(0.,0.),"flat fixture")
    s["Mu"][2]=[0.];req(geom(s,p)==(1.,.5),"depression fixture")
    a={k:{"capacity":1.,"subspill":1.,"out":0.} for k in range(1,481)}
    c={k:{"capacity":0.,"subspill":0.,"out":.01} for k in range(1,481)}
    req(all(v["pass"] for v in compare(a,c)),"positive window")
    a[181]["subspill"]=0.;req(not compare(a,c)[0]["pass"] and compare(a,c)[1]["pass"],"single step below gate")
    s0={"epoch":0,"ledger":{"out":0.},"Mu":s["Mu"],"Ms":s["Ms"],"H":s["H"]}
    s1={**s0,"epoch":1,"ledger":{"out":.1}}
    row={"step":1,"before":digest(s0),"owner":digest(s1),"state":s1,"metrics":{"out_m3":.1}}
    req(checkpoint(row,s0,p)["out"]==.1,"ledger fixture")
    row["metrics"]["out_m3"]=.2
    try: checkpoint(row,s0,p)
    except ValueError: pass
    else: raise ValueError("bad ledger accepted")
