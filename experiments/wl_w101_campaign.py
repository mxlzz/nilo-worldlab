"""Bounded W10.1 paired campaign, archive-first and independent regional/global audit."""
import json,math,pathlib,subprocess,sys,tempfile,zipfile
import wl_w101_regional as regional
import wl_w101_audit as audit
import wl_w91_event as event
import wl_w91_archive as arc
ROOT=pathlib.Path(__file__).resolve().parents[1]
HIST=ROOT/"evidence/W9/W9_1/control-init"
req=arc.req
arc.CAP=100_000_000;arc.RESERVE=20_000_000
SEGS={"L-1":("L",240,"L-init"),"R-1":("R",210,"R-init"),"R-2":("R",30,"R-1"),"replay":("R",30,"R-1")}
def read(p):return json.loads(p.read_text())
def save(p,x):arc.atomic_json(p,x)
def call(root,label,arm,cmd,cp=None,out=None,n=None,observe=False,reject=None):
    args=[sys.executable,str(ROOT/"experiments/wl_w101_regional.py"),cmd,"--arm",arm]
    before=arc.sha(cp) if cp else None
    if cp:args+=["--checkpoint",str(cp)]
    if out:args+=["--output",str(out)]
    if n is not None:args+=["--steps",str(n),"--root",str(root)]
    if observe:args+=["--observe"]
    log=root/(label+".log")
    with log.open("w") as f:r=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if cp:req(arc.sha(cp)==before,"input mutation "+label)
    if reject is None:req(r.returncode==0,"process "+label)
    else:req(r.returncode!=0 and reject in log.read_text(),"rejection "+label)
def attempts(root):return sum(read(root/l/"attempts.json")["attempts"] for l in SEGS if (root/l/"attempts.json").exists())
def preflight(root):
    fixture=event.fixture();af=audit.fixtures()
    _,patch=regional.audit_global();(root/"audit.diff").write_text(patch)
    refs={};cps={}
    for arm in ("L","R"):
        for label in (arm+"-init",arm+"-again"):call(root,label,arm,"init",out=root/label)
        a,b=root/(arm+"-init"),root/(arm+"-again")
        req((a/"checkpoint.json").read_bytes()==(b/"checkpoint.json").read_bytes() and (a/"reference.json").read_bytes()==(b/"reference.json").read_bytes(),"repeated init")
        refs[arm]=read(a/"reference.json");cps[arm]=a/"checkpoint.json"
        call(root,arm+"-inspect0",arm,"inspect",cp=cps[arm])
        call(root,arm+"-historic-law",arm,"inspect",cp=HIST/"checkpoint.json",reject="checkpoint law")
        bad=read(cps[arm]);bad["state"]["H"][refs[arm]["params"]["core"][0]]+=.001
        path=root/(arm+"-corrupt.json");save(path,bad);call(root,arm+"-corrupt",arm,"inspect",cp=path,reject="checkpoint integrity")
    l,r=refs["L"],refs["R"];p=l["params"];a,b=l["state"],r["state"]
    req(a==read(HIST/"reference.json")["state"],"control historical initial")
    req({k:v for k,v in l["params"].items() if k!="regional"}=={k:v for k,v in r["params"].items() if k!="regional"}==read(HIST/"reference.json")["params"],"common parameters")
    reg=audit.topology(p);D=[i for i in p["core"] if reg[i]=="D"]
    req(D==p["regional"]["D"] and all(a[k]==b[k] for k in a if k not in ("H","E")),"only H/E differs")
    req(all(a[k][i]==b[k][i] for k in ("H","E") for i in range(len(a["H"])) if i not in D),"receiver only")
    extra=math.fsum(b["H"][i]-a["H"][i] for i in D);energy=math.fsum(b["E"][i]-a["E"][i] for i in D)
    req(abs(extra-21.294810911597313)<=1e-8 and abs(energy-p["CW"]*extra*(300-p["TR"]))<=.001,"initial stock oracle")
    for arm,other in (("L","R"),("R","L")):call(root,arm+"-cross",arm,"inspect",cp=cps[other],reject="checkpoint law")
    # One pinned historical no-rain row verifies both adapted readers before any new solve.
    historical=HIST.parent/"control-1";idx=read(historical/"row-index.json")["rows-0001-0120.zip"]
    z=historical/"rows-0001-0120.zip"
    req(arc.sha(z)==idx["sha256"]=="86b4d95027cb7820f39254f78fd2d199d8b8a7c4a8243ec575770594756bce80","fixture ZIP pin")
    with tempfile.TemporaryDirectory(prefix="wl-w101-fixture-") as tmp:
        td=pathlib.Path(tmp)
        with zipfile.ZipFile(z) as f:
            req(f.testzip() is None,"fixture CRC");raw=f.read("row0001.json")
        req(arc.sha_bytes(raw)==idx["members"]["row0001.json"]=="357449be0355bf454e5daee06c2a67e170395d0300f380b5024d8a653e09c64a","fixture row pin")
        (td/"row0001.json").write_bytes(raw)
        glob,_=regional.audit_global()
        for reader,reason in ((glob,"complete active horizon"),(audit.audit,"regional population")):
            try:reader(l,(td,))
            except ValueError as ex:req(str(ex)==reason,"historical row fixture: "+str(ex))
            else:raise ValueError("short history accepted")
        row=read(td/"row0001.json");row["owner"]="corrupt";save(td/"row0001.json",row)
        try:glob(l,(td,))
        except ValueError as ex:req(str(ex)=="chain","corruption fixture")
        else:raise ValueError("corrupt historical row accepted")
    req(attempts(root)==0,"preflight physical count")
    save(root/"preflight.json",{"status":"passed","calendar":fixture,"regional_fixtures":af,"historical_row_fixture":"both per-row audits pass; short population rejected; corrupt owner rejected","checkpoint_rejections":6,"initial_extra_m3":extra,"initial_extra_J":energy,"owners":{k:v["owner"] for k,v in refs.items()},"physical_attempts":0})
def run(root):
    req(read(root/"preflight.json")["status"]=="passed" and attempts(root)==0,"fresh preflight")
    for label,(arm,n,parent) in SEGS.items():
        req(attempts(root)+n<=510,"attempt cap")
        call(root,label,arm,"advance",cp=root/parent/"checkpoint.json",out=root/label,n=n,observe=label=="replay")
        req(read(root/label/"attempts.json")["attempts"]==n,"segment attempts")
        # Complete segment archive immediately; preserve prior successful segments even on later failure.
        req(len(arc.manifest(root/label))==n,"segment population")
    req(attempts(root)==510,"attempt count")
    results={};global_results={}
    with tempfile.TemporaryDirectory(prefix="wl-w101-audit-") as tmp:
        td=pathlib.Path(tmp);folders={};hashes={}
        for label in SEGS:
            folders[label]=td/label;folders[label].mkdir()
            hashes[label]=arc.manifest(root/label,folders[label])
            req(len(hashes[label])==SEGS[label][1],"archive population")
        req(hashes["R-2"]==hashes["replay"] and arc.sha(root/"R-2/checkpoint.json")==arc.sha(root/"replay/checkpoint.json"),"replay exact")
        for arm,labels in (("L",("L-1",)),("R",("R-1","R-2"))):
            ref=read(root/(arm+"-init")/"reference.json")
            paths=tuple(folders[l] for l in labels)
            glob,_=regional.audit_global()
            global_results[arm]=glob(ref,paths)
            req(global_results[arm]["owner"]==read(root/labels[-1]/"checkpoint.json")["owner"],"terminal owner")
            results[arm],frames=audit.audit(ref,paths)
            save(root/(arm+"-regional-rows.json"),frames)
            save(root/"global-audits.json",global_results);save(root/"regional-audits.json",results)
            for label in labels:call(root,label+"-inspect",arm,"inspect",cp=root/label/"checkpoint.json")
    l,r=results["L"],results["R"]
    threshold=read(root/"preflight.json")["initial_extra_m3"]*.01
    reversal=all(l["first_signed_toward_U_m3"][k]<0<r["first_signed_toward_U_m3"][k] for k in ("151","152"))
    bidirectional=all(v>1e-9 for z in results.values() for v in z["gross"]["surface"].values())
    ds=r["totals"]["U"]["surface"]-l["totals"]["U"]["surface"];dw=r["final"]["U"]["water"]-l["final"]["U"]["water"]
    activity=all(v["activity_pass"] for v in global_results.values())
    gates={"reversal":reversal,"bidirectional":bidirectional,"surface_delta":ds>=threshold,"upstream_stock_delta":dw>=threshold}
    status="inconclusive_activity" if not activity else ("supported_limited" if all(gates.values()) else "not_supported")
    save(root/"result.json",{"status":status,"G0":True,"G1":activity,"G2":activity and all(gates.values()),"gates":gates,"activity":{a:v["activity"] for a,v in global_results.items()},"threshold_m3":threshold,"surface_net_delta_to_U_m3":ds,"upstream_stock_delta_m3":dw,"attempts":510,"unique_rows":480,"replay_exact":True})
    req(arc.size(root)<=arc.CAP,"retention cap")
def finalize(root):
    for label in SEGS:
        if (root/label).exists():arc.manifest(root/label)
    save(root/"retention.json",{"bytes_before_receipt":arc.size(root),"attempts":attempts(root),"cap":arc.CAP})
    req(arc.size(root)<=arc.CAP,"durable cap")
if __name__=="__main__":
    cmd=sys.argv[1];root=pathlib.Path(sys.argv[2]).resolve();req(root.is_dir(),"campaign root")
    {"preflight":preflight,"run":run,"finalize":finalize}[cmd](root)
