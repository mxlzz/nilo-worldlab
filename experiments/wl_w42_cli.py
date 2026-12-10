"""W4 scale reference CLI: W3 physics unchanged, profiling optional. Run as one process per command."""
import argparse, os, pathlib, shutil, tempfile, sys, math
import wl_cf02b_driver as d
import wl_w42_stratified as m
import ast,time,statistics
d.m=m
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=pathlib.Path("evidence/W3/W3_1/init/reference.json")
MODEL=pathlib.Path("experiments/wl_w42_stratified.py")
PROTOCOL=pathlib.Path("research/P2/WL_W4_2_PROTOCOLO.md")
def law(ref):
    return {"seed":ref["params"]["seed"],"params_sha256":ref["params_sha256"],"model_sha256":d.sha(MODEL),"protocol_sha256":d.sha(PROTOCOL),"mode":"active","K":m.K,"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":m.DT}
def configure(seed,size):
    os.chdir(ROOT)
    for name,h in (("wl_w2_stratified.py","2d93ef96b8fa78ae6c6a37d0ad2b28caa9cf6b6a"),("wl_w4_stratified.py","dc1abb65162215d4ab8db8c4f74b742e7f1564fb"),("wl_w2_layer.py","e72d1ecbae9987e21a8b20871c7a483b81c60cee"),("p4ra_moisture.py","c5ef69f4baab8aef23e5a1b81ad1344b8172e960"),("p4rb_interface.py","3c0ce103852153854ee06c389a1e968284a08c8b")):
        d.req(d.blob(pathlib.Path("experiments")/name)==h,"source pin "+name)
    old=pathlib.Path("experiments/wl_w2_stratified.py").read_text()
    scale=pathlib.Path("experiments/wl_w4_stratified.py").read_text()
    expected=old[:old.index("def configure_s")]+scale[scale.index("def configure_s"):].replace('VERSION="W3-S-v1"','VERSION="W2-S-v1"')+"\n"+old[old.index('    PARAMS["layer_rule"]'):]
    d.req(MODEL.read_text()==expected,"exact configuration transformation")
    base=pathlib.Path("evidence/W2/W2_1/init/reference.json" if size==17 else "evidence/W4/W4_1/init47/reference.json")
    d.req(d.blob(base)==("3bb37d09b35337a284f4796cf90330bf7a1ec44f" if size==17 else "67fce13c826ce80e9daa68921a0948cb92b7302c"),"initial pin")
    m.configure_s(seed,size);st=m.initial();orig=d.read(base)
    ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
    if size==17:d.req(ref==orig,"W2 initial identity")
    else:
        d.req({**st,"schema":orig["state"]["schema"]}==orig["state"],"W4 scale initial identity")
        p={k:v for k,v in m.PARAMS.items() if k!="layer_rule"};p["schema"]=orig["params"]["schema"]
        d.req(p==orig["params"],"W4 scale params identity")
        d.req(m.C.sum()==2025 and m.AIR_DRY==1215.,"scale geometry")
    m.validate(st,0);return ref

class Profiler:
    # exclusive elapsed wall time; nested wrapped functions subtract their time from parents.
    def __init__(self):self.stack=[];self.totals={}
    def wrap(self,obj,name,label):
        fn=getattr(obj,name)
        def measured(*args,**kwargs):
            self.stack.append([time.perf_counter(),0.])
            try:return fn(*args,**kwargs)
            finally:
                t,child=self.stack.pop();elapsed=time.perf_counter()-t
                self.totals[label]=self.totals.get(label,0.)+max(0.,elapsed-child)
                if self.stack:self.stack[-1][1]+=elapsed
        setattr(obj,name,measured)
    def install(self):
        for obj,name,label in ((m,"projection","projection"),(m.old.Model,"__init__","surface_setup"),(m.old.Model,"flow","surface_solver"),(m.old,"proposal","RBD"),(m.GroundwaterDupuitPercolator,"__init__","GDP_setup"),(m.GroundwaterDupuitPercolator,"run_one_step","GDP_solver"),(m.atm,"exchange","air_exchange"),(m,"validate","validation"),(m,"digest","digest"),(m,"mix","layer_mix")):self.wrap(obj,name,label)
def load(p,ref):
    x=d.read(p);return d.load(p,law(ref),x["epoch"]),law(ref)
def inspect(st):
    h=m.digest(st);m.observe(st)
    Mu,Ms,U,S,H,E,q,hl,T,bal=m.validate(st)
    z=m.z(Mu,Ms)
    ans={"owner":h,"epoch":st["epoch"],"nominal_time_s":st["epoch"]*m.DT,"horizon":m.STEPS,"water_m3":{"surface":math.fsum(H),"upper":math.fsum(U),"lower":math.fsum(S)},"solid_class_m3":(Mu+Ms).sum(axis=0).tolist(),"temperature_K":[float(T[m.C].min()),float(T[m.C].max())],"elevation_m":[float(z[m.C].min()),float(z[m.C].max())],"ledger":st["ledger"].copy(),"air":st["air"].copy(),"internal":st["internal"].copy(),"residuals":bal}
    d.req(m.digest(st)==h,"query mutation");return ans
def advance(inp,out,n,observed,ref,profile=False):
    st,l=load(inp,ref)
    d.req(0<n<=m.STEPS-st["epoch"],"step budget/horizon")
    out.mkdir()
    d.write(out/"attempts.json",{"attempts":0})
    shutil.copyfile(inp,out/"parent.json")
    d.checkpoint(out/"checkpoint.json",st,l)
    prof=Profiler();timings=[]
    if profile:prof.install()
    with tempfile.TemporaryDirectory(prefix="worldlab-w4-") as name:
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
                prof.totals={};t=time.perf_counter()
                new,row=m.advance(st,RBD,observed=observed)
                elapsed=time.perf_counter()-t;parts=prof.totals.copy();t=time.perf_counter()
                d.req(row["before"]==old and row["owner"]==m.digest(new) and new["epoch"]==k,"step identity")
                d.write(out/f"row{k:04d}.json",row)
                d.checkpoint(out/"checkpoint.json",new,l)
                io=time.perf_counter()-t
                timings.append({"epoch":k,"advance_s":elapsed,"commit_s":io,"parts_s":parts})
                if profile:d.write(out/"timings.json",timings)
                st=new
        finally:os.chdir(ROOT)
    d.write(out/"result.json",{"status":"passed",**inspect(st)})
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--seed",type=int,required=True,choices=(2606120901,));a.add_argument("--size",type=int,required=True,choices=(17,47));sub=a.add_subparsers(dest="command",required=True)
    p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
    p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
    p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true");p.add_argument("--profile",action="store_true")
    x=a.parse_args()
    for key in ("checkpoint","output"):
        if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
    ref=configure(x.seed,x.size)
    if x.command=="init":
        x.output.mkdir();st=m.initial();d.req(st==ref["state"],"initial reference")
        d.checkpoint(x.output/"checkpoint.json",st,law(ref));d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",inspect(st))
    elif x.command=="inspect":
        import json
        st,_=load(x.checkpoint,ref);print(json.dumps(inspect(st),sort_keys=True,allow_nan=False))
    else:advance(x.checkpoint,x.output,x.steps,x.observe,ref,x.profile)
if __name__=="__main__":main()
