"""W6.2 isolated configuration; original scientific CLI functions reused."""
import argparse, copy, importlib, json, os, pathlib
import wl_w12_cli as cli
ROOT=pathlib.Path(__file__).resolve().parents[1]
d=cli.d
a=argparse.ArgumentParser()
a.add_argument("--arm",choices=("bulk","thermal"),required=True)
sub=a.add_subparsers(dest="command",required=True)
p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true")
x=a.parse_args()
for key in ("checkpoint","output"):
    if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
os.chdir(ROOT)
model=ROOT/"experiments"/("wl_w73_thermal.py" if x.arm=="thermal" else "wl_w62_t_live.py")
original=ROOT/"experiments/wl_w62_t_live.py"
proto=ROOT/"research/P2/WL_W7_2_CONTRATO_Y_W7_3_PROTOCOLO.md"
transforms=ROOT/"research/P2/WL_W7_3_TRANSFORMS.json"
helper=ROOT/"experiments/wl_w73_heat.py"
d.req(d.blob(original)=="128a1fb89c82b6fb5ac02bdb54c27c05f4db0fda","parent model")
d.req(d.blob(proto)=="c89b742137bef255c52ce09af140399abfe6601f","protocol")
d.req(d.blob(ROOT/"experiments/wl_w12_cli.py")=="ef2bb9aa76a5e493c530e33973d7890f23006b2a","parent CLI")
d.req(d.blob(helper)=="fc2c0a8b146dc11dc062e6eb2ec14140156f042d","helper")
expected=original.read_text()
if x.arm=="thermal":
    for before,after in json.loads(transforms.read_text()):
        d.req(expected.count(before)==1,"unique transformation")
        expected=expected.replace(before,after)
d.req(model.read_text()==expected,"exact model")
m=importlib.import_module(model.stem);cli.m=d.m=m
m.configure_s(2606120921,17)
st=m.initial();oldparams=copy.deepcopy(m.PARAMS)
d.req(oldparams["theta"]==.8,"original theta")
Original=m.old.Model
class Native(Original):
    def __init__(self,ds,RBD):
        super().__init__(ds,RBD);d.req(self.of._theta==.8,"original theta");self.of._theta=1.;d.req(self.of._theta==1.,"native theta")
m.old.Model=Native;m.PARAMS["theta"]=1.
ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
d.req({**m.PARAMS,"theta":.8}==oldparams and m.initial()==st,"only theta changed")
d.req(m.C.sum()==225 and m.ACT.sum()==421 and m.GA.sum()==420 and m.AIR_DRY==135. and m.STEPS==480,"profile")
m.validate(st,0)
newlaw={"seed":2606120921,"params_sha256":ref["params_sha256"],"model_sha256":d.sha(model),"protocol_sha256":d.sha(proto),"mode":"active","K":m.K,"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":m.DT,"adapter_sha256":d.sha(pathlib.Path(__file__)),"parent_cli_sha256":d.sha(ROOT/"experiments/wl_w12_cli.py"),"source_sha256":d.sha(original),"transform_sha256":d.sha(transforms),"heat_sha256":d.sha(helper),"flow_sha256":d.sha(ROOT/"experiments/p6_horizon_r.py"),"limiter_sha256":d.sha(ROOT/"experiments/p6_limiter.py")}
cli.law=lambda r:newlaw
if x.command=="init":
    x.output.mkdir();d.checkpoint(x.output/"checkpoint.json",ref["state"],newlaw);d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",cli.inspect(ref["state"]))
elif x.command=="inspect":
    st,_=cli.load(x.checkpoint,ref);print(json.dumps(cli.inspect(st),sort_keys=True,allow_nan=False))
else:cli.advance(x.checkpoint,x.output,x.steps,x.observe,ref)
