"""W11.1 grouped preflight and exact, bounded regression (never run before G0)."""
import argparse, ast, copy, hashlib, json, os, pathlib, subprocess, sys, time
import wl_w111_projection as p
ROOT=pathlib.Path(__file__).resolve().parents[1]
FIX=ROOT/"evidence/W11/W11_1/fixtures"
LIMITS={"W6.5":(120,240),"W9.3":(1200,2370,2400),"W10.1-R":(210,240)}
CAP=30_000_000
SOURCE_PINS={"wl_w64s_native.py":"111ea27c46184b189ff6d585d9613afc8f783f80","wl_w64_gravity.py":"28c0b83a5cfe2c9c3436452a6d8bcef46c603d03","wl_w12_stratified.py":"3386caba9618002a135dfa404221b8d1d47b17c2","wl_w91_event.py":"7afeaf6c55861e6054a2e5ff331c7b37f9061651","wl_w101_regional.py":"c5670204d78ac8a6cefd00c85b8e4a56e5c8d5c0","wl_w52_operational.py":"9588e4de2bd369b09770a8a73f3429bc25f4b122","wl_w12_cli.py":"ef2bb9aa76a5e493c530e33973d7890f23006b2a","wl_cf02b_driver.py":"697e9c4c6ec514430494c9d37dde42c289c692cd"}
def read(path):return json.loads(path.read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def save(path,x):path.write_bytes(p.row_bytes(x))
def cp(profile,k):return FIX/profile/f"{k}.json"
def indexes(profile):
    out={}
    for path in sorted((FIX/profile).glob("index*.json")):
        for packet in read(path).values():
            for name,h in packet["members"].items():
                p.req(name.startswith("row") and name.endswith(".json"),"row name")
                k=int(name[3:-5])
                p.req(k not in out and len(h)==64,"duplicate or invalid row")
                out[k]=h
    p.req(sorted(out)==list(range(1,LIMITS[profile][-1]+1)),"population")
    return out
def law(c,ref,profile):
    names=("wl_w111_core.py","wl_w111_projection.py","wl_w111_campaign.py","wl_w64_gravity.py","wl_w64s_native.py","wl_w12_stratified.py","wl_w91_event.py","wl_w101_regional.py","wl_w52_operational.py","wl_w12_cli.py","wl_cf02b_driver.py")
    return {"schema":p.SCHEMA,"scenario":profile,"mode":"active","params_sha256":ref["params_sha256"],"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":c.DT,"sources":{n:sha((ROOT/"experiments"/n).read_bytes()) for n in names}}
def bind(profile):
    import wl_w111_core as c
    import wl_w12_cli as cli
    import wl_w52_operational as op
    ref=c.configure(profile);l=law(c,ref,profile)
    cli.m=cli.d.m=op.m=c;op.c=cli;op.d=cli.d;op.ROOT=ROOT
    cli.law=lambda r:l
    return c,cli,op,ref,l
def check_cp(s,profile,k):
    hist=read(cp(profile,k))
    p.req(p.row_bytes(p.checkpoint(s,profile,hist["law"]))==cp(profile,k).read_bytes(),"CP projection "+profile+" "+str(k))
def fresh(profile,out):
    c,cli,op,ref,l=bind(profile)
    st=c.initial();p.req(st==ref["state"],"fresh reference")
    save(out,op.envelope(st,l))
def fixture(profile):
    """Real archived row bytes, checked against index before lifting metadata."""
    hist=read(cp(profile,0))
    path=FIX/profile/"row0001.json"
    p.req(path.is_file(),"missing real row fixture "+profile)
    b=path.read_bytes();p.req(sha(b)==indexes(profile)[1],"fixture digest")
    r=read(path)
    def lift(s):
        v=copy.deepcopy(s);v["schema"]=p.SCHEMA;v["ledger"].setdefault("gravity_heat_J",0.);return v
    before=lift(hist["state"]);new=copy.deepcopy(r);new["state"]=lift(r["state"])
    new["native_state"]=lift(r.get("native_state",r["state"]))
    new["gravity"]=copy.deepcopy(r.get("gravity",{"volume":0.,"heat":0.,"dP_gravity":0.,"transfers":[]}))
    new.update(before=p.digest(before),owner=p.digest(new["state"]),native_owner=p.digest(new["native_state"]))
    p.req(p.row_bytes(p.row(new,before,profile))==b,"real row projection")
def source_audit():
    for name,pin in SOURCE_PINS.items():
        p.req(blob((ROOT/"experiments"/name).read_bytes())==pin,"source pin "+name)
    def fn(file,name):
        text=(ROOT/"experiments"/file).read_text()
        return ast.get_source_segment(text,next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name))
    source=fn("wl_w64s_native.py","advance")
    wanted=source.replace("def advance(","def _native_advance(",1).replace("if phase(k)<=120:sw[C]","if sw_active(k):sw[C]",1)
    p.req(wanted==fn("wl_w111_core.py","_native_advance"),"native source delta")
    source=fn("wl_w64s_native.py","validate")
    wanted=source.replace('expected_sw=((k//240*120+min(k%240,120))*.8*600.*A*DT*int(C.sum())) if s["mode"]=="active" else 0.','expected_sw=sw_prefix(k) if s["mode"]=="active" else 0.',1)
    p.req(wanted==fn("wl_w111_core.py","validate"),"validate source delta")
    return True
def guards(profile,out):
    c,cli,op,ref,l=bind(profile)
    original=op.envelope(c.initial(),l)
    for kind in ("hash","epoch","schema","law","stock","duplicate","historical"):
        z=copy.deepcopy(original)
        if kind=="hash":z["owner"]="0"*64
        elif kind=="epoch":z["epoch"]=1
        elif kind=="schema":z["state"]["schema"]="bad"
        elif kind=="law":z["law"]["scenario"]="other";z["law_sha256"]=p.digest(z["law"])
        elif kind=="stock":z["state"]["U"][18]=-1.
        elif kind=="duplicate":z["state"]["extra"]=0
        else:z=read(cp(profile,0))
        if kind in ("schema","stock","duplicate"):z["owner"]=p.digest(z["state"])
        dest=out/(kind+".json");save(dest,z)
        try:cli.load(dest,ref)
        except (ValueError,AssertionError):pass
        else:raise ValueError("accepted corruption "+kind)
    return 7
def preflight(out):
    import wl_w91_event as event
    out.mkdir(); results={"G0":False,"attempts":0,"calendar":event.fixture(),"source_audit":source_audit(),"profiles":{}}
    for profile in LIMITS:
        info={};results["profiles"][profile]=info
        try:
            info["index_count"]=len(indexes(profile))
            a=out/(profile+"-fresh-a.json");b=out/(profile+"-fresh-b.json")
            for dest in (a,b):
                subprocess.run([sys.executable,__file__,"fresh",profile,str(dest)],check=True)
            info["repeat_exact"]=a.read_bytes()==b.read_bytes()
            guard_dir=out/(profile+"-guards");guard_dir.mkdir()
            v=subprocess.run([sys.executable,__file__,"guards",profile,str(guard_dir)],check=True,capture_output=True,text=True)
            info["guard_rejections"]=int(v.stdout.strip())
            info["CP0_exact"]=p.row_bytes(p.checkpoint(read(a)["state"],profile,read(cp(profile,0))["law"]))==cp(profile,0).read_bytes()
            try:fixture(profile);info["row_fixture"]=True
            except ValueError as e:info["row_fixture"]=False;info["row_error"]=str(e)
        except Exception as e:info["error"]=str(e)
    # G0 may not be promoted until guard, manifest and source audit is completed.
    results["G0"]=False
    results["status"]="partial_preflight_no_CI"
    save(out/"preflight.json",results)
    return results
def regression(profile,root,gate):
    """Only called after an independently verified G0 record is present.
    Existing transactional wrapper remains responsible for lock, commit, receipts and recovery.
    """
    g=read(gate)
    p.req(g.get("G0") is True and g.get("attempts")==0,"G0 not approved")
    c,cli,op,ref,l=bind(profile)
    root.mkdir();parent=root/"fresh.json";save(parent,op.envelope(c.initial(),l))
    check_cp(read(parent)["state"],profile,0)
    w=root/"world";op.create(parent,w,ref)
    oracle=indexes(profile);native=c.advance
    compare=root/"comparison";compare.mkdir()
    def wrapped(s,RBD,observed=False):
        n,r=native(s,RBD,observed=observed)
        k=n["epoch"];new=sha(p.row_bytes(r));projected=p.row_bytes(p.row(r,s,profile));h=sha(projected)
        if h!=oracle[k]:
            save(root/"mismatch.json",{"epoch":k,"actual":h,"expected":oracle[k]})
            (root/"mismatch-row.json").write_bytes(projected)
            raise ValueError("row projection mismatch")
        save(compare/f"{k:04d}.json",{"epoch":k,"actual_row_sha256":new,"projected_row_sha256":h})
        return n,r
    c.advance=wrapped
    for k in LIMITS[profile]:
        prior={x.name:sha(x.read_bytes()) for x in (w/"receipts").glob("*.json")}
        op.run(w,k,ref,root/f"attempts-{k}.json",False,observed=True)
        p.req(all(sha((w/"receipts"/n).read_bytes())==h for n,h in prior.items()),"prefix mutation")
        st,_,_=op.recover(w,ref);check_cp(st,profile,k)
        before=(w/"checkpoint.json").read_bytes()
        cli.inspect(st);p.req((w/"checkpoint.json").read_bytes()==before,"query mutation")
        save(root/f"CP{k}.json",op.envelope(st,l))
        p.req(sum(x.stat().st_size for x in root.rglob("*") if x.is_file())<=CAP,"retention")
    save(root/"result.json",{"status":"exact","attempts":LIMITS[profile][-1]})
def main():
    a=argparse.ArgumentParser();s=a.add_subparsers(dest="cmd",required=True)
    for name in ("fresh","regression","guards"):
        q=s.add_parser(name);q.add_argument("profile",choices=LIMITS);q.add_argument("out",type=pathlib.Path)
        if name=="regression":q.add_argument("--gate",type=pathlib.Path,required=True)
    q=s.add_parser("preflight");q.add_argument("out",type=pathlib.Path)
    x=a.parse_args()
    if x.cmd=="fresh":fresh(x.profile,x.out.resolve())
    elif x.cmd=="guards":print(guards(x.profile,x.out.resolve()))
    elif x.cmd=="preflight":print(json.dumps(preflight(x.out.resolve()),sort_keys=True))
    else:regression(x.profile,x.out.resolve(),x.gate.resolve())
if __name__=="__main__":main()
