"""Read archived W9.1 trajectories using the unchanged W6.1 spatial instrument."""
import gzip, hashlib, json, math, pathlib, sys, time, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"_w61_history/experiments"))
import wl_w61_screen as screen
import wl_w51_temporal as old
req,read,sha,digest=old.req,old.read,old.sha,old.digest
SRC=ROOT/"evidence/W9/W9_1"
SPECS={"control":(("control-1",1200),("control-2",2400)),"event":(("event-1",1200),("event-2",2370),("event-3",2400))}
LAWS={"control":"ac784107733fde07e4582fdf20ac5724e38d5f4fe9b1147778088b94314fefa0","event":"ba4f9a4c9e43ec5280ff22f81768c3e4795c2de4ffb1845652393dc91c0798e2"}
PINS={"_w61_history/experiments/wl_w61_screen.py":"7ec9607c301ba3a677500f075c8c9233d40b5272","_w61_history/experiments/wl_w51_temporal.py":"c45d5041b2ab63cc817524fe5834342ad034c13c","research/P2/WL_W9_2_PROTOCOLO.md":"94573beb8ae38b75ff375c21e002279491fa7307","evidence/W9/W9_1/manifest.sha256":"b102f299415163657f6a3eb4a52a5a95cb1e8f24","evidence/W9/W9_1/result.json":"fd683bd9afdcb125304d13997cea96f3952e6f43","evidence/W9/W9_1/audits.json":"e8f79ba86b331bb5109ee482f8f5273fd21f9b75"}
def classify(c,e):
    return { (False,False):"neither", (False,True):"event_only", (True,False):"control_only", (True,True):"both"}[(bool(c),bool(e))]
def fixtures():
    report=screen.fixtures()
    w=screen.Window(2341)
    v={"id":1,"birth":100,"eligible":True,"gate":True,"capacity":.2,"occupancy":.1,"raw_capacity":.2,"raw_occupancy":.1,"overlap":2,"jaccard":1.}
    for k in range(2341,2400):w.add({"epoch":k,"components":[v]},0.)
    req(not w.report()["qualifying"],"59 frames")
    w.add({"epoch":2400,"components":[v]},0.)
    req(len(w.report()["qualifying"])==1,"60 frames")
    req([classify(c,e) for c,e in ((0,0),(0,1),(1,0),(1,1))]==["neither","event_only","control_only","both"],"classification")
    return {"historical":report,"final_window":True,"classification":True}
def case(sc,ref,man,geometry,output):
    ini=SRC/(sc+"-init")
    cp=old.envelope(ROOT,ini/"checkpoint.json",man,ref)
    law=cp["law"]
    req(cp["state"]==ref["state"] and cp["epoch"]==0 and cp["law_sha256"]==LAWS[sc],"initial law")
    req(law["scenario"]==sc and law["horizon"]==2400 and law["dt_s"]==.1,"scenario law")
    for name,h in law["pins"].items():req(screen.blob(ROOT/name)==h,"law pin "+name)
    for k,p in (("model_sha256","experiments/wl_w12_stratified.py"),("adapter_sha256","experiments/wl_w91_event.py"),("protocol_sha256","research/P2/WL_W9_1_PROTOCOLO.md")):
        req(law[k]==sha(ROOT/p),"source law "+k)
    p=ref["params"];top=screen.topology(p);tr=screen.Tracker(top[1]);win=screen.Window(2341)
    prev=cp["state"];n=0;zc=0;zb=0;births=[]
    def emit(fo,s,out,owner):
        f=screen.frame(s,p,top,tr);f["out"]=out;f["owner"]=owner
        if str(s["epoch"]) in geometry:
            g=geometry[str(s["epoch"])]
            req(abs(f["capacity"]-g["capacity_m3"])<=1e-9 and abs(f["subspill"]-g["below_spill_m3"])<=1e-9,"archived geometry")
        for v in f["components"]:
            if v["strict_birth"]:births.append({"epoch":f["epoch"],"id":v["id"],"cells":v["cells"]})
        fo.write(json.dumps(f,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
        win.add(f,out)
        return f
    with gzip.open(output/(sc+".jsonl.gz"),"wt",encoding="utf8",compresslevel=3) as fo:
        f=emit(fo,prev,0.,cp["owner"]);initial=f["capacity"]
        for segment,end in SPECS[sc]:
            folder=SRC/segment
            req(old.envelope(ROOT,folder/"parent.json",man,ref)==cp,"phase parent")
            idx=old.checked(ROOT,folder/"row-index.json",man)
            req(set(idx)=={z.name for z in folder.glob("rows-*.zip")},"zip population")
            for name,v in sorted(idx.items()):
                zp=folder/name
                old.checked(ROOT,zp,man)
                req(sha(zp)==v["sha256"] and zp.stat().st_size==v["bytes"] and len(v["members"])<=120,"zip index")
                zc+=1;zb+=v["bytes"]
                with zipfile.ZipFile(zp) as z:
                    req(len(z.namelist())==len(v["members"]) and set(z.namelist())==set(v["members"]),"member population")
                    for member,hsh in sorted(v["members"].items()):
                        raw=z.read(member);req(hashlib.sha256(raw).hexdigest()==hsh,"member digest")
                        row=json.loads(raw);s=row["state"];k=prev["epoch"]+1
                        req(member==f"row{k:04d}.json" and row["step"]==s["epoch"]==k and row["before"]==digest(prev) and row["owner"]==digest(s),"row chain")
                        out=row["metrics"]["out_m3"];rain=.0018 if sc=="event" and k<=1200 else 0.
                        req(math.isfinite(out) and out>=0 and abs(s["ledger"]["out"]-prev["ledger"]["out"]-out)<=1e-10,"export ledger")
                        req(abs(row["metrics"]["rain_m3"]-rain)<=1e-10 and abs(s["ledger"]["rain"]-prev["ledger"]["rain"]-rain)<=1e-10,"rain ledger")
                        f=emit(fo,s,out,row["owner"]);prev=s;n+=1
                fo.flush()
                req(sum(p.stat().st_size for p in output.rglob("*") if p.is_file())<=29_000_000,"output reserve")
            cp=old.envelope(ROOT,folder/"checkpoint.json",man,ref)
            req(cp["state"]==prev and cp["law"]==law and cp["epoch"]==end,"phase final")
    req(n==2400 and win.count==60 and prev["epoch"]==2400,"complete population")
    return {"status":"complete","scenario":sc,"rows":n,"zip_count":zc,"zip_bytes":zb,"initial_capacity":initial,"final_capacity":f["capacity"],"initial_cells":len(tr.initial),"history_cells":len(tr.history),"strict_births":tr.births,"births":births,"events":tr.events,"window":win.report(),"terminal_components":f["components"],"terminal_owner":cp["owner"]}
def main(output):
    t=time.monotonic()
    for name,h in PINS.items():req(screen.blob(ROOT/name)==h,"pin "+name)
    screen.save(output/"fixtures.json",fixtures())
    man=old.manifest(ROOT,SRC)
    result=old.checked(ROOT,SRC/"result.json",man)
    req(result["status"]=="supported_limited" and result["unique_rows"]==4800,"source result")
    audits=old.checked(ROOT,SRC/"audits.json",man)
    geo=old.checked(ROOT,SRC/"geometry.json",man)
    refs={sc:old.checked(ROOT,SRC/(sc+"-init")/"reference.json",man) for sc in SPECS}
    for ref in refs.values():req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference digest")
    c,e=refs["control"],refs["event"]
    req(c["state"]==e["state"] and c["owner"]==e["owner"] and {k:v for k,v in c["params"].items() if k!="rain_schedule"}=={k:v for k,v in e["params"].items() if k!="rain_schedule"},"matched initial")
    cases={}
    for sc in SPECS:
        cases[sc]=case(sc,refs[sc],man,geo[sc],output)
        req(cases[sc]["terminal_owner"]==audits[sc]["owner"],"audited terminal")
        screen.save(output/"partial.json",cases)
    req(sum(c["rows"] for c in cases.values())==4800 and sum(c["zip_count"] for c in cases.values())==41 and sum(c["zip_bytes"] for c in cases.values())==490464454,"total population")
    screen.save(output/"result.json",{"status":"complete","classification":classify(cases["control"]["window"]["qualifying"],cases["event"]["window"]["qualifying"]),"cases":cases,"physical_advances":0,"physical_solves":0,"wall_s":time.monotonic()-t})
if __name__=="__main__":main(pathlib.Path(sys.argv[1]).resolve())
