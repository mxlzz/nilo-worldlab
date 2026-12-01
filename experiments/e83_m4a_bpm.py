"""M4a: use external LAMMPS executable, nominal two-mass bond failure."""
import hashlib,json,math,pathlib,resource,subprocess,sys,time,traceback
import numpy as np
DT=.001;K=10.;OMEGA=math.sqrt(20.);N=600
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def input_data():
    return """M4a two material points

2 atoms
1 bonds
1 atom types
1 bond types

-10 10 xlo xhi
-10 10 ylo yhi
-10 10 zlo zhi

Masses

1 1.0

Atoms # bond

1 1 1 -0.5 0 0
2 1 1 0.5 0 0

Bonds

1 1 1 2
"""
def output_commands():
    return """fix integrator all nve
compute live all nbond/atom
thermo 100
thermo_style custom step atoms ke pe ebond
thermo_modify norm no format float %.17g
dump state all custom 1 state.dump id mass x y z vx vy vz c_live
dump_modify state sort id format float %.17g
"""
def execute(folder,script):
    (folder/"in.lmp").write_text(script)
    t=time.perf_counter()
    with (folder/"screen.log").open("w") as f:
        cp=subprocess.run(["lmp","-in","in.lmp","-log","log.lammps"],cwd=folder,stdout=f,stderr=subprocess.STDOUT,timeout=60)
    if cp.returncode!=0:print((folder/"screen.log").read_text(),flush=True)
    req(cp.returncode==0,"LAMMPS execution "+folder.name)
    return time.perf_counter()-t
def parse(p):
    lines=p.read_text().splitlines();data={};i=0
    while i<len(lines):
        req(lines[i]=="ITEM: TIMESTEP","dump timestep");step=int(lines[i+1])
        req(lines[i+2]=="ITEM: NUMBER OF ATOMS" and int(lines[i+3])==2,"atom count")
        req(lines[i+4].startswith("ITEM: BOX BOUNDS") and lines[i+8]=="ITEM: ATOMS id mass x y z vx vy vz c_live","dump schema")
        a=np.array([[float(v) for v in lines[i+j].split()] for j in (9,10)])
        req(a.shape==(2,9) and np.isfinite(a).all(),"dump shape")
        if step in data:req(np.array_equal(a,data[step]),"duplicate frame")
        data[step]=a;i+=11
    steps=np.array(sorted(data));return steps,np.stack([data[k] for k in steps])
def analyze(folder,v,crit,elapsed):
    steps,a=parse(folder/"state.dump");req(np.array_equal(steps,np.arange(N+1)),"producer timeline")
    live=a[:,:,8];x=a[:,:,2:5];vel=a[:,:,5:8];d=np.linalg.norm(x[:,1]-x[:,0],axis=1)-1
    intact=live[:,0]==1;broken=np.flatnonzero(~intact);first=int(broken[0]) if len(broken) else None
    kinetic=.5*np.sum(vel**2,axis=(1,2));elastic=np.where(intact,.5*K*d*d,0.);removed=np.where(intact,0.,.5*K*crit*crit)
    energy=kinetic+elastic+removed
    maxp=float(np.max(np.abs(vel.sum(axis=1))));maxcm=float(np.max(np.abs(x.mean(axis=1))))
    predicted=2*v/OMEGA*np.sin(OMEGA*steps*DT);pred_err=float(np.max(np.abs(d[intact]-predicted[intact])))
    gates={"identity_mass":bool(np.all(a[:,:,0]==[1,2]) and np.all(a[:,:,1]==1)),"symmetric_bonds":bool(np.all((live==0)|(live==1)) and np.all(live[:,0]==live[:,1])),"no_reconnection":bool(np.all(np.diff(live[:,0])<=0)),"momentum":maxp<=1e-10,"center":maxcm<=1e-10,"analytic_intact":pred_err<=1e-5}
    g={"case":folder.name,"v":v,"critical_strain":crit,"first_break_step":first,"max_momentum":maxp,"max_center":maxcm,"max_intact_extension_error":pred_err,"max_energy_ledger_error":float(np.max(np.abs(energy-v*v))),"final_distance":float(d[-1]+1),"wall_s":elapsed}
    if folder.name=="weak_high":
        reference=math.asin(crit*OMEGA/(2*v))/OMEGA
        gates.update(break_time=first is not None and abs(first*DT-reference)<=2*DT,break_extension=first is not None and crit<=d[first]<=.102,free_motion=first is not None and np.max(np.abs(vel[first+1:]-vel[first]))<=1e-10,energy_ledger=g["max_energy_ledger_error"]<=.001,final_separation=d[-1]+1>1.2,checkpoint_states=bool(intact[100] and not intact[300]))
        g["reference_break_time"]=reference;g["extension_at_break"]=float(d[first]) if first is not None else None
    else:gates.update(no_break=first is None,energy_balance=g["max_energy_ledger_error"]/(v*v)<=1e-4)
    g["gates"]={k:bool(v) for k,v in gates.items()}
    np.savez_compressed(folder/"series.npz",step=steps,atoms=a,extension=d,kinetic=kinetic,elastic=elastic,removed_ledger=removed)
    return g
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M4a","cases":{}}
    try:
        for name,v,crit in (("weak_high",.4,.1),("weak_low",.2,.1),("strong_high",.4,.3)):
            p=out/name;p.mkdir();(p/"material.data").write_text(input_data())
            script=f"""units lj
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
group left id 1
group right id 2
velocity left set {-v} 0 0 units box
velocity right set {v} 0 0 units box
timestep {DT}
"""+output_commands()
            if name=="weak_high":script+="run 100\nwrite_restart step100.restart\nrun 200\nwrite_restart step300.restart\nrun 300\n"
            else:script+="run 600\n"
            a=analyze(p,v,crit,execute(p,script));r["cases"][name]=a;write(p/"result.json",a)
        r["checkpoints"]={str(i):sha(out/"weak_high"/f"step{i}.restart") for i in (100,300)}
        write(out/"checkpoints.json",r["checkpoints"])
        r["status"]="passed_limited" if all(all(a["gates"].values()) for a in r["cases"].values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M4A_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def verify(p,d):req(sha(p)==d,"restart digest")
def consume(inp,out):
    out.mkdir();r={"cases":{}}
    try:
        m=json.loads((inp/"checkpoints.json").read_text())
        for i in (100,300):
            f=inp/f"step{i}.restart";verify(f,m[str(i)]);p=out/str(i);p.mkdir()
            bad=p/"corrupt.restart";raw=bytearray(f.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw)
            try:verify(bad,m[str(i)])
            except ValueError:pass
            else:raise ValueError("corrupt restart accepted")
            script=f"""read_restart {f.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep {DT}
"""+output_commands()+f"run {N-i}\n"
            elapsed=execute(p,script);steps,a=parse(p/"state.dump");req(np.array_equal(steps,np.arange(i,N+1)),"restart timeline")
            np.savez_compressed(p/"series.npz",step=steps,atoms=a)
            r["cases"][str(i)]={"digest":m[str(i)],"corruption_rejected":True,"steps":int(len(steps)-1),"wall_s":elapsed}
        r["status"]="passed"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    write(out/"result.json",r);print("WORLD_E83M4A_CONSUMER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text())
    req(a["status"]=="passed_limited" and b["status"]=="passed","run status")
    r={"producer":a,"consumer":b,"restart":{}}
    with np.load(prod/"weak_high/series.npz",allow_pickle=False) as x:
        for i in (100,300):
            with np.load(cons/str(i)/"series.npz",allow_pickle=False) as y:
                old=x["atoms"][i:];new=y["atoms"];err=float(np.max(np.abs(old[:,:,2:8]-new[:,:,2:8])))
                exact=bool(np.array_equal(old[:,:,0:2],new[:,:,0:2]) and np.array_equal(old[:,:,8],new[:,:,8]) and np.array_equal(x["step"][i:],y["step"]))
                r["restart"][str(i)]={"topology_identity_exact":exact,"max_abs_position_velocity":err,"all_arrays_exact":bool(np.array_equal(old,new)),"passed":exact and err<=1e-10}
    r["status"]="passed_limited" if all(x["passed"] for x in r["restart"].values()) else "negative_or_inconclusive"
    write(out,r);print("WORLD_E83M4A_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":
    raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(p).resolve() for p in sys.argv[2:]]))
