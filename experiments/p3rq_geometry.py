"""P3RQ: native depression geometry on disposable copies, no physical advances."""
import hashlib,inspect,json,pathlib,resource,sys,time,traceback
import numpy as np
from importlib.metadata import version
from landlab import RasterModelGrid,NodeStatus
from landlab.components import DepressionFinderAndRouter
K=1/128;A=4.;SH=(5,9);LEVELS=[1+K*u for u in (0,.5,1,1.5,2,2.5,3,4)]
FIX={
 "slope":[0,1,2,3,4,5,6,7,8],
 "single":[0,2,1,3,4,5,6,7,8],
 "raised":[0,2.5,1,3,4,5,6,7,8],
 "separate":[0,2,1,1.5,4,1.5,1,3,0],
 "connected":[0,2,1,1.5,.5,1.5,1,3,0],
 "closed":[0,2,1,3,4,5,6,7,8]}
def req(x,msg):
    if not bool(x):raise ValueError(msg)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def owner(name):
    z=[1+K*(FIX[name][x] if y==2 else 12+x/4+abs(y-2)) for y in range(5) for x in range(9)]
    h=[.04 if i==20 else 0. for i in range(45)]
    status=[int(NodeStatus.CORE if 0<i%9<8 and 0<i//9<4 else NodeStatus.FIXED_VALUE if name!="closed" and i in (18,26) else NodeStatus.CLOSED) for i in range(45)]
    return {"name":name,"shape":list(SH),"dx_m":2.,"z":z,"H_m3":h,"status":status}
def make(o):
    g=RasterModelGrid(SH,xy_spacing=2.)
    g.status_at_node[:]=o["status"]
    g.at_node["topographic__elevation"]=np.array(o["z"],dtype=float)
    g.at_node["worldlab__water_volume"]=np.array(o["H_m3"],dtype=float)
    d=DepressionFinderAndRouter(g,routing="D4",pits=None,reroute_flow=False)
    return g,d
def snapshot(g,d,o):
    before=digest(o)
    raw={"owner_before":before}
    try:
        d.map_depressions()
        dep=g.at_node["depression__depth"]
        groups=[]
        for code,sill,area,vol in zip(d.lake_codes,d.lake_outlets,d.lake_areas,d.lake_volumes):
            members=np.where(d.lake_map==code)[0].tolist()
            sill=int(sill);z=o["z"];level=z[sill]
            curves=[{"level":lev,"volume_m3":sum(A*max(0,min(lev,level)-z[i]) for i in members),"wet_area_m2":sum(A for i in members if min(lev,level)>z[i])} for lev in LEVELS]
            groups.append({"nodes":members,"sill":sill,"sill_z":level,"area_m2":float(area),"capacity_m3":float(vol),"curve":curves})
        raw.update(groups=sorted(groups,key=lambda x:x["nodes"]),depth=dep.tolist(),outlet_map=g.at_node["depression__outlet_node"].tolist(),lake_map=d.lake_map.tolist(),number=int(d.number_of_lakes))
    except Exception as e:raw.update(error=repr(e),traceback=traceback.format_exc())
    raw.update(owner_after=digest(o),grid_z=g.at_node["topographic__elevation"].tolist(),grid_H_m3=g.at_node["worldlab__water_volume"].tolist(),grid_status=g.status_at_node.tolist(),flow_fields=sorted(k for k in g.at_node.keys() if k.startswith("flow__") or k=="surface_water__discharge"))
    return raw
def main(p):
    p.mkdir(parents=True,exist_ok=True);t=time.monotonic()
    b=pathlib.Path(inspect.getsourcefile(DepressionFinderAndRouter)).read_bytes();sha=hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
    r={"version":version("landlab"),"source_blob":sha,"cases":{},"calls":0}
    req(r["version"]=="2.11.0" and sha=="3205fa8d9ace6de64f02d10f9537a00b98d48697","source")
    for name in FIX:
        o=owner(name);g,d=make(o);rows=[snapshot(g,d,o)];r["calls"]+=1
        if name!="closed":
            rows.append(snapshot(g,d,o));r["calls"]+=1
            g2,d2=make(o);rows.append(snapshot(g2,d2,o));r["calls"]+=1
        r["cases"][name]={"input":o,"queries":rows}
        write(p/"partial.json",r)
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,physical_advances=0)
    write(p/"result.json",r);print(json.dumps({"calls":r["calls"],"wall_s":r["wall_s"],"cases":{k:[{"number":v.get("number"),"error":v.get("error"),"groups":v.get("groups")} for v in x["queries"][:1]] for k,x in r["cases"].items()}}));return 0
if __name__=="__main__":sys.exit(main(pathlib.Path(sys.argv[1])))
