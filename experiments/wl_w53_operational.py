"""W5.3: exact W4.3 configuration, unchanged W5.2 operational functions."""
import argparse, pathlib, copy, json, importlib
import wl_w52_operational as op
ROOT=pathlib.Path(__file__).resolve().parents[1]
x=argparse.Namespace(seed=2606120901,regime="candidate")
if op.d.blob(ROOT/"experiments/wl_w43_cli.py")!="52222795e769b1f902a8f02d5a55ad361d2a6961" or op.d.blob(ROOT/"experiments/wl_w52_operational.py")!="9588e4de2bd369b09770a8a73f3429bc25f4b122":raise ValueError("parent pins")
name,model_pin,cli_pin={
    "baseline":("wl_w42_cli","592001f4e9afa6fb9454ee14caa8716cde42d089","5331ce4c26de2aa66a8d000e037c0303ae09c9c7"),
    "candidate":("wl_w12_cli","3386caba9618002a135dfa404221b8d1d47b17c2","ef2bb9aa76a5e493c530e33973d7890f23006b2a"),
}[x.regime]
cli=importlib.import_module(name);m=cli.m;d=cli.d
d.req(d.blob(ROOT/"experiments"/(name+".py"))==cli_pin and d.blob(ROOT/cli.MODEL)==model_pin,"parent source pins")
for n,h in (("wl_w42_stratified.py","592001f4e9afa6fb9454ee14caa8716cde42d089"),("wl_w12_stratified.py","3386caba9618002a135dfa404221b8d1d47b17c2"),("wl_w2_stratified.py","2d93ef96b8fa78ae6c6a37d0ad2b28caa9cf6b6a"),("wl_w4_stratified.py","dc1abb65162215d4ab8db8c4f74b742e7f1564fb"),("wl_w2_layer.py","e72d1ecbae9987e21a8b20871c7a483b81c60cee"),("p4ra_moisture.py","c5ef69f4baab8aef23e5a1b81ad1344b8172e960"),("p4rb_interface.py","3c0ce103852153854ee06c389a1e968284a08c8b"),("p6_horizon_r.py","9cdd824bf9b0537a1f9ac50c6188e235260d077f"),("p6_limiter.py","bd7c7cc30185430c5d9f65a129747034aaba1efd")):
    d.req(d.blob(ROOT/"experiments"/n)==h,"source pin "+n)
base=(ROOT/"experiments/wl_w42_stratified.py").read_text()
cand=(ROOT/"experiments/wl_w12_stratified.py").read_text()
d.req(base.split("def configure_s")[0]==cand.split("def configure_s")[0],"physical operator identity")
if x.regime=="baseline":
    ref=cli.configure(x.seed,47)
    historical=ROOT/"evidence/W4/W4_2/init47/reference.json"
    d.req(d.blob(historical)=="e7c3a54075c00e94923aba017a7be27f65617b7e" and ref==d.read(historical),"historical baseline identity")
else:
    import os
    os.chdir(ROOT)
    m.configure_s(x.seed,47)
    st=m.initial()
    ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
    m.validate(st,0)
d.req(m.C.sum()==2025 and m.AIR_DRY==1215.,"scale geometry")
oldlaw=cli.law(ref)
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
newlaw={**oldlaw,"params_sha256":ref["params_sha256"],"protocol_sha256":d.sha(ROOT/"research/P2/WL_W4_3_PROTOCOLO.md"),"adapter_sha256":d.sha(ROOT/"experiments/wl_w43_cli.py"),"parent_cli_sha256":d.sha(ROOT/"experiments"/(name+".py")),"flow_sha256":d.sha(ROOT/"experiments/p6_horizon_r.py"),"limiter_sha256":d.sha(ROOT/"experiments/p6_limiter.py")}
cli.law=lambda r:newlaw

d.m=m
op.c,op.d,op.m=cli,d,m
def main():
    a=argparse.ArgumentParser(description=__doc__);s=a.add_subparsers(dest="command",required=True)
    p=s.add_parser("init");p.add_argument("parent",type=pathlib.Path);p.add_argument("workspace",type=pathlib.Path)
    p=s.add_parser("run");p.add_argument("workspace",type=pathlib.Path);p.add_argument("attempts",type=pathlib.Path);p.add_argument("--target",type=int,required=True);p.add_argument("--profile",action="store_true");p.add_argument("--observe",action="store_true");p.add_argument("--fault",choices=("before","after"));p.add_argument("--fault-epoch",type=int)
    p=s.add_parser("inspect");p.add_argument("workspace",type=pathlib.Path)
    p=s.add_parser("corrupt-test");p.add_argument("parent",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
    p=s.add_parser("advance");p.add_argument("parent",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--profile",action="store_true")
    v=a.parse_args()
    for key in ("workspace","parent","attempts","output"):
        if hasattr(v,key):setattr(v,key,getattr(v,key).resolve())
    if v.command=="init":op.create(v.parent,v.workspace,ref)
    elif v.command=="inspect":print(json.dumps(cli.inspect(cli.load(v.workspace/"checkpoint.json",ref)[0]),sort_keys=True,allow_nan=False))
    elif v.command=="corrupt-test":
        st,l=cli.load(v.parent,ref);print(json.dumps(d.corrupt(v.output,v.parent,l,st["epoch"])))
    elif v.command=="advance":cli.advance(v.parent,v.output,v.steps,False,ref,profile=v.profile)
    else:
        d.req((v.fault is None)==(v.fault_epoch is None),"fault specification")
        print(json.dumps(op.run(v.workspace,v.target,ref,v.attempts,v.profile,v.fault_epoch,v.fault,v.observe),sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
