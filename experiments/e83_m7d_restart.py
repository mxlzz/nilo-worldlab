"""M7D: targeted diagnosis, not a retry of M7 or a change of its gates."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
from e83_m7_roof3d import X,N,BI,BJ,I,J,R0,EDGES,LOOK,ANCHOR,K,A,RC,setup,outputs,parse,ROOT
from e83_m4a_bpm import execute,req,sha,write
P=ROOT/"evidence/E8/E83M7";START=3000;END=3300;CRIT=.005
def extract(out):
    p=P/"e83m7-roof.zip";m=json.loads((P/"archive_manifest.json").read_text())
    req(p.stat().st_size==17671222 and sha(p)==m["zip_sha256"]=="4ff62a421655f0b3f2195b4c5635850e30199264be7b05c17c2627ec9516edc4","M7 zip")
    with zipfile.ZipFile(p) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==53 and set(names)==set(m["members"]),"members")
        for n,a in m["members"].items():
            b=z.read(n);req(len(b)==a["bytes"] and hashlib.sha256(b).hexdigest()==a["sha256"],"member")
        r=json.loads(z.read("e83m7-comparison.json"));req(r==json.loads((P/"readback.json").read_text()) and r["status"]=="negative_or_inconclusive","M7 report")
        f=out/"archived.restart";f.write_bytes(z.read("e83m7-input/step3000.restart"));req(sha(f)==r["producer"]["checkpoint_sha256"],"parent hash")
    return f
def instruments():
    return """dump_modify state every 1
dump_modify topology every 1
compute ref all bond/local dist b1
dump references all local 1 refs.dump c_edges[1] c_edges[2] c_ref[1] c_ref[2]
dump_modify references format float %.17g
dump ordering all custom 1 order.dump id
dump_modify ordering sort off
"""
def dense(p,local):
    lines=p.read_text().splitlines();data={};i=0
    while i<len(lines):
        req(lines[i]=="ITEM: TIMESTEP","dense timestep");step=int(lines[i+1]);n=int(lines[i+3])
        header="ITEM: ENTRIES c_edges[1] c_edges[2] c_ref[1] c_ref[2]" if local else "ITEM: ATOMS id"
        req(lines[i+8]==header,"dense header "+lines[i+8])
        arr=np.array([[float(v) for v in lines[i+9+j].split()] for j in range(n)]).reshape(n,4 if local else 1);req(np.isfinite(arr).all(),"dense finite")
        if step in data:req(np.array_equal(data[step],arr),"duplicate dense frame")
        data[step]=arr;i+=9+n
    req(set(data)==set(range(START,END+1)),"dense timeline")
    return data
def series(p):
    atoms=parse(p/"state.dump");edges=parse(p/"bonds.dump",True);ss=np.arange(START,END+1)
    req(all(i in atoms and i in edges for i in ss),"state timeline")
    a=np.stack([atoms[i] for i in ss]);e=np.stack([edges[i] for i in ss])
    order=dense(p/"order.dump",False);raw=dense(p/"refs.dump",True);r0=np.zeros(e.shape);dist=np.zeros(e.shape);edge_order=np.full(e.shape,-1,int)
    for i,s in enumerate(ss):
        ids=order[s][:,0];req(np.array_equal(np.sort(ids),np.arange(1,N+1)),"raw IDs")
        rr=raw[s];keys=[tuple(sorted((int(x[0]),int(x[1])))) for x in rr];req(len(set(keys))==len(keys) and all(k in LOOK for k in keys),"ref IDs")
        ix=[LOOK[k] for k in keys];mask=np.zeros(len(EDGES),bool);mask[ix]=True;req(np.array_equal(mask,e[i]),"ref topology")
        edge_order[i,:len(ix)]=ix;r0[i,ix]=rr[:,3];dist[i,ix]=rr[:,2]
    d=np.linalg.norm(a[:,BJ,2:5]-a[:,BI,2:5],axis=2);de=np.zeros((len(ss),N),int)
    for j,(i,k) in enumerate(zip(BI,BJ)):de[:,i]+=e[:,j];de[:,k]+=e[:,j]
    req(np.all(a[:,:,0]==np.arange(1,N+1)) and np.all(a[:,:,1]==1) and np.array_equal(de,a[:,:,11]),"IDs/mass/degree")
    req(not np.any(e[1:]&~e[:-1]) and np.all(r0[e]>0),"topology/reference")
    derr=float(np.max(np.abs(dist[e]-d[e])));req(derr<=1e-12,"native distance")
    order=np.stack([order[i][:,0] for i in ss]);referr=float(np.max(np.abs((r0-R0)[e])))
    # Compare native force with observed live topology and original reference length.
    f=np.zeros_like(a[:,:,8:11])
    for t in range(len(ss)):
        q=a[t,BJ,2:5]-a[t,BI,2:5];r=d[t];val=K*(r-R0)[:,None]*q/np.maximum(r[:,None],1e-15)*e[t,:,None]
        np.add.at(f[t],BI,val);np.add.at(f[t],BJ,-val)
        q=a[t,J,2:5]-a[t,I,2:5];r=np.linalg.norm(q,axis=1);on=r<RC;val=(-A*np.pi/RC*np.sin(np.pi*r[on]/RC))[:,None]*q[on]/np.maximum(r[on,None],1e-15)
        np.add.at(f[t],I[on],val);np.add.at(f[t],J[on],-val)
    f[:,~ANCHOR,2]-=.2
    ferr=np.max(np.abs(a[:,:,8:11]-f),axis=(1,2))
    np.savez_compressed(p/"diagnostics.npz",step=ss,atoms=a,edges=e,r0=r0,dist=dist,order=order,edge_order=edge_order,force_error=ferr)
    return {"step":ss,"atoms":a,"edges":e,"r0":r0,"dist":d,"order":order,"edge_order":edge_order,"force_error":ferr,"summary":{"reference_length_error":referr,"native_distance_error":derr,"max_force_formula_error":float(ferr.max()),"initial_bonds":int(e[0].sum()),"final_bonds":int(e[-1].sum()),"order_changes":int(np.count_nonzero(np.any(order[1:]!=order[:-1],axis=1)))}}
def first(s,mask):
    i=np.flatnonzero(mask);return None if len(i)==0 else int(s[i[0]])
def compare(a,b):
    s=a["step"];x=a["atoms"];y=b["atoms"];e=a["edges"];h=b["edges"];d=np.max(np.abs(x-y),axis=1);pv=np.max(d[:,2:8],axis=1);force=np.max(d[:,8:11],axis=1)
    diff=np.any(e!=h,axis=1);common=e&h
    rdiff=np.max(np.where(common,np.abs(a["r0"]-b["r0"]),0),axis=1)
    out={"first_posvel_nonzero":first(s,pv>0),"first_posvel_over_gate":first(s,pv>1e-10),"first_force_nonzero":first(s,force>0),"first_graph_difference":first(s,diff),"first_raw_atom_order_difference":first(s,np.any(a["order"]!=b["order"],axis=1)),"first_raw_edge_order_difference":first(s,np.any(a["edge_order"]!=b["edge_order"],axis=1)),"max_posvel_error":float(pv.max()),"max_force_error":float(force.max()),"max_common_r0_error":float(rdiff.max()),"first_divergent_bonds":[]}
    if diff.any():
        t=int(np.flatnonzero(diff)[0]);prev=max(t-1,0)
        for k in np.flatnonzero(e[t]!=h[t]):
            q={"edge":list(map(int,EDGES[k]))}
            for role,v in (("left",a),("right",b)):
                ref=v["r0"][prev,k] if v["edges"][prev,k] else R0[k];strain=(v["dist"][t,k]-ref)/ref
                q[role]={"live":bool(v["edges"][t,k]),"prior_r0":float(ref),"strain":float(strain),"prior_strain":float((v["dist"][prev,k]-ref)/ref),"absolute_margin":float(abs(strain)-CRIT)}
            out["first_divergent_bonds"].append(q)
    return out
def historical(a,c):
    with zipfile.ZipFile(P/"e83m7-roof.zip") as z:
        out={}
        for name,v,member,off in (("A",a,"e83m7-producer/weak/series.npz",300),("C",c,"e83m7-consumer/series.npz",0)):
            with np.load(io.BytesIO(z.read(member)),allow_pickle=False) as x:
                old=x["atoms"][off:off+31];ed=x["edges"][off:off+31]
                out[name]={"max_posvel_error":float(np.max(np.abs(old[:,:,2:8]-v["atoms"][::10,:,2:8]))),"topology_exact":bool(np.array_equal(ed,v["edges"][::10]))}
        return out
def producer_script(off):
    cmd=setup(.2,CRIT,True)
    if off:cmd=cmd.replace("neighbor 0.3 bin","atom_modify sort 0 0.0\nneighbor 0.3 bin",1)
    return cmd+"run 3000\nwrite_restart step3000.restart\n"+instruments()+"run 300\n"
def consumer_script(path,off):
    cmd=f"""read_restart {path.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep 0.001
"""
    if off:cmd+="atom_modify sort 0 0.0\n"
    return cmd+outputs(.2,True)+instruments()+"run 300\n"
def main(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M7D","cases":{}}
    try:
        archived=extract(out);v={}
        from e83_m7_roof3d import material
        for name,off,source in (("A",False,None),("B",False,"A"),("C",False,"archived"),("D",True,None),("E",True,"D")):
            p=out/name;p.mkdir()
            if source is None:
                (p/"material.data").write_text(material());cmd=producer_script(off)
            else:
                f=archived if source=="archived" else out/source/"step3000.restart"
                (p/"input.restart").write_bytes(f.read_bytes());req(sha(p/"input.restart")==sha(f),"input digest")
                cmd=consumer_script(p/"input.restart",off)
            elapsed=execute(p,cmd);v[name]=series(p);r["cases"][name]=dict(v[name]["summary"],wall_s=elapsed)
            if source is None:r["cases"][name]["checkpoint_sha256"]=sha(p/"step3000.restart")
            else:r["cases"][name]["input_sha256"]=sha(p/"input.restart")
        r["comparisons"]={a+b:compare(v[a],v[b]) for a,b in (("A","B"),("A","C"),("D","E"))}
        r["historical"]=historical(v["A"],v["C"])
        r["status"]="diagnostic_complete"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M7D_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="diagnostic_complete")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1]).resolve()))
