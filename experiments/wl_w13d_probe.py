"""W1.3D: two isolated read-only hydraulic proposals; no physical advance."""
import hashlib, importlib, inspect, json, pathlib, sys, math
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]
label=sys.argv[1]
out=pathlib.Path(sys.argv[2]).resolve()
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def save(x):out.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
if label=="candidate":
    import wl_w13_cli as cli
    ref=cli.configure(2606120902,17);epoch=104
    expected="c8b65484b555ce3f7e40267c17697a3d49fec8c197fbc5fdcf93f51ff8726a7f"
    owner="15ef5ff41648aab8afeec63f2abfb06536d4bed0ffe5c5f8b298a8c7a811ed70"
elif label=="baseline":
    import wl_w22_cli as cli
    ref=cli.configure(2606120902);epoch=240
    expected="a704b5275a42e260a8b929704394176ee900a5775b1491a78b4b7847c1598ba4"
    owner="70af02af2f0c00b8fd3dc6866e70c147319c14b6b77b15cf6750daeb84d0c6c7"
else:raise ValueError("label")
m=cli.m
path=ROOT/"evidence/W1/W1_3"/label/"checkpoint.json"
req(sha(path)==expected,"checkpoint pin")
s=cli.d.load(path,cli.law(ref),epoch);req(m.digest(s)==owner,"owner")
ds=m.projection(s);hyd=m.old.Model(ds,None)
provider=importlib.import_module("landlab.components.overland_flow.generate_overland_flow_deAlmeida")
provider_path=pathlib.Path(inspect.getfile(provider))
req(blob(provider_path)=="bba5c4cabd60e099156437ebf4ecd63c138657cb","provider pin")
c=hyd.c;g=hyd.g;idx=int(np.flatnonzero(hyd.b)[0]);req(np.count_nonzero(hyd.b)==1 and idx==24,"boundary")
z=m.old.zphys(ds);h0=hyd.h.copy();q0=hyd.q.copy();hl0=hyd.of._h_links.copy()
par=np.asarray(g.parallel_links_at_link).copy();status=np.asarray(g.status_at_link).copy()
capture={};counts={};orig={}
def serial(x):
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    return x
def wrap(name):
    fn=getattr(provider,name);orig[name]=fn
    def wrapped(*args,**kwargs):
        counts[name]=counts.get(name,0)+1
        before=[serial(np.copy(x)) if isinstance(x,np.ndarray) else serial(x) for x in args]
        kw={k:serial(np.copy(v)) if isinstance(v,np.ndarray) else serial(v) for k,v in kwargs.items() if k!="out"}
        result=fn(*args,**kwargs)
        capture[name]={"args":before,"kwargs":kw,"result":serial(np.copy(result))}
        return result
    setattr(provider,name,wrapped)
for name in ("zero_out_dry_links","calc_weighted_mean_of_parallel_links","calc_discharge_at_links"):wrap(name)
limit=m.old.limit
def capture_limit(H,f,t,head,core,act):
    capture["limit"]={"raw_f":f.copy().tolist(),"raw_q":hyd.q.copy().tolist(),"h":hyd.h.copy().tolist(),"hl":hyd.of._h_links.copy().tolist()}
    counts["limit"]=counts.get("limit",0)+1
    return limit(H,f,t,head,core,act)
m.old.limit=capture_limit
reason=None;accepted=None
cfl=float(hyd.of.calc_time_step())
try:
    h,q,hl,u,prev,rr,export,inc,local=hyd.flow(epoch+1,False)
    accepted={"q":q.tolist(),"h":h.tolist(),"hl":hl.tolist(),"rr":rr,"out":export,"inc":inc,"local":local}
except ValueError as e:reason=str(e)
finally:
    m.old.limit=limit
    for name,fn in orig.items():setattr(provider,name,fn)
data={"case":label,"epoch":epoch,"owner":owner,"owner_after":m.digest(s),"checkpoint_sha256":sha(path),"provider_blob":blob(provider_path),"landlab":m.landlab.__version__,"cfl_s":cfl,"counts":counts,"reason":reason,"accepted":accepted,"capture":capture,"boundary_link":idx,"boundary_sign":int(hyd.b[idx]),"parallel_links":par.tolist(),"status_at_link":status.tolist(),"tail":hyd.t.tolist(),"head":hyd.hd.tolist(),"core":c.tolist(),"z":z.tolist(),"h_prev":h0.tolist(),"q_prev":q0.tolist(),"hl_prev":hl0.tolist()}
save(data)
req(m.digest(s)==owner and sha(path)==expected,"mutation")
req(cfl>=m.DT and counts=={name:1 for name in ("zero_out_dry_links","calc_weighted_mean_of_parallel_links","calc_discharge_at_links","limit")},"one proposal")
raw=np.asarray(capture["limit"]["raw_q"]);req(np.array_equal(raw,np.asarray(capture["calc_discharge_at_links"]["result"])),"proposal identity")
req(np.all(np.isfinite(raw)),"finite")
if label=="candidate":req(reason=="undeclared inflow" and raw[idx]*hyd.b[idx]<0 and accepted is None,"reproduce rejection")
else:req(reason is None and accepted is not None and accepted["inc"]==0 and raw[idx]*hyd.b[idx]>=0,"legal control")
