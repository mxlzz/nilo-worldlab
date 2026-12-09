"""W0 reference CLI: unchanged CF02B law, finite profile. Run as one process per command."""
import argparse, os, pathlib, shutil, tempfile, sys, math
import wl_cf02b_driver as d
import wl_cf02b_stratified as m
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=pathlib.Path("evidence/P2/WL_CF_02B/live-run/retained")
ARCHIVE_LAW={"K":0.001,"dt_s":0.1,"mode":"active","model_sha256":"5b679a39c8bc39e80a00cb5fc1cb5d2e4d44729453ca66d4e6a8fd73a3a40b3f","params_sha256":"aab350f55987cd2e571a6083f3c6749b61ed441d7a31203cb62f06b1bd9d23b0","parent_epoch":240,"parent_owner":"598450085bb5be1803a0af66453349de26886afe3e6ae16472ccfda561684d47","protocol_sha256":"158112cc8794b9a13f18695ed332c49d76e0fd7ba08bd38e2ea26e4c4de1ca08","seed":26061208}
def configure():
    os.chdir(ROOT)
    p=BASE/"preflight.json"
    d.req(d.blob(p)=="17eeb2d12451118cd6170fcf668e297339df7356","preflight identity")
    ref=d.read(p);d.configure(ref)
    return ref
def load(p,ref):
    x=d.read(p);law=x["law"]
    d.req(law in (d.law(ref,ref["state"]),ARCHIVE_LAW),"unexpected law")
    d.req(x["epoch"]>=law["parent_epoch"],"parent epoch")
    return d.load(p,law,x["epoch"]),law
def inspect(st):
    h=m.digest(st);m.observe(st)
    Mu,Ms,U,S,H,E,q,hl,T,bal=m.validate(st)
    z=m.z(Mu,Ms)
    ans={"owner":h,"epoch":st["epoch"],"nominal_time_s":st["epoch"]*m.DT,"horizon":m.STEPS,"water_m3":{"surface":math.fsum(H),"upper":math.fsum(U),"lower":math.fsum(S)},"solid_class_m3":(Mu+Ms).sum(axis=0).tolist(),"temperature_K":[float(T[m.C].min()),float(T[m.C].max())],"elevation_m":[float(z[m.C].min()),float(z[m.C].max())],"ledger":st["ledger"].copy(),"residuals":bal}
    d.req(m.digest(st)==h,"query mutation");return ans
def advance(inp,out,n,observed,ref):
    st,l=load(inp,ref)
    d.req(0<n<=m.STEPS-st["epoch"],"step budget/horizon")
    out.mkdir()
    d.write(out/"attempts.json",{"attempts":0})
    shutil.copyfile(inp,out/"parent.json")
    d.checkpoint(out/"checkpoint.json",st,l)
    with tempfile.TemporaryDirectory(prefix="worldlab-w0-") as name:
        work=pathlib.Path(name)
        for rel in ("research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE"):
            src=ROOT/rel;dst=work/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if src.is_dir():shutil.copytree(src,dst)
            else:shutil.copy2(src,dst)
        provider=out/"provider";provider.mkdir()
        os.chdir(work)
        try:
            RBD=m.load_provider(provider)
            for i in range(n):
                d.write(out/"attempts.json",{"attempts":i+1})
                old=m.digest(st);k=st["epoch"]+1
                new,row=m.advance(st,RBD,observed=observed)
                d.req(row["before"]==old and row["owner"]==m.digest(new) and new["epoch"]==k,"step identity")
                d.write(out/f"row{k:04d}.json",row)
                d.checkpoint(out/"checkpoint.json",new,l)
                st=new
        finally:os.chdir(ROOT)
    d.write(out/"result.json",{"status":"passed",**inspect(st)})
def main():
    a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest="command",required=True)
    p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
    p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
    p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true")
    x=a.parse_args()
    for key in ("checkpoint","output"):
        if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
    ref=configure()
    if x.command=="init":
        x.output.mkdir();st=m.initial();d.req(st==ref["state"],"initial reference")
        d.checkpoint(x.output/"checkpoint.json",st,d.law(ref,st));d.write(x.output/"result.json",inspect(st))
    elif x.command=="inspect":
        import json
        st,_=load(x.checkpoint,ref);print(json.dumps(inspect(st),sort_keys=True,allow_nan=False))
    else:advance(x.checkpoint,x.output,x.steps,x.observe,ref)
if __name__=="__main__":main()
