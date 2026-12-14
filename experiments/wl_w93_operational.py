"""W9.3: bind the unchanged transactional wrapper to the exact W9.1 event law."""
import argparse,json,pathlib
import wl_w52_operational as op
import wl_w91_event as event
import wl_w81_view as view
ROOT=pathlib.Path(__file__).resolve().parents[1]
LAW="ba4f9a4c9e43ec5280ff22f81768c3e4795c2de4ffb1845652393dc91c0798e2"
def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="cmd",required=True)
    a=s.add_parser("fresh");a.add_argument("output",type=pathlib.Path)
    a=s.add_parser("init");a.add_argument("parent",type=pathlib.Path);a.add_argument("workspace",type=pathlib.Path)
    a=s.add_parser("run");a.add_argument("workspace",type=pathlib.Path);a.add_argument("attempts",type=pathlib.Path);a.add_argument("--target",type=int,required=True);a.add_argument("--observe",action="store_true")
    a=s.add_parser("inspect");a.add_argument("workspace",type=pathlib.Path)
    a=s.add_parser("query");a.add_argument("workspace",type=pathlib.Path);a.add_argument("--node",type=int,action="append",required=True);a.add_argument("--law",default=LAW)
    x=p.parse_args()
    for k in ("output","parent","workspace","attempts"):
        if hasattr(x,k):setattr(x,k,getattr(x,k).resolve())
    cli,ref,law,_=event.configure("event");d,m=cli.d,cli.m
    op.c,op.d,op.m,op.ROOT=cli,d,m,ROOT;d.m=m
    d.req(op.c.m is op.m is d.m and op.c.d is d,"rebind identity")
    for name,pin in (("wl_w52_operational.py","9588e4de2bd369b09770a8a73f3429bc25f4b122"),("wl_w81_view.py","389df02dd5ea23a4a6c5a9aecc6e3fa83e930e54"),("wl_w91_event.py","7afeaf6c55861e6054a2e5ff331c7b37f9061651")):
        d.req(d.blob(ROOT/"experiments"/name)==pin,"source pin "+name)
    d.req(m.digest(law)==LAW and m.STEPS==2400,"event law")
    if x.cmd=="fresh":
        x.output.mkdir();d.checkpoint(x.output/"checkpoint.json",ref["state"],law);d.write(x.output/"reference.json",ref);return
    if x.cmd=="init":op.create(x.parent,x.workspace,ref);return
    if x.cmd=="run":ans=op.run(x.workspace,x.target,ref,x.attempts,False,observed=x.observe)
    elif x.cmd=="inspect":ans=cli.inspect(cli.load(x.workspace/"checkpoint.json",ref)[0])
    else:ans=view.query(ref,d.read(x.workspace/"checkpoint.json"),x.law,x.node,[])
    print(json.dumps(ans,sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
