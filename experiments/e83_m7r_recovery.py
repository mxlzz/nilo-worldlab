"""M7R native run-0 initialization, fixed physical law, archived negative control."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
from e83_m7_roof3d import X,N,BI,BJ,EDGES,LOOK,R0,ANCHOR,I,J,K,A,RC,setup,outputs,material,read,parse,analyze,ROOT
from e83_m4a_bpm import execute,req,sha,write
START=3000;END=6000;P=ROOT/"evidence/E8";CRIT=.005
def verify(folder,name,expected,count,report):
    p=P/folder;z=p/name;m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==m["zip_bytes"] and sha(z)==m["zip_sha256"]==expected,"zip hash")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==count and set(names)==set(m["members"]),"members")
        for n,a in m["members"].items():
            raw=f.read(n);req(len(raw)==a["bytes"] and hashlib.sha256(raw).hexdigest()==a["sha256"],"member "+n)
        req(json.loads(f.read(report))==json.loads((p/"readback.json").read_text()),"readback")
    return z
def refs():
    return """compute ref all bond/local dist b1
dump references all local 10 refs.dump c_edges[1] c_edges[2] c_ref[1] c_ref[2]
dump_modify references format float %.17g
"""
def suffix(p):
    s,a,e=read(p,START) if p.name!="A" else (lambda s,a,e:(s[300:],a[300:],e[300:]))(*read(p,0))
    lines=(p/"refs.dump").read_text().splitlines();seen={};i=0
    while i<len(lines):
        req(lines[i]=="ITEM: TIMESTEP","ref time");step=int(lines[i+1]);n=int(lines[i+3])
        req(lines[i+8]=="ITEM: ENTRIES c_edges[1] c_edges[2] c_ref[1] c_ref[2]","ref header")
        q=np.array([[float(v) for v in lines[i+9+j].split()] for j in range(n)]).reshape(n,4);req(np.isfinite(q).all(),"finite reference")
        keys=[tuple(sorted((int(x[0]),int(x[1])))) for x in q];req(len(set(keys))==len(keys) and all(k in LOOK for k in keys),"reference IDs")
        ix=[LOOK[k] for k in keys];rv=np.zeros(len(EDGES));dv=rv.copy();mask=np.zeros(len(EDGES),bool)
        rv[ix]=q[:,3];dv[ix]=q[:,2];mask[ix]=True
        if step in seen:req(all(np.array_equal(x,y) for x,y in zip(seen[step],(rv,dv,mask))),"duplicate reference")
        seen[step]=(rv,dv,mask);i+=9+n
    req(set(seen)==set(s),"reference timeline")
    r,d,m=(np.stack([seen[i][j] for i in s]) for j in range(3));req(np.array_equal(m,e) and np.all(r[e]>0),"reference topology")
    deg=np.zeros((len(s),N),int)
    for j,(u,v) in enumerate(zip(BI,BJ)):deg[:,u]+=e[:,j];deg[:,v]+=e[:,j]
    req(np.all(a[:,:,0]==np.arange(1,N+1)) and np.all(a[:,:,1]==1) and np.array_equal(deg,a[:,:,11]) and not np.any(e[1:]&~e[:-1]),"identity/topology")
    x=a[:,:,2:5];vel=a[:,:,5:8];dist=np.linalg.norm(x[:,BJ]-x[:,BI],axis=2);pair=np.linalg.norm(x[:,J]-x[:,I],axis=2)
    derr=float(np.max(np.abs(d[e]-dist[e])));req(derr<=1e-12,"reference distance")
    energy=.5*np.sum(vel**2,axis=(1,2))+.5*K*np.sum(e*(dist-R0)**2,axis=1)+A*np.sum(np.where(pair<RC,1+np.cos(np.pi*pair/RC),0),axis=1)+.2*x[:,~ANCHOR,2].sum(axis=1)+.5*K*np.sum((~e)*(CRIT*R0)**2,axis=1)
    mom=vel[:,~ANCHOR].sum(axis=1)
    bad=np.abs(r-R0)>1e-12;bad &= e
    ix=np.flatnonzero(bad.any(axis=1))
    summary={"max_r0_error":float(np.max(np.abs((r-R0)[e]))),"first_r0_error_step":None if not len(ix) else int(s[ix[0]]),"max_wrong_references":int(bad.sum(axis=1).max()),"initial_bonds":int(e[0].sum()),"final_bonds":int(e[-1].sum()),"distance_error":derr}
    np.savez_compressed(p/"suffix.npz",step=s,atoms=a,edges=e,r0=r,energy=energy,momentum=mom)
    return {"step":s,"atoms":a,"edges":e,"r0":r,"energy":energy,"momentum":mom,"summary":summary}
def cmp(a,b):
    x=a["atoms"];y=b["atoms"];pv=np.max(np.abs(x[:,:,2:8]-y[:,:,2:8]),axis=(1,2));g=np.any(a["edges"]!=b["edges"],axis=1);idx=np.flatnonzero(g)
    return {"topology_exact":bool(not g.any()),"first_graph_difference":None if not len(idx) else int(a["step"][idx[0]]),"max_position_velocity_error":float(pv.max()),"max_force_error":float(np.max(np.abs(x[:,:,8:11]-y[:,:,8:11]))),"max_energy_error":float(np.max(np.abs(a["energy"]-b["energy"]))),"max_momentum_error":float(np.max(np.abs(a["momentum"]-b["momentum"]))),"all_arrays_exact":bool(np.array_equal(x,y))}
def restart(p):
    return f"""read_restart {p.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep 0.001
"""
def main(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M7R","cases":{},"gates":{}}
    try:
        z=verify("E83M7","e83m7-roof.zip","4ff62a421655f0b3f2195b4c5635850e30199264be7b05c17c2627ec9516edc4",53,"e83m7-comparison.json")
        verify("E83M7D","e83m7d-restart.zip","ec1a6f153ca2c0e5b5560a5d108b9977280b94741f1f6b83f3a9510857996d95",56,"e83m7d/result.json")
        p=out/"archived.restart"
        with zipfile.ZipFile(z) as f:p.write_bytes(f.read("e83m7-input/step3000.restart"))
        expected="d6a6931b51e4b0efa91f5fe2d70c97cc94d069073d6ba8da1aaa071f64eb92dc";req(sha(p)==expected,"archived checkpoint")
        bad=out/"corrupt.restart";raw=bytearray(p.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw);r["gates"]["corrupt_rejected"]=sha(bad)!=expected
        vv={}
        for name in "ABC":
            d=out/name;d.mkdir()
            if name=="A":
                (d/"material.data").write_text(material());cmd=setup(.2,CRIT,True)+"run 3000\nwrite_restart step3000.restart\n"+refs()+"run 3000\n"
            else:
                f=d/"input.restart";f.write_bytes(p.read_bytes());req(sha(f)==expected,"input hash")
                cmd=restart(f)+outputs(.2,True)+refs()
                if name=="C":
                    # Capture zero-step setup independently, retaining all fixes and computes.
                    cmd=cmd.replace("state.dump","setup-state.dump").replace("bonds.dump","setup-bonds.dump").replace("refs.dump","setup-refs.dump")
                    cmd+="run 0\nundump state\nundump topology\nundump references\ndump state all custom 10 state.dump id mass x y z vx vy vz fx fy fz c_live\ndump_modify state sort id format float %.17g\ndump topology all local 10 bonds.dump c_edges[1] c_edges[2] c_edges[3]\ndump references all local 10 refs.dump c_edges[1] c_edges[2] c_ref[1] c_ref[2]\ndump_modify references format float %.17g\nrun 3000 pre yes\n"
                else:cmd+="run 3000\n"
            elapsed=execute(d,cmd)
            if name=="A":
                r["gates"]["A_checkpoint_exact"]=sha(d/"step3000.restart")==expected
                q=analyze(d,.2,CRIT,True,elapsed);r["A_physics"]=q;r["gates"]["A_physics"]=all(q["gates"].values())
            vv[name]=suffix(d);r["cases"][name]=dict(vv[name]["summary"],wall_s=elapsed)
        a,b,c=(vv[n] for n in "ABC")
        sx=parse(out/"C/setup-state.dump");se=parse(out/"C/setup-bonds.dump",True)
        r["gates"]["zero_step_state"]=set(sx)==set(se)=={START} and np.array_equal(sx[START][:,0:8],a["atoms"][0,:,0:8]) and np.array_equal(sx[START][:,11],a["atoms"][0,:,11]) and np.array_equal(se[START],a["edges"][0]) and np.max(np.abs(sx[START][:,8:11]-a["atoms"][0,:,8:11]))<=1e-10
        r["comparisons"]={"AB":cmp(a,b),"AC":cmp(a,c)}
        r["historical"]={}
        with zipfile.ZipFile(z) as f:
            for name,member,off in (("A","e83m7-producer/weak/series.npz",300),("B","e83m7-consumer/series.npz",0)):
                with np.load(io.BytesIO(f.read(member)),allow_pickle=False) as q:
                    v=vv[name];hist={"topology_exact":bool(np.array_equal(q["edges"][off:],v["edges"])),"max_posvel_error":float(np.max(np.abs(q["atoms"][off:,:,2:8]-v["atoms"][:,:,2:8])))}
                    r["historical"][name]=hist;r["gates"]["historical_"+name]=hist["topology_exact"] and hist["max_posvel_error"]<=1e-10
        ab,ac=r["comparisons"]["AB"],r["comparisons"]["AC"]
        r["gates"].update(negative_reproduced=not ab["topology_exact"] and b["summary"]["max_r0_error"]>1e-12,A_reference=a["summary"]["max_r0_error"]<=1e-12,C_reference=c["summary"]["max_r0_error"]<=1e-12,C_topology=ac["topology_exact"],C_trajectory=ac["max_position_velocity_error"]<=1e-10,C_energy_momentum=ac["max_energy_error"]<=1e-9 and ac["max_momentum_error"]<=1e-9)
        r["gates"]={k:bool(v) for k,v in r["gates"].items()};r["status"]="passed_limited" if all(r["gates"].values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M7R_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1]).resolve()))
