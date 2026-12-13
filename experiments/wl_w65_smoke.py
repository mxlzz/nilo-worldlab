"""W6.5 isolated end-to-end operational candidate; no change to physical law."""
import traceback,fcntl
from wl_w43_smoke import *
def call(label,args,arm="live",cp=None,expect_ok=True,op=False):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_W6_4S_PROTOCOLO.md","research/P2/WL_W6_4S_SOURCE_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_W6_4S_PROTOCOLO.md","research/P2/WL_W6_4S_SOURCE_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        started=time.monotonic()
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,*(["experiments/wl_w65_operational.py"] if op else ["experiments/wl_w64s_cli.py","--arm",arm]),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        save(OUT/(label+"-process.json"),{"wall_s":time.monotonic()-started,"returncode":p.returncode})
        req(all(sha(w/name)==h for name,h in files.items()),"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))

def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def receipt(p):
    x=read(p);req(set(x)=={"body","sha256"} and x["sha256"]==hashlib.sha256(encode(x["body"])).hexdigest(),"receipt digest");return x["body"]


def inventory(w):
    return {str(p.relative_to(w)):sha(p) for p in w.rglob("*") if p.is_file()}
def inspect(w,label):
    inv=inventory(w)
    call(label,["inspect",str(w)],op=True)
    req(inv==inventory(w),"inspection mutation")
def reject(w,label,reason,target=240):
    inv=inventory(w);a=OUT/(label+"-attempts.json")
    call(label,["run",str(w),str(a),"--target",str(target)],op=True,expect_ok=False)
    req(not a.exists() and reason in (OUT/(label+".log")).read_text() and inventory(w)==inv,"nonmutating rejection "+label)
def main():
    start=time.monotonic();result={"status":"inconclusive","G0":False,"G1":False,"G2":False}
    try:
        historical=ROOT/"evidence/W6/W6_4S/live-init/checkpoint.json"
        req(blob(historical)=="f3c8aa84472279cd5b482e3abca81a50ae6cdcc4" and sha(historical)=="229dfd0d4a909af0c5c86fc0064afb4db92f6aac9467528d1872e0fe223d8e60","historical CP0 pin")
        fresh=OUT/"fresh";fixed=OUT/"fixed";w=OUT/"operational"
        call("fresh-init",["init",str(fresh)])
        cp0=fresh/"checkpoint.json";initial=read(cp0)
        req(sha(cp0)==sha(historical) and initial["epoch"]==0 and initial["owner"]=="4f18f3fd480d5f1c82efaa3b1576486921dd536672cd9f12d771c4cba58a1141","fresh CP0 identity")
        call("operational-init",["init","input.json",str(w)],cp=cp0,op=True)
        req(sha(w/"checkpoint.json")==sha(cp0) and not list((w/"receipts").iterdir()),"operational CP0")
        req(receipt(w/"anchor.json")=={"epoch":0,"owner":initial["owner"],"law_sha256":initial["law_sha256"]},"anchor")
        inspect(w,"inspect0")
        call("fixed-init",["init",str(fixed)],arm="fixed")
        req(read(fixed/"checkpoint.json")["state"]==initial["state"],"fixed initial state")
        dest=OUT/"rejected-fixed"
        call("reject-fixed",["init","input.json",str(dest)],cp=fixed/"checkpoint.json",op=True,expect_ok=False)
        req(not dest.exists() and "checkpoint law" in (OUT/"reject-fixed.log").read_text(),"cross law rejection")
        call("corrupt",["corrupt-test","input.json",str(OUT/"corruptions")],cp=cp0,op=True)
        rejected=json.loads((OUT/"corrupt.log").read_text().splitlines()[-1])
        req("hash" in rejected and "stock" in rejected,"checkpoint corruption")
        with (w/"writer.lock").open("r+b") as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            reject(w,"lock","BlockingIOError",120)
        result["G0"]=True;save(OUT/"partial.json",result)
        # Run operational before science: no future scientific row can enter its workspace.
        a=OUT/"first-attempts.json";b=OUT/"resume-attempts.json"
        call("first-run",["run",str(w),str(a),"--target","120"],op=True)
        req(read(a)=={"start":0,"attempts":120,"removed_pending":[]},"first attempts")
        cp120=OUT/"CP120.json";shutil.copy2(w/"checkpoint.json",cp120)
        prefix=inventory(w/"receipts")
        req(set(prefix)=={f"{k:04d}.json" for k in range(1,121)} and read(cp120)["epoch"]==120,"first prefix")
        inspect(w,"inspect120")
        call("resume-run",["run",str(w),str(b),"--target","240","--observe"],op=True)
        req(read(b)=={"start":120,"attempts":120,"removed_pending":[]},"resume attempts")
        req(all(sha(w/"receipts"/p)==h for p,h in prefix.items()),"confirmed prefix mutation")
        inspect(w,"inspect240")
        for kind,reason in (("hash","receipt integrity"),("gap","receipt population"),("chain","receipt chain")):
            with tempfile.TemporaryDirectory(prefix="wl-w65-bad-") as tmp:
                v=pathlib.Path(tmp)/"case";shutil.copytree(w,v);p=v/"receipts/0001.json";r=read(p)
                if kind=="gap":p.unlink()
                else:
                    if kind=="hash":r["sha256"]="0"*64
                    else:
                        r["body"]["before"]="0"*64
                        r["sha256"]=hashlib.sha256(encode(r["body"])).hexdigest()
                    p.write_bytes(encode(r))
                reject(v,"bad-"+kind,reason)
        science=OUT/"science"
        call("science",["advance","input.json",str(science),"--steps","240"],cp=cp0)
        req(read(science/"attempts.json")["attempts"]==240,"science attempts")
        req(sha(cp0)==sha(historical),"CP0 mutation")
        req(set(p.name for p in (w/"receipts").iterdir())=={f"{k:04d}.json" for k in range(1,241)} and not (w/"checkpoint.json.tmp").exists(),"receipt population")
        req([p.name for p in rows(science)]==[f"row{k:04d}.json" for k in range(1,241)],"science population")
        before=initial["owner"];sw=ow=0
        for k in range(1,241):
            f=science/f"row{k:04d}.json";row=read(f);p=w/"receipts"/f"{k:04d}.json";v=receipt(p)
            cp={"state":row["state"],"epoch":k,"owner":row["owner"],"law":initial["law"],"law_sha256":initial["law_sha256"]}
            cb=encode(cp)
            req(v=={"epoch":k,"before":before,"owner":row["owner"],"row_sha256":sha(f),"row_bytes":f.stat().st_size,"checkpoint_bytes":len(cb)} and row["before"]==before and row["owner"]==digest(row["state"]) and row["state"]["epoch"]==k,"row/receipt exact "+str(k))
            if k==120:req(cp120.read_bytes()==cb,"CP120 exact")
            if k==240:req((w/"checkpoint.json").read_bytes()==cb==(science/"checkpoint.json").read_bytes(),"CP240 exact")
            before=v["owner"];sw+=f.stat().st_size+len(cb);ow+=p.stat().st_size+len(cb)
        sr=(science/"checkpoint.json").stat().st_size+sum(f.stat().st_size for f in rows(science))
        ore=(w/"checkpoint.json").stat().st_size+sum(p.stat().st_size for p in (w/"receipts").iterdir())
        result.update(G1=True,rows_exact=240,owner=before,checkpoint_sha256=sha(w/"checkpoint.json"),science_written=sw,operational_written=ow,science_retained=sr,operational_retained=ore,written_ratio=ow/sw,retained_ratio=ore/sr,workspace_actual_bytes=sum(p.stat().st_size for p in w.rglob("*") if p.is_file()),corruptions=rejected)
        result["G2"]=ow/sw<=.6 and ore/sr<=.1
        result["status"]="passed_limited" if result["G2"] else "economics_not_supported"
        # Native guards run in both trajectories; independent retrospective audit of the science rows.
        from wl_w64r_audit import audit
        au=audit(read(fresh/"reference.json"),(science,),control=False,end=240,diagnostic_path=OUT/"science-audit-diagnostic.json")
        save(OUT/"science-audit.json",au)
        req(au["owner"]==before,"audit owner")
    except Exception as e:
        result["status"]="inconclusive";result["error"]=str(e)
        (OUT/"error.log").write_text(traceback.format_exc())
    attempts={str(p.relative_to(OUT)):read(p)["attempts"] for p in OUT.glob("*-attempts.json")}
    if (OUT/"science/attempts.json").exists():attempts["science/attempts.json"]=read(OUT/"science/attempts.json")["attempts"]
    total=sum(attempts.values())
    result.update(attempts=attempts,total_attempts=total,wall_s=time.monotonic()-start)
    save(OUT/"result.json",result)
    req(total<=480,"attempt budget")
    req(result["status"]!="inconclusive" and total==480,"inconclusive")

def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("science",):
        folder=OUT/label
        if not folder.exists():continue
        fs=rows(folder);idx={}
        for i in range(0,len(fs),24):
            group=fs[i:i+24];target=folder/f"rows-{i//24:03d}.zip"
            req(not target.exists(),"archive exists")
            dig={f.name:sha(f) for f in group}
            with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as zf:
                for f in group:zf.write(f,f.name)
            with zipfile.ZipFile(target) as zf:
                req(zf.testzip() is None and set(zf.namelist())==set(dig) and all(hashlib.sha256(zf.read(n)).hexdigest()==h for n,h in dig.items()),"row archive")
            req(target.stat().st_size<100_000_000,"Git file limit")
            idx[target.name]={"sha256":sha(target),"bytes":target.stat().st_size,"members":dig}
            tmp=folder/"row-index.tmp";save(tmp,idx);tmp.replace(folder/"row-index.json")
            for f in group:f.unlink()
        if not fs:save(folder/"row-index.json",idx)

if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
