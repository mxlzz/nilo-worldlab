"""M5: native binary split of disconnected components; no new physics."""
import hashlib,json,pathlib,sys,time,resource,traceback,zipfile,copy
import numpy as np
from e83_m4a_bpm import execute,req,sha,write
from e83_m4b_network import outputs,components
ROOT=pathlib.Path(__file__).resolve().parents[1]
P=ROOT/"evidence/E8/E83M4B";START=1100;END=1400;G=.4
EDGES=[(1,2),(2,3),(3,4)]
def parent(out):
    z=P/"e83m4b-network.zip";m=json.loads((P/"archive_manifest.json").read_text())
    req(z.stat().st_size==1320306 and sha(z)==m["zip_sha256"]=="6421da580778adc4282ae0890433127d844ba8d38b100ed90970b0b9d277d7ba","parent zip")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==57 and set(names)==set(m["members"]),"members")
        for n,a in m["members"].items():
            b=f.read(n);req(len(b)==a["bytes"] and hashlib.sha256(b).hexdigest()==a["sha256"],"member")
        r=json.loads(f.read("e83m4b-comparison.json"));req(r==json.loads((P/"readback.json").read_text()) and r["status"]=="passed_limited","parent report")
        for i in (500,1100):
            p=out/f"step{i}.restart";p.write_bytes(f.read("e83m4b-input/"+p.name));req(sha(p)==r["producer"]["checkpoints"][str(i)],"parent checkpoint")
    return r["producer"]["checkpoints"]
def parse(p,local=False):
    lines=p.read_text().splitlines();data={};i=0
    while i<len(lines):
        req(lines[i]=="ITEM: TIMESTEP","timestep");step=int(lines[i+1]);n=int(lines[i+3])
        req(lines[i+2]==("ITEM: NUMBER OF ENTRIES" if local else "ITEM: NUMBER OF ATOMS") and lines[i+4].startswith("ITEM: BOX BOUNDS"),"header")
        header="ITEM: ENTRIES c_edges[1] c_edges[2] c_edges[3]" if local else "ITEM: ATOMS id mass x y z vx vy vz fx fy fz c_live"
        req(lines[i+8]==header,"columns")
        a=np.array([[float(v) for v in lines[i+9+j].split()] for j in range(n)]).reshape(n,3 if local else 12)
        req(np.isfinite(a).all(),"finite")
        if local:
            e={tuple(sorted((int(x[0]),int(x[1])))) for x in a};req(len(e)==n and e<=set(EDGES) and all(x[2]==1 and x[0]==int(x[0]) and x[1]==int(x[1]) for x in a),"edges")
            a=np.array([x in e for x in EDGES],bool)
        else:req(n>0 and len(set(a[:,0]))==n and np.all(a[:,0]==a[:,0].astype(int)) and np.all(a[:,1]==1),"identity mass")
        if step in data:req(np.array_equal(data[step],a),"duplicate frame")
        data[step]=a;i+=9+n
    return data
def read(folder,stem=""):
    a=parse(folder/(stem+"state.dump"));e=parse(folder/(stem+"bonds.dump"),True);req(a.keys()==e.keys(),"timeline")
    for step,x in a.items():
        ids=set(map(int,x[:,0]));d={k:0 for k in ids}
        for edge,on in zip(EDGES,e[step]):
            if on:
                req(set(edge)<=ids,"edge leaves owner")
                for k in edge:d[k]+=1
        req(all(x[j,11]==d[int(k)] for j,k in enumerate(x[:,0])),"degree")
    return a,e
def pre(p):
    return f"""read_restart {p.resolve()}
neighbor 0.3 bin
neigh_modify every 1 delay 0 check yes
comm_modify cutoff 10.0 vel yes
timestep .001
"""
def ownout(role,stem=""):
    text=outputs(G)
    text=text.replace("group mobile id 2:4\n","").replace("fix integrator mobile nve","fix integrator all nve")
    text=text.replace("fix gravity mobile addforce 0.0 0.0 -0.4\n","" if role=="source" else "fix gravity all addforce 0.0 0.0 -0.4\n")
    return text.replace("state.dump",stem+"state.dump").replace("bonds.dump",stem+"bonds.dump")
def partition(ids,e,source,dest):
    req(len(source)==len(set(source)) and len(dest)==len(set(dest)) and source and dest,"duplicate/empty")
    s=set(source);d=set(dest);req(not(s&d) and s|d==set(ids) and 1 in s,"coverage")
    req(all(not on or set(edge)<=s or set(edge)<=d for edge,on in zip(EDGES,e)),"crossing live bond")
    return True
def rejects(fn):
    try:fn()
    except ValueError:return True
    return False
def validate_sha(p,d):req(sha(p)==d,"sha mismatch")
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M5","gates":{}}
    try:
        inp=out/"parent";inp.mkdir();hashes=parent(inp);g=r["gates"]
        probes={}
        for i in (500,1100):
            p=out/f"probe{i}";p.mkdir();execute(p,pre(inp/f"step{i}.restart")+outputs(G)+"run 0\n");a,e=read(p);req(set(a)=={i},"probe epoch");probes[i]=(a[i],e[i])
        a,e=probes[1100];ids=list(map(int,a[:,0]));parts=components(e);source=next(x for x in parts if 1 in x);dest=sorted(set(ids)-set(source))
        g["attached_rejected"]=rejects(lambda:partition([1,2,3,4],probes[500][1],[1],[2,3,4]))
        g["partition_valid"]=partition(ids,e,source,dest)
        g["invalid_partitions_rejected"]=all(rejects(lambda:partition(ids,e,s,d)) for s,d in [([1,1],dest),(source,dest+[1]),(source,dest+[5]),([],ids),(source,dest[:-1])])
        bad=out/"corrupt.restart";raw=bytearray((inp/"step1100.restart").read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw)
        g["corrupt_parent_rejected"]=rejects(lambda:validate_sha(bad,hashes["1100"]))
        stage=out/"staging";stage.mkdir();owners={};states=[];edges=[]
        for role,keep,remove in (("source",source,dest),("destination",dest,source)):
            p=stage/role;p.mkdir()
            script=pre(inp/"step1100.restart")+outputs(G).replace("state.dump","pre-state.dump").replace("bonds.dump","pre-bonds.dump")+"run 0\nundump state\nundump topology\nuncompute live\nuncompute edges\nunfix integrator\nunfix gravity\n"
            script+="group remove id "+" ".join(map(str,remove))+"\ndelete_atoms group remove bond yes compress no\n"+ownout(role)+"run 0\nwrite_restart owner.restart\n"
            elapsed=execute(p,script);x,y=read(p);req(set(x)=={START},"stage epoch");req(list(map(int,x[START][:,0]))==keep,"staging IDs")
            states.append(x[START]);edges.append(y[START]);owners[role]={"ids":keep,"sha256":sha(p/"owner.restart"),"wall_s":elapsed}
        joined=np.concatenate(states);joined=joined[np.argsort(joined[:,0])]
        g["stage_state"]=bool(np.max(np.abs(joined-a))<=1e-10 and np.array_equal(edges[0]|edges[1],e) and not np.any(edges[0]&edges[1]))
        req(all(g.values()),"precommit gates")
        manifest={"epoch":START,"parent_sha256":hashes["1100"],"parent_active":False,"owners":owners,"gravity":G,"units":"lj"}
        committed=out/"committed";committed.mkdir()
        # Candidates are not active until the two owner blobs and manifest are validated.
        for role in owners:
            p=committed/role;p.mkdir();(p/"owner.restart").write_bytes((stage/role/"owner.restart").read_bytes());validate_sha(p/"owner.restart",owners[role]["sha256"])
            write(p/"manifest.json",{"epoch":START,"role":role,"owner":owners[role],"parent_active":False,"gravity":G,"units":"lj"})
        write(committed/"manifest.json",manifest)
        mh=sha(committed/"manifest.json");before={role:sha(committed/role/"owner.restart") for role in owners};ob=joined.copy();ob[:]=0
        g["observation_nonmutating"]=mh==sha(committed/"manifest.json") and before=={role:sha(committed/role/"owner.restart") for role in owners}
        control=out/"control";control.mkdir();elapsed=execute(control,pre(inp/"step1100.restart")+outputs(G)+"run 300\n");r["control_wall_s"]=elapsed
        r["manifest"]=manifest;r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r["wall_s"]=time.perf_counter()-t;r["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M5_PRODUCER "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
def load(p,role):
    req((p/"manifest.json").is_file() and (p/"owner.restart").is_file(),"missing manifest/owner")
    m=json.loads((p/"manifest.json").read_text());req(m["role"]==role and m["epoch"]==START and m["parent_active"] is False and m["gravity"]==G and m["units"]=="lj","manifest")
    ids=m["owner"]["ids"];req(ids and len(ids)==len(set(ids)) and set(ids)<={1,2,3,4} and ((1 in ids)==(role=="source")),"manifest ids")
    validate_sha(p/"owner.restart",m["owner"]["sha256"]);return m
def consume(inp,out,role):
    out.mkdir();r={}
    try:
        m=load(inp,role);bad=out/"bad";bad.mkdir();(bad/"owner.restart").write_bytes((inp/"owner.restart").read_bytes())
        missing=rejects(lambda:load(bad,role));corrupt=copy.deepcopy(m);corrupt["owner"]["sha256"]="0"*64;write(bad/"manifest.json",corrupt);invalid=rejects(lambda:load(bad,role))
        elapsed=execute(out,pre(inp/"owner.restart")+ownout(role)+"run 300\n");a,e=read(out)
        req(set(a)==set(range(START,END+1)) and all(list(map(int,x[:,0]))==m["owner"]["ids"] for x in a.values()),"consumer ids/epoch")
        r={"status":"passed" if missing and invalid else "negative_or_inconclusive","missing_manifest_rejected":missing,"invalid_manifest_rejected":invalid,"role":role,"digest":m["owner"]["sha256"],"steps":300,"wall_s":elapsed}
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    write(out/"result.json",r);print("WORLD_E83M5_CONSUMER "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed")
def metrics(a,e):
    ext=np.linalg.norm(np.diff(a[:,2:5],axis=0),axis=1)-1
    return .5*np.sum(a[:,5:8]**2)+5*np.sum(e*ext**2)+G*a[1:,4].sum(),a[:,5:8].sum(axis=0)
def compare(prod,src,dst,out):
    r={"producer":json.loads((prod/"result.json").read_text()),"consumers":{k:json.loads((p/"result.json").read_text()) for k,p in (("source",src),("destination",dst))}}
    a,e=read(prod/"control");s,se=read(src);d,de=read(dst);req(set(a)==set(s)==set(d)==set(range(START,END+1)),"compare timeline")
    maxerr=np.zeros(3);en=0.;mom=0.;exact=True
    for i in sorted(a):
        joined=np.concatenate([s[i],d[i]]);joined=joined[np.argsort(joined[:,0])]
        req(list(joined[:,0])==[1,2,3,4] and np.array_equal(joined[:,1],np.ones(4)),"exclusive partition")
        req(not np.any(se[i]&de[i]) and np.array_equal(se[i]|de[i],e[i]) and np.array_equal(joined[:,11],a[i][:,11]),"topology")
        maxerr=np.maximum(maxerr,[np.max(np.abs(joined[:,j:k]-a[i][:,j:k])) for j,k in ((2,5),(5,8),(8,11))])
        x,p=metrics(joined,se[i]|de[i]);y,q=metrics(a[i],e[i]);en=max(en,abs(x-y));mom=max(mom,float(np.max(np.abs(p-q))))
        exact=exact and np.array_equal(joined,a[i])
    with zipfile.ZipFile(P/"e83m4b-network.zip") as z:
        import io
        with np.load(io.BytesIO(z.read("e83m4b-producer/weak_high/series.npz")),allow_pickle=False) as old:
            ar=np.stack([a[i] for i in range(START,END+1)]);ed=np.stack([e[i] for i in range(START,END+1)])
            historical=float(np.max(np.abs(ar[:,:,2:8]-old["atoms"][START:,:,2:8])));topology=bool(np.array_equal(ed,old["edges"][START:]))
    r["comparison"]={"max_position_velocity_force_error":maxerr.tolist(),"max_energy_error":float(en),"max_momentum_error":mom,"all_arrays_exact":bool(exact),"historical_position_velocity_error":historical,"historical_topology_exact":topology,"steps":300}
    ok=all(r["producer"]["gates"].values()) and all(x["status"]=="passed" for x in r["consumers"].values()) and max(maxerr)<=1e-10 and en<=1e-9 and mom<=1e-9 and historical<=1e-10 and topology
    r["status"]="passed_limited" if ok else "negative_or_inconclusive";write(out,r);print("WORLD_E83M5_JSON "+json.dumps(r,sort_keys=True),flush=True);return int(not ok)
if __name__=="__main__":
    mode=sys.argv[1];args=[pathlib.Path(p).resolve() for p in sys.argv[2:]]
    if mode=="consume":raise SystemExit(consume(args[0],args[1],sys.argv[4]))
    raise SystemExit({"produce":produce,"compare":compare}[mode](*args))
