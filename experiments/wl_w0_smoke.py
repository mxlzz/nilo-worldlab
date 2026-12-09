"""W0 bounded interface smoke. Stdlib coordinator; no physics imports or solves."""
import copy, hashlib, json, pathlib, shutil, subprocess, sys, tempfile, time
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=ROOT/"evidence/P2/WL_CF_02B/live-run"
CP=BASE/"retained/live/checkpoint690.json"
FINAL=BASE/"retained/live/checkpoint720.json"
PREF=BASE/"retained/preflight.json"
OUT=pathlib.Path(sys.argv[1]).resolve()
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def check_parents():
    req(blob(CP)=="e4d231d89dd5d12ac3eb1b8cfe29662280302ed8" and blob(FINAL)=="da108dd019df8086c04f94768c29efbbf5c6669e","CP pins")
    req(blob(BASE/"manifest.sha256")=="87b39471cb5753f7ffd6a8937d6af4f63b0e7de3","manifest pin")
    mf={line.split(None,1)[1].strip():line.split()[0] for line in (BASE/"manifest.sha256").read_text().splitlines()}
    for p in (CP,FINAL,PREF):req(sha(p)==mf[str(p.relative_to(ROOT))],"archived digest")
def call(label,args,cp=None,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w0-input-") as tmp:
        w=pathlib.Path(tmp)
        (w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",str(PREF.relative_to(ROOT))):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        req(not any("checkpoint720" in k or "checkpoint690" in k for k in files),"future leakage")
        save(OUT/(label+"-inputs.json"),files)
        cmd=[sys.executable,"experiments/wl_w0_cli.py",*args]
        p=subprocess.run(cmd,cwd=w,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (OUT/(label+".log")).write_text(p.stdout)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input changed")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
        return p.stdout
def rows(p):return [read(x) for x in sorted(p.glob("row*.json"))]
def main():
    start=time.monotonic();check_parents()
    init=OUT/"init";first=OUT/"first";direct=OUT/"direct";left=OUT/"left";right=OUT/"right"
    call("init",["init",str(init)])
    req(read(init/"checkpoint.json")["state"]==read(PREF)["state"],"initial")
    call("first",["advance","input.json",str(first),"--steps","1"],init/"checkpoint.json")
    # Corruptions are validated without attempting an advance.
    bad=OUT/"corruptions";bad.mkdir();kinds=("hash","epoch","schema","seed","duplicate","stock")
    for kind in kinds:
        x=copy.deepcopy(read(CP))
        if kind=="hash":x["owner"]="0"*64
        elif kind=="epoch":x["state"]["epoch"]-=1
        elif kind=="schema":x["state"]["schema"]="bad"
        elif kind=="seed":x["law"]["seed"]=0;x["law_sha256"]=digest(x["law"])
        elif kind=="duplicate":x["state"]["W"]=x["state"]["U"]
        else:x["state"]["S"][18]=-1.
        if kind!="hash":x["owner"]=digest(x["state"])
        p=bad/(kind+".json");save(p,x);call("reject-"+kind,["inspect","input.json"],p,False)
    call("inspect",["inspect","input.json"],CP)
    call("direct",["advance","input.json",str(direct),"--steps","30"],CP)
    call("left",["advance","input.json",str(left),"--steps","15","--observe"],CP)
    call("right",["advance","input.json",str(right),"--steps","15","--observe"],left/"checkpoint.json")
    counts={p.name:read(p/"attempts.json")["attempts"] for p in (first,direct,left,right)}
    req(counts=={"first":1,"direct":30,"left":15,"right":15},"attempt budget")
    a=rows(direct);b=rows(left)+rows(right)
    req(len(a)==len(b)==30 and a==b,"row equivalence")
    q=read(direct/"checkpoint.json");req(q==read(right/"checkpoint.json") and q["epoch"]==720,"restart exact")
    hist=read(FINAL)
    save(OUT/"result.json",{"status":"passed_limited","attempts":counts,"total_attempts":sum(counts.values()),"initial_exact":True,"rows_exact":True,"restart_exact":True,"observation_exact":True,"corruptions_rejected":list(kinds),"owner720":q["owner"],"archived_owner720":hist["owner"],"archived_exact_retrospective":q==hist,"wall_s":time.monotonic()-start,"limits":"same host/profile; finite 720, seed26061208; no new physics"})
if __name__=="__main__":main()
