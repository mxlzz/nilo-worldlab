"""W9.1 isolated calendar and pinned adaptation. No physics in fixture."""
from fractions import Fraction
import argparse, copy, difflib, inspect, json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROTOCOL=ROOT/"research/P2/WL_W9_1_PROTOCOLO.md"
HIST=ROOT/"evidence/W1/W1_4/2606120901/candidate-init/reference.json"
PINS={"experiments/wl_w14_cli.py":"3a4342fcb540e0b46d6c432b731c28a036736de1","experiments/wl_w12_cli.py":"ef2bb9aa76a5e493c530e33973d7890f23006b2a","experiments/wl_w12_stratified.py":"3386caba9618002a135dfa404221b8d1d47b17c2","experiments/p6_horizon_r.py":"9cdd824bf9b0537a1f9ac50c6188e235260d077f","experiments/p6_limiter.py":"bd7c7cc30185430c5d9f65a129747034aaba1efd","experiments/wl_w14_smoke.py":"7da6ca1fc846d9dbc2ab4582ed4307dcedf52206","evidence/W1/W1_4/2606120901/candidate-init/reference.json":"e0e555bcfc9b73cc16a859a5e2898347840fc18d","research/P2/WL_W9_1_PROTOCOLO.md":"d6aa3d8712f5c62c7363053e2a1d38febc8ba35d"}
def req(ok,msg):
    if not ok:raise ValueError(msg)
def overlap(a,b,left,right):
    return max(0,min(b,right)-max(a,left))
def packet(scenario,a,b):
    """Exact interval integrals, ticks=0.1s; arbitrary ticks only for calendar tests."""
    req(scenario in ("event","control"),"scenario")
    req(type(a) is int and type(b) is int and 0<=a<=b<=2400,"calendar interval")
    wet=overlap(a,b,0,1200) if scenario=="event" else 0
    return Fraction(wet*9,5000),43200*(b-a)
def rate(scenario,k):
    req(type(k) is int and 1<=k<=2400,"calendar step")
    return float(packet(scenario,k-1,k)[0]/90)
def fixture():
    partitions=(list(range(2401)),[0,2400],[0,1,1199,1200,1201,2399,2400],list(range(0,2400,37))+[2400])
    n=0
    for scenario in ("event","control"):
        for edges in partitions:
            packets=[packet(scenario,a,b) for a,b in zip(edges,edges[1:])]
            req(sum(x[0] for x in packets)==(Fraction(54,25) if scenario=="event" else 0),"partition rain")
            req(sum(x[1] for x in packets)==103680000,"partition SW");n+=1
        for k in (0,1,1199,1200,1201,2399,2400):
            water,sw=packet(scenario,0,k)
            req(water==(Fraction(9,5000)*min(k,1200) if scenario=="event" else 0) and sw==43200*k,"prefix")
            if k: req(abs(rate(scenario,k)-(72/3.6e6 if scenario=="event" and k<=1200 else 0))<1e-18,"step rate")
            n+=1
    bad=0
    for args in (("event",-1,0),("event",0,2401),("event",5,4),("event",0.,1),("bad",0,1),("event",True,1)):
        try:packet(*args)
        except ValueError:bad+=1
        else:raise ValueError("accepted invalid interval")
    return {"status":"passed","checks":n,"rejections":bad,"physical_attempts":0}
def replace_one(src,old,new):
    req(src.count(old)==1,"source match: "+old)
    dst=src.replace(old,new,1)
    req(dst.count(new)==1 and dst.replace(new,old,1)==src,"inverse source match")
    return dst
def diff(src,dst):
    return "".join(difflib.unified_diff(src.splitlines(True),dst.splitlines(True),fromfile="historical",tofile="W9.1"))
def configure(scenario):
    import wl_w12_cli as cli
    m,d=cli.m,cli.d
    for path,blob in PINS.items():req(d.blob(ROOT/path)==blob,"source pin "+path)
    ref=cli.configure(2606120901,17)
    req(ref==d.read(ROOT/"evidence/W1/W1_2/candidate-init/reference.json"),"W1.2 reference")
    Original=m.old.Model
    class Native(Original):
        def __init__(self,ds,RBD):
            super().__init__(ds,RBD)
            req(self.of._theta==.8,"original theta")
            self.of._theta=1.
            req(self.of._theta==1.,"native theta")
    m.old.Model=Native
    m.PARAMS["theta"]=1.
    historical={**ref,"params":copy.deepcopy(m.PARAMS),"params_sha256":m.digest(m.PARAMS)}
    req(historical==d.read(HIST) and m.initial()==historical["state"],"W1.4 exact init")
    req(m.DT==.1 and m.A==4. and len(historical["params"]["core"])==225,"physical scale")
    patches={}
    for name,old,new in (
        ("advance","if phase(k)<=120:sw[C]=.8*600.*A*DT","if 1<=k<=2400:sw[C]=.8*600.*A*DT"),
        ("validate",'expected_sw=((k//240*120+min(k%240,120))*.8*600.*A*DT*int(C.sum())) if s["mode"]=="active" else 0.','expected_sw=43200*k if s["mode"]=="active" else 0.')):
        src=inspect.getsource(getattr(m,name));dst=replace_one(src,old,new)
        exec(compile(dst,"W9.1:"+name,"exec"),m.__dict__)
        patches[name]=diff(src,dst)
    m.old.rate=lambda mode,k:rate(scenario,k)
    m.rain_total=lambda mode,k:float(packet(scenario,0,k)[0])
    m.STEPS=2400;m.MID=1200
    p=copy.deepcopy(historical["params"])
    p.update(steps=2400,mid=1200,rain_schedule={"scenario":scenario,"tick_s":.1,"event_ticks":[0,1200],"event_mm_h":72 if scenario=="event" else 0,"end_tick":2400})
    p["external"]["active"]="SW 480 W/m2 throughout [0,240)s; LW prescribed; sensible/vapor internal"
    normalized=copy.deepcopy(p)
    for key in ("steps","mid","rain_schedule","external"):normalized[key]=historical["params"][key]
    req(normalized==historical["params"] and {k:v for k,v in p["external"].items() if k!="active"}=={k:v for k,v in historical["params"]["external"].items() if k!="active"},"metadata only")
    m.PARAMS=p
    ref={**historical,"params":p,"params_sha256":m.digest(p)}
    req(m.initial()==historical["state"] and m.digest(m.initial())==historical["owner"],"same owner")
    law={**cli.law(ref),"scenario":scenario,"protocol_sha256":d.sha(PROTOCOL),"adapter_sha256":d.sha(pathlib.Path(__file__)),"pins":PINS,"horizon":2400}
    cli.law=lambda r:law
    m.validate(ref["state"],0)
    return cli,ref,law,patches
def auditor(scenario):
    # Import historical helper only after providing its required argv; no historical main invoked.
    import importlib
    previous=sys.argv[:]
    try:
        sys.argv=["wl_w14_smoke.py","audit",".","2606120901"]
        sm=importlib.import_module("wl_w14_smoke")
    finally:sys.argv=previous
    src=inspect.getsource(sm.audit);dst=src
    replacements=(
        ("def audit(ref,folders,parent=None,control=False,end=480):","def audit(ref,folders,parent=None,control=False,end=2400):"),
        ("(end-first+239)//240","(end-first+1199)//1200"),
        ("full,rem=divmod(step,240);rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p[\"dt_s\"]*p[\"A_m2\"]*len(core)","rain=(72*min(step,1200) if EVENT else 0)/3.6e6*p[\"dt_s\"]*p[\"A_m2\"]*len(core)"),
        ("sw=(full*120+min(rem,120))*.8*600*p[\"A_m2\"]*p[\"dt_s\"]*len(core)","sw=step*.8*600*p[\"A_m2\"]*p[\"dt_s\"]*len(core)"),
        ('req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")','req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6 and abs(l["rain_J"]-rain*p["CW"]*(300-p["TR"]))<=.001 and abs(met["rain_m3"]-(.0018 if EVENT and step<=1200 else 0.))<=1e-10,"forcing")'),
        ("(step-first-1)//240","(step-first-1)//1200"),
        ("if step<=240:cycle_up+=max(x,0.);cycle_down+=max(-x,0.)","if step<=1200:cycle_up+=max(x,0.);cycle_down+=max(-x,0.)"),
        ('req(step==end and all((c["solid"]==0. if control else c["solid"]>1e-9) and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"activity")','req(step==end and not control and len(cy)==2,"complete active horizon");activity={"solid":math.fsum(c["solid"] for c in cy)>1e-9,"gw":math.fsum(c["gw"] for c in cy)>1e-8,"evap":math.fsum(c["evap"] for c in cy)>1e-5,"sw":all(abs(c["sw"]-51840000)<=1e-6 for c in cy)}'),
        ('req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")','activity["finite_feedback"]=best>=10 and old["air"]["vapor_kg"]>0'),
        ('req((moved_up<=1e-12 and moved_down<=1e-12) if control else (cycle_up>1e-4 and cycle_down>1e-4),"layer activity")','activity["layer"]=moved_up>1e-4 and moved_down>1e-4'),
        ('return {"steps":step,"cycles":cy,','return {"activity":activity,"activity_pass":all(activity.values()),"steps":step,"cycles":cy,'))
    # Last replacement contains a fragment present only once; all substitutions individually inverse-checked.
    for old,new in replacements:dst=replace_one(dst,old,new)
    env={**sm.__dict__,"EVENT":scenario=="event"}
    exec(compile(dst,"W9.1:audit","exec"),env)
    return env["audit"],sm.geom,diff(src,dst)
def main():
    a=argparse.ArgumentParser();a.add_argument("command",choices=("fixture","init","inspect","advance"));a.add_argument("--scenario",choices=("event","control"));a.add_argument("--checkpoint",type=pathlib.Path);a.add_argument("--output",type=pathlib.Path);a.add_argument("--steps",type=int);a.add_argument("--observe",action="store_true");a.add_argument("--campaign-root",type=pathlib.Path);x=a.parse_args()
    if x.command=="fixture":print(json.dumps(fixture(),sort_keys=True));return
    req(x.scenario is not None,"scenario required")
    cli,ref,law,patches=configure(x.scenario);d=cli.d
    if x.command=="init":
        x.output=x.output.resolve();x.output.mkdir()
        d.checkpoint(x.output/"checkpoint.json",ref["state"],law);d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",cli.inspect(ref["state"]))
        _,_,patch=auditor(x.scenario)
        d.write(x.output/"source-diffs.json",{**patches,"audit":patch})
    elif x.command=="inspect":
        st,_=cli.load(x.checkpoint.resolve(),ref);print(json.dumps(cli.inspect(st),sort_keys=True,allow_nan=False))
    else:
        import wl_w91_archive as archive
        root=x.campaign_root.resolve();folder=x.output.resolve()
        req(folder.parent==root and root.is_dir() and not folder.exists(),"campaign output")
        archive.install(cli,root,folder)
        try:cli.advance(x.checkpoint.resolve(),folder,x.steps,x.observe,ref)
        finally:
            if folder.exists():archive.pack(folder,True)
        req(archive.size(root)<=archive.CAP,"archive cap")
if __name__=="__main__":main()
