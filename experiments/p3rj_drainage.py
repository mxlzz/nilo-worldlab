"""P3RJ isolated native surface flux proposal, single conservative owner."""
import copy,hashlib,inspect,json,math,pathlib,resource,sys,time,traceback
from fractions import Fraction
import numpy as np
from landlab import RasterModelGrid,NodeStatus
from landlab.components import OverlandFlow
from importlib.metadata import version
V="P3RJ-v1"; DX=2.; A=4.; FILM=1e-8; SOURCE=.000114; N=25
MODES={"pulse01":(.1,True,True,0.),"pulse1":(1.,True,True,0.),"closed1":(1.,False,True,0.),"dry1":(1.,True,False,0.),"wet1":(1.,True,False,.04)}
def req(x,m):
    if not bool(x): raise ValueError(m)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def native(mode):
    dt,opened,pulse,wet=MODES[mode]
    g=RasterModelGrid((5,5),xy_spacing=DX)
    g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    if opened:g.status_at_node[2]=NodeStatus.FIXED_VALUE
    g.at_node["topographic__elevation"]=1.+.1*g.node_y
    g.at_node["surface_water__depth"]=np.zeros(N)
    of=OverlandFlow(g,h_init=FILM,alpha=.7,theta=.8,mannings_n=.03,g=9.81,steep_slopes=False,rainfall_intensity=0.)
    c=np.asarray(g.status_at_node)==NodeStatus.CORE
    t=np.asarray(g.node_at_link_tail);h=np.asarray(g.node_at_link_head)
    a=np.zeros(g.number_of_links,dtype=bool);a[g.active_links]=True
    b=c[t].astype(int)-c[h].astype(int);b[~a]=0
    req(c.sum()==9 and np.count_nonzero(b)==int(opened),"topology")
    return g,of,c,t,h,a,b
def initial(mode):
    dt,opened,pulse,wet=MODES[mode]
    H=[0.]*N;H[7]=wet
    return {"schema":V,"mode":mode,"step":0,"H":H,"q":[0.]*40,"hl":[FILM]*40,"source":0.,"out":0.}
def validate(s,mode,c,a):
    dt,opened,pulse,wet=MODES[mode]
    req(set(s)==set(initial(mode)) and s["schema"]==V and s["mode"]==mode,"schema")
    k=s["step"];req(type(k)==int and 0<=k<=round(120/dt),"epoch")
    H,q,hl=map(lambda n:np.asarray(s[n],float),("H","q","hl"))
    req(H.shape==(N,) and q.shape==hl.shape==(40,) and all(np.isfinite(x).all() for x in (H,q,hl)),"shape/finite")
    req(np.all(H>=0) and np.all(H[~c]==0) and np.all(q[~a]==0) and np.all(hl>=FILM) and np.all(hl[~a]==FILM),"bounds/cache")
    req(s["source"]==(SOURCE if pulse and k else 0.) and 0<=s["out"]<=wet+s["source"]+1e-10,"ledger")
    req(abs(math.fsum(H)+s["out"]-wet-s["source"])<=1e-10,"global")
    return H,q,hl
def sums(q,dt,t,h):
    f=q*DX*dt;src=np.where(f>=0,t,h);dst=np.where(f>=0,h,t)
    gross=np.zeros(N);inc=np.zeros(N);np.add.at(gross,src,np.abs(f));np.add.at(inc,dst,np.abs(f))
    exact=[Fraction(0) for _ in range(N)]
    for i,v in zip(src,f):exact[int(i)]+=Fraction(float(abs(v)))
    return f,src,gross,inc,exact
def accept(H,raw,dt,c,t,h,a):
    q=raw.copy()
    f0,src,gross,inc,ex=sums(q,dt,t,h)
    bad=(f0!=0)&(~c[src]);rejected=float(np.abs(f0[bad]).sum());q[bad]=0.
    f,src,gross,inc,ex=sums(q,dt,t,h);scale=np.ones(N)
    affected=[]
    for i in range(N):
        if gross[i]>H[i] or ex[i]>Fraction(float(H[i])):
            denom=max(float(gross[i]),float(ex[i]))
            scale[i]=max(0.,float(np.nextafter(H[i]/denom,0.)))
            affected.append(i)
    mask=np.isin(src,affected)&(f!=0);q[mask]=(f[mask]*scale[src[mask]])/(DX*dt)
    req(q[~(mask|bad)].tobytes()==raw[~(mask|bad)].tobytes(),"safe proposal identity")
    before=q.copy();corrections=0
    for i in affected:
        ix=np.flatnonzero((src==i)&(f!=0))
        def valid():
            vals=np.abs(q[ix]*DX*dt);fl=0.
            for v in vals:fl+=float(v)
            return fl<=H[i] and sum((Fraction(float(v)) for v in vals),Fraction(0))<=Fraction(float(H[i]))
        count=0
        while not valid():
            req(count<64,"roundtrip limit")
            j=ix[np.argmax(np.abs(q[ix]*DX*dt))]
            new=np.nextafter(q[j],0.);req(new!=q[j],"no decrement")
            q[j]=new;count+=1
        corrections+=count
    removed=float(np.abs(q*DX*dt-before*DX*dt).sum())
    ff,ss,gg,ii,xx=sums(q,dt,t,h)
    req(removed<=1e-12 and np.all(gg<=H) and all(v<=Fraction(float(w)) for v,w in zip(xx,H)),"representable budget")
    req(np.all(q[~a]==0) and np.all(gg[~c]==0) and np.all(np.abs(q)<=np.abs(raw)+1e-30) and np.all((q==0)|(np.signbit(q)==np.signbit(raw))),"accepted direction")
    return q,ff,gg,ii,{"limited_nodes":affected,"corrections":corrections,"roundtrip_removed":removed,"rejected_inflow":rejected}
class Model:
    def __init__(self,mode):
        self.mode=mode;self.dt=MODES[mode][0];self.g,self.of,self.c,self.t,self.h,self.a,self.b=native(mode)
    def advance(self,s,obs=False):
        dt=self.dt;c,t,h,a,b=self.c,self.t,self.h,self.a,self.b
        H,q,hl=validate(s,self.mode,c,a);old=digest(s);k=s["step"]+1
        if obs:
            Hcopy=H.copy();Hcopy[:]=-1;req(digest(s)==old,"observe")
        source=SOURCE if MODES[self.mode][2] and k==1 else 0.
        before=H.copy();before[7]+=source
        self.g.at_node["surface_water__depth"][:]=before/A
        self.g.at_link["surface_water__discharge"][:]=q
        self.of._h_links[:]=hl
        cfl=None;native_h=before/A
        if not np.any(before):
            raw=np.zeros_like(q);newhl=np.full_like(hl,FILM);skipped=True
        else:
            cfl=float(self.of.calc_time_step());req(math.isfinite(cfl) and dt<=cfl,"CFL")
            req(self.of.run_one_step(dt)==dt,"duration")
            raw=self.g.at_link["surface_water__discharge"].copy();newhl=self.of._h_links.copy();native_h=self.g.at_node["surface_water__depth"].copy();skipped=False
        req(np.isfinite(raw).all() and np.isfinite(native_h).all() and np.isfinite(newhl).all() and np.all(raw[~a]==0),"native proposal")
        qq,ff,gross,inc,meta=accept(before,raw,dt,c,t,h,a)
        Hn=before-gross+inc;Hn[~c]=0.
        out=float((ff*b).sum());req(out>=0,"out")
        div=self.g.calc_flux_div_at_node(qq)
        local=float(np.max(np.abs((Hn-before+div*A*dt)[c])))
        req(local<=1e-10,"local")
        if np.array_equal(raw,qq):req(np.max(np.abs(native_h[c]-Hn[c]/A))<=1e-10,"native continuity")
        n={"schema":V,"mode":self.mode,"step":k,"H":Hn.tolist(),"q":qq.tolist(),"hl":newhl.tolist(),"source":s["source"]+source,"out":s["out"]+out}
        validate(n,self.mode,c,a);req(digest(s)==old,"input mutation")
        row={"step":k,"before":old,"owner":digest(n),"state":n,"raw_q":raw.tolist(),"source_step":source,"out_step":out,"cfl":cfl,"dry_skip":skipped,"local":local,**meta}
        return n,row
def evolve(mode,s,end,p,obs=False,cp=None):
    m=Model(mode);p.mkdir(parents=True,exist_ok=True)
    with (p/"rows.jsonl").open("w") as fp:
        while s["step"]<end:
            s,row=m.advance(s,obs);fp.write(json.dumps(row,separators=(",",":"),allow_nan=False)+"\n");fp.flush()
            if cp and s["step"]==60:write(cp,{"state":s,"sha256":digest(s)})
    write(p/"result.json",{"state":s,"owner":digest(s)})
    return s
def load(p):
    x=read(p);s=x["state"];req(set(x)=={"state","sha256"} and x["sha256"]==digest(s),"hash")
    req(s["step"]==60,"epoch");m=Model("pulse1");validate(s,"pulse1",m.c,m.a);return s
def produce(p):
    p.mkdir(parents=True,exist_ok=True);start=time.monotonic();r={"status":"running","gates":{},"cases":{}}
    try:
        req(version("landlab")=="2.11.0","version")
        raw=pathlib.Path(inspect.getsourcefile(OverlandFlow)).read_bytes()
        sha=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        r["source_blob"]=sha;req(sha=="bba5c4cabd60e099156437ebf4ecd63c138657cb","source blob")
        m=Model("dry1");m.g.at_node["surface_water__depth"][:]=0.
        try:m.of.calc_time_step()
        except Exception as e:req(type(e).__name__=="NoWaterError","wrong dry exception");r["dry_exception"]=type(e).__name__
        else:raise ValueError("dry CFL did not reject")
        for mode in MODES:
            s=evolve(mode,initial(mode),round(120/MODES[mode][0]),p/mode,cp=p/"checkpoint.json" if mode=="pulse1" else None)
            r["cases"][mode]={"out":s["out"],"H":math.fsum(s["H"]),"source":s["source"],"steps":s["step"]}
        s=evolve("pulse1",initial("pulse1"),120,p/"observed",True)
        c=r["cases"];r["gates"]={"dry":c["dry1"]["out"]==c["dry1"]["H"]==0.,"pulse":min(c["pulse01"]["out"],c["pulse1"]["out"])>1e-9,"closed":c["closed1"]["out"]==0 and abs(c["closed1"]["H"]-SOURCE)<=1e-10,"wet":c["wet1"]["out"]>1e-6,"observation":(p/"observed/rows.jsonl").read_bytes()==(p/"pulse1/rows.jsonl").read_bytes()}
        r["status"]="passed_limited" if all(r["gates"].values()) else "negative"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;write(p/"summary.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed_limited")
def consume(cp,p):
    p.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);bad=[]
    for key in ("hash","epoch","schema","stock"):
        x=copy.deepcopy(o)
        if key=="hash":x["sha256"]="0"*64
        elif key=="epoch":x["state"]["step"]=59
        elif key=="schema":x["state"]["schema"]="bad"
        else:x["state"]["H"][7]=-1.
        if key!="hash":x["sha256"]=digest(x["state"])
        path=p/("bad-"+key+".json");write(path,x)
        try:load(path)
        except ValueError:bad.append(key)
        else:raise ValueError("corruption accepted "+key)
    evolve("pulse1",s,120,p/"suffix");write(p/"summary.json",{"rejected":bad,"steps":60});return 0
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
