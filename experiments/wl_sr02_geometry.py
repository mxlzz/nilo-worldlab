"""WL-SR-02: read-only geometry of retained producer owners."""
import hashlib,heapq,inspect,io,json,pathlib,resource,sys,time,zipfile
from importlib.metadata import version
import numpy as np
import xarray as xr
from landlab import RasterModelGrid
from landlab.components import DepressionFinderAndRouter
import p3rq_geometry as q

A=4.; EPS=1e-12
ARCH={
"P72K":("p72k-integration.zip","87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe"),
"E81RC":("e81rc-horizon.zip","70e84f49270c35b4f7fea3da37e5de81a831bd9b141cfa1cb79188d680131cf3")}
def req(v,m):
    if not bool(v): raise ValueError(m)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def write(path,value): path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")
def arr(a): return np.asarray(a).tolist()
def signature(ds):
    h=hashlib.sha256(json.dumps(dict(ds.attrs),sort_keys=True,default=str).encode())
    for k in sorted(ds.variables):
        x=ds[k];v=np.asarray(x.values)
        h.update(json.dumps([k,list(x.dims),v.dtype.str,list(v.shape),dict(x.attrs)],sort_keys=True,default=str).encode());h.update(v.tobytes())
    return h.hexdigest()
def neighbors(i,nx,ny):
    y,x=divmod(i,nx)
    return [j for j in (i-nx if y else -1,i+nx if y<ny-1 else -1,i-1 if x else -1,i+1 if x<nx-1 else -1) if j>=0]
def oracle(o):
    z=np.array(o["z"]);s=np.array(o["status"]);ny,nx=o["shape"];core=s==0;active=(s==0)|(s==1)
    d=np.full(len(z),np.inf);queue=[]
    for i in np.flatnonzero(s==1):
        d[i]=z[i];heapq.heappush(queue,(float(d[i]),int(i)))
    req(queue,"no open boundary")
    while queue:
        lev,i=heapq.heappop(queue)
        if lev!=d[i]: continue
        for j in neighbors(i,nx,ny):
            if not active[j]:continue
            new=max(lev,z[j])
            if new<d[j]:d[j]=new;heapq.heappush(queue,(float(new),j))
    req(np.isfinite(d[core]).all(),"unreachable core")
    dep=np.zeros(len(z));dep[core]=d[core]-z[core]
    escape=z.copy();escape[core]=d[core]
    return arr(dep),arr(escape)
def query(o):
    ny,nx=o["shape"];g=RasterModelGrid((ny,nx),xy_spacing=2.)
    g.status_at_node[:]=o["status"];g.at_node["topographic__elevation"]=np.array(o["z"],dtype=float)
    g.at_node["worldlab__water_volume"]=np.array(o["H_m3"],dtype=float)
    owner=q.digest(o);d=DepressionFinderAndRouter(g,routing="D4",pits=None,reroute_flow=False)
    d.map_depressions();groups=[]
    for code,sill,area,vol in zip(d.lake_codes,d.lake_outlets,d.lake_areas,d.lake_volumes):
        i=int(sill);groups.append({"nodes":np.flatnonzero(d.lake_map==code).tolist(),"sill":i,"sill_z":o["z"][i],"area_m2":float(area),"capacity_m3":float(vol)})
    depth,escape=oracle(o)
    return {"owner_before":owner,"owner_after":q.digest(o),"grid_z":arr(g.at_node["topographic__elevation"]),"grid_H_m3":arr(g.at_node["worldlab__water_volume"]),"grid_status":arr(g.status_at_node),"flow_fields":sorted(k for k in g.at_node if k.startswith("flow__") or k=="surface_water__discharge"),"groups":sorted(groups,key=lambda x:x["nodes"]),"depth":arr(g.at_node["depression__depth"]),"oracle_depth":depth,"oracle_escape":escape,"lake_map":arr(d.lake_map),"outlet_map":arr(g.at_node["depression__outlet_node"])}
def load_archive(root,label):
    path=root/label;name,expected=ARCH[label];raw=(path/name).read_bytes();m=json.loads((path/"archive_manifest.json").read_text())
    req(sha(raw)==expected==m["zip_sha256"] and len(raw)==m["zip_bytes"],"zip "+label)
    f=zipfile.ZipFile(io.BytesIO(raw));names=[i.filename for i in f.infolist() if not i.is_dir()]
    req(f.testzip() is None and len(names)==len(set(names)) and set(names)==set(m["members"]),"members "+label)
    for n,v in m["members"].items():
        b=f.read(n);req(len(b)==v["bytes"] and sha(b)==v["sha256"],"member "+n)
    return f,{"zip_sha256":expected,"members":len(names),"all_members_rehashed":True}
def read_owner(raw,n,k):
    with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:ds=x.load()
    before=signature(ds)
    req(int(ds.attrs["step"])==k and abs(float(ds.attrs["time_s"])-k*.1)<=EPS and ds.attrs["dx_m"]==2.,"clock")
    g=RasterModelGrid((n,n),xy_spacing=2.);g.set_closed_boundaries_at_grid_edges(True,True,True,True);g.status_at_node[n//2]=1
    core=g.status_at_node==0;active=np.zeros(g.number_of_links,dtype=int);active[g.active_links]=1
    fixed={"status":g.status_at_node,"core":core,"x":g.node_x,"y":g.node_y,"active":active,"tail":g.node_at_link_tail,"head":g.node_at_link_head}
    for key,v in fixed.items():req(np.array_equal(ds[key].values,v),"topology "+key)
    V=ds.V_class.values;H=ds.H.values;B=ds.bedrock.values;Z=ds.z0.values
    req(V.shape==(n*n,2) and all(np.isfinite(a).all() for a in (V,H,B,Z)) and (V>=0).all() and (H>=0).all() and (V[~core]==0).all() and (H[~core]==0).all(),"stocks")
    z=np.where(core,B+V.sum(axis=1)/2.4,Z)
    o={"shape":[n,n],"dx_m":2.,"z":arr(z),"H_m3":arr(H),"status":arr(g.status_at_node)}
    return ds,before,o,arr(Z),arr(B)
def main(root,out):
    out.mkdir(exist_ok=True,parents=True);t=time.monotonic()
    raw=pathlib.Path(inspect.getsourcefile(DepressionFinderAndRouter)).read_bytes()
    blob=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
    req(version("landlab")=="2.11.0" and blob=="3205fa8d9ace6de64f02d10f9537a00b98d48697","provider")
    r={"version":version("landlab"),"source_blob":blob,"physical_advances":0,"calls":0,"fixtures":{},"archives":{},"trajectories":{}}
    for name in q.FIX:
        o=q.owner(name);g,d=q.make(o);x=q.snapshot(g,d,o);r["calls"]+=1
        if name!="closed":x["oracle_depth"],x["oracle_escape"]=oracle(o)
        r["fixtures"][name]={"input":o,"query":x}
    write(out/"partial.json",r)
    expected={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    for name,case in r["fixtures"].items():
        o=case["input"];x=case["query"]
        req(x["owner_before"]==x["owner_after"]==q.digest(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"],"fixture immutable "+name)
        if name=="closed":
            req("requires that there is at least one open boundary node" in x.get("error",""),"closed fixture")
        else:
            req("error" not in x and np.max(np.abs(np.array(x["depth"])-x["oracle_depth"]))<=EPS,"fixture oracle "+name)
            req([(v["nodes"],v["sill"],v["capacity_m3"]) for v in x["groups"]]==expected[name],"fixture analytical "+name)
    for label in ARCH:
        f,meta=load_archive(root,label);r["archives"][label]=meta
        if label=="P72K":
            cases=[(seed,17,[(k,f"reference/{seed}_live/step{k:04d}.nc") for k in (0,240,480)]) for seed in ("seed26061109","seed26061110")]
        else:cases=[("seed26061111_rc",47,[(k,f"e81rc-producer/trajectory/step{k}.nc") for k in (240,300,360,420,480)])]
        with f:
            for name,n,paths in cases:
                rows=[];base=None
                for k,path in paths:
                    raw=f.read(path);ds,before,o,z0,b=read_owner(raw,n,k)
                    if base is None:base=(z0,b,o["status"])
                    req(base==(z0,b,o["status"]),"fixed geometry")
                    x=query(o);r["calls"]+=1
                    req(signature(ds)==before,"owner mutation")
                    rows.append({"step":k,"member":path,"sha256":sha(raw),"owner_before":before,"owner_after":signature(ds),"input":o,"query":x})
                    if len(rows)==1:
                        fresh=query(o);r["calls"]+=1
                        hzero={**o,"H_m3":[0.]*len(o["z"])};hz=query(hzero);r["calls"]+=1
                        zref={**hzero,"z":z0};zr=query(zref);r["calls"]+=1
                r["trajectories"][name]={"rows":rows,"z0":{"input":zref,"query":zr},"fresh":fresh,"hzero":{"input":hzero,"query":hz}}
                write(out/"partial.json",r)
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    req(r["calls"]==26,"budget")
    write(out/"result.json",r);print(json.dumps({"calls":r["calls"],"wall_s":r["wall_s"]}))
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
