"""P3RT independent ledger, causal comparison and transport/stability gates."""
import json,math,hashlib,pathlib,sys
from fractions import Fraction
p=pathlib.Path(sys.argv[1]);prod=p/"producer";cons=p/"consumer"
MODES={"low01":(.1,.04),"low005":(.05,.04),"high01":(.1,.04),"high005":(.05,.04),"sub01":(.1,.02),"closed01":(.1,.04),"dry01":(.1,0.),"baseline01":(.1,.04),"baseline005":(.05,.04)}
core={y*9+x for y in range(1,4) for x in range(1,8)}
links=[]
for y in range(5):
    links.extend((9*y+x,9*y+x+1) for x in range(8))
    if y<4:links.extend((9*y+x,9*(y+1)+x) for x in range(9))
def read(x):return json.loads(x.read_text())
def rows(x):
    for f in sorted(x.glob("rows-*.jsonl")):
        for line in f.read_text().splitlines():yield json.loads(line)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not x:raise ValueError(m)
def audit(mode):
    dt,S=MODES[mode];H=[0.]*45;H[20]=S
    old={"schema":"P3RT-v1","mode":mode,"step":0,"H":H,"q":[0.]*76,"hl":[1e-8]*76,"source":0.,"out":0.}
    nsteps=round(120/dt);stride=round(1/dt);maxerr=maxglobal=0.;count=skips=limited=corrections=0;rejected=0.;mincfl=None;first=None;common={};sill=west=east=0.;stationary=True
    theta=.8 if mode.startswith("baseline") else 1.
    forward=reverse=rawgross=intervention=0.;tv=[0.,0.];peak=[0.,0.];last=[0.,0.];max_fr=0.
    for k,row in enumerate(rows(prod/mode),1):
        n=row["state"];req(row["step"]==n["step"]==k and row["before"]==digest(old) and row["owner"]==digest(n),"chain")
        req(n["schema"]==old["schema"] and n["mode"]==mode and n["source"]==row["source_step"]==0. and row["geometry_intact"] and row["theta"]==theta,"schema/source/geometry/theta")
        before=old["H"];out=0.;net=[0.]*45;gross=[Fraction(0) for _ in range(45)];sp=we=ea=0.
        req(len(n["H"])==45 and len(n["q"])==len(n["hl"])==len(row["raw_q"])==76,"shape")
        for (i,j),q,raw,hl in zip(links,n["q"],row["raw_q"],n["hl"]):
            active=(i in core and j in core) or mode!="closed01" and (i,j) in ((18,19),(25,26))
            req(all(math.isfinite(v) for v in (q,raw,hl)) and hl>=1e-8 and (active or q==raw==0 and hl==1e-8),"cache/inactive")
            f=q*2.*dt;don=i if f>=0 else j
            rawgross+=abs(raw*2.*dt);intervention+=abs((raw-q)*2.*dt)
            if hl>1e-6:max_fr=max(max_fr,abs(q)/(hl*math.sqrt(9.81*hl)))
            req(not f or don in core,"inflow");req(abs(q)<=abs(raw)+1e-30 and (not q or q*raw>0),"direction")
            gross[don]+=Fraction(abs(f));net[i]-=f;net[j]+=f
            out+=f*((i in core)-(j in core)) if active else 0.
            if (i,j)==(19,20):sp=-f
            if (i,j)==(18,19):we=-f
            if (i,j)==(25,26):ea=f
        req(all(x<=Fraction(v) for x,v in zip(gross,before)),"exact gross")
        err=max(abs(n["H"][i]-before[i]-net[i]) for i in core);maxerr=max(err,maxerr)
        req(err<=1e-10 and all(math.isfinite(h) and h>=0 and (i in core or h==0) for i,h in enumerate(n["H"])),"local/bounds")
        glob=abs(math.fsum(n["H"])+n["out"]-S);maxglobal=max(maxglobal,glob)
        req(out>=0 and abs(out-row["out_step"])<=1e-15 and abs(n["out"]-old["out"]-out)<=1e-15 and glob<=1e-10,"ledger")
        req(sp==row["sill_step"] and we==row["west_step"] and ea==row["east_step"] and we>=0 and ea>=0 and abs(out-we-ea)<=1e-15,"sill/boundary")
        sill+=sp;west+=we;east+=ea
        forward+=max(sp,0.);reverse+=max(-sp,0.)
        for j,v in enumerate((sp/(2*dt),we/(2*dt))):
            tv[j]+=abs(v-last[j]);peak[j]=max(peak[j],abs(v));last[j]=v
        req(row["roundtrip_removed"]<=1e-12,"roundtrip")
        if row["dry_skip"]:
            req(not any(before) and not any(n["q"]) and row["cfl"] is None,"dry");skips+=1
        else:
            req(math.isfinite(row["cfl"]) and row["cfl"]>=dt,"CFL");mincfl=row["cfl"] if mincfl is None else min(mincfl,row["cfl"])
        if first is None and out>0:first={"step":k,"t_s":k*dt,"out_m3":out}
        stationary &= n["H"]==H and not any(n["q"]) and n["out"]==0.
        if k%stride==0:common[k//stride]={"O":n["out"],"H":n["H"],"sill":sill,"west":west,"east":east}
        limited+=int(bool(row["limited_nodes"]));corrections+=row["corrections"];rejected+=row["rejected_inflow"];count+=1;old=n
    req(count==nsteps and len(common)==120,"length")
    res=read(prod/mode/"result.json");req(res["state"]==old and res["owner"]==digest(old),"final owner")
    return {"steps":count,"dry_skips":skips,"limited_steps":limited,"corrections":corrections,"rejected_inflow_m3":rejected,"max_local_m3":maxerr,"max_global_m3":maxglobal,"min_cfl_s":mincfl,"first_export":first,"out_m3":old["out"],"H_m3":math.fsum(old["H"]),"H20_m3":old["H"][20],"sill_net_m3":sill,"west_m3":west,"east_m3":east,"stationary":stationary,"theta":theta,"forward_sill_m3":forward,"reverse_sill_m3":reverse,"tv_sill_west_m2_s":tv,"peak_sill_west_m2_s":peak,"max_froude":max_fr,"raw_gross_m3":rawgross,"intervention_m3":intervention},common
def distances(a,b):
    req(set(a)==set(b)==set(range(1,121)),"common times")
    return {"dO":max(abs(a[t]["O"]-b[t]["O"])/.04 for t in a),"dH":max(math.fsum(abs(x-y) for x,y in zip(a[t]["H"],b[t]["H"]))/.04 for t in a),"dSill":max(abs(a[t]["sill"]-b[t]["sill"])/.04 for t in a)}
r={"status":"instrument_or_audit_failure","cases":{}}
try:
    common={}
    for mode in MODES:r["cases"][mode],common[mode]=audit(mode)
    cp=read(prod/"checkpoint.json");fine=list(rows(prod/"low005"));obs=list(rows(prod/"observed"));suf=list(rows(cons/"suffix"));cs=read(cons/"summary.json");ps=read(prod/"summary.json");c=r["cases"]
    r["integrity"]={"producer":ps["status"]=="producer_complete","closed":c["closed01"]["out_m3"]==0 and abs(c["closed01"]["H_m3"]-.04)<=1e-10,"dry":c["dry01"]["stationary"] and c["dry01"]["dry_skips"]==1200,"checkpoint":cp["state"]==fine[1199]["state"] and cp["sha256"]==fine[1199]["owner"],"observation":len(obs)==20 and obs==fine[1200:1220],"restart":len(suf)==1200 and suf==fine[1200:] and read(cons/"suffix/result.json")["owner"]==fine[-1]["owner"],"corruption":cs["rejected"]==["hash","epoch","schema","stock"],"budget":sum(v["steps"] for v in c.values())+len(obs)+len(suf)==15620,"no_rejections":not any(p.rglob("rejected.json"))}
    r["functional"]={**{k:c[k]["sill_net_m3"]>1e-3 and c[k]["west_m3"]>1e-6 and c[k]["east_m3"]==0 for k in ("low01","low005")},**{k:c[k]["stationary"] for k in ("high01","high005","sub01")},"contrast01":c["high01"]["H20_m3"]-c["low01"]["H20_m3"]>=1e-3,"contrast005":c["high005"]["H20_m3"]-c["low005"]["H20_m3"]>=1e-3}
    r["metrics"]=distances(common["low01"],common["low005"])
    r["temporal"]={k:v<=({"dO":.02,"dH":.04,"dSill":.02}[k]) for k,v in r["metrics"].items()}
    r["baseline_metrics"]=distances(common["baseline01"],common["baseline005"])
    bm=r["baseline_metrics"];tm=r["metrics"]
    def relative(a,b):
        return {"O":max(abs(a[t]["O"]-b[t]["O"]) for t in a)/max(a[120]["O"],b[120]["O"],1e-6),"Sill":max(abs(a[t]["sill"]-b[t]["sill"]) for t in a)/max(abs(a[120]["sill"]),abs(b[120]["sill"]),1e-3)}
    r["relative"]=relative(common["low01"],common["low005"])
    r["baseline_relative"]=relative(common["baseline01"],common["baseline005"])
    r["causal"]={"baseline_functional":all(c[k]["sill_net_m3"]>1e-3 and c[k]["west_m3"]>1e-6 and c[k]["east_m3"]==0 for k in ("baseline01","baseline005")),"baseline_negative":bm["dSill"]>.02 and bm["dO"]<=.02 and bm["dH"]<=.04,"improvement":tm["dO"]<bm["dO"] and tm["dSill"]<bm["dSill"] and tm["dSill"]<=.02}
    r["relative_gates"]={k:v<=.10 and v<r["baseline_relative"][k] for k,v in r["relative"].items()}
    r["stability"]={}
    for k in ("low01","low005"):
        a=c[k]
        r["stability"][k+"_reverse"]=a["reverse_sill_m3"]<=.1*a["forward_sill_m3"]
        r["stability"][k+"_variation"]=all(v<=4*pk for v,pk in zip(a["tv_sill_west_m2_s"],a["peak_sill_west_m2_s"]))
        r["stability"][k+"_intervention"]=a["intervention_m3"]<=.01*a["raw_gross_m3"]
    ok=all(r["integrity"].values());good=all(r["functional"].values()) and all(r["temporal"].values()) and all(r["causal"].values()) and all(r["relative_gates"].values()) and all(r["stability"].values())
    r["status"]="passed_limited" if ok and good else "negative_or_inconclusive_causal" if ok else "integrity_failure"
    (p/"common_times.json").write_text(json.dumps(common,sort_keys=True,separators=(",",":"))+"\n")
except Exception as e:r["error"]=repr(e)
(p/"audit.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print(json.dumps(r));sys.exit(r["status"] not in ("passed_limited","negative_or_inconclusive_causal"))
