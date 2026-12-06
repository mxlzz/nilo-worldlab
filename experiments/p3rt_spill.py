"""P3RT native theta=1 intervention with same-host theta=.8 controls; R acceptance unchanged."""
import copy,hashlib,inspect,json,math,pathlib,resource,sys,time,traceback
from fractions import Fraction
import numpy as np
from landlab import RasterModelGrid,NodeStatus
from landlab.components import OverlandFlow
from importlib.metadata import version
V="P3RT-v1"; DX=2.; A=4.; FILM=1e-8; N=45; L=76; SOURCE=0.; FINE="low005"; MID=1200; END=2400
MODES={"low01":(.1,True,False,.04),"low005":(.05,True,False,.04),"high01":(.1,True,True,.04),"high005":(.05,True,True,.04),"sub01":(.1,True,False,.02),"closed01":(.1,False,False,.04),"dry01":(.1,True,False,0.),"baseline01":(.1,True,False,.04),"baseline005":(.05,True,False,.04)}
def theta(mode):return .8 if mode.startswith("baseline") else 1.
def req(x,m):
    if not bool(x): raise ValueError(m)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def native(mode):
    dt,opened,raised,wet=MODES[mode]
    g=RasterModelGrid((5,9),xy_spacing=DX)
    g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    if opened:g.status_at_node[[18,26]]=NodeStatus.FIXED_VALUE
    u=[0,2.5 if raised else 2,1,3,4,5,6,7,8]
    g.at_node["topographic__elevation"]=np.array([1+(u[x] if y==2 else 12+x/4+abs(y-2))/128 for y in range(5) for x in range(9)])
    g.at_node["surface_water__depth"]=np.zeros(N)
    of=OverlandFlow(g,h_init=FILM,alpha=.7,theta=theta(mode),mannings_n=.03,g=9.81,steep_slopes=False,rainfall_intensity=0.)
    c=np.asarray(g.status_at_node)==NodeStatus.CORE
    t=np.asarray(g.node_at_link_tail);h=np.asarray(g.node_at_link_head)
    a=np.zeros(g.number_of_links,dtype=bool);a[g.active_links]=True
    b=c[t].astype(int)-c[h].astype(int);b[~a]=0
    req(c.sum()==21 and np.count_nonzero(b)==2*int(opened) and len(t)==L,"topology")
    return g,of,c,t,h,a,b
def initial(mode):
    dt,opened,raised,wet=MODES[mode]
    H=[0.]*N;H[20]=wet
    return {"schema":V,"mode":mode,"step":0,"H":H,"q":[0.]*L,"hl":[FILM]*L,"source":0.,"out":0.}
def validate(s,mode,c,a):
    dt,opened,raised,wet=MODES[mode]
    req(set(s)==set(initial(mode)) and s["schema"]==V and s["mode"]==mode,"schema")
    k=s["step"];req(type(k)==int and 0<=k<=round(120/dt),"epoch")
    H,q,hl=map(lambda n:np.asarray(s[n],float),("H","q","hl"))
    req(H.shape==(N,) and q.shape==hl.shape==(L,) and all(np.isfinite(x).all() for x in (H,q,hl)),"shape/finite")
    req(np.all(H>=0) and np.all(H[~c]==0) and np.all(q[~a]==0) and np.all(hl>=FILM) and np.all(hl[~a]==FILM),"bounds/cache")
    req(s["source"]==0. and 0<=s["out"]<=wet+1e-10,"ledger")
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
        self.z=self.g.at_node["topographic__elevation"].copy();self.pending={}
        req(self.of._theta==theta(mode),"theta configuration")
        self.sill=int(np.flatnonzero((self.t==19)&(self.h==20))[0]);self.west=int(np.flatnonzero((self.t==18)&(self.h==19))[0]);self.east=int(np.flatnonzero((self.t==25)&(self.h==26))[0])
    def advance(self,s,obs=False):
        dt=self.dt;c,t,h,a,b=self.c,self.t,self.h,self.a,self.b
        H,q,hl=validate(s,self.mode,c,a);old=digest(s);k=s["step"]+1
        if obs:
            Hcopy=H.copy();Hcopy[:]=-1;req(digest(s)==old,"observe")
        source=0.
        before=H.copy();self.pending={"state_before":s}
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
        self.pending.update(raw_q=raw.tolist(),native_h=native_h.tolist(),newhl=newhl.tolist(),cfl=cfl)
        req(np.array_equal(self.g.at_node["topographic__elevation"],self.z) and self.of._theta==theta(self.mode),"geometry/theta mutation")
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
        row={"step":k,"before":old,"owner":digest(n),"state":n,"raw_q":raw.tolist(),"source_step":source,"out_step":out,"cfl":cfl,"dry_skip":skipped,"local":local,"sill_step":float(-ff[self.sill]),"west_step":float(-ff[self.west]),"east_step":float(ff[self.east]),"geometry_intact":True,"theta":theta(self.mode),**meta}
        return n,row
def evolve(mode,s,end,p,obs=False,cp=None):
    m=Model(mode);p.mkdir(parents=True,exist_ok=True);start=time.monotonic();fp=None;count=0
    try:
        while s["step"]<end:
            if count%200==0:
                if fp:fp.close()
                fp=(p/("rows-%06d.jsonl"%(s["step"]+1))).open("w")
            try:s,row=m.advance(s,obs)
            except Exception as e:
                (p/"rejected.json").write_text(json.dumps({"snapshot":m.pending,"state_before":s,"error":repr(e),"traceback":traceback.format_exc()},allow_nan=True)+"\n");raise
            fp.write(json.dumps(row,separators=(",",":"),allow_nan=False)+"\n");fp.flush();count+=1
            if cp and s["step"]==MID:write(cp,{"state":s,"sha256":digest(s)})
    finally:
        if fp:fp.close()
        write(p/"result.json",{"state":s,"owner":digest(s),"advances":count,"wall_s":time.monotonic()-start})
    return s
def load(p):
    x=read(p);s=x["state"];req(set(x)=={"state","sha256"} and x["sha256"]==digest(s),"hash")
    req(s["step"]==MID,"epoch");m=Model(FINE);validate(s,FINE,m.c,m.a);return s
def produce(p):
    p.mkdir(parents=True,exist_ok=True);start=time.monotonic();r={"status":"running","cases":{}}
    try:
        req(version("landlab")=="2.11.0","version")
        raw=pathlib.Path(inspect.getsourcefile(OverlandFlow)).read_bytes()
        sha=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
        r["source_blob"]=sha;req(sha=="bba5c4cabd60e099156437ebf4ecd63c138657cb","source blob")
        for mode in MODES:
            s=evolve(mode,initial(mode),round(120/MODES[mode][0]),p/mode,cp=p/"checkpoint.json" if mode==FINE else None)
            r["cases"][mode]={"out":s["out"],"H":math.fsum(s["H"]),"steps":s["step"],"theta":theta(mode),"wall_s":read(p/mode/"result.json")["wall_s"]}
        evolve(FINE,load(p/"checkpoint.json"),MID+20,p/"observed",True)
        r["status"]="producer_complete"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;write(p/"summary.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="producer_complete")
def consume(cp,p):
    p.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);bad=[]
    for key in ("hash","epoch","schema","stock"):
        x=copy.deepcopy(o)
        if key=="hash":x["sha256"]="0"*64
        elif key=="epoch":x["state"]["step"]=MID-1
        elif key=="schema":x["state"]["schema"]="bad"
        else:x["state"]["H"][20]=-1.
        if key!="hash":x["sha256"]=digest(x["state"])
        path=p/("bad-"+key+".json");write(path,x)
        try:load(path)
        except ValueError:bad.append(key)
        else:raise ValueError("corruption accepted "+key)
    evolve(FINE,s,END,p/"suffix");write(p/"summary.json",{"rejected":bad,"steps":END-MID});return 0
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
