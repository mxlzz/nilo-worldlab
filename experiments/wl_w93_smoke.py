"""W9.3 operational regression; archived hashes are oracles, never future inputs."""
import fcntl,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time
import wl_w91_event as event
ROOT=pathlib.Path(__file__).resolve().parents[1]
HIST=ROOT/"evidence/W9/W9_1"
LAW="ba4f9a4c9e43ec5280ff22f81768c3e4795c2de4ffb1845652393dc91c0798e2"
SEGMENTS=(("event-1",1200,"5f3aa4da2b2f4a46a7d49cbcc28f6ae52dc21c0a","f89cdf13c8bc9bb1a83d09dcef4e4788e14544c2"),("event-2",2370,"ce2b99e53851d67d94f2a88dc26bfcf4937205d5","cb48536cc3421c55ee11b03ce5a362b98d035438"),("event-3",2400,"705a123b6b878441c3b0f4c22c0db83868bbae25","ed4f582bd174638b96cb56f1ea0d4f5ce7d40e95"))
req=event.req
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read(p):return json.loads(p.read_bytes())
def save(p,x):p.write_bytes(encode(x))
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def receipt(p):
    x=read(p);req(set(x)=={"body","sha256"} and x["sha256"]==sha(encode(x["body"])),"receipt integrity");return x["body"]
def inventory(w):return {str(p.relative_to(w)):sha(p.read_bytes()) for p in w.rglob("*") if p.is_file()}
def call(out,label,args,reject=None):
    log=out/(label+".log")
    with log.open("w") as f:r=subprocess.run([sys.executable,str(ROOT/"experiments/wl_w93_operational.py"),*map(str,args)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if reject is not None:req(r.returncode!=0 and reject in log.read_text(),"rejection "+label)
    else:req(r.returncode==0,"process "+label)
    return log
def reject_run(out,w,label,reason,target):
    inv=inventory(w);a=out/(label+"-attempts.json")
    call(out,label,["run",w,a,"--target",target],reason)
    req(not a.exists() and inventory(w)==inv,"nonmutating rejection "+label)
def inspect(out,w,ref,k):
    before=inventory(w);cp=read(w/"checkpoint.json")
    r=read(call(out,"inspect"+str(k),["inspect",w]))
    req(r["epoch"]==k and r["owner"]==cp["owner"] and r["nominal_time_s"]==k*.1,"inspection identity")
    p=ref["params"];s=cp["state"];nodes=[p["core"][0],p["core"][len(p["core"])//2],p["core"][-1]]
    args=["query",w]
    for i in nodes:args+=["--node",i]
    q=read(call(out,"query"+str(k),args))
    req(q["epoch"]==k and q["owner"]==cp["owner"] and q["law_sha256"]==LAW and [v["node"] for v in q["cells"]]==nodes,"query identity")
    for v,i in zip(q["cells"],nodes):
        mu,ms=s["Mu"][i],s["Ms"][i];u,sw,h=(s[a][i] for a in ("U","S","H"))
        cap=p["CS"]*(math.fsum(mu)+math.fsum(ms))+p["CW"]*(u+sw+h)
        req(v["upper_solid_class_m3"]==mu and v["lower_solid_class_m3"]==ms and v["upper_water_m3"]==u and v["lower_water_m3"]==sw and v["surface_water_m3"]==h and abs(v["temperature_bulk_K"]-(p["TR"]+s["E"][i]/cap))<=1e-12,"query stock")
        req(abs(v["elevation_m"]-(math.fsum(mu)+math.fsum(ms))/((1-p["phi"])*p["A_m2"]))<=1e-12 and abs(v["surface_depth_m"]-h/p["A_m2"])<=1e-12,"query geometry")
    if k==0:
        call(out,"query-halo",["query",w,"--node",0],"query core")
        call(out,"query-wrong-law",["query",w,"--node",nodes[0],"--law","0"*64],"checkpoint law")
    req(inventory(w)==before,"observation mutation")
def main(out):
    t=time.monotonic();w=out/"world";fresh=out/"fresh";man={}
    req(blob(HIST/"manifest.sha256")=="b102f299415163657f6a3eb4a52a5a95cb1e8f24","manifest pin")
    for l in (HIST/"manifest.sha256").read_text().splitlines():
        h,name=l.split(maxsplit=1);req(name not in man,"manifest duplicate");man[name]=h
    def historical(p,pin=None):
        req((pin is None or blob(p)==pin) and sha(p.read_bytes())==man[str(p.relative_to(ROOT))],"historical pin "+str(p));return p
    save(out/"calendar.json",event.fixture())
    call(out,"fresh-init",["fresh",fresh])
    cp0=historical(HIST/"event-init/checkpoint.json","0920b09d580524887bcc81ac01b6a5a1460d1051")
    ref=read(fresh/"reference.json")
    req((fresh/"checkpoint.json").read_bytes()==cp0.read_bytes() and (fresh/"reference.json").read_bytes()==historical(HIST/"event-init/reference.json").read_bytes(),"fresh identity")
    initial=read(cp0)
    call(out,"world-init",["init",fresh/"checkpoint.json",w])
    req((w/"checkpoint.json").read_bytes()==cp0.read_bytes() and not list((w/"receipts").iterdir()),"fresh workspace")
    req(receipt(w/"anchor.json")=={"epoch":0,"owner":initial["owner"],"law_sha256":LAW},"anchor")
    inspect(out,w,ref,0)
    bad=out/"rejected-control";call(out,"cross-law",["init",historical(HIST/"control-init/checkpoint.json"),bad],"checkpoint law");req(not bad.exists(),"cross-law workspace")
    corrupt=read(cp0);corrupt["state"]["H"][ref["params"]["core"][0]]+=.001
    save(out/"corrupt.json",corrupt);bad=out/"rejected-corrupt";call(out,"corrupt",["init",out/"corrupt.json",bad],"checkpoint integrity");req(not bad.exists(),"corrupt workspace")
    with (w/"writer.lock").open("r+b") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);reject_run(out,w,"lock","BlockingIOError",1200)
    save(out/"partial.json",{"G0":True,"attempts":0,"rows_exact":0})
    before=initial["owner"];prev=0;sw=ow=raw=0;prefix={};checks=[]
    for segment,end,ipin,cpin in SEGMENTS:
        a=out/(segment+"-attempts.json")
        call(out,segment,["run",w,a,"--target",end]+(["--observe"] if end==2400 else []))
        req(read(a)=={"start":prev,"attempts":end-prev,"removed_pending":[]},"attempt population")
        req(all(sha((w/"receipts"/p).read_bytes())==h for p,h in prefix.items()),"confirmed prefix")
        idx=read(historical(HIST/segment/"row-index.json",ipin));hashes={}
        for v in idx.values():
            for name,h in v["members"].items():
                req(name not in hashes,"duplicate row");hashes[name]=h
        req(set(hashes)=={f"row{i:04d}.json" for i in range(prev+1,end+1)},"historical population")
        req(set(p.name for p in (w/"receipts").iterdir())=={f"{i:04d}.json" for i in range(1,end+1)} and not (w/"checkpoint.json.tmp").exists(),"receipt population")
        for i in range(prev+1,end+1):
            p=w/"receipts"/f"{i:04d}.json";v=receipt(p)
            req(set(v)=={"epoch","before","owner","row_sha256","row_bytes","checkpoint_bytes"} and v["epoch"]==i and v["before"]==before and v["row_sha256"]==hashes[f"row{i:04d}.json"],"receipt mismatch "+str(i))
            req(all(type(v[k]) is int and v[k]>0 for k in ("row_bytes","checkpoint_bytes")),"receipt sizes")
            before=v["owner"];sw+=v["row_bytes"]+v["checkpoint_bytes"];ow+=p.stat().st_size+v["checkpoint_bytes"];raw+=v["row_bytes"]
            prefix[p.name]=sha(p.read_bytes())
        cp=w/"checkpoint.json";req(cp.read_bytes()==historical(HIST/segment/"checkpoint.json",cpin).read_bytes() and read(cp)["owner"]==before,"terminal CP "+str(end))
        shutil.copy2(cp,out/f"CP{end}.json");inspect(out,w,ref,end)
        prev=end;checks.append({"epoch":end,"owner":before,"rows_exact":end,"prefix_unchanged":True})
        save(out/"partial.json",{"G0":True,"attempts":end,"rows_exact":end,"checks":checks})
        req(sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=29_000_000,"retention reserve")
    # Reject bad confirmed receipts before any attempt (use target horizon; recovery runs before horizon check).
    for kind,reason in (("hash","receipt integrity"),("gap","receipt population"),("chain","receipt chain")):
        with tempfile.TemporaryDirectory(prefix="wl-w93-bad-") as tmp:
            q=pathlib.Path(tmp)/"world";shutil.copytree(w,q);p=q/"receipts/0001.json";v=read(p)
            if kind=="gap":p.unlink()
            else:
                if kind=="hash":v["sha256"]="0"*64
                else:v["body"]["before"]="0"*64;v["sha256"]=sha(encode(v["body"]))
                save(p,v)
            reject_run(out,q,"bad-"+kind,reason,2400)
    total=sum(read(p)["attempts"] for p in out.glob("*-attempts.json"))
    req(total==2400 and prev==2400,"attempt budget")
    actual=sum(p.stat().st_size for p in w.rglob("*") if p.is_file())
    retained_raw=raw+(w/"checkpoint.json").stat().st_size
    logical_ratio=ow/sw;zip_ratio=actual/245975931
    result={"status":"passed_limited" if logical_ratio<=.6 and zip_ratio<=.1 else "economics_not_supported","G0":True,"G1":True,"G2":logical_ratio<=.6 and zip_ratio<=.1,"attempts":total,"rows_exact":prev,"checks":checks,"owner":before,"science_logical_written_B":sw,"operational_logical_written_B":ow,"logical_written_ratio":logical_ratio,"science_raw_retained_B":retained_raw,"operational_workspace_B":actual,"retained_raw_ratio":actual/retained_raw,"historical_zip_B":245975931,"retained_zip_ratio":zip_ratio,"wall_s":time.monotonic()-t}
    save(out/"result.json",result)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]).resolve())
