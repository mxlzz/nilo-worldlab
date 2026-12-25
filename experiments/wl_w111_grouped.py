"""One bounded W11.1 campaign, one process per restart segment."""
import argparse, hashlib, json, pathlib, subprocess, sys, time
import wl_w111_campaign as w
import wl_w111_g0_integrity as integrity
import wl_w111_projection as p
GATE=w.ROOT/"evidence/W11/W11_1/g0-gate.json"
def gate():
    g=w.read(GATE);p.req(g["G0"] is True and g["attempts"]==0,"G0")
    p.req(w.blob((w.ROOT/"experiments/wl_w111_core.py").read_bytes())==g["core_blob"],"core pin")
    p.req(w.blob((w.ROOT/"experiments/wl_w111_projection.py").read_bytes())==g["projection_blob"],"projection pin")
    w.source_audit();integrity.run()
    return g
def segment(profile,root,k):
    c,cli,op,ref,l=w.bind(profile)
    targets=w.LIMITS[profile];p.req(k in targets,"target")
    start=0 if k==targets[0] else targets[targets.index(k)-1]
    world=root/"world";compare=root/"comparison"
    if start==0:
        root.mkdir();compare.mkdir();parent=root/"fresh.json";w.save(parent,op.envelope(c.initial(),l))
        w.check_cp(c.initial(),profile,0);op.create(parent,world,ref)
    st,_,_=op.recover(world,ref);p.req(st["epoch"]==start,"restart epoch");w.check_cp(st,profile,start)
    prior={x.name:w.sha(x.read_bytes()) for x in (world/"receipts").glob("*.json")}
    oracle=w.indexes(profile);native=c.advance
    def wrapped(s,RBD,observed=False):
        n,r=native(s,RBD,observed=observed)
        epoch=n["epoch"];raw=p.row_bytes(r);projected=p.row_bytes(p.row(r,s,profile));h=w.sha(projected)
        if h!=oracle[epoch]:
            w.save(root/"mismatch.json",{"epoch":epoch,"actual":h,"expected":oracle[epoch]})
            (root/"mismatch-row.json").write_bytes(projected)
            raise ValueError("row projection mismatch")
        w.save(compare/f"{epoch:04d}.json",{"epoch":epoch,"actual_row_sha256":w.sha(raw),"projected_row_sha256":h})
        return n,r
    c.advance=wrapped
    op.run(world,k,ref,root/f"attempts-{k}.json",False,observed=True)
    p.req(all(w.sha((world/"receipts"/n).read_bytes())==h for n,h in prior.items()),"prefix mutation")
    st,_,_=op.recover(world,ref);w.check_cp(st,profile,k)
    before=(world/"checkpoint.json").read_bytes();cli.inspect(st)
    p.req((world/"checkpoint.json").read_bytes()==before,"query mutation")
    for i in range(start+1,k+1):
        r=w.read(compare/f"{i:04d}.json");b=op.uncheck(world/"receipts"/f"{i:04d}.json")
        p.req(r["epoch"]==b["epoch"]==i and r["actual_row_sha256"]==b["row_sha256"] and r["projected_row_sha256"]==oracle[i],"receipt comparison")
    w.save(root/f"CP{k}.json",op.envelope(st,l))
    w.save(root/f"segment-{k}.json",{"start":start,"end":k,"attempts":k-start,"rows_exact":k-start,"CP_exact":True,"prefix_unchanged":True,"query_unchanged":True})
def grouped(root):
    g=gate();root.mkdir(parents=True,exist_ok=True)
    started=time.monotonic();completed=[];status="pass";error=None
    try:
        for profile,targets in w.LIMITS.items():
            for k in targets:
                remaining=g["limits"]["campaign_s"]-(time.monotonic()-started)
                p.req(remaining>0,"campaign timeout")
                subprocess.run([sys.executable,__file__,"segment",str(root/profile),profile,str(k)],check=True,timeout=remaining)
                completed.append({"profile":profile,"epoch":k})
                p.req(sum(x.stat().st_size for x in root.rglob("*") if x.is_file())<=w.CAP,"retention")
    except Exception as exc:
        status="incomplete";error=repr(exc)
    attempts=sum(w.read(x)["attempts"] for x in root.glob("*/attempts-*.json"))
    p.req(attempts<=2880,"attempt cap")
    if status=="pass":p.req(attempts==2880 and len(completed)==7,"campaign population")
    w.save(root/"result.json",{"status":status,"error":error,"attempts":attempts,"completed":completed,"campaign_s":time.monotonic()-started})
    return 0 if status=="pass" else 1
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("command",choices=["group","segment"]);a.add_argument("root",type=pathlib.Path);a.add_argument("profile",nargs="?");a.add_argument("target",nargs="?",type=int);x=a.parse_args()
    if x.command=="group":sys.exit(grouped(x.root.resolve()))
    segment(x.profile,x.root.resolve(),x.target)
