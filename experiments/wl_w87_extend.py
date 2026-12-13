"""Extend archived W6.1 lineage state without replaying physical dynamics."""
import copy,gzip,hashlib,json,math,pathlib,sys,time,traceback,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
HIST=ROOT/"_w61_history"
sys.path.insert(0,str(HIST/"experiments"))
import wl_w61_screen as trk
import wl_w51_temporal as old
req,read,sha,digest=old.req,old.read,old.sha,old.digest
LAW="de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c"
KEYS=("id","birth","eligible","strict_birth","reasons","jaccard","overlap","cells")
def pin(p,b):
    req(trk.blob(p)==b,"blob "+str(p))
def manifest(root,folder,b):
    pin(folder/"manifest.sha256",b)
    return old.manifest(root,folder)
def checked(root,p,m):
    old.checked(root,p,m)
    return read(p) if p.suffix==".json" else None
def receipt_body(r,k):
    req(set(r)=={"body","sha256"} and r["sha256"]==hashlib.sha256((json.dumps(r["body"],sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()).hexdigest() and r["body"]["epoch"]==k,"receipt integrity")
    return r["body"]
def receipt(k,m):
    p=ROOT/"evidence/W8/W8_2/world/receipts"/f"{k:04d}.json"
    return receipt_body(checked(ROOT,p,m),k)
def receipt_fixtures(m,out):
    samples=[]
    for k in (1,240):
        p=ROOT/"evidence/W8/W8_2/world/receipts"/f"{k:04d}.json"
        r=checked(ROOT,p,m);req(receipt_body(r,k)==r["body"],"historical receipt fixture")
        samples.append({"epoch":k,"sha256":r["sha256"]})
    bad=[({**r,"sha256":"0"*64},k),({**r,"body":{**r["body"],"row_bytes":r["body"]["row_bytes"]+1}},k),({**r,"extra":True},k),(r,k+1)]
    for x,epoch in bad:
        try:receipt_body(x,epoch)
        except ValueError as e:req(str(e)=="receipt integrity","fixture rejection")
        else:raise ValueError("altered receipt accepted")
    trk.save(out/"receipt-fixtures.json",{"historical":samples,"rejections":len(bad),"status":"passed"})
def meta(c):
    return {k:c[k] for k in KEYS}
def saved(tr):
    return {"initial":sorted(tr.initial),"history":sorted(tr.history),"serial":tr.serial,"births":tr.births,"events":tr.events,"prev":[{**meta(c),"cells":sorted(c["set"])} for c in tr.prev]}
def check_metrics(c):
    req(c["cells"]==sorted(set(c["cells"])) and c["threshold_cells"]==sorted(set(c["threshold_cells"])) and set(c["threshold_cells"])<=set(c["cells"]),"mask shape")
    req(all(math.isfinite(c[k]) and c[k]>=0 for k in ("capacity","occupancy","raw_capacity","raw_occupancy")) and c["occupancy"]<=c["capacity"]+1e-12 and c["raw_occupancy"]<=c["raw_capacity"]+1e-12 and c["capacity"]<=c["raw_capacity"]+1e-12 and c["occupancy"]<=c["raw_occupancy"]+1e-12,"metrics bounds")
    req(c["gate"]==(len(c["threshold_cells"])>=2 and c["capacity"]>=.1 and c["occupancy"]>=.01),"historical gate")
def core_frame(f):
    return {k:v for k,v in f.items() if k not in ("out","owner")}
def restore(ref,cp0,cp240,m8,out):
    hf=HIST/"evidence/W6/W6_1"
    mh=manifest(HIST,hf,"6e5bf665ba7691ddf5532fb2ea5a5c7855299987")
    for file in ("A-large-diverse.jsonl.gz","result.json","fixtures.json","inputs.json"):
        checked(HIST,hf/file,mh)
    req(sha(hf/"A-large-diverse.jsonl.gz")=="8b0b9a2db43f7ad63fdf382e47047c5e33e7aee2766ffacbe5f28708a4b3b445","prefix gzip")
    req(sha(hf/"result.json")=="04f2f150fcd762df7faaebe81a5c4a5e80c13c145655f1d62d5c78ba43c126a1","prefix result")
    rep=read(hf/"result.json");prior=next(x for x in rep["cases"] if x["name"]=="A-large-diverse")
    req(rep["control_discriminates"] and prior["status"]=="complete" and prior["rows"]==240 and prior["strict_births"]==0 and prior["zip_bytes"]==259406365,"historical result")
    req(read(hf/"fixtures.json")==read(out/"fixtures.json"),"fixture identity")
    p=ref["params"];top=trk.topology(p);t=trk.Tracker(top[1]);w=trk.Window(181)
    prev_owner=cp0["owner"];exports=[];n=0;initial=None
    with gzip.open(hf/"A-large-diverse.jsonl.gz","rt",encoding="utf8") as fo:
        for line in fo:
            f=json.loads(line);k=n;req(f["epoch"]==k and k<=240,"prefix frame sequence")
            cs=f["components"];comps=[set(c["cells"]) for c in cs];allcells=set().union(*comps)
            req(allcells<=top[0] and sum(map(len,comps))==len(allcells) and all(comps),"prefix disjoint/core")
            d={i:1. for i in allcells};h=[1.]*len(p["z0"])
            req(trk.components(d,top[1])==comps,"prefix topology")
            for c in cs:check_metrics(c)
            req(all(math.isfinite(f[key]) and f[key]>=0 for key in ("capacity","subspill")) and abs(math.fsum(c["raw_capacity"] for c in cs)-f["capacity"])<=1e-5 and abs(math.fsum(c["raw_occupancy"] for c in cs)-f["subspill"])<=1e-5,"prefix global metrics")
            if k==0:
                req(trk.frame(cp0["state"],p,top,copy.deepcopy(t))==core_frame(f),"CP0 frame exact")
                initial=f["capacity"]
            else:
                r=receipt(k,m8);req(r["before"]==prev_owner and r["owner"]==f["owner"],"prefix owner/receipt chain")
                prev_owner=f["owner"];v=f["out"];req(math.isfinite(v) and v>=0,"prefix export")
                exports.append(v);w.add(f,v)
            if k==240:
                req(trk.frame(cp240["state"],p,top,copy.deepcopy(t))==core_frame(f),"CP240 frame exact")
            cs2,deaths=t.next(k,comps,d,h,p["A_m2"])
            req([meta(c) for c in cs2]==[meta(c) for c in cs] and deaths==f["deaths"],"prefix lineage transition")
            n+=1
    req(n==241 and prev_owner==cp240["owner"] and abs(math.fsum(exports)-cp240["state"]["ledger"]["out"])<=1e-10,"prefix population/ledger")
    req(initial==prior["initial_capacity"] and f["capacity"]==prior["final_capacity"] and len(t.initial)==prior["initial_cells"] and t.births==prior["strict_births"] and t.events==prior["events"] and [w.report()]==prior["windows"],"prefix summary")
    # Reconstitute the full final prev record with real archival metrics, not synthetic metrics.
    t.prev=[{**c,"set":set(c["cells"])} for c in f["components"]]
    trk.save(out/"restored.json",{"frames":n,"owner":prev_owner,"last_frame":f,"tracker":saved(t),"window181":w.report(),"historical_summary_exact":True})
    return t,top,prior
def scan(folder,m,ref,cp,expected,top,t,w,fo,m8,progress,out):
    parent=old.envelope(ROOT,folder/"parent.json",m,ref);req(parent==cp,"phase parent")
    idx=checked(ROOT,folder/"row-index.json",m)
    req(set(idx)=={p.name for p in folder.glob("rows-*.zip")},"ZIP population")
    for name,v in sorted(idx.items()):
        zp=folder/name;checked(ROOT,zp,m);req(zp.stat().st_size==v["bytes"] and sha(zp)==v["sha256"],"ZIP index")
        progress["zip_count"]+=1;progress["zip_bytes"]+=v["bytes"]
        with zipfile.ZipFile(zp) as z:
            req(len(z.namelist())==len(v["members"]) and set(z.namelist())==set(v["members"]),"ZIP member population")
            for member,hsh in sorted(v["members"].items()):
                raw=z.read(member);req(hashlib.sha256(raw).hexdigest()==hsh,"member SHA")
                row=json.loads(raw);s=row["state"];k=cp["epoch"]+1
                req(member==f"row{k:04d}.json" and row["step"]==s["epoch"]==k and row["before"]==cp["owner"] and row["owner"]==digest(s),"row chain")
                r=receipt(k,m8);req(r["row_sha256"]==hsh and r["row_bytes"]==len(raw) and r["before"]==row["before"] and r["owner"]==row["owner"],"row receipt")
                export=row["metrics"]["out_m3"];req(math.isfinite(export) and export>=0 and abs(s["ledger"]["out"]-cp["state"]["ledger"]["out"]-export)<=1e-10,"export ledger")
                if (k-1)%240+1>=181:req(row["metrics"]["rain_m3"]==0.,"dry forcing")
                f=trk.frame(s,ref["params"],top,t);f.update(out=export,owner=row["owner"])
                fo.write(json.dumps(f,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
                w.add(f,export);cp={**cp,"epoch":k,"owner":row["owner"],"state":s}
                progress["rows"]+=1;progress["last_epoch"]=k;progress["last_owner"]=row["owner"];progress["last_frame"]={"capacity":f["capacity"],"subspill":f["subspill"]}
        trk.save(out/"partial.json",progress)
    final=old.envelope(ROOT,folder/"checkpoint.json",m,ref);req(final==cp and final["epoch"]==expected,"phase terminal")
    return final
def main(out):
    started=time.monotonic();out.mkdir(exist_ok=True)
    progress={"status":"inconclusive","G0":False,"G1":False,"rows":0,"zip_count":0,"zip_bytes":0,"physical_advances":0,"solves":0,"new_control":False}
    try:
        for p,b in [(HIST/"experiments/wl_w61_screen.py","7ec9607c301ba3a677500f075c8c9233d40b5272"),(HIST/"experiments/wl_w51_temporal.py","c45d5041b2ab63cc817524fe5834342ad034c13c"),(HIST/"research/P2/WL_W6_1_PROTOCOLO.md","1cf86c89633d4c6ecc62b09397e7c35b41997bb2")]:pin(p,b)
        trk.save(out/"fixtures.json",trk.fixtures())
        a=ROOT/"evidence/W4/W4_3";b=ROOT/"evidence/W5/W5_3";c=ROOT/"evidence/W8/W8_2"
        m4=manifest(ROOT,a,"3e2cd0ce7493d3a406ea3ce68c63f8e8275b3570")
        m5=manifest(ROOT,b,"2536aefaae296a76a47620e252a28a291886e523")
        m8=manifest(ROOT,c,"98f698d427f8e0d1663f062d390ae24b0540f7f0")
        receipt_fixtures(m8,out)
        rp=a/"candidate-init/reference.json";pin(rp,"76294424ba0ba470f5f22fc8a073e329785c8c70");ref=checked(ROOT,rp,m4)
        req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference identity")
        p0=a/"candidate-init/checkpoint.json";p240=a/"candidate-tail/checkpoint.json"
        pin(p0,"1351c57572425ad0a227b1bd3edaec9ed7baa153");pin(p240,"a960d4eb7f107ef91773e4d7bfb2f705e0eedfce")
        cp0=old.envelope(ROOT,p0,m4,ref);cp240=old.envelope(ROOT,p240,m4,ref)
        req(cp0["epoch"]==0 and cp0["state"]==ref["state"] and cp240["epoch"]==240 and cp0["law_sha256"]==cp240["law_sha256"]==LAW and cp0["law"]==cp240["law"],"pinned law")
        pin(b/"science/row-index.json","71ab02fa08be2879dd61897d1993fce436d8d967");pin(c/"science/row-index.json","09055c4d65dcf963184105cb92926ce065bc3171")
        t,top,prior=restore(ref,cp0,cp240,m8,out);progress["G0"]=True;trk.save(out/"partial.json",progress)
        w=trk.Window(421)
        with gzip.open(out/"second-cycle.jsonl.gz","wt",encoding="utf8",compresslevel=3) as fo:
            cp270=scan(b/"science",m5,ref,cp240,270,top,t,w,fo,m8,progress,out)
            pin(b/"science/checkpoint.json","a81202d676167c8e28d54929d71519f03f5519bc")
            cp480=scan(c/"science",m8,ref,cp270,480,top,t,w,fo,m8,progress,out)
        pin(c/"science/checkpoint.json","965f1b59f085bec80349c80d0b33a5b9b1c823f0")
        req((progress["rows"],progress["zip_count"],progress["zip_bytes"])==(240,11,260970110) and w.count==60 and cp480["epoch"]==480,"complete suffix")
        progress.update(G1=True,status="descriptive_positive" if w.report()["qualifying"] else "descriptive_negative",strict_births_total=t.births,strict_births_second_cycle=t.births-prior["strict_births"],events_total=t.events,events_second_cycle={k:v-prior["events"].get(k,0) for k,v in t.events.items()},window421=w.report(),first_cycle=prior)
        trk.save(out/"final_tracker.json",saved(t))
    except Exception as e:
        progress["error"]=str(e);(out/"error.log").write_text(traceback.format_exc())
    progress["wall_s"]=time.monotonic()-started;trk.save(out/"result.json",progress)
    req(progress["G0"] and progress["G1"],"screen incomplete")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]).resolve())
