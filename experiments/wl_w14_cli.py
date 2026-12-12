"""W1.4 isolated adapter: reuse original CLI/physics, change only native theta."""
import argparse, pathlib, copy, json, importlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser(description=__doc__)
a.add_argument("--seed",type=int,choices=(2606120901,2606120902),required=True)
a.add_argument("--regime",choices=("baseline","candidate"),required=True)
sub=a.add_subparsers(dest="command",required=True)
p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true")
p=sub.add_parser("fork");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
x=a.parse_args()
for key in ("checkpoint","output"):
    if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
name,prefix,model_pin,cli_pin={
    (2606120901,"baseline"):("wl_w42_cli","W1_2/baseline-init","592001f4e9afa6fb9454ee14caa8716cde42d089","5331ce4c26de2aa66a8d000e037c0303ae09c9c7"),
    (2606120901,"candidate"):("wl_w12_cli","W1_2/candidate-init","3386caba9618002a135dfa404221b8d1d47b17c2","ef2bb9aa76a5e493c530e33973d7890f23006b2a"),
    (2606120902,"baseline"):("wl_w22_cli","W1_3/baseline-init","c50e1d40bf80c869548ba5710e30483bf6a30b77","24b8032b41a4f413cef583ddf97f931e52d1f003"),
    (2606120902,"candidate"):("wl_w13_cli","W1_3/candidate-init","9af77fb2280c3fa925bb98dba6e87afad5110f22","fde11ee1b4efbb3a6c8052842ed48840638edae3"),
}[(x.seed,x.regime)]
cli=importlib.import_module(name);m=cli.m;d=cli.d
d.req(d.blob(ROOT/"experiments"/(name+".py"))==cli_pin and d.blob(ROOT/cli.MODEL)==model_pin,"parent source pins")
d.req(d.blob(ROOT/"experiments/p6_horizon_r.py")=="9cdd824bf9b0537a1f9ac50c6188e235260d077f" and d.blob(ROOT/"experiments/p6_limiter.py")=="bd7c7cc30185430c5d9f65a129747034aaba1efd","flow/limit pins")
ref=cli.configure(x.seed) if name=="wl_w22_cli" else cli.configure(x.seed,17)
d.req(ref==d.read(ROOT/"evidence/W1"/prefix/"reference.json"),"historical reference identity")
oldlaw=cli.law(ref)
parent=None
if x.command=="fork":
    d.req(x.seed==2606120902,"fork seed")
    epoch=104 if x.regime=="candidate" else 240
    expected="c8b65484b555ce3f7e40267c17697a3d49fec8c197fbc5fdcf93f51ff8726a7f" if x.regime=="candidate" else "a704b5275a42e260a8b929704394176ee900a5775b1491a78b4b7847c1598ba4"
    d.req(d.sha(x.checkpoint)==expected,"fork parent pin")
    parent=d.load(x.checkpoint,oldlaw,epoch)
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
newlaw={**oldlaw,"params_sha256":ref["params_sha256"],"protocol_sha256":d.sha(ROOT/"research/P2/WL_W1_4_PROTOCOLO.md"),"adapter_sha256":d.sha(pathlib.Path(__file__)),"parent_cli_sha256":d.sha(ROOT/"experiments"/(name+".py")),"flow_sha256":d.sha(ROOT/"experiments/p6_horizon_r.py"),"limiter_sha256":d.sha(ROOT/"experiments/p6_limiter.py")}
if parent is not None:
    newlaw.update(parent_owner=m.digest(parent),parent_epoch=parent["epoch"])
cli.law=lambda r:newlaw
if x.command=="init":
    x.output.mkdir();d.checkpoint(x.output/"checkpoint.json",ref["state"],newlaw);d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",cli.inspect(ref["state"]))
elif x.command=="inspect":
    st,_=cli.load(x.checkpoint,ref);print(json.dumps(cli.inspect(st),sort_keys=True,allow_nan=False))
elif x.command=="advance":
    cli.advance(x.checkpoint,x.output,x.steps,x.observe,ref)
else:
    x.output.mkdir()
    import shutil
    shutil.copyfile(x.checkpoint,x.output/"historical.json")
    def reject(path,law,epoch):
        try:d.load(path,law,epoch)
        except ValueError as e:d.req(str(e)=="checkpoint law","rejection reason")
        else:raise ValueError("accepted foreign law")
    reject(x.checkpoint,newlaw,parent["epoch"])
    boundary=x.output/"boundary.json"
    d.checkpoint(boundary,parent,newlaw)
    d.req(d.load(boundary,newlaw,parent["epoch"])==parent,"fork owner identity")
    reject(boundary,oldlaw,parent["epoch"])
    fresh={**newlaw,"parent_owner":ref["owner"],"parent_epoch":0}
    reject(boundary,fresh,parent["epoch"])
    cli.advance(boundary,x.output/"step",1,False,ref)
    st=d.read(x.output/"step/checkpoint.json")["state"]
    link=int(next(i for i,v in enumerate(m.BSIGN) if v!=0))
    d.req(st["q"][link]*m.BSIGN[link]>0 if x.regime=="candidate" else st["q"][link]*m.BSIGN[link]>=0,"fork boundary direction")
    d.req(d.sha(x.checkpoint)==expected,"parent mutation")
    d.write(x.output/"result.json",{"status":"passed","parent_owner":m.digest(parent),"owner":m.digest(st),"epoch":st["epoch"],"q_boundary":st["q"][link],"sign":int(m.BSIGN[link]),"law":newlaw,"rejected":["old_by_new","new_by_old","fork_by_fresh"]})
