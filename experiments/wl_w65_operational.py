"""W6.5: exact W6.4-S live law; W5.2 operational wrapper unchanged."""
import wl_w52_operational as op
import argparse,copy,json,os,pathlib,traceback
import wl_w12_cli as cli
import wl_w64s_native as m
import wl_w64_gravity as grav
ROOT=pathlib.Path(__file__).resolve().parents[1];d=cli.d
x=argparse.Namespace(arm="live")
d.req(d.blob(ROOT/"experiments/wl_w64s_cli.py")=="b97e80c121ca84a8ddc9fbabcd90ebfa6b9c7885" and d.blob(ROOT/"experiments/wl_w52_operational.py")=="9588e4de2bd369b09770a8a73f3429bc25f4b122","adapter source pins")
os.chdir(ROOT)
model=ROOT/"experiments/wl_w64s_native.py";source=ROOT/"experiments/wl_w64r_native.py"
protocol=ROOT/"research/P2/WL_W6_4S_PROTOCOLO.md"
transforms=ROOT/"research/P2/WL_W6_4S_SOURCE_TRANSFORMS.json"
module=ROOT/"experiments/wl_w64_gravity.py"
for name,pin in (("wl_w64r_native.py","a342ce55191ea16393a39f973c2e51ebf1f76524"),("wl_w12_cli.py","ef2bb9aa76a5e493c530e33973d7890f23006b2a"),("wl_w2_layer.py","e72d1ecbae9987e21a8b20871c7a483b81c60cee"),("p4_energy.py","138748b56755f4aa826f6bd02152f14ce85e2238"),("p6_horizon_r.py","9cdd824bf9b0537a1f9ac50c6188e235260d077f"),("p6_limiter.py","bd7c7cc30185430c5d9f65a129747034aaba1efd")):
    d.req(d.blob(ROOT/"experiments"/name)==pin,"parent "+name)
d.req(d.blob(protocol)=="fb6a38a6f361a8b926eff8c50f8b70f3b17d6b6e","protocol pin")
transform=d.read(transforms);d.req(transform["parent"]==d.blob(source),"transform parent")
expected=source.read_text()
for old,new in transform["changes"]:
    d.req(expected.count(old)==1,"unique transform")
    expected=expected.replace(old,new)
d.req(expected==model.read_text(),"exact source transform")
cli.m=d.m=m
m.configure_s(2606120922,17)
# Independent discrete prefix forcing check.
for k in range(1,481):
    prefix=sum((720 if 61<=((j-1)%240+1)<=120 else 540 if 181<=((j-1)%240+1)<=240 else 0) for j in range(1,k+1))/3.6e6*.1*900
    d.req(abs(m.rain_total("active",k)-prefix)<=1e-12,"forcing prefix")
d.req(abs(m.rain_total("active",240)-1.89)<=1e-12 and abs((720/3.6e6-.0001)*6*900+(540/3.6e6-.0001)*6*900-.81)<=1e-12,"rain excess oracle")
Original=m.old.Model
class Native(Original):
    def __init__(self,ds,RBD):
        super().__init__(ds,RBD)
        d.req(self.of._theta==.8,"native original theta")
        self.of._theta=1.
        d.req(self.of._theta==1.,"native theta")
m.old.Model=Native
m.PARAMS["theta"]=1.
m.PARAMS["gravity"]={"enabled":x.arm=="live","angle_deg":30.,"g":9.81,"density":2650.,"eps_m":1e-6,"reserve_m3":1e-9,"max_sweeps":128,"order":["H0","H1","V0","V1"],"dry":"U=S=H=0 both endpoints","heat":"solid potential drop at receiver"}
d.req(m.C.sum()==225 and m.ACT.sum()==421 and m.STEPS==480,"profile")
groups=grav.pairs(m.SHAPE,m.C,m.TAIL,m.HEAD)
d.req(sum(map(len,groups))==420,"internal links")
st=m.initial();m.validate(st,0)
import math
d.req(all(v==0. for k in ("U","H") for v in st[k]),"dry upper and surface initial")
d.req(abs(math.fsum(st["S"])-57.6)<=1e-12 and sum(v>0 for v in st["S"])==105,"aquifer initial")
d.req(all(abs(st["S"][i]-(m.PHI*m.A*(.6*max(0,i//17-8)/7) if m.C[i] else 0.))<=1e-12 for i in range(len(st["S"]))),"aquifer formula")
ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
law={"seed":2606120922,"params_sha256":ref["params_sha256"],"model_sha256":d.sha(model),"protocol_sha256":d.sha(protocol),"mode":"active","K":m.K,"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":m.DT,"adapter_sha256":d.sha(ROOT/"experiments/wl_w64s_cli.py"),"gravity_sha256":d.sha(module),"parent_cli_sha256":d.sha(ROOT/"experiments/wl_w12_cli.py"),"source_sha256":d.sha(source),"transform_sha256":d.sha(transforms),"flow_sha256":d.sha(ROOT/"experiments/p6_horizon_r.py"),"limiter_sha256":d.sha(ROOT/"experiments/p6_limiter.py")}
cli.law=lambda _:law
native=m.advance
def advance(state,RBD,observed=False):
    import math,numpy as np
    p0=math.fsum(grav.potential(np.array(state["Mu"]),np.array(state["Ms"])))
    intermediate,row=native(state,RBD,observed=observed)
    try:
        final,report=grav.relax(intermediate,m.C,groups,x.arm=="live")
        m.validate(final,final["epoch"])
    except Exception as e:
        if hasattr(x,"output") and x.output.exists():
            d.write(x.output/"gravity-failure.json",{"epoch":intermediate["epoch"],"native_row":row,"error":str(e),"traceback":traceback.format_exc()})
        raise
    if observed:m.observe(final)
    report["dP_native"]=report["P_before"]-p0
    report["dP_gravity"]=report["P_after"]-report["P_before"]
    row["native_state"]=intermediate
    row["native_owner"]=row["owner"]
    row["state"]=final
    row["owner"]=m.digest(final)
    row["gravity"]=report
    return final,row
m.advance=advance

op.c,op.d,op.m=cli,d,m
d.req(op.c is cli and op.d is d and op.m is m and cli.m is m and d.m is m,"operational rebind identity")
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
