"""M7 nominal 3D cohesive roof; LAMMPS native dynamics and independent intact reference."""
import hashlib,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
from scipy.integrate import solve_ivp
from e83_m4a_bpm import execute,req,sha,write
ROOT=pathlib.Path(__file__).resolve().parents[1];P=ROOT/"evidence/E8/E83M6"
X=np.array([(x,y,z) for x in range(9) for y in range(3) for z in range(2)],float)
N=len(X);I,J=np.triu_indices(N,1);R=np.linalg.norm(X[J]-X[I],axis=1);sel=R<=np.sqrt(3)+1e-12
BI,BJ=I[sel],J[sel];R0=R[sel];EDGES=list(zip(BI+1,BJ+1));LOOK={e:k for k,e in enumerate(EDGES)}
ANCHOR=(X[:,0]==0)|(X[:,0]==8);DT=.001;END=6000;STRIDE=10;K=10.;A=.5;RC=.65
def verify_parent():
    z=P/"e83m6-contact.zip";m=json.loads((P/"archive_manifest.json").read_text())
    req(z.stat().st_size==667438 and sha(z)==m["zip_sha256"]=="9f90a2838c7db66b97d1ebac8ad257c73f0c9be7abe0685396cc41a781acd27f","M6 hash")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==45 and set(names)==set(m["members"]),"M6 archive")
        for n,a in m["members"].items():
            raw=f.read(n);req(len(raw)==a["bytes"] and hashlib.sha256(raw).hexdigest()==a["sha256"],"M6 member")
        r=json.loads(f.read("e83m6-comparison.json"));req(r==json.loads((P/"readback.json").read_text()) and r["status"]=="passed_limited","M6 report")
def material():
    rows=["M7 nominal 3D roof","",f"{N} atoms",f"{len(EDGES)} bonds","1 atom types","1 bond types","","-20 20 xlo xhi","-20 20 ylo yhi","-20 20 zlo zhi","","Masses","","1 1.0","","Atoms # bond",""]
    rows += [f"{i+1} 1 1 {x} {y} {z}" for i,(x,y,z) in enumerate(X)]
    rows += ["","Bonds",""]+[f"{k+1} 1 {i} {j}" for k,(i,j) in enumerate(EDGES)]
    return "\n".join(rows)+"\n"
def outputs(g,supported):
    ids=" ".join(map(str,np.flatnonzero(ANCHOR)+1))
    groups=f"group anchor id {ids}\ngroup mobile subtract all anchor\n" if supported else "group mobile union all\n"
    return groups+f"""fix integrator mobile nve
fix gravity mobile addforce 0.0 0.0 {-g}
compute live all nbond/atom
compute edges all property/local batom1 batom2 btype
thermo 500
thermo_style custom step atoms ke pe ebond
thermo_modify norm no format float %.17g
dump state all custom 10 state.dump id mass x y z vx vy vz fx fy fz c_live
dump_modify state sort id format float %.17g
dump topology all local 10 bonds.dump c_edges[1] c_edges[2] c_edges[3]
"""
def setup(g,c,supported):
    return f"""units lj
atom_style bond
boundary f f f
newton on
read_data material.data
pair_style soft {RC}
pair_coeff * * {A}
special_bonds lj/coul 1 1 1
bond_style bpm/spring smooth no normalize no overlay/pair yes
bond_coeff 1 {K} {c} 0.0
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep {DT}
"""+outputs(g,supported)
def parse(p,local=False):
    lines=p.read_text().splitlines();data={};k=0
    while k<len(lines):
        req(lines[k]=="ITEM: TIMESTEP","timestep");step=int(lines[k+1]);n=int(lines[k+3])
        req(lines[k+2]==("ITEM: NUMBER OF ENTRIES" if local else "ITEM: NUMBER OF ATOMS"),"count")
        h="ITEM: ENTRIES c_edges[1] c_edges[2] c_edges[3]" if local else "ITEM: ATOMS id mass x y z vx vy vz fx fy fz c_live"
        req(lines[k+8]==h,"header")
        a=np.array([[float(v) for v in lines[k+9+j].split()] for j in range(n)]).reshape(n,3 if local else 12)
        req(np.isfinite(a).all(),"finite")
        if local:
            edges=[tuple(sorted((int(x[0]),int(x[1])))) for x in a]
            req(len(set(edges))==n and all(e in LOOK for e in edges) and all(x[2]==1 for x in a),"edge IDs")
            a=np.zeros(len(EDGES),bool);a[[LOOK[e] for e in edges]]=True
        else:req(n==N,"lost atoms")
        if step in data:req(np.array_equal(data[step],a),"duplicate frame")
        data[step]=a;k+=9+n
    return data
def read(folder,start):
    a=parse(folder/"state.dump");e=parse(folder/"bonds.dump",True)
    s=np.arange(start,END+1,STRIDE);req(set(a)==set(e)==set(s),"timeline")
    return s,np.stack([a[i] for i in s]),np.stack([e[i] for i in s])
def force(x,g,mob):
    f=np.zeros_like(x);d=x[BJ]-x[BI];r=np.linalg.norm(d,axis=1);q=K*(r-R0)[:,None]*d/np.maximum(r[:,None],1e-15)
    np.add.at(f,BI,q);np.add.at(f,BJ,-q)
    d=x[J]-x[I];r=np.linalg.norm(d,axis=1);on=r<RC;i=I[on];j=J[on];q=(-A*np.pi/RC*np.sin(np.pi*r[on]/RC))[:,None]*d[on]/np.maximum(r[on,None],1e-15)
    np.add.at(f,i,q);np.add.at(f,j,-q);f[mob,2]-=g;f[~mob]=0
    return f
def reference(g,mob):
    def rhs(t,y):
        x=y[:3*N].reshape(N,3);v=y[3*N:].reshape(N,3);return np.r_[v.ravel(),force(x,g,mob).ravel()]
    s=solve_ivp(rhs,(0,END*DT),np.r_[X.ravel(),np.zeros(3*N)],method="DOP853",rtol=1e-10,atol=1e-11,t_eval=np.arange(0,END+1,STRIDE)*DT)
    req(s.success and s.y.shape==(6*N,END//STRIDE+1),"reference")
    return s.y[:3*N].T.reshape(-1,N,3),s.y[3*N:].T.reshape(-1,N,3)
def parts(e):
    parent=list(range(N))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    for i,j,on in zip(BI,BJ,e):
        if on:parent[root(int(i))]=root(int(j))
    groups={}
    for i in range(N):groups.setdefault(root(i),[]).append(i)
    return list(groups.values())
def analyze(folder,g,crit,supported,elapsed):
    s,a,e=read(folder,0);x=a[:,:,2:5];v=a[:,:,5:8];f=a[:,:,8:11];mob=~ANCHOR if supported else np.ones(N,bool)
    deg=np.zeros((len(s),N),int)
    for k,(i,j) in enumerate(zip(BI,BJ)):deg[:,i]+=e[:,k];deg[:,j]+=e[:,k]
    intact=e.all(axis=1);broken=np.flatnonzero(~intact);first=int(broken[0]) if len(broken) else None
    xr,vr=reference(g,mob);sr=np.max(np.abs(np.linalg.norm(xr[:,BJ]-xr[:,BI],axis=2)/R0-1),axis=1)
    cross=np.flatnonzero(sr>crit);pred=int(cross[0]) if len(cross) else None
    referr=float(max(np.max(np.abs(x[intact]-xr[intact])),np.max(np.abs(v[intact]-vr[intact]))))
    r=np.linalg.norm(x[:,BJ]-x[:,BI],axis=2);rp=np.linalg.norm(x[:,J]-x[:,I],axis=2)
    E=.5*np.sum(v*v,axis=(1,2))+.5*K*np.sum(e*(r-R0)**2,axis=1)+A*np.sum(np.where(rp<RC,1+np.cos(np.pi*rp/RC),0),axis=1)+g*x[:,mob,2].sum(axis=1)+.5*K*np.sum((~e)*(crit*R0)**2,axis=1)
    mom=v[:,mob].sum(axis=1);external=-f[:,~mob].sum(axis=1);external[:,2]-=g*mob.sum()
    impulse=np.vstack([np.zeros(3),np.cumsum((external[1:]+external[:-1])*.5*DT*STRIDE,axis=0)])
    ee=float(np.max(np.abs(E-E[0])));ie=float(np.max(np.abs(mom-impulse)))
    pp=[parts(row) for row in e];coverage=all(sorted(sum(p,[]))==list(range(N)) for p in pp)
    detached=[sum(len(c) for c in p if not np.any(ANCHOR[c])) for p in pp] if supported else [N]*len(s)
    mind=float(rp.min());minz=float(x[:,mob,2].min());weak=folder.name=="weak"
    gates={"identity_mass":np.all(a[:,:,0]==np.arange(1,N+1)) and np.all(a[:,:,1]==1),"topology_monotone":np.all(e[0]) and not np.any(e[1:]&~e[:-1]),"degree_exact":np.array_equal(deg,a[:,:,11]),"component_partition":coverage,"anchor":not supported or (np.array_equal(x[:,ANCHOR],np.broadcast_to(X[ANCHOR],x[:,ANCHOR].shape)) and np.all(v[:,ANCHOR]==0)),"min_distance":mind>.1,"reference_prefix":referr<=2e-4,"energy_ledger":ee<=(.05 if weak else .002),"impulse":ie<=(.05 if weak else .002)}
    if weak:gates.update(native_break=first is not None and pred is not None and abs(first-pred)<=2,detached_fraction=detached[-1]/mob.sum()>=.25,void_intrusion=minz<-2)
    elif supported:gates.update(no_break=first is None,connected=detached[-1]==0,limited_intrusion=minz>=-2)
    else:
        analytic=X[None,:,:]+np.array([0,0,-.5*g])[None,None,:]*(s*DT)[:,None,None]**2
        gates.update(no_break=first is None,freefall=np.max(np.abs(x-analytic))<=1e-7)
    np.savez_compressed(folder/"series.npz",step=s,atoms=a,edges=e,reference_x=xr,reference_v=vr,reference_strain=sr,energy_ledger=E,momentum=mom,impulse=impulse,detached_mass=detached,edge_ids=np.array(EDGES),reference_lengths=R0)
    return {"g":g,"critical_strain":crit,"supported":supported,"gates":{k:bool(v) for k,v in gates.items()},"first_break_sample_step":None if first is None else int(s[first]),"predicted_first_sample_step":None if pred is None else int(s[pred]),"broken_final":int((~e[-1]).sum()),"detached_final":int(detached[-1]),"final_components":[[i+1 for i in p] for p in pp[-1]],"minimum_z_mobile":minz,"minimum_distance":mind,"max_reference_error":referr,"max_energy_ledger_error":ee,"max_impulse_error":ie,"wall_s":elapsed}
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M7","cases":{}}
    try:
        verify_parent();req(N==54 and len(EDGES)==323,"geometry")
        for name,g,c,supported in (("weak",.2,.005,True),("strong",.2,.5,True),("low_g",.002,.005,True),("unsupported",.2,.5,False)):
            p=out/name;p.mkdir();(p/"material.data").write_text(material());script=setup(g,c,supported)
            script+="run 3000\nwrite_restart step3000.restart\nrun 3000\n" if name=="weak" else "run 6000\n"
            q=analyze(p,g,c,supported,execute(p,script));r["cases"][name]=q;write(p/"result.json",q)
        r["checkpoint_sha256"]=sha(out/"weak/step3000.restart");write(out/"checkpoint.json",{"sha256":r["checkpoint_sha256"],"step":3000})
        r["status"]="passed_limited" if all(all(q["gates"].values()) for q in r["cases"].values()) else "negative_or_inconclusive"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M7_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(inp,out):
    out.mkdir();r={}
    try:
        m=json.loads((inp/"checkpoint.json").read_text());p=inp/"step3000.restart";req(m["step"]==3000 and sha(p)==m["sha256"],"checkpoint")
        bad=out/"corrupt.restart";raw=bytearray(p.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw);req(sha(bad)!=m["sha256"],"corruption")
        script=f"""read_restart {p.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep {DT}
"""+outputs(.2,True)+"run 3000\n"
        t=execute(out,script);s,a,e=read(out,3000);np.savez_compressed(out/"series.npz",step=s,atoms=a,edges=e)
        r={"status":"passed","steps":3000,"sha256":m["sha256"],"corruption_rejected":True,"wall_s":t}
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    write(out/"result.json",r);print("WORLD_E83M7_CONSUMER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text());req(a["status"]=="passed_limited" and b["status"]=="passed","status")
    with np.load(prod/"weak/series.npz",allow_pickle=False) as x,np.load(cons/"series.npz",allow_pickle=False) as y:
        old=x["atoms"][300:];new=y["atoms"];err=float(np.max(np.abs(old[:,:,2:8]-new[:,:,2:8])));forceerr=float(np.max(np.abs(old[:,:,8:11]-new[:,:,8:11])))
        exact=bool(np.array_equal(old[:,:,[0,1,11]],new[:,:,[0,1,11]]) and np.array_equal(x["edges"][300:],y["edges"]) and np.array_equal(x["step"][300:],y["step"]))
        r={"producer":a,"consumer":b,"restart":{"topology_identity_exact":exact,"max_position_velocity_error":err,"max_force_error":forceerr,"all_arrays_exact":bool(np.array_equal(old,new))}}
    r["status"]="passed_limited" if exact and err<=1e-10 and a["checkpoint_sha256"]==b["sha256"] else "negative_or_inconclusive"
    write(out,r);print("WORLD_E83M7_JSON "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(p).resolve() for p in sys.argv[2:]]))
