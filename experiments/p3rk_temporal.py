"""P3RK: unchanged P3RJ operator; compare only time discretization."""
import copy,hashlib,inspect,json,math,pathlib,resource,sys,time,traceback
import p3rj_drainage as j
from importlib.metadata import version
MODES={"pulse01":(.1,True,True,0.),"pulse005":(.05,True,True,0.),"pulse0025":(.025,True,True,0.),"closed0025":(.025,False,True,0.),"dry1":(1.,True,False,0.)}
j.MODES.update(MODES)
FINE="pulse0025"; MID=2400; END=4800; SOURCE=j.SOURCE
def req(ok,m):j.req(ok,m)
def write(p,x):j.write(p,x)
def read(p):return j.read(p)
def evolve(mode,s,end,p,observed=False,cp=None):
    model=j.Model(mode);p.mkdir(parents=True,exist_ok=True)
    t=time.monotonic();start=s["step"];fp=None
    stats={"advances":0,"dry_skips":0,"limited_steps":0,"corrections":0,"rejected_inflow_m3":0.,"min_cfl_s":None,"max_local_m3":0.,"first_export_m3":None}
    try:
        while s["step"]<end:
            if stats["advances"]%200==0:
                if fp:fp.close()
                fp=(p/("rows-%06d.jsonl"%(s["step"]+1))).open("w")
            s,row=model.advance(s,observed);fp.write(json.dumps(row,separators=(",",":"),allow_nan=False)+"\n");fp.flush()
            stats["advances"]+=1;stats["dry_skips"]+=int(row["dry_skip"]);stats["limited_steps"]+=int(bool(row["limited_nodes"]));stats["corrections"]+=row["corrections"];stats["rejected_inflow_m3"]+=row["rejected_inflow"]
            stats["max_local_m3"]=max(stats["max_local_m3"],row["local"])
            if row["cfl"] is not None:stats["min_cfl_s"]=row["cfl"] if stats["min_cfl_s"] is None else min(stats["min_cfl_s"],row["cfl"])
            if stats["first_export_m3"] is None and row["out_step"]>0:stats["first_export_m3"]=row["out_step"]
            if cp and s["step"]==MID:write(cp,{"state":s,"sha256":j.digest(s)})
    finally:
        if fp:fp.close()
        stats.update(start=start,end=s["step"],H=math.fsum(s["H"]),out=s["out"],source=s["source"],wall_s=time.monotonic()-t)
        write(p/"result.json",{"state":s,"owner":j.digest(s),"stats":stats})
    return stats
def load(p):
    x=read(p);s=x["state"]
    req(set(x)=={"state","sha256"} and x["sha256"]==j.digest(s),"hash")
    req(s["step"]==MID,"epoch");m=j.Model(FINE);j.validate(s,FINE,m.c,m.a);return s
def produce(p):
    p.mkdir(parents=True,exist_ok=True);t=time.monotonic();report={"status":"running","cases":{}}
    try:
        req(version("landlab")=="2.11.0","version")
        raw=pathlib.Path(inspect.getsourcefile(j.OverlandFlow)).read_bytes()
        sha=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        req(sha=="bba5c4cabd60e099156437ebf4ecd63c138657cb","provider source")
        raw=pathlib.Path(j.__file__).read_bytes();sha_j=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        req(sha_j=="303f62efd07f441f0c62b7090acf6e4a28840852","operator source")
        report.update(provider_blob=sha,operator_blob=sha_j)
        for mode,params in MODES.items():
            report["cases"][mode]=evolve(mode,j.initial(mode),round(120/params[0]),p/mode,cp=p/"checkpoint.json" if mode==FINE else None)
        report["cases"]["observed"]=evolve(FINE,load(p/"checkpoint.json"),MID+40,p/"observed",True)
        report["status"]="producer_complete"
    except Exception as e:
        traceback.print_exc();report.update(status="instrument_failure",error=repr(e))
    report.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(p/"summary.json",report);print(json.dumps(report),flush=True)
    return int(report["status"]!="producer_complete")
def consume(cp,p):
    p.mkdir(parents=True,exist_ok=True);s=load(cp);orig=read(cp);rejected=[]
    for key in ("hash","epoch","schema","stock"):
        x=copy.deepcopy(orig)
        if key=="hash":x["sha256"]="0"*64
        elif key=="epoch":x["state"]["step"]=MID-1
        elif key=="schema":x["state"]["schema"]="bad"
        else:x["state"]["H"][7]=-1.
        if key!="hash":x["sha256"]=j.digest(x["state"])
        path=p/("bad-"+key+".json");write(path,x)
        try:load(path)
        except ValueError:rejected.append(key)
        else:raise ValueError("corruption accepted "+key)
    stats=evolve(FINE,s,END,p/"suffix")
    write(p/"summary.json",{"rejected":rejected,"stats":stats});return 0
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
