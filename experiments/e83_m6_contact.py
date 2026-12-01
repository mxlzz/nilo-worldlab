"""M6: reciprocal native soft contact with archived cohesive fragment."""
import hashlib,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
from scipy.integrate import solve_ivp
from e83_m4a_bpm import execute,req,sha,write
from e83_m5_split import pre,ownout,read,validate_sha,rejects
ROOT=pathlib.Path(__file__).resolve().parents[1];P=ROOT/"evidence/E8/E83M5"
START=1100;MID=1600;END=2100;DT=.001;RC=.6
def extract(out):
    z=P/"e83m5-split.zip";m=json.loads((P/"archive_manifest.json").read_text())
    req(z.stat().st_size==116081 and sha(z)==m["zip_sha256"]=="0447a5d1089d2bab5471f6b7afaae7d8ffd773693669065f0b90cb574a200d82","M5 hash")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==68 and set(names)==set(m["members"]),"M5 members")
        for n,a in m["members"].items():
            b=f.read(n);req(len(b)==a["bytes"] and hashlib.sha256(b).hexdigest()==a["sha256"],"M5 member")
        r=json.loads(f.read("e83m5-comparison.json"));req(r==json.loads((P/"readback.json").read_text()) and r["status"]=="passed_limited","M5 report")
        p=out/"parent.restart";p.write_bytes(f.read("e83m5-producer/parent/step1100.restart"));validate_sha(p,r["producer"]["manifest"]["parent_sha256"])
    return p
def native(p,A,z):
    return pre(p)+ownout("source","before-")+"run 0\nundump state\nundump topology\nuncompute live\nuncompute edges\nunfix integrator\n"+f"create_atoms 1 single 0 0 {z:.17g} units box\npair_style soft {RC}\npair_coeff * * {A}\n"+ownout("source")
def arrays(p,start,end):
    a,e=read(p);req(set(a)==set(range(start,end+1)),"timeline")
    return np.stack([a[i] for i in range(start,end+1)]),np.stack([e[i] for i in range(start,end+1)])
def physics(z,A):
    f=np.zeros(5);U=0.;pair=np.zeros(5)
    for i,j in ((1,2),(2,3)):
        d=z[j]-z[i];r=abs(d);s=10*(r-1)*np.sign(d);f[i]+=s;f[j]-=s;U+=5*(r-1)**2
    for i in range(5):
        for j in range(i+1,5):
            d=z[j]-z[i];r=abs(d)
            if r<RC:
                s=-A*np.pi/RC*np.sin(np.pi*r/RC)*np.sign(d);pair[i]+=s;pair[j]-=s;U+=A*(1+np.cos(np.pi*r/RC))
    return f+pair,U,pair
def evaluate(p,A,original,elapsed):
    a,e=arrays(p,START,END);z=a[:,:,4];v=a[:,:,7];force=a[:,:,10]
    ref=solve_ivp(lambda t,y:np.r_[y[5:],physics(y[:5],A)[0]],(0.,1.),np.r_[z[0],v[0]],method="DOP853",rtol=1e-11,atol=1e-12,t_eval=np.arange(1001)*DT)
    req(ref.success and ref.y.shape==(10,1001),"reference integration")
    fields=[physics(x,A) for x in z];fs=np.stack([x[0] for x in fields]);u=np.array([x[1] for x in fields]);pair=np.stack([x[2] for x in fields])
    E=.5*np.sum(v*v,axis=1)+u;mom=v.sum(axis=1);sep=np.min(np.abs(z[:,1:4]-z[:,4:5]),axis=1)
    ip=np.r_[0.,np.cumsum(.5*DT*(pair[1:,4]+pair[:-1,4]))]
    fragmom=v[:,1:4].sum(axis=1)
    err={"force":float(np.max(np.abs(force-fs))),"momentum":float(np.max(np.abs(mom-mom[0]))),"energy":float(np.max(np.abs(E-E[0]))),"reference":float(np.max(np.abs(np.c_[z,v]-ref.y.T))),"reciprocal_impulse":float(np.max(np.abs(v[:,4]-v[0,4]+fragmom-fragmom[0]))),"receiver_impulse":float(np.max(np.abs(v[:,4]-ip)))}
    gates={"identity_mass":bool(np.all(a[:,:,0]==np.arange(1,6)) and np.all(a[:,:,1]==1)),"axis":bool(np.all(a[:,:,[2,3,5,6]]==0)),"topology":bool(np.all(e==[False,True,True])),"initial_continuity":float(np.max(np.abs(a[0,:4,2:8]-original[:,2:8])))<=1e-10,"initial_receiver":v[0,4]==0,"force":err["force"]<=1e-8,"momentum":err["momentum"]<=1e-8,"energy":err["energy"]<=1e-5,"reference":err["reference"]<=2e-5}
    if A:
        gates.update(contact=sep.min()<RC and sep.min()>.1,receiver_response=np.max(np.abs(v[:,4]))>.02,reciprocal_impulse=err["reciprocal_impulse"]<=1e-8 and err["receiver_impulse"]<=1e-8,independent_partition_rejected=bool(np.any(np.abs(pair[:,4])>1e-8)))
    else:gates["sham_receiver_static"]=bool(np.all(v[:,4]==0) and np.all(z[:,4]==z[0,4]) and np.all(pair==0))
    np.savez_compressed(p/"series.npz",atoms=a,edges=e,reference=ref.y.T,energy=E,momentum=mom,pair_force=pair,separation=sep)
    return {"A":A,"gates":{k:bool(v) for k,v in gates.items()},"errors":err,"min_distance":float(sep.min()),"max_receiver_speed":float(np.max(np.abs(v[:,4]))),"receiver_final_z":float(z[-1,4]),"fragment_final_momentum":float(fragmom[-1]),"max_cross_force":float(np.max(np.abs(pair[:,4]))),"wall_s":elapsed}
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M6","cases":{}}
    try:
        p=extract(out);probe=out/"probe";probe.mkdir();execute(probe,pre(p)+ownout("source")+"run 0\n");a,e=read(probe);req(set(a)=={START} and np.array_equal(e[START],[False,True,True]),"parent topology")
        original=a[START];z=float(original[:,4].min()-.65);r["receiver_initial_z"]=z
        for name,A in (("contact",.05),("sham",0.)):
            d=out/name;d.mkdir();script=native(p,A,z)
            script+="run 500\nwrite_restart step1600.restart\nrun 500\n" if A else "run 1000\n"
            q=evaluate(d,A,original,execute(d,script));r["cases"][name]=q;write(d/"result.json",q)
        c,s=r["cases"]["contact"],r["cases"]["sham"]
        r["cross_gates"]={"fragment_momentum_difference":abs(c["fragment_final_momentum"]-s["fragment_final_momentum"])>.01,"receiver_displacement_difference":abs(c["receiver_final_z"]-s["receiver_final_z"])>.01}
        r["checkpoint_sha256"]=sha(out/"contact/step1600.restart")
        write(out/"checkpoint.json",{"sha256":r["checkpoint_sha256"],"step":MID})
        r["status"]="passed_limited" if all(all(a["gates"].values()) for a in r["cases"].values()) and all(r["cross_gates"].values()) else "negative_or_inconclusive"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M6_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(inp,out):
    out.mkdir();r={}
    try:
        m=json.loads((inp/"checkpoint.json").read_text());p=inp/"step1600.restart";validate_sha(p,m["sha256"]);req(m["step"]==MID,"checkpoint step")
        bad=out/"corrupt.restart";raw=bytearray(p.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw);req(rejects(lambda:validate_sha(bad,m["sha256"])),"corrupt accepted")
        t=execute(out,pre(p)+ownout("source")+"run 500\n");a,e=arrays(out,MID,END);np.savez_compressed(out/"series.npz",atoms=a,edges=e)
        r={"status":"passed","steps":500,"sha256":m["sha256"],"corruption_rejected":True,"wall_s":t}
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    write(out/"result.json",r);print("WORLD_E83M6_CONSUMER "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text());req(a["status"]=="passed_limited" and b["status"]=="passed","status")
    with np.load(prod/"contact/series.npz",allow_pickle=False) as x,np.load(cons/"series.npz",allow_pickle=False) as y:
        old=x["atoms"][500:];new=y["atoms"];err=float(np.max(np.abs(old[:,:,2:8]-new[:,:,2:8])));force=float(np.max(np.abs(old[:,:,8:11]-new[:,:,8:11])))
        exact=bool(np.array_equal(old[:,:,[0,1,11]],new[:,:,[0,1,11]]) and np.array_equal(x["edges"][500:],y["edges"]))
        r={"producer":a,"consumer":b,"restart":{"topology_identity_exact":exact,"max_position_velocity_error":err,"max_force_error":force,"all_arrays_exact":bool(np.array_equal(old,new))}}
    r["status"]="passed_limited" if exact and err<=1e-10 and a["checkpoint_sha256"]==b["sha256"] else "negative_or_inconclusive"
    write(out,r);print("WORLD_E83M6_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(p).resolve() for p in sys.argv[2:]]))
