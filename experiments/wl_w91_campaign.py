"""W9.1 paired campaign coordinator: preflight, exact replay, independent audits."""
import json, math, pathlib, subprocess, sys, tempfile, zipfile
import wl_w91_event as event
import wl_w91_archive as archive
ROOT=pathlib.Path(__file__).resolve().parents[1]
HIST=ROOT/"evidence/W1/W1_4/2606120901"
req=archive.req
def read(p):return json.loads(p.read_text())
def save(p,x):archive.atomic_json(p,x)
def call(root,label,scenario,command,cp=None,out=None,steps=None,observe=False,reject=None):
    cmd=[sys.executable,str(ROOT/"experiments/wl_w91_event.py"),command,"--scenario",scenario]
    before=archive.sha(cp) if cp else None
    if cp:cmd+=["--checkpoint",str(cp)]
    if out:cmd+=["--output",str(out)]
    if steps is not None:cmd+=["--steps",str(steps),"--campaign-root",str(root)]
    if observe:cmd+=["--observe"]
    log=root/(label+".log")
    with log.open("w") as f:r=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if cp:req(archive.sha(cp)==before,"input mutation "+label)
    if reject is None:req(r.returncode==0,"failed "+label)
    else:req(r.returncode!=0 and reject in log.read_text(),"rejection "+label)
def preflight(root):
    fixtures=event.fixture();refs={};cps={}
    for sc in ("event","control"):
        for label in (sc+"-init",sc+"-again"):
            call(root,label,sc,"init",out=root/label)
        a,b=root/(sc+"-init"),root/(sc+"-again")
        req(archive.sha(a/"checkpoint.json")==archive.sha(b/"checkpoint.json") and read(a/"reference.json")==read(b/"reference.json"),"repeated init")
        refs[sc]=read(a/"reference.json");cps[sc]=a/"checkpoint.json"
        call(root,sc+"-inspect0",sc,"inspect",cp=cps[sc])
        call(root,sc+"-old-law",sc,"inspect",cp=HIST/"candidate-init/checkpoint.json",reject="checkpoint law")
        corrupt=read(cps[sc]);corrupt["state"]["H"][refs[sc]["params"]["core"][0]]+=.001
        bad=root/(sc+"-corrupt.json");save(bad,corrupt)
        call(root,sc+"-corrupt",sc,"inspect",cp=bad,reject="checkpoint integrity")
    e,c=refs["event"],refs["control"]
    req(e["state"]==c["state"] and e["owner"]==c["owner"] and e["params_sha256"]!=c["params_sha256"],"common initial owner")
    req({k:v for k,v in e["params"].items() if k!="rain_schedule"}=={k:v for k,v in c["params"].items() if k!="rain_schedule"},"common physical parameters")
    for sc,other in (("event","control"),("control","event")):
        call(root,sc+"-cross",sc,"inspect",cp=cps[other],reject="checkpoint law")
    # Historical first step has exactly the event forcing. No new solve.
    with tempfile.TemporaryDirectory(prefix="wl-w91-audit-fixture-") as tmp:
        td=pathlib.Path(tmp);z=HIST/"candidate/rows-000.zip";idx=read(HIST/"candidate/row-index.json")["rows-000.zip"]
        req(archive.sha(z)==idx["sha256"],"historical ZIP pin")
        with zipfile.ZipFile(z) as f:
            req(f.testzip() is None,"historical CRC");b=f.read("row0001.json")
        req(archive.sha_bytes(b)==idx["members"]["row0001.json"]=="6bbd07adda9f70bd012dc12ce48f5bb94e9f9fe2cd52e1563f4990ea3d47630b","historical row pin")
        rp=td/"row0001.json";rp.write_bytes(b)
        for sc,reason in (("event","complete active horizon"),("control","forcing")):
            audit,_,_=event.auditor(sc)
            try:audit(refs[sc],(td,))
            except ValueError as ex:req(str(ex)==reason,"auditor fixture "+str(ex))
            else:raise ValueError("fixture accepted full horizon")
        row=read(rp);row["owner"]="corrupt";save(rp,row)
        audit,_,_=event.auditor("event")
        try:audit(e,(td,))
        except ValueError as ex:req(str(ex)=="chain","chain fixture")
        else:raise ValueError("corrupt row accepted")
    archive.budget(root)
    save(root/"preflight.json",{"status":"passed","calendar":fixtures,"same_owner":e["owner"],"checkpoint_rejections":6,"auditor_fixture":["event row passes per-row checks then horizon rejects","control forcing rejected","corrupt chain rejected"],"physical_attempts":0})
SEGMENTS={"control-1":("control",1200,"control-init"),"control-2":("control",1200,"control-1"),"event-1":("event",1200,"event-init"),"event-2":("event",1170,"event-1"),"event-3":("event",30,"event-2"),"replay":("event",30,"event-2")}
def attempts(root):
    return sum(read(root/name/"attempts.json")["attempts"] for name in SEGMENTS if (root/name/"attempts.json").exists())
def totals(s):
    return {"H_m3":math.fsum(s["H"]),"U_m3":math.fsum(s["U"]),"S_m3":math.fsum(s["S"]),"vapor_m3":s["air"]["vapor_kg"]/1000,"energy_J":math.fsum(s["E"]+[s["air"]["enthalpy_J"]]),**s["ledger"],**s["internal"]}
def water(t):return math.fsum(t[k] for k in ("H_m3","U_m3","S_m3","vapor_m3","out"))
def run(root):
    req(read(root/"preflight.json")["status"]=="passed" and attempts(root)==0,"fresh preflight")
    for label,(sc,n,parent) in SEGMENTS.items():
        req(attempts(root)+n<=4830,"attempt cap");archive.budget(root)
        call(root,label,sc,"advance",cp=root/parent/"checkpoint.json",out=root/label,steps=n,observe=label=="replay")
        req(read(root/label/"attempts.json")["attempts"]==n,"attempt count")
    req(attempts(root)==4830,"complete attempts")
    audits={};geometry={};hydro={};snap={};refs={};states={}
    with tempfile.TemporaryDirectory(prefix="wl-w91-audit-") as tmp:
        td=pathlib.Path(tmp);hashes={};folders={}
        for label in SEGMENTS:
            folders[label]=td/label;folders[label].mkdir()
            hashes[label]=archive.manifest(root/label,folders[label])
            req(len(hashes[label])==SEGMENTS[label][1],"archive count")
        req(hashes["event-3"]==hashes["replay"] and archive.sha(root/"event-3/checkpoint.json")==archive.sha(root/"replay/checkpoint.json"),"exact observed replay")
        for sc,labels in (("control",("control-1","control-2")),("event",("event-1","event-2","event-3"))):
            ref=read(root/(sc+"-init")/"reference.json");refs[sc]=ref
            audit,geom,_=event.auditor(sc)
            audits[sc]=audit(ref,tuple(folders[x] for x in labels))
            states[sc]={k:read(root/l/"checkpoint.json")["state"] for k,l in ((0,sc+"-init"),(1200,labels[0]),(2400,labels[-1]))}
            req(audits[sc]["owner"]==read(root/labels[-1]/"checkpoint.json")["owner"],"terminal owner")
            geometry[sc]={k:geom(s,ref["params"]) for k,s in states[sc].items()}
            snap[sc]={k:totals(s) for k,s in states[sc].items()}
            hydro[sc]=[]
            for label in labels:
                for p in sorted(folders[label].glob("row*.json")):
                    row=read(p);hydro[sc].append([row["step"],row["metrics"]["out_m3"],row["metrics"]["rain_m3"]])
            req([x[0] for x in hydro[sc]]==list(range(1,2401)),"hydrograph epochs")
            for k,l in ((1200,labels[0]),(2400,labels[-1])):call(root,sc+"-inspect"+str(k),sc,"inspect",cp=root/l/"checkpoint.json")
        call(root,"event-inspect2370","event","inspect",cp=root/"event-2/checkpoint.json")
    save(root/"audits.json",audits);save(root/"hydrograph.json",{"columns":["epoch","export_m3","rain_m3"],"data":hydro});save(root/"geometry.json",geometry);save(root/"stocks.json",snap)
    if not all(v["activity_pass"] for v in audits.values()):
        save(root/"result.json",{"status":"inconclusive_activity","attempts":4830,"replay_exact":True,"activity":{k:v["activity"] for k,v in audits.items()}});return
    d={k:water(snap["event"][k])-water(snap["control"][k]) for k in (0,1200,2400)}
    req(abs(d[0])<=2e-8 and abs(d[1200]-2.16)<=2e-8 and abs(d[2400]-2.16)<=2e-8 and abs(d[2400]-d[1200])<=4e-8,"differential balance")
    req(abs(snap["event"][1200]["rain"]-2.16)<=1e-10 and abs(snap["event"][2400]["rain"]-2.16)<=1e-10 and all(snap["control"][k]["rain"]==0. for k in (0,1200,2400)),"rain cessation")
    rec=(snap["event"][2400]["out"]-snap["event"][1200]["out"])-(snap["control"][2400]["out"]-snap["control"][1200]["out"])
    a,b=states["event"][2400],states["control"][2400];core=refs["event"]["params"]["core"]
    local=[math.fsum(a[k][i]-b[k][i] for k in ("H","U","S")) for i in core];mean=math.fsum(local)/len(core)
    l1=math.fsum(abs(x-mean) for x in local);g={"export":abs(rec)>=.0216,"spatial":l1>=.0216}
    z0=geometry["event"][0]["z"];zdelta={sc:max(abs(x-y) for x,y in zip(geometry[sc][2400]["z"],z0)) for sc in ("event","control")}
    save(root/"result.json",{"status":"supported_limited" if any(g.values()) else "not_supported","gates":g,"recession_export_delta_m3":rec,"centered_spatial_L1_m3":l1,"differential_water_m3":d,"attempts":4830,"unique_rows":4800,"replay_exact":True,"max_relief_change_m":zdelta})
    req(archive.size(root)<=archive.CAP,"archive cap")
def finalize(root):
    for label in SEGMENTS:
        folder=root/label
        if folder.exists():archive.manifest(folder)
    save(root/"retention.json",{"bytes_before_retention_receipt":archive.size(root),"attempts":attempts(root),"cap":archive.CAP})
    req(archive.size(root)<=archive.CAP,"durable archive cap")
if __name__=="__main__":
    command=sys.argv[1];root=pathlib.Path(sys.argv[2]).resolve()
    req(root.is_dir(),"output root")
    {"preflight":preflight,"run":run,"finalize":finalize}[command](root)
