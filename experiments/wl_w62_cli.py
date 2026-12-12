"""W6.2 isolated configuration; original scientific CLI functions reused."""
import argparse, copy, importlib, json, os, pathlib
import wl_w12_cli as cli
ROOT=pathlib.Path(__file__).resolve().parents[1]
d=cli.d
a=argparse.ArgumentParser()
a.add_argument("--arm",choices=("r_live","r_fixed","t_live","t_fixed"),required=True)
sub=a.add_subparsers(dest="command",required=True)
p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true")
x=a.parse_args()
for key in ("checkpoint","output"):
    if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
os.chdir(ROOT)
family=x.arm[0];fixed=x.arm.endswith("fixed")
source="wl_w22_stratified.py" if family=="r" else "wl_w12_stratified.py"
seed="2606120902" if family=="r" else "2606120901"
model=ROOT/"experiments"/("wl_w62_"+x.arm+".py")
original=ROOT/"experiments"/source
d.req(d.blob(original)==("c50e1d40bf80c869548ba5710e30483bf6a30b77" if family=="r" else "3386caba9618002a135dfa404221b8d1d47b17c2"),"parent model")
d.req(d.blob(ROOT/"experiments/wl_w12_cli.py")=="ef2bb9aa76a5e493c530e33973d7890f23006b2a","parent CLI")
expected=original.read_text().replace("seed=="+seed,"seed==2606120921")
if fixed:expected=expected.replace("accepted=raw*fac[src,None]","accepted=np.zeros_like(raw)").replace('VERSION="W2-S-v1"','VERSION="W62-'+family.upper()+'-NOS-v1"')
d.req(model.read_text()==expected,"exact transformation")
m=importlib.import_module("wl_w62_"+x.arm);cli.m=d.m=m
if family=="r":m.configure_s(2606120921)
else:m.configure_s(2606120921,17)
st=m.initial()
ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
if family=="t":
    oldparams=copy.deepcopy(ref["params"]);d.req(oldparams["theta"]==.8,"original theta")
    Original=m.old.Model
    class Native(Original):
        def __init__(self,ds,RBD):
            super().__init__(ds,RBD)
            d.req(self.of._theta==.8,"native original theta")
            self.of._theta=1.
            d.req(self.of._theta==1.,"native theta")
    m.old.Model=Native
    m.PARAMS["theta"]=1.
    ref={**ref,"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
    d.req({**ref["params"],"theta":.8}==oldparams and m.initial()==ref["state"],"only theta changed")
d.req(m.C.sum()==225 and m.AIR_DRY==135. and m.ACT.sum()==421 and m.STEPS==480,"profile")
m.validate(st,0)
newlaw={"seed":2606120921,"params_sha256":ref["params_sha256"],"model_sha256":d.sha(model),"protocol_sha256":d.sha(ROOT/"research/P2/WL_W6_2_PROTOCOLO.md"),"mode":"active","K":m.K,"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":m.DT,"adapter_sha256":d.sha(pathlib.Path(__file__)),"parent_cli_sha256":d.sha(ROOT/"experiments/wl_w12_cli.py"),"source_sha256":d.sha(original),"flow_sha256":d.sha(ROOT/"experiments/p6_horizon_r.py"),"limiter_sha256":d.sha(ROOT/"experiments/p6_limiter.py")}
cli.law=lambda r:newlaw
if x.command=="init":
    x.output.mkdir();d.checkpoint(x.output/"checkpoint.json",ref["state"],newlaw);d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",cli.inspect(ref["state"]))
elif x.command=="inspect":
    st,_=cli.load(x.checkpoint,ref);print(json.dumps(cli.inspect(st),sort_keys=True,allow_nan=False))
else:cli.advance(x.checkpoint,x.output,x.steps,x.observe,ref)
