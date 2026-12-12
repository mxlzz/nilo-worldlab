"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive, W4 scale."""
import copy,fcntl,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=pathlib.Path(sys.argv[2]).resolve()
SEED=2606120901
PREF="evidence/P2/WL_CF_02B/live-run/retained/preflight.json"
REF="evidence/W3/W3_1/init/reference.json"
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def call(label,args,cp=None,op=False,expected=0,original=False):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W5_2_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W5_3_PROTOCOLO.md","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W5_2_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W5_3_PROTOCOLO.md","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,*(["experiments/wl_w43_cli.py","--seed",str(SEED),"--regime","candidate"] if original else ["experiments/wl_w53_operational.py"]),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req(p.returncode==expected if expected>=0 else p.returncode!=0,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def receipt(p):
    x=read(p);req(set(x)=={"body","sha256"} and x["sha256"]==hashlib.sha256(encode(x["body"])).hexdigest(),"receipt digest");return x["body"]
def snapshot(w,label):
    cp=w/"checkpoint.json";dest=OUT/(label+".json");shutil.copy2(cp,dest)
    x=read(cp);return {"epoch":x["epoch"],"owner":x["owner"],"sha256":sha(cp),"receipt_names":sorted(p.name for p in (w/"receipts").iterdir()),"pending_cp":(w/"checkpoint.json.tmp").exists()}
def compare(w,science,initial):
    before=initial["owner"];total_science=total_operational=0
    cp_end=read(science/"checkpoint.json")
    for k in range(241,271):
        f=science/f"row{k:04d}.json";row=read(f);p=w/"receipts"/f"{k:04d}.json";v=receipt(p)
        cp={"state":row["state"],"epoch":k,"owner":row["owner"],"law":initial["law"],"law_sha256":initial["law_sha256"]}
        req(v["epoch"]==k and v["before"]==before==row["before"] and v["owner"]==row["owner"]==digest(row["state"]) and v["row_sha256"]==sha(f) and v["row_bytes"]==f.stat().st_size and v["checkpoint_bytes"]==len(encode(cp)),"row/receipt exact")
        before=v["owner"];total_science+=f.stat().st_size+len(encode(cp));total_operational+=p.stat().st_size+len(encode(cp))
    req(sha(w/"checkpoint.json")==sha(science/"checkpoint.json") and before==cp_end["owner"],"final checkpoint bytes")
    req(not (w/"checkpoint.json.tmp").exists() and len(list((w/"receipts").iterdir()))==30,"no pending")
    retained_science=(science/"checkpoint.json").stat().st_size+sum(f.stat().st_size for f in rows(science))
    retained_operational=(w/"checkpoint.json").stat().st_size+sum(p.stat().st_size for p in (w/"receipts").iterdir())
    return {"rows_exact":30,"owner":before,"checkpoint_sha256":sha(w/"checkpoint.json"),"science_written":total_science,"operational_written":total_operational,"science_retained":retained_science,"operational_retained":retained_operational,"written_ratio":total_operational/total_science,"retained_ratio":retained_operational/retained_science}
def timing(p):
    x=read(p);req(len(x)==30 and [q["epoch"] for q in x]==list(range(241,271)),"timings")
    return {k:statistics.median(q[k] for q in x[5:]) for k in ("advance_s","commit_s")}
def main():
    start=time.monotonic();parent=ROOT/"evidence/W4/W4_3/candidate-tail/checkpoint.json"
    req(blob(parent)=="a960d4eb7f107ef91773e4d7bfb2f705e0eedfce" and sha(parent)=="4bf6c07e07d19bae1f6a1d25650b89eaafcdd9a24da389f00971c1d5da8b4d1f","parent pin")
    initial=read(parent);req(initial["epoch"]==240 and initial["owner"]=="459f0d6dce95b692d6c9523eb6468942b7b356f8685174527778e63832bb4a94","parent owner")
    call("fresh-science-init",["init",str(OUT/"fresh-science")],original=True)
    fresh=OUT/"fresh-science/checkpoint.json"
    req(blob(fresh)=="1351c57572425ad0a227b1bd3edaec9ed7baa153" and sha(fresh)=="028d58f4b4c9de6575b16278fefb07161f7a6f4ded58181b0754e8fa5cc6dff9","fresh CP0 pin")
    w0=OUT/"fresh-operational"
    call("fresh-operational-init",["init","input.json",str(w0)],fresh,op=True)
    req(sha(w0/"checkpoint.json")==sha(fresh),"fresh operational CP0 exact")
    inv={str(p.relative_to(w0)):sha(p) for p in w0.rglob("*") if p.is_file()}
    call("fresh-operational-inspect",["inspect",str(w0)],op=True)
    req(inv=={str(p.relative_to(w0)):sha(p) for p in w0.rglob("*") if p.is_file()},"fresh inspect mutation")
    science=OUT/"science";normal=OUT/"normal";crash=OUT/"interrupted"
    call("normal-init",["init","input.json",str(normal)],parent,op=True)
    call("crash-init",["init","input.json",str(crash)],parent,op=True)
    req(sha(normal/"checkpoint.json")==sha(crash/"checkpoint.json")==sha(parent),"initial checkpoint bytes")
    call("corrupt",["corrupt-test","input.json",str(OUT/"corruptions")],parent,op=True)
    rejected=json.loads((OUT/"corrupt.log").read_text().splitlines()[-1]);req(rejected==["hash","epoch","schema","seed","duplicate","stock"],"corruptions")
    with (normal/"writer.lock").open("r+b") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        call("lock",["run",str(normal),str(OUT/"lock-attempts.json"),"--target","241"],op=True,expected=-1)
    req(not (OUT/"lock-attempts.json").exists() and "BlockingIOError" in (OUT/"lock.log").read_text(),"lock refusal")
    call("science",["advance","input.json",str(science),"--steps","30","--profile"],parent)
    n=OUT/"normal-attempts.json";x=OUT/"crash-before-attempts.json";y=OUT/"crash-after-attempts.json";z=OUT/"resume-attempts.json"
    call("normal-run",["run",str(normal),str(n),"--target","270","--profile"],op=True)
    call("crash-before",["run",str(crash),str(x),"--target","270","--fault","before","--fault-epoch","250"],op=True,expected=71)
    pre=snapshot(crash,"before-stop");req(pre["epoch"]==249 and pre["pending_cp"] and "0250.json" in pre["receipt_names"],"before replace boundary")
    call("crash-after",["run",str(crash),str(y),"--target","270","--fault","after","--fault-epoch","260"],op=True,expected=72)
    post=snapshot(crash,"after-stop");req(post["epoch"]==260 and not post["pending_cp"] and "0260.json" in post["receipt_names"],"after commit boundary")
    call("resume",["run",str(crash),str(z),"--target","270","--observe"],op=True)
    req(read(y)["start"]==249 and set(read(y)["removed_pending"])=={"0250.json","checkpoint.json.tmp"} and read(z)["start"]==260 and read(z)["removed_pending"]==[],"resume boundaries")
    counts=[read(p)["attempts"] for p in (science/"attempts.json",n,x,y,z)];req(counts==[30,30,10,11,10],"attempt count")
    normal_result=compare(normal,science,initial);crash_result=compare(crash,science,initial)
    for w in (normal,crash):
        before={str(p.relative_to(w)):sha(p) for p in w.rglob("*") if p.is_file()}
        call(w.name+"-inspect",["inspect",str(w)],op=True)
        req(before=={str(p.relative_to(w)):sha(p) for p in w.rglob("*") if p.is_file()},"query mutation")
    for kind in ("hash","gap","chain"):
        with tempfile.TemporaryDirectory(prefix="wl-w52-bad-") as tmp:
            w=pathlib.Path(tmp)/"case";shutil.copytree(normal,w);p=w/"receipts/0241.json";v=read(p)
            if kind=="gap":p.unlink()
            else:
                if kind=="hash":v["sha256"]="0"*64
                else:
                    v["body"]["before"]="0"*64;v["sha256"]=hashlib.sha256(encode(v["body"])).hexdigest()
                p.write_bytes(encode(v))
            log="bad-"+kind;attempt=OUT/(log+"-attempts.json")
            call(log,["run",str(w),str(attempt),"--target","270"],op=True,expected=-1)
            req(not attempt.exists() and {"hash":"receipt integrity","gap":"receipt population","chain":"receipt chain"}[kind] in (OUT/(log+".log")).read_text(),"corrupt receipt rejected")
    economics=normal_result["written_ratio"]<=.6 and normal_result["retained_ratio"]<=.1
    save(OUT/"result.json",{"status":"passed_limited" if economics else "economics_not_supported","attempts":sum(counts),"counts":counts,"parent_sha256":sha(parent),"normal":normal_result,"interrupted":crash_result,"before_stop":pre,"after_stop":post,"corruptions":rejected,"receipt_corruptions":["hash","gap","chain"],"lock_rejected":True,"inspect_nonmutation":True,"economics_pass":economics,"science_timing":timing(science/"timings.json"),"operational_timing":timing(n.with_suffix(".timings.json")),"wall_s":time.monotonic()-start})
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
