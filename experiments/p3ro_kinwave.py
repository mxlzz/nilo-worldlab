"""P3RO: isolated native module with explicit root tolerance; M ledger unchanged."""
import copy,hashlib,inspect,json,math,pathlib,resource,sys,time,traceback,importlib,importlib.util
import numpy as np
from landlab import RasterModelGrid,NodeStatus
from landlab.components import KinwaveImplicitOverlandFlow
from scipy.optimize import newton
import scipy.optimize
from importlib.metadata import version
A=4.;W=2.;S=.1;G=9.81;NU=1e-6;V="P3RO-v1"
MODES={}
for law,p,C in (("m",5/3,math.sqrt(S)/.03),("l",3.,G*S/(3*NU))):
    for name,h in (("sub",.5e-6),("micro",28.5e-6),("high",100e-6)):
        for dtname,dt in (("1",1.),("01",.1)):
            MODES[f"{law}_{name}_{dtname}"]=(p,C,h,dt,True)
MODES["dry"]=(3.,G*S/(3*NU),0.,1.,True)
MODES["closed"]=(3.,G*S/(3*NU),28.5e-6,1.,False)
FINE="l_micro_01";MID=600;END=1200
def req(ok,m):
    if not bool(ok):raise ValueError(m)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
CANON=importlib.import_module(KinwaveImplicitOverlandFlow.__module__)
PRIVATE=None;LAST_ROOT=[]
def source_blob(fn):
    raw=pathlib.Path(inspect.getsourcefile(fn)).read_bytes()
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
def tight(func,x0,*args,**kwargs):
    aa,w,cc,p,ee=kwargs["args"]
    rec={"x0":float(x0),"args":[float(v) for v in (aa,w,cc,p,ee)],"tol":1e-14}
    LAST_ROOT.append(rec)
    req(w==1. and len(LAST_ROOT)==1,"root contract")
    x=newton(func,x0,*args,tol=1e-14,**kwargs)
    rec.update(root=float(x),residual_m3=float(abs(A*func(x,aa,w,cc,p,ee))))
    req(math.isfinite(x) and x>=0 and rec["residual_m3"]<=1e-12,"root residual")
    return x
def private_class():
    global PRIVATE
    if PRIVATE is None:
        req(version("landlab")=="2.11.0" and version("scipy")=="1.18.1","versions")
        req(source_blob(KinwaveImplicitOverlandFlow)=="e81230cd19e800aac8e3983c711343c37d673859" and source_blob(newton)=="e05c6cd033fda83db120f5db1bbc24c777f3949f","source")
        spec=importlib.util.spec_from_file_location("_worldlab_p3ro_kinwave",inspect.getsourcefile(KinwaveImplicitOverlandFlow))
        module=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=module
        try:
            spec.loader.exec_module(module)
            cls=module.KinwaveImplicitOverlandFlow
            req(cls is not KinwaveImplicitOverlandFlow and cls._info==KinwaveImplicitOverlandFlow._info and cls._name==KinwaveImplicitOverlandFlow._name,"class metadata")
            req(module.newton is newton and cls.run_one_step.__globals__ is module.__dict__,"module identity")
            module.newton=tight
            PRIVATE=module
        except Exception:
            sys.modules.pop(spec.name,None);raise
    check_isolation()
    return PRIVATE.KinwaveImplicitOverlandFlow
def check_isolation():
    req(PRIVATE is not None and PRIVATE is not CANON and PRIVATE.newton is tight and CANON.newton is newton and scipy.optimize.newton is newton and KinwaveImplicitOverlandFlow.run_one_step.__globals__ is CANON.__dict__ and PRIVATE.KinwaveImplicitOverlandFlow.run_one_step.__globals__ is PRIVATE.__dict__,"isolation")
def isolation():
    check_isolation()
    return {"private_distinct":PRIVATE is not CANON,"canonical_intact":CANON.newton is newton,"scipy_intact":scipy.optimize.newton is newton,"private_tolerance":1e-14,"source_blob":source_blob(KinwaveImplicitOverlandFlow),"scipy_blob":source_blob(newton),"private_class":PRIVATE.KinwaveImplicitOverlandFlow.__module__,"canonical_class":KinwaveImplicitOverlandFlow.__module__}
def safe(x):
    if isinstance(x,float) and not math.isfinite(x):return repr(x)
    if isinstance(x,list):return [safe(v) for v in x]
    if isinstance(x,dict):return {k:safe(v) for k,v in x.items()}
    return x
def initial(mode):
    p,C,h,dt,opened=MODES[mode]
    return {"schema":V,"mode":mode,"step":0,"H":A*h,"out":0.}
def validate(s,mode):
    p,C,h,dt,opened=MODES[mode]
    req(set(s)==set(initial(mode)) and s["schema"]==V and s["mode"]==mode,"schema")
    req(type(s["step"])==int and 0<=s["step"]<=round(120/dt),"epoch")
    req(all(math.isfinite(s[k]) and s[k]>=0 for k in ("H","out")),"bounds")
    req(abs(s["H"]+s["out"]-A*h)<=1e-10,"ledger")
class Model:
    def __init__(self,mode,cls=None):
        self.cls=private_class() if cls is None else cls
        self.is_private=self.cls is not KinwaveImplicitOverlandFlow;self.pending={}
        self.mode=mode;self.p,self.C,self.h0,self.dt,self.opened=MODES[mode]
        self.g=RasterModelGrid((3,3),xy_spacing=2.)
        self.g.set_closed_boundaries_at_grid_edges(True,True,True,True)
        if self.opened:self.g.status_at_node[1]=NodeStatus.FIXED_VALUE
        self.g.at_node["topographic__elevation"]=1.+S*self.g.node_y
        self.k=self.cls(self.g,runoff_rate=0.,roughness=math.sqrt(S)/self.C,changing_topo=False,depth_exp=self.p,weight=1.)
        req(self.g.core_nodes.tolist()==[4] and self.g.area_of_cell.tolist()==[A],"geometry")
    def advance(self,s,observed=False):
        validate(s,self.mode);old=digest(s);H=s["H"];dt=self.dt
        if observed:
            clone=copy.deepcopy(s);clone["H"]=-1.;req(digest(s)==old,"observation")
        depth=self.g.at_node["surface_water__depth"];depth[:]=0.;depth[4]=H/A
        check_isolation();LAST_ROOT.clear();self.pending={"state_before":copy.deepcopy(s),"private":self.is_private}
        try:self.k.run_one_step(dt)
        except Exception:
            self.pending.update(depth=depth.tolist(),inflow=self.g.at_node["surface_water_inflow__discharge"].tolist(),root=copy.deepcopy(LAST_ROOT));raise
        inflow=self.g.at_node["surface_water_inflow__discharge"].copy()
        native=float(depth[4]);q=float(inflow[1]);alpha=float(self.k._alpha[4]);gw=float(self.k._grad_width_sum[4])
        rec=self.g.at_node["flow__receiver_node"][4];prop=self.k._flow_accum.flow_director._proportions[4]
        self.pending.update(native_h=native,q_out_m3_s=q,alpha=alpha,grad_width_sum=gw,receiver=rec.tolist(),proportion=prop.tolist(),depth=depth.tolist(),halo_inflow=inflow.tolist(),root=copy.deepcopy(LAST_ROOT),native_residual_m3=abs(native*A-(H-q*dt)))
        check_isolation()
        if self.is_private:req(len(LAST_ROOT)==1 and LAST_ROOT[0]["root"]==native,"root identity")
        if self.opened:
            req(np.count_nonzero(prop)==1 and np.array_equal(rec[prop>0],np.array([1])) and prop[prop>0][0]==1.,"routing")
            req(abs(gw-W*math.sqrt(S))<=1e-12 and abs(alpha-dt*W*self.C/A)<=1e-10*max(1.,abs(alpha)),"geometry cache")
        else:req(gw==alpha==0.,"closed routing")
        req(np.isfinite(depth).all() and np.isfinite(inflow).all() and native>=0 and q>=0,"native finite")
        req(np.all(depth[np.arange(9)!=4]==0.) and np.all(inflow[np.arange(9)!=1]==0.),"halo/inflow")
        flux=q*dt;req(flux<=H,"overdraw")
        Hn=H-flux;res=abs(native*A-Hn)
        law=W*self.C*native**self.p if self.opened else 0.
        req(res<=1e-12 and abs(q-law)<=max(1e-18,1e-10*q),"native continuity/constitutive")
        ns={"schema":V,"mode":self.mode,"step":s["step"]+1,"H":Hn,"out":s["out"]+flux}
        validate(ns,self.mode);req(digest(s)==old,"owner mutation")
        row={"step":ns["step"],"before":old,"owner":digest(ns),"state":ns,"native_h":native,"q_out_m3_s":q,"flux_m3":flux,"native_residual_m3":res,"alpha":alpha,"grad_width_sum":gw,"receiver":rec.tolist(),"proportion":prop.tolist(),"halo_inflow":inflow.tolist(),"native_depth":depth.tolist(),"root":copy.deepcopy(LAST_ROOT),"isolation":True}
        return ns,row
def evolve(mode,s,end,p,observed=False,cp=None):
    m=Model(mode);p.mkdir(parents=True,exist_ok=True);t=time.monotonic();start=s["step"];fp=None;count=0;maxres=0.
    try:
        while s["step"]<end:
            if count%200==0:
                if fp:fp.close()
                fp=(p/("rows-%06d.jsonl"%(s["step"]+1))).open("w")
            try:s,row=m.advance(s,observed)
            except Exception as e:
                write(p/"rejected.json",safe({"snapshot":m.pending,"error":repr(e),"traceback":traceback.format_exc()}));raise
            fp.write(json.dumps(row,separators=(",",":"),allow_nan=False)+"\n");fp.flush();count+=1
            maxres=max(maxres,row["native_residual_m3"])
            if cp and s["step"]==MID:write(cp,{"state":s,"sha256":digest(s)})
    finally:
        if fp:fp.close()
        stats={"start":start,"end":s["step"],"advances":count,"H":s["H"],"out":s["out"],"max_native_residual_m3":maxres,"wall_s":time.monotonic()-t}
        write(p/"result.json",{"state":s,"owner":digest(s),"stats":stats})
    return stats
def load(p):
    x=read(p);s=x["state"];req(set(x)=={"state","sha256"} and x["sha256"]==digest(s),"hash")
    req(s["step"]==MID,"epoch");validate(s,FINE);return s
def preflight(p):
    private_class()
    results=[]
    for cls in (KinwaveImplicitOverlandFlow,PRIVATE.KinwaveImplicitOverlandFlow,KinwaveImplicitOverlandFlow):
        m=Model("m_micro_1",cls);s=initial("m_micro_1")
        try:m.advance(s);err=None
        except Exception as e:err=repr(e)
        results.append({"snapshot":safe(m.pending),"error":err,"owner_unchanged":s==initial("m_micro_1")})
        write(p/"preflight.json",{"calls":results,"isolation":isolation()})
    a,b,c=results
    req(a==c and a["error"]=="ValueError('native continuity/constitutive')" and a["snapshot"]["native_residual_m3"]>1e-12 and abs(a["snapshot"]["q_out_m3_s"]-W*C_M*a["snapshot"]["native_h"]**(5/3))<=1e-18,"canonical control")
    req(b["error"] is None and b["snapshot"]["native_residual_m3"]<=1e-12 and abs(b["snapshot"]["native_h"]-2.8360988406988383e-5)<=1e-14 and all(x["owner_unchanged"] for x in results),"private preflight")
    return isolation()
C_M=math.sqrt(S)/.03
def produce(p):
    p.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"status":"running","cases":{}}
    try:
        req(version("landlab")=="2.11.0","version")
        raw=pathlib.Path(inspect.getsourcefile(KinwaveImplicitOverlandFlow)).read_bytes()
        sha=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        r["source_blob"]=sha;req(sha=="e81230cd19e800aac8e3983c711343c37d673859","source")
        r["isolation"]=preflight(p)
        for mode,params in MODES.items():
            r["cases"][mode]=evolve(mode,initial(mode),round(120/params[3]),p/mode,cp=p/"checkpoint.json" if mode==FINE else None)
        r["cases"]["observed"]=evolve(FINE,load(p/"checkpoint.json"),MID+10,p/"observed",True)
        r["isolation_final"]=isolation();r["status"]="producer_complete"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(p/"summary.json",r);print(json.dumps(r),flush=True);return int(r["status"]!="producer_complete")
def consume(cp,p):
    p.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);bad=[]
    for key in ("hash","epoch","schema","stock"):
        x=copy.deepcopy(o)
        if key=="hash":x["sha256"]="0"*64
        elif key=="epoch":x["state"]["step"]=MID-1
        elif key=="schema":x["state"]["schema"]="bad"
        else:x["state"]["H"]=-1.
        if key!="hash":x["sha256"]=digest(x["state"])
        path=p/("bad-"+key+".json");write(path,x)
        try:load(path)
        except ValueError:bad.append(key)
        else:raise ValueError("corruption accepted "+key)
    private_class();before=isolation();stats=evolve(FINE,s,END,p/"suffix");write(p/"summary.json",{"rejected":bad,"stats":stats,"isolation":before,"isolation_final":isolation()});return 0
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
