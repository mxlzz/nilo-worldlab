"""M4b isolated gravitational cohesive chain; external LAMMPS, native topology."""
import hashlib,json,pathlib,resource,sys,time,traceback,zipfile
import numpy as np
from e83_m4a_bpm import execute,req,sha,write
DT=.001;N=1400;K=10.;ROOT=pathlib.Path(__file__).resolve().parents[1]
EDGES={(1,2),(2,3),(3,4)}
def verify_parent():
    p=ROOT/"evidence/E8/E83M4A";z=p/"e83m4a-bpm.zip";m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==177206 and sha(z)==m["zip_sha256"]=="f2d4c3d46028b2f9d276f0e8731fcd1c86760bf5ef18a1baa5ebc1fdffac986f","M4a hash")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==48 and set(names)==set(m["members"]),"M4a archive")
        for n,a in m["members"].items():
            b=f.read(n);req(len(b)==a["bytes"] and hashlib.sha256(b).hexdigest()==a["sha256"],"M4a member "+n)
        r=json.loads(f.read("e83m4a-comparison.json"))
        req(r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited","M4a readback")
def material():
    return """M4b homogeneous chain

4 atoms
3 bonds
1 atom types
1 bond types

-20 20 xlo xhi
-20 20 ylo yhi
-20 20 zlo zhi

Masses

1 1.0

Atoms # bond

1 1 1 0 0 0
2 1 1 0 0 -1
3 1 1 0 0 -2
4 1 1 0 0 -3

Bonds

1 1 1 2
2 1 2 3
3 1 3 4
"""
def outputs(g):
    return f"""group mobile id 2:4
fix integrator mobile nve
fix gravity mobile addforce 0.0 0.0 {-g}
compute live all nbond/atom
compute edges all property/local batom1 batom2 btype
thermo 100
thermo_style custom step atoms ke pe ebond
thermo_modify norm no format float %.17g
dump state all custom 1 state.dump id mass x y z vx vy vz fx fy fz c_live
dump_modify state sort id format float %.17g
dump topology all local 1 bonds.dump c_edges[1] c_edges[2] c_edges[3]
"""
def setup(g,crit):
    return f"""units lj
atom_style bond
boundary f f f
newton on
read_data material.data
pair_style zero 10.0
pair_coeff * *
special_bonds lj/coul 1 1 1
bond_style bpm/spring smooth no overlay/pair yes
bond_coeff 1 {K} {crit} 0.0
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep {DT}
"""+outputs(g)
def parse_frames(p,local=False):
    lines=p.read_text().splitlines();data={};i=0
    while i<len(lines):
        req(lines[i]=="ITEM: TIMESTEP","frame timestep");step=int(lines[i+1])
        req(lines[i+2]==("ITEM: NUMBER OF ENTRIES" if local else "ITEM: NUMBER OF ATOMS"),"frame count")
        n=int(lines[i+3]);req(lines[i+4].startswith("ITEM: BOX BOUNDS"),"box")
        header="ITEM: ENTRIES c_edges[1] c_edges[2] c_edges[3]" if local else "ITEM: ATOMS id mass x y z vx vy vz fx fy fz c_live"
        req(lines[i+8]==header,"frame header "+lines[i+8])
        raw=[[float(v) for v in lines[i+9+j].split()] for j in range(n)]
        a=np.array(raw,dtype=float).reshape(n,3 if local else 12)
        req(np.isfinite(a).all(),"finite frame")
        if local:
            req(all(x[2]==1 and x[0]==int(x[0]) and x[1]==int(x[1]) and x[0]!=x[1] for x in a),"edge values")
            edges={tuple(sorted((int(x[0]),int(x[1])))) for x in a}
            req(len(edges)==n and edges<=EDGES,"edge identities")
            a=np.array([e in edges for e in sorted(EDGES)],dtype=bool)
        else:req(n==4,"lost atoms")
        if step in data:req(np.array_equal(data[step],a),"duplicate frame mismatch")
        data[step]=a;i+=9+n
    steps=np.array(sorted(data));return steps,np.stack([data[k] for k in steps])
def series(folder,first):
    s,a=parse_frames(folder/"state.dump");b,e=parse_frames(folder/"bonds.dump",True)
    req(np.array_equal(s,b) and np.array_equal(s,np.arange(first,N+1)),"complete paired timeline")
    np.savez_compressed(folder/"series.npz",step=s,atoms=a,edges=e)
    return s,a,e
def reference(g,steps):
    A=K*np.array([[2.,-1,0],[-1,2,-1],[0,-1,1]])
    lam,Q=np.linalg.eigh(A);t=steps*DT
    d=(Q@(((Q.T@np.ones(3)*g)/lam)[:,None]*(1-np.cos(np.sqrt(lam)[:,None]*t)))).T
    ext=np.diff(np.c_[np.zeros(len(t)),d],axis=1)
    return -np.arange(1,4)[None,:]-d,ext
def components(e):
    groups=[{1},{2},{3},{4}]
    for (i,j),on in zip(sorted(EDGES),e):
        if on:
            a=next(x for x in groups if i in x);b=next(x for x in groups if j in x)
            if a is not b:groups.remove(a);groups.remove(b);groups.append(a|b)
    return sorted([sorted(x) for x in groups])
def analyze(folder,g,crit,elapsed):
    steps,a,e=series(folder,0);z=a[:,:,4];v=a[:,:,7];fz=a[:,:,10]
    degree=np.zeros((len(steps),4),int)
    for j,(i,k) in enumerate(sorted(EDGES)):degree[:,i-1]+=e[:,j];degree[:,k-1]+=e[:,j]
    intact=e.all(axis=1);broken=np.flatnonzero(~intact);first=int(broken[0]) if len(broken) else None
    zref,extref=reference(g,steps);cross=np.argwhere(np.abs(extref)>crit);pred=int(cross[0,0]) if len(cross) else None;prededge=int(cross[0,1]) if len(cross) else None
    err=float(np.max(np.abs(z[intact,1:]-zref[intact])))
    ext=np.linalg.norm(np.diff(a[:,:,2:5],axis=1),axis=2)-1
    kinetic=.5*np.sum(a[:,:,5:8]**2,axis=(1,2));elastic=.5*K*np.sum(e*ext**2,axis=1)
    grav=g*z[:,1:].sum(axis=1);removed=.5*K*crit**2*(3-e.sum(axis=1));energy=kinetic+elastic+grav+removed
    force=-3*g-fz[:,0];impulse=np.r_[0.,np.cumsum((force[1:]+force[:-1])*.5*DT)]
    mom=v[:,1:].sum(axis=1)
    energyerr=float(np.max(np.abs(energy-energy[0])));imperr=float(np.max(np.abs(mom-impulse)))
    parts=[components(x) for x in e];partition=all(sorted(sum(p,[]))==[1,2,3,4] for p in parts)
    detached=[sum(len(x) for x in p if 1 not in x) for p in parts]
    gates={"identity_mass":np.all(a[:,:,0]==[1,2,3,4]) and np.all(a[:,:,1]==1),"anchor":np.all(a[:,0,2:8]==0),"axis":np.all(a[:,:,[2,3,5,6]]==0),"topology_monotone":np.all(e[0]) and not np.any(e[1:]&~e[:-1]),"degree_exact":np.array_equal(degree,a[:,:,11]),"component_partition":partition,"analytic_prefix":err<=2e-5,"impulse":imperr<=1e-7,"energy_ledger":energyerr<=(.002 if folder.name=="weak_high" else 1e-4)}
    r={"case":folder.name,"g":g,"critical_strain":crit,"first_break_step":first,"predicted_first_step":pred,"predicted_edge":list(sorted(EDGES)[prededge]) if prededge is not None else None,"first_broken_edges":[list(k) for k,on in zip(sorted(EDGES),e[first]) if not on] if first is not None else [],"final_components":parts[-1],"detached_mass":detached[-1],"max_prefix_error":err,"max_energy_ledger_error":energyerr,"max_impulse_error":imperr,"wall_s":elapsed}
    if folder.name=="weak_high":
        gates["native_break"]=first is not None and pred is not None and abs(first-pred)<=2 and np.array_equal(e[first],np.arange(3)!=prededge)
        gates["detach"]=detached[-1]==3 and first is not None and detached[first]==3
        gates["checkpoint_states"]=bool(intact[500] and detached[1100]==3)
        if first is not None:
            t=(steps[first:]-first)*DT;cm=z[:,1:].mean(axis=1);cv=v[:,1:].mean(axis=1)
            ez=float(np.max(np.abs(cm[first:]-(cm[first]+cv[first]*t-.5*g*t*t))))
            ev=float(np.max(np.abs(cv[first:]-(cv[first]-g*t))))
            r.update(com_drop=float(cm[first]-cm[-1]),com_position_error=ez,com_velocity_error=ev)
            gates["ballistic_com"]=ez<=2e-5 and ev<=2e-5 and r["com_drop"]>.05
        else:gates["ballistic_com"]=False
    else:gates["no_break"]=first is None and pred is None
    r["gates"]={k:bool(v) for k,v in gates.items()}
    np.savez_compressed(folder/"diagnostics.npz",reference_z=zref,reference_extension=extref,kinetic=kinetic,elastic=elastic,gravity=grav,removed_ledger=removed,momentum=mom,external_impulse=impulse,detached_mass=detached)
    return r
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M4b","cases":{}}
    try:
        verify_parent()
        for name,g,crit in (("weak_high",.4,.1),("weak_low",.04,.1),("strong_high",.4,.5)):
            p=out/name;p.mkdir();(p/"material.data").write_text(material());script=setup(g,crit)
            script+= "run 500\nwrite_restart step500.restart\nrun 600\nwrite_restart step1100.restart\nrun 300\n" if name=="weak_high" else "run 1400\n"
            a=analyze(p,g,crit,execute(p,script));r["cases"][name]=a;write(p/"result.json",a)
        r["checkpoints"]={str(i):sha(out/"weak_high"/f"step{i}.restart") for i in (500,1100)};write(out/"checkpoints.json",r["checkpoints"])
        r["status"]="passed_limited" if all(all(a["gates"].values()) for a in r["cases"].values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M4B_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(inp,out):
    out.mkdir();r={"cases":{}}
    try:
        m=json.loads((inp/"checkpoints.json").read_text())
        for i in (500,1100):
            p=out/str(i);p.mkdir();f=inp/f"step{i}.restart";req(sha(f)==m[str(i)],"checkpoint digest")
            bad=p/"corrupt.restart";raw=bytearray(f.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw);req(sha(bad)!=m[str(i)],"corruption")
            script=f"""read_restart {f.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep {DT}
"""+outputs(.4)+f"run {N-i}\n"
            elapsed=execute(p,script);s,a,e=series(p,i);r["cases"][str(i)]={"digest":m[str(i)],"corruption_rejected":True,"steps":int(len(s)-1),"wall_s":elapsed}
        r["status"]="passed"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    write(out/"result.json",r);print("WORLD_E83M4B_CONSUMER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text());req(a["status"]=="passed_limited" and b["status"]=="passed","status")
    r={"producer":a,"consumer":b,"restart":{}}
    with np.load(prod/"weak_high/series.npz",allow_pickle=False) as x:
        for i in (500,1100):
            with np.load(cons/str(i)/"series.npz",allow_pickle=False) as y:
                old=x["atoms"][i:];new=y["atoms"];err=float(np.max(np.abs(old[:,:,2:8]-new[:,:,2:8])));forceerr=float(np.max(np.abs(old[:,:,8:11]-new[:,:,8:11])))
                exact=bool(np.array_equal(old[:,:,[0,1,11]],new[:,:,[0,1,11]]) and np.array_equal(x["edges"][i:],y["edges"]) and np.array_equal(x["step"][i:],y["step"]))
                r["restart"][str(i)]={"topology_identity_exact":exact,"max_position_velocity_error":err,"max_force_error":forceerr,"all_arrays_exact":bool(np.array_equal(old,new)),"passed":exact and err<=1e-10}
    r["status"]="passed_limited" if all(x["passed"] for x in r["restart"].values()) else "negative_or_inconclusive"
    write(out,r);print("WORLD_E83M4B_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(p).resolve() for p in sys.argv[2:]]))
