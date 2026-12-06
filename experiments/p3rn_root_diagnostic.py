"""Eight isolated native calls; capture rejected state before any guard."""
import hashlib,inspect,importlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
from landlab import RasterModelGrid,NodeStatus
from landlab.components import KinwaveImplicitOverlandFlow
from scipy.optimize import newton,brentq
from importlib.metadata import version
A=4.;W=2.;S=.1;P=5/3;C=math.sqrt(S)/.03;DT=1.
FIX={"sub":(.5e-6,True),"micro":(28.5e-6,True),"dry":(0.,True),"closed":(28.5e-6,False)}
mod=importlib.import_module(KinwaveImplicitOverlandFlow.__module__)
def blob(fn):
    b=pathlib.Path(inspect.getsourcefile(fn)).read_bytes()
    return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def one(h,opened,tight):
    g=RasterModelGrid((3,3),xy_spacing=2.)
    g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    if opened:g.status_at_node[1]=NodeStatus.FIXED_VALUE
    g.at_node["topographic__elevation"]=1.+S*g.node_y
    k=KinwaveImplicitOverlandFlow(g,runoff_rate=0.,roughness=.03,changing_topo=False,depth_exp=P,weight=1.)
    depth=g.at_node["surface_water__depth"];depth[:]=0.;depth[4]=h
    orig=mod.newton;calls=[];row={"h0":h,"opened":opened,"tight":tight,"symbol_before":orig is newton}
    def wrapper(func,x0,*args,**kwargs):
        record={"x0":float(x0),"args":[float(v) for v in kwargs.get("args",())],"tol":1e-14}
        calls.append(record)
        ans=orig(func,x0,*args,tol=1e-14,**kwargs)
        record["root"]=float(ans);return ans
    try:
        if tight:mod.newton=wrapper
        k.run_one_step(DT)
        inflow=g.at_node["surface_water_inflow__discharge"].copy()
        hn=float(depth[4]);q=float(inflow[1]);alpha=float(k._alpha[4]);gw=float(k._grad_width_sum[4])
        rec=g.at_node["flow__receiver_node"][4];prop=k._flow_accum.flow_director._proportions[4]
        row.update(native_h=hn,q_out=q,alpha=alpha,grad_width_sum=gw,depth=depth.tolist(),inflow=inflow.tolist(),receiver=rec.tolist(),proportion=prop.tolist(),core=g.core_nodes.tolist(),area=g.area_of_cell.tolist(),root_args=[alpha,1.,h,P,0.],continuity_residual=abs(A*hn-(A*h-q*DT)),constitutive_residual=abs(q-(W*C*hn**P if opened else 0.)),root_residual=abs(A*(hn-h+alpha*hn**P)),H_after=A*h-q*DT)
    except Exception as e:row["error"]=repr(e);row["traceback"]=traceback.format_exc()
    finally:
        mod.newton=orig
        row["symbol_restored"]=mod.newton is newton;row["calls"]=calls
    return row
def reference(h,opened):
    alpha=DT*W*C/A if opened else 0.
    f=lambda x:x-h+alpha*x**P
    if h==0 or not opened:x=h
    else:x=brentq(f,0.,h,xtol=1e-18,rtol=4*np.finfo(float).eps)
    direct=newton(f,h)
    return {"h":float(x),"q":W*C*x**P if opened else 0.,"residual":abs(A*f(x)),"direct_default":float(direct),"direct_default_residual":abs(A*f(direct))}
def main(p):
    p.mkdir(parents=True,exist_ok=True);t=time.monotonic()
    out={"versions":{"landlab":version("landlab"),"scipy":version("scipy")},"blobs":{"landlab":blob(KinwaveImplicitOverlandFlow),"scipy":blob(newton)},"cases":{}}
    for name,(h,opened) in FIX.items():
        out["cases"][name]={"default":one(h,opened,False),"tight":one(h,opened,True)}
        try:out["cases"][name]["reference"]=reference(h,opened)
        except Exception as e:out["cases"][name]["reference"]={"error":repr(e)}
        (p/"partial.json").write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+"\n")
    out["wall_s"]=time.monotonic()-t;out["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (p/"result.json").write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps(out,allow_nan=False));return 0
if __name__=="__main__":sys.exit(main(pathlib.Path(sys.argv[1])))
