"""W5.2 Linux operational wrapper. Physical law and checkpoint format unchanged."""
import argparse,contextlib,fcntl,hashlib,json,os,pathlib,shutil,tempfile,time
import wl_w42_cli as c
d,m=c.d,c.m
ROOT=c.ROOT
def encode(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(p,data,fault=None):
    tmp=p.with_suffix(p.suffix+".tmp")
    with tmp.open("wb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    if fault=="before":os._exit(71)
    os.replace(tmp,p);syncdir(p.parent)
    if fault=="after":os._exit(72)
def envelope(st,l):
    return {"state":st,"owner":m.digest(st),"epoch":st["epoch"],"law":l,"law_sha256":m.digest(l)}
def checked(x):
    return {"body":x,"sha256":sha(encode(x))}
def uncheck(p):
    x=d.read(p);d.req(set(x)=={"body","sha256"} and x["sha256"]==sha(encode(x["body"])),"receipt integrity")
    return x["body"]
@contextlib.contextmanager
def locked(w):
    with (w/"writer.lock").open("r+b") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def create(parent,w,ref):
    st,l=c.load(parent,ref);w.mkdir();(w/"receipts").mkdir();(w/"writer.lock").touch()
    atomic(w/"anchor.json",encode(checked({"epoch":st["epoch"],"owner":m.digest(st),"law_sha256":m.digest(l)})))
    atomic(w/"checkpoint.json",encode(envelope(st,l)))
    syncdir(w);syncdir(w.parent)
def recover(w,ref):
    st,l=c.load(w/"checkpoint.json",ref);anchor=uncheck(w/"anchor.json")
    d.req(set(anchor)=={"epoch","owner","law_sha256"} and anchor["law_sha256"]==m.digest(l) and 0<=anchor["epoch"]<=st["epoch"],"anchor")
    folder=w/"receipts";before=anchor["owner"];k=st["epoch"];start=anchor["epoch"]
    expected={f"{i:04d}.json" for i in range(start+1,k+1)}
    pending={f"{k+1:04d}.json",f"{k+1:04d}.json.tmp"}
    names={p.name for p in folder.iterdir()}
    d.req(expected<=names and names<=expected|pending,"receipt population")
    for i in range(start+1,k+1):
        v=uncheck(folder/f"{i:04d}.json")
        d.req(set(v)=={"epoch","before","owner","row_sha256","row_bytes","checkpoint_bytes"} and v["epoch"]==i and v["before"]==before and all(isinstance(v[x],str) and len(v[x])==64 and all(z in "0123456789abcdef" for z in v[x]) for x in ("before","owner","row_sha256")) and all(type(v[x]) is int and v[x]>0 for x in ("row_bytes","checkpoint_bytes")),"receipt chain")
        before=v["owner"]
    d.req(before==m.digest(st),"receipt owner")
    removed=[]
    for p in [*(folder/n for n in sorted(names-expected)),w/"checkpoint.json.tmp"]:
        if p.exists():p.unlink();syncdir(p.parent);removed.append(p.name)
    return st,l,removed
def run(w,target,ref,attempts,profile,fault_epoch=None,fault=None,observed=False):
    with locked(w):
        st,l,removed=recover(w,ref);start=st["epoch"]
        d.req(start<target<=m.STEPS and (fault_epoch is None or start<fault_epoch<=target),"step budget")
        d.write(attempts,{"start":start,"attempts":0,"removed_pending":removed})
        prof=c.Profiler()
        if profile:prof.install()
        timings=[]
        with tempfile.TemporaryDirectory(prefix="wl-w52-provider-") as name:
            work=pathlib.Path(name)
            for rel in ("research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE"):
                src=ROOT/rel;dst=work/rel;dst.parent.mkdir(parents=True,exist_ok=True)
                if src.is_dir():shutil.copytree(src,dst)
                else:shutil.copy2(src,dst)
            provider=work/"provider";provider.mkdir();os.chdir(work)
            try:
                RBD=m.load_provider(provider)
                for i in range(start+1,target+1):
                    d.write(attempts,{"start":start,"attempts":i-start,"removed_pending":removed})
                    old=m.digest(st);prof.totals={};t=time.perf_counter()
                    new,row=m.advance(st,RBD,observed=observed)
                    elapsed=time.perf_counter()-t;t=time.perf_counter()
                    d.req(row["before"]==old and row["owner"]==m.digest(new) and new["epoch"]==i,"step identity")
                    rb=encode(row);cb=encode(envelope(new,l))
                    rec=encode(checked({"epoch":i,"before":old,"owner":row["owner"],"row_sha256":sha(rb),"row_bytes":len(rb),"checkpoint_bytes":len(cb)}))
                    atomic(w/"receipts"/f"{i:04d}.json",rec)
                    atomic(w/"checkpoint.json",cb,fault if i==fault_epoch else None)
                    io=time.perf_counter()-t
                    timings.append({"epoch":i,"advance_s":elapsed,"commit_s":io,"parts_s":prof.totals.copy(),"receipt_bytes":len(rec),"checkpoint_bytes":len(cb)})
                    if profile:d.write(attempts.with_suffix(".timings.json"),timings)
                    st=new
            finally:os.chdir(ROOT)
        return c.inspect(st)
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--size",type=int,choices=(47,),default=47);s=a.add_subparsers(dest="command",required=True)
    p=s.add_parser("init");p.add_argument("parent",type=pathlib.Path);p.add_argument("workspace",type=pathlib.Path)
    p=s.add_parser("run");p.add_argument("workspace",type=pathlib.Path);p.add_argument("attempts",type=pathlib.Path);p.add_argument("--target",type=int,required=True);p.add_argument("--profile",action="store_true");p.add_argument("--observe",action="store_true");p.add_argument("--fault",choices=("before","after"));p.add_argument("--fault-epoch",type=int)
    p=s.add_parser("inspect");p.add_argument("workspace",type=pathlib.Path)
    p=s.add_parser("corrupt-test");p.add_argument("parent",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
    x=a.parse_args()
    for key in ("workspace","parent","attempts","output"):
        if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
    ref=c.configure(2606120901,x.size)
    if x.command=="init":create(x.parent,x.workspace,ref)
    elif x.command=="inspect":print(json.dumps(c.inspect(c.load(x.workspace/"checkpoint.json",ref)[0]),sort_keys=True,allow_nan=False))
    elif x.command=="corrupt-test":
        st,l=c.load(x.parent,ref);print(json.dumps(d.corrupt(x.output,x.parent,l,st["epoch"])))
    else:
        d.req((x.fault is None)==(x.fault_epoch is None),"fault specification")
        print(json.dumps(run(x.workspace,x.target,ref,x.attempts,x.profile,x.fault_epoch,x.fault,x.observe),sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
