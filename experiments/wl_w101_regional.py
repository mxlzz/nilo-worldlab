"""W10.1: finite receptor initial condition, unchanged W9.1 no-rain physics."""
import argparse,copy,inspect,json,math,pathlib,statistics
import wl_w91_event as event
import wl_w91_archive as archive
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROTOCOL=ROOT/"research/P2/WL_W10_0_SELECCION_Y_W10_1_PROTOCOLO.md"
HIST=ROOT/"evidence/W9/W9_1/control-init/reference.json"
req=event.req
def partition(p):
    nx=p["shape"][1];core=set(p["core"]);D={i for i in core if i//nx<=4};U=core-D
    cuts=[l for l,(a,b,v) in enumerate(zip(p["tail"],p["head"],p["active_surface"])) if v and ((a in D and b in U) or (b in D and a in U))]
    outer=[l for l,(a,b,v) in enumerate(zip(p["tail"],p["head"],p["active_surface"])) if v and ((a in core)!=(b in core))]
    req(len(D)==60 and len(U)==165 and cuts==list(range(149,164)) and outer==[24],"partition")
    req(all(p["active_gw"][l] for l in cuts) and not p["active_gw"][24],"groundwater partition")
    req({frozenset((p["tail"][l],p["head"][l])) for l in cuts}=={frozenset((4*nx+j,5*nx+j)) for j in range(1,16)},"raster cut")
    req(any(i in D for i in (p["tail"][24],p["head"][24])),"external receiver")
    return sorted(D),sorted(U),cuts
def geometry(ref):
    p,s=ref["params"],ref["state"];D,U,cuts=partition(p);A=p["A_m2"]
    z=[sum(s["Mu"][i]+s["Ms"][i])/((1-p["phi"])*A) if i in p["core"] else p["z0"][i] for i in range(len(p["z0"]))]
    pairs=[(a,b) if a in U else (b,a) for a,b in ((p["tail"][l],p["head"][l]) for l in cuts)]
    stage=statistics.median(z[u]+s["H"][u]/A for u,d in pairs)+.02
    new=s["H"].copy()
    for i in D:new[i]=max(new[i],A*(stage-z[i]))
    delta=math.fsum(new[i]-s["H"][i] for i in D)
    grads=[[l,z[u]+s["H"][u]/A-z[d]-s["H"][d]/A,z[u]+new[u]/A-z[d]-new[d]/A] for l,(u,d) in zip(cuts,pairs)]
    req(abs(stage-1.421342272689478)<=1e-10 and abs(delta-21.294810911597313)<=1e-8 and sum(new[i]>s["H"][i] for i in D)==41,"geometric oracle")
    req(all(g[1]>0 and g[2]<0 for g in grads if g[0] in (151,152)),"initial gradient oracle")
    return {"D":D,"U":U,"cuts":cuts,"stage_m":stage,"extra_m3":delta,"gradients":grads},new
def configure(arm):
    req(arm in ("L","R"),"arm")
    cli,base,base_law,patches=event.configure("control");d,m=cli.d,cli.m
    req(d.blob(PROTOCOL)=="675e74893a46b34b4a400cd730c1e4ac4444119e" and d.blob(ROOT/"experiments/wl_w91_event.py")=="7afeaf6c55861e6054a2e5ff331c7b37f9061651","source pins")
    req(base==d.read(HIST) and m.digest(base_law)=="ac784107733fde07e4582fdf20ac5724e38d5f4fe9b1147778088b94314fefa0","historical control")
    g,new=geometry(base)
    original=m.initial
    def initial(mode="active"):
        s=original(mode)
        if arm=="R":
            for i in g["D"]:
                delta=new[i]-s["H"][i]
                s["H"][i]=new[i];s["E"][i]+=m.CW*delta*(300-m.TR)
        return s
    m.initial=initial
    st=m.initial();p=copy.deepcopy(base["params"])
    p["regional"]={"arm":arm,"D":g["D"],"U":g["U"],"cuts":g["cuts"],"stage_m":g["stage_m"],"extra_m3":g["extra_m3"] if arm=="R" else 0.,"init":"finite H/E receptor at 300K; no boundary source"}
    m.PARAMS=p
    ref={"state":st,"params":p,"owner":m.digest(st),"params_sha256":m.digest(p)}
    law={**base_law,"params_sha256":ref["params_sha256"],"parent_owner":ref["owner"],"protocol_sha256":d.sha(PROTOCOL),"regional_adapter_sha256":d.sha(pathlib.Path(__file__)),"arm":arm,"base_law_sha256":m.digest(base_law)}
    cli.law=lambda _:law
    req(m.initial()==st and (arm!="L" or st==base["state"]),"initial identity")
    m.validate(st,0)
    return cli,ref,law,g
def audit_global():
    # Reuse independent W1.4 all-row auditor; only calendar and horizon changes.
    import importlib,sys
    argv=sys.argv[:]
    try:
        sys.argv=["wl_w14_smoke.py","audit",".","2606120901"]
        sm=importlib.import_module("wl_w14_smoke")
    finally:sys.argv=argv
    src=inspect.getsource(sm.audit);dst=src
    changes=(
        ("def audit(ref,folders,parent=None,control=False,end=480):","def audit(ref,folders,parent=None,control=False,end=240):"),
        ('full,rem=divmod(step,240);rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)',"rain=0."),
        ('sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)', 'sw=step*.8*600*p["A_m2"]*p["dt_s"]*len(core)'),
        ('req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")','req(abs(l["rain"]-rain)<=1e-10 and abs(l["rain_J"])<=.001 and abs(met["rain_m3"])<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")'),
        ('req(step==end and all((c["solid"]==0. if control else c["solid"]>1e-9) and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"activity")','req(step==end and len(cy)==1 and not control,"complete active horizon");activity={"solid":cy[0]["solid"]>1e-9,"gw":cy[0]["gw"]>1e-8,"evap":cy[0]["evap"]>1e-5,"sw":abs(cy[0]["sw"]-10368000)<=1e-6}'),
        ('req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")','activity["finite_feedback"]=best>=10 and old["air"]["vapor_kg"]>0'),
        ('req((moved_up<=1e-12 and moved_down<=1e-12) if control else (cycle_up>1e-4 and cycle_down>1e-4),"layer activity")','activity["layer"]=cycle_up>1e-4 and cycle_down>1e-4'),
        ('return {"steps":step,"cycles":cy,','return {"activity":activity,"activity_pass":all(activity.values()),"steps":step,"cycles":cy,'))
    for old,new in changes:dst=event.replace_one(dst,old,new)
    env=sm.__dict__.copy();exec(compile(dst,"W10.1:audit","exec"),env)
    return env["audit"],event.diff(src,dst)
def main():
    a=argparse.ArgumentParser();a.add_argument("command",choices=("init","inspect","advance"));a.add_argument("--arm",required=True,choices=("L","R"));a.add_argument("--output",type=pathlib.Path);a.add_argument("--checkpoint",type=pathlib.Path);a.add_argument("--steps",type=int);a.add_argument("--observe",action="store_true");a.add_argument("--root",type=pathlib.Path);x=a.parse_args()
    cli,ref,law,g=configure(x.arm);d=cli.d
    if x.command=="init":
        out=x.output.resolve();out.mkdir();d.checkpoint(out/"checkpoint.json",ref["state"],law);d.write(out/"reference.json",ref);d.write(out/"geometry.json",g);d.write(out/"result.json",cli.inspect(ref["state"]))
    elif x.command=="inspect":
        st,_=cli.load(x.checkpoint.resolve(),ref);print(json.dumps(cli.inspect(st),sort_keys=True,allow_nan=False))
    else:
        root=x.root.resolve();folder=x.output.resolve()
        req(folder.parent==root and root.is_dir() and not folder.exists(),"campaign path")
        st,_=cli.load(x.checkpoint.resolve(),ref);req(0<x.steps<=240-st["epoch"],"campaign horizon")
        archive.CAP=100_000_000;archive.RESERVE=20_000_000
        archive.install(cli,root,folder)
        try:cli.advance(x.checkpoint.resolve(),folder,x.steps,x.observe,ref)
        finally:
            if folder.exists():archive.pack(folder,True)
        req(archive.size(root)<=archive.CAP,"retention cap")
if __name__=="__main__":main()
