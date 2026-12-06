"""P3RK audit: independent ledger arithmetic and preregistered common-time metrics."""
import pathlib,json,math,hashlib,sys
from fractions import Fraction
p=pathlib.Path(sys.argv[1]);prod=p/"producer";cons=p/"consumer";S=.000114
MODES={"pulse01":.1,"pulse005":.05,"pulse0025":.025,"closed0025":.025,"dry1":1.}
core={6,7,8,11,12,13,16,17,18};links=[]
for y in range(5):
    links.extend((5*y+x,5*y+x+1) for x in range(4))
    if y<4:links.extend((5*y+x,5*(y+1)+x) for x in range(5))
def read(x):return json.loads(x.read_text())
def rows(x):
    for f in sorted(x.glob("rows-*.jsonl")):
        for line in f.read_text().splitlines():yield json.loads(line)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not x:raise ValueError(m)
def audit(mode):
    dt=MODES[mode];old={"schema":"P3RJ-v1","mode":mode,"step":0,"H":[0.]*25,"q":[0.]*40,"hl":[1e-8]*40,"source":0.,"out":0.}
    nsteps=round(120/dt);stride=round(1/dt);maxerr=0.;maxglobal=0.;count=0;skips=0;limited=0;corrections=0;rejected=0.;mincfl=None;first=None;common={}
    for k,row in enumerate(rows(prod/mode),1):
        n=row["state"];req(row["step"]==n["step"]==k and row["before"]==digest(old) and row["owner"]==digest(n),"chain")
        req(n["schema"]==old["schema"] and n["mode"]==mode,"schema")
        src=S if k==1 and mode!="dry1" else 0.
        req(row["source_step"]==src and n["source"]==old["source"]+src,"source")
        before=old["H"].copy();before[7]+=src;out=0.;net=[0.]*25;gross=[Fraction(0) for _ in range(25)]
        req(len(n["H"])==25 and len(n["q"])==len(n["hl"])==len(row["raw_q"])==40,"shape")
        for (i,j),q,raw,hl in zip(links,n["q"],row["raw_q"],n["hl"]):
            active=(i in core and j in core) or mode!="closed0025" and {i,j}=={2,7}
            req(all(math.isfinite(v) for v in (q,raw,hl)) and hl>=1e-8 and (active or q==0 and raw==0 and hl==1e-8),"cache/inactive")
            f=q*2.*dt;don=i if f>=0 else j
            req(not f or don in core,"inflow")
            req(abs(q)<=abs(raw)+1e-30 and (not q or q*raw>0),"direction")
            gross[don]+=Fraction(abs(f));net[i]-=f;net[j]+=f
            out+=f*((i in core)-(j in core)) if active else 0.
        req(all(x<=Fraction(v) for x,v in zip(gross,before)),"exact gross")
        err=max(abs(n["H"][i]-before[i]-net[i]) for i in core);maxerr=max(err,maxerr)
        req(err<=1e-10 and all(math.isfinite(h) and h>=0 and (i in core or h==0) for i,h in enumerate(n["H"])),"local/bounds")
        glob=abs(math.fsum(n["H"])+n["out"]-n["source"]);maxglobal=max(maxglobal,glob)
        req(out>=0 and abs(out-row["out_step"])<=1e-15 and abs(n["out"]-old["out"]-out)<=1e-15 and glob<=1e-10,"ledger")
        req(row["roundtrip_removed"]<=1e-12,"roundtrip")
        if row["dry_skip"]:
            req(not any(before) and not any(n["q"]) and row["cfl"] is None,"dry");skips+=1
        else:
            req(math.isfinite(row["cfl"]) and row["cfl"]>=dt,"CFL")
            mincfl=row["cfl"] if mincfl is None else min(mincfl,row["cfl"])
        if first is None and out>0:first={"step":k,"t_s":k*dt,"out_m3":out}
        if k%stride==0:common[k//stride]={"O":n["out"],"H":n["H"],"q_out_m2_s":-n["q"][6]}
        limited+=int(bool(row["limited_nodes"]));corrections+=row["corrections"];rejected+=row["rejected_inflow"];count+=1;old=n
    req(count==nsteps and len(common)==120,"length")
    res=read(prod/mode/"result.json");req(res["state"]==old and res["owner"]==digest(old),"final owner")
    return {"steps":count,"dry_skips":skips,"limited_steps":limited,"corrections":corrections,"rejected_inflow_m3":rejected,"max_local_m3":maxerr,"max_global_m3":maxglobal,"min_cfl_s":mincfl,"first_export":first,"out_m3":old["out"],"H_m3":math.fsum(old["H"]),"q_out_final_m2_s":common[120]["q_out_m2_s"]},common
def distances(a,b):
    req(set(a)==set(b)==set(range(1,121)),"common times")
    return {"dO":max(abs(a[t]["O"]-b[t]["O"])/S for t in a),"dH":max(math.fsum(abs(x-y) for x,y in zip(a[t]["H"],b[t]["H"]))/S for t in a),"dF":abs(a[120]["O"]-b[120]["O"])/S}
r={"status":"instrument_or_audit_failure","cases":{}}
try:
    common={}
    for mode in MODES:r["cases"][mode],common[mode]=audit(mode)
    cp=read(prod/"checkpoint.json");fine=list(rows(prod/"pulse0025"));obs=list(rows(prod/"observed"));suf=list(rows(cons/"suffix"))
    cs=read(cons/"summary.json");ps=read(prod/"summary.json");cases=r["cases"]
    r["integrity"]={"producer":ps["status"]=="producer_complete","open":min(cases[k]["out_m3"] for k in ("pulse01","pulse005","pulse0025"))>1e-9,"closed":cases["closed0025"]["out_m3"]==0 and abs(cases["closed0025"]["H_m3"]-S)<=1e-10,"dry":cases["dry1"]["out_m3"]==cases["dry1"]["H_m3"]==0 and cases["dry1"]["dry_skips"]==120,"checkpoint":cp["state"]==fine[2399]["state"] and cp["sha256"]==fine[2399]["owner"],"observation":len(obs)==40 and obs==fine[2400:2440],"restart":len(suf)==2400 and suf==fine[2400:] and read(cons/"suffix/result.json")["owner"]==fine[-1]["owner"],"corruption":cs["rejected"]==["hash","epoch","schema","stock"],"budget":sum(v["steps"] for v in cases.values())+len(obs)+len(suf)==15760}
    a=distances(common["pulse01"],common["pulse005"]);b=distances(common["pulse005"],common["pulse0025"])
    r["metrics"]={"coarse":a,"fine":b}
    r["convergence"]={"dO":b["dO"]<=.02,"dF":b["dF"]<=.02,"dH":b["dH"]<=.04,"nonincreasing":all(b[k]<=a[k]+1e-12 for k in a)}
    ok=all(r["integrity"].values());conv=all(r["convergence"].values())
    r["status"]="passed_limited" if ok and conv else "negative_convergence" if ok else "integrity_failure"
    r["candidate_dt_s"]=.025 if ok and conv else None
    (p/"common_times.json").write_text(json.dumps(common,sort_keys=True,separators=(",",":"))+"\n")
except Exception as e:r["error"]=repr(e)
(p/"audit.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print(json.dumps(r));sys.exit(r["status"] not in ("passed_limited","negative_convergence"))
