"""P3RJ independent arithmetic audit of retained JSONL, no native solver."""
import pathlib,json,math,hashlib,sys
from fractions import Fraction
p=pathlib.Path(sys.argv[1]);prod=p/"producer";cons=p/"consumer"
def read(x):return json.loads(x.read_text())
def rows(x):return [json.loads(line) for line in x.read_text().splitlines()]
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not x:raise ValueError(m)
core={6,7,8,11,12,13,16,17,18};links=[]
for y in range(5):
    links.extend((5*y+x,5*y+x+1) for x in range(4))
    if y<4:links.extend((5*y+x,5*(y+1)+x) for x in range(5))
def audit(mode,rr):
    dt=.1 if mode=="pulse01" else 1.;wet=.04 if mode=="wet1" else 0.
    H=[0.]*25;H[7]=wet;old={"schema":"P3RJ-v1","mode":mode,"step":0,"H":H,"q":[0.]*40,"hl":[1e-8]*40,"source":0.,"out":0.}
    maxerr=0.; mincfl=None; count=0; total_rejected=0.; total_corrections=0
    for k,row in enumerate(rr,1):
        n=row["state"];req(row["step"]==n["step"]==k and row["before"]==digest(old) and row["owner"]==digest(n),"chain")
        source=.000114 if k==1 and mode in ("pulse01","pulse1","closed1") else 0.
        req(row["source_step"]==source and n["source"]==old["source"]+source,"source")
        before=old["H"].copy();before[7]+=source;out=0.;net=[0.]*25;gross=[Fraction(0) for _ in range(25)]
        for (i,j),q,raw,hl in zip(links,n["q"],row["raw_q"],n["hl"]):
            active=(i in core and j in core) or mode!="closed1" and {i,j}=={2,7}
            req(hl>=1e-8 and (active or q==0 and raw==0 and hl==1e-8),"cache/inactive")
            f=q*2.*dt;don=i if f>=0 else j
            req(not f or don in core,"inflow")
            req(abs(q)<=abs(raw)+1e-30 and (not q or q*raw>0),"direction")
            gross[don]+=Fraction(abs(f));net[i]-=f;net[j]+=f
            out+=f*((i in core)-(j in core)) if active else 0.
        req(all(x<=Fraction(v) for x,v in zip(gross,before)),"exact gross")
        err=max(abs(n["H"][i]-before[i]-net[i]) for i in core);maxerr=max(err,maxerr)
        req(err<=1e-10 and all(h>=0 and (i in core or h==0) for i,h in enumerate(n["H"])),"local/bounds")
        req(abs(out-row["out_step"])<=1e-15 and abs(n["out"]-old["out"]-out)<=1e-15 and abs(math.fsum(n["H"])+n["out"]-n["source"]-wet)<=1e-10,"ledger")
        req(row["roundtrip_removed"]<=1e-12,"roundtrip")
        if row["dry_skip"]:req(not any(before) and not any(n["q"]) and row["cfl"] is None,"dry")
        else:
            req(row["cfl"]>=dt,"CFL")
            mincfl=row["cfl"] if mincfl is None else min(mincfl,row["cfl"])
        total_rejected+=row["rejected_inflow"];total_corrections+=row["corrections"];count+=1;old=n
    req(count==round(120/dt),"length")
    return {"steps":count,"max_local_m3":maxerr,"min_cfl_s":mincfl,"rejected_inflow_m3":total_rejected,"corrections":total_corrections,"out":old["out"],"H":math.fsum(old["H"])}
a={};r={"status":"failed","cases":a}
try:
    for mode in ("pulse01","pulse1","closed1","dry1","wet1"):a[mode]=audit(mode,rows(prod/mode/"rows.jsonl"))
    ar=rows(prod/"pulse1/rows.jsonl");obs=rows(prod/"observed/rows.jsonl");suf=rows(cons/"suffix/rows.jsonl")
    r["checks"]={"obs":ar==obs,"restart":ar[60:]==suf,"corruptions":read(cons/"summary.json")["rejected"]==["hash","epoch","schema","stock"],"producer":read(prod/"summary.json")["status"]=="passed_limited","export":min(a["pulse01"]["out"],a["pulse1"]["out"])>1e-9 and a["wet1"]["out"]>1e-6,"controls":a["closed1"]["out"]==a["dry1"]["out"]==a["dry1"]["H"]==0. and abs(a["closed1"]["H"]-.000114)<=1e-10}
    r["status"]="passed" if all(r["checks"].values()) else "failed"
except Exception as e:r["error"]=repr(e)
(p/"audit.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print(json.dumps(r));sys.exit(r["status"]!="passed")
