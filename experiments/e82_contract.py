"""E8.2 experimental local contract, no new physical law or external service."""
import hashlib,io,json,pathlib,sys,time,zipfile,traceback
import numpy as np
import xarray as xr
import e81_scale as s
from p3_water import digest,sha
from p3_exner import req
ROOT=s.ROOT;P=ROOT/"evidence/E8/E81";VERSION="E82-v1";ID="E82-transfer-001"
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def write(p,x):s.write(p,x)
def load_parent(k):
    zpath=P/"e81-scale.zip";man=json.loads((P/"archive_manifest.json").read_text())
    req(zpath.stat().st_size==1075826 and sha(zpath)==man["zip_sha256"]=="202859590c7e79e0c0c5be7053a8e7e9bf8c164e3a8a248c28adbf5f7116098a","archive")
    with zipfile.ZipFile(zpath) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==55 and set(names)==set(man["members"]),"members")
        for n,m in man["members"].items():
            raw=z.read(n);req(len(raw)==m["bytes"] and hashlib.sha256(raw).hexdigest()==m["sha256"],"member "+n)
        r=json.loads(z.read("e81-scale/summary.json"));req(r==json.loads((P/"readback.json").read_text()),"readback")
        case=r["cases"]["scale32"];req(case["status"]=="passed" and case["steps"]==240,"base")
        raw=z.read("e81-scale/scale32/step0120.nc")
        req(hashlib.sha256(raw).hexdigest()==case["snapshots"]["120"]["sha256"],"NC")
        with xr.open_dataset(io.BytesIO(raw),engine="scipy") as x:d=x.load()
        req(digest(d)==case["snapshots"]["120"]["owner_sha"],"owner")
        with np.load(io.BytesIO(z.read("e81-scale/scale32/series.npz")),allow_pickle=False) as a:ref=a["owner_sha"][120:128].tolist()
    k.validate(d,120);return d,ref
def cache(model):return [model.h.copy(),model.q.copy(),model.of._h_links.copy()]
def signature(model,events):return digest(model.ds),canonical(events),cache(model)
def equal_arrays(a,b):return all(np.array_equal(x,y) for x,y in zip(a,b))
def unchanged(model,events,before):
    a=signature(model,events);req(a[:2]==before[:2] and equal_arrays(a[2],before[2]),"mutation")
def index(d,xy):
    req(isinstance(xy,(list,tuple)) and len(xy)==2 and all(type(v) in (float,int) and np.isfinite(v) for v in xy),"coordinates")
    ids=np.flatnonzero((d["x"].values==xy[0])&(d["y"].values==xy[1])&d.core.values.astype(bool))
    req(len(ids)==1,"core coordinate");return int(ids[0])
def context(d,step,owner):req(type(step) is int and step==d.attrs["step"] and owner==digest(d),"stale context")
FIELDS={"H":"m3","W":"m3","E_sensible_J":"J","z":"m","T":"K"}
def query(model,b,step,owner,region,fields):
    d=model.ds;context(d,step,owner)
    req(isinstance(region,(list,tuple)) and len(region)==4,"region")
    x0,x1,y0,y1=region
    index(d,(x0,y0));index(d,(x1,y1));req(x0<=x1 and y0<=y1,"region order")
    req(isinstance(fields,dict) and bool(fields) and all(n in FIELDS and FIELDS[n]==u for n,u in fields.items()),"fields/units")
    x,y=d["x"].values,d["y"].values;ids=np.flatnonzero(d.core.values.astype(bool)&(x>=x0)&(x<=x1)&(y>=y0)&(y<=y1))
    v={n:d[n].values for n in ("H","W","E_sensible_J")};v["z"]=b.zphys(d);v["T"]=b.temp(v["E_sensible_J"],b.capacity(b.total(d),v["W"],v["H"]),d.core.values.astype(bool))
    return {"step":step,"owner":owner,"units":dict(fields),"node":ids.copy(),"x":x[ids].copy(),"y":y[ids].copy(),"values":{n:v[n][ids].copy() for n in fields}}
def reject(model,events,fn):
    before=signature(model,events)
    try:fn()
    except ValueError:pass
    else:raise ValueError("invalid request accepted")
    unchanged(model,events,before)
def queries(model,b,events):
    d=model.ds;before=signature(model,events);step=int(d.attrs["step"]);owner=digest(d);region=[20,24,20,24]
    a=query(model,b,step,owner,region,FIELDS);z=query(model,b,step,owner,region,FIELDS)
    ids=np.array([index(d,(x,y)) for y in (20,22,24) for x in (20,22,24)])
    req(np.array_equal(a["node"],ids) and np.array_equal(a["x"],d["x"].values[ids]) and np.array_equal(a["y"],d["y"].values[ids]),"query ids")
    V=d.V_class.values.sum(axis=1);H=d.H.values;W=d.W.values;E=d.E_sensible_J.values
    ref={"H":H,"W":W,"E_sensible_J":E,"z":d.bedrock.values+V/((1-b.PHI)*b.A),"T":b.TR+np.divide(E,b.CS*V+b.CW*(W+H),out=np.zeros_like(E),where=V>0)}
    req(all(np.array_equal(a["values"][n],ref[n][ids]) and np.array_equal(a["values"][n],z["values"][n]) for n in FIELDS),"query values")
    req(a["step"]==step and a["owner"]==owner and a["units"]==FIELDS,"query metadata")
    for arr in [a["node"],a["x"],a["y"],*a["values"].values()]:arr[:]=0
    unchanged(model,events,before)
    tests=[("halo",[0,24,20,24],FIELDS,step,owner),("inverted",[24,20,20,24],FIELDS,step,owner),("unaligned",[21,24,20,24],FIELDS,step,owner),("nan",[float("nan"),24,20,24],FIELDS,step,owner),("field",region,{"no":"m3"},step,owner),("unit",region,{"H":"L"},step,owner),("stale_owner",region,FIELDS,step,"0"*64),("stale_step",region,FIELDS,step-1,owner)]
    for name,r,f,k,o in tests:reject(model,events,lambda:query(model,b,k,o,r,f))
    return [x[0] for x in tests]
def client_a(d):return {"version":VERSION,"id":ID,"op":"transfer_surface_water","step":int(d.attrs["step"]),"owner":digest(d),"source":[20.,20.],"destination":[22.,20.],"amount":.001,"unit":"m3"}
def client_b(d):
    src_row,src_col=10,10;dst_row,dst_col=10,11;litres=1.
    return dict(version=VERSION,id=ID,op="transfer_surface_water",step=int(d.attrs["step"]),owner=digest(d),source=[float(src_col*2),float(src_row*2)],destination=[float(dst_col*2),float(dst_row*2)],amount=litres/1000.,unit="m3")
def apply(model,k,b,events,r):
    d=model.ds;req(set(r)==set(client_a(d)),"request fields")
    req(r["version"]==VERSION and r["op"]=="transfer_surface_water" and r["unit"]=="m3" and type(r["id"]) is str and bool(r["id"]),"contract")
    req(not any(e["request"]["id"]==r["id"] for e in events),"duplicate")
    context(d,r["step"],r["owner"]);i,j=index(d,r["source"]),index(d,r["destination"]);req(i!=j,"same node")
    a=r["amount"];req(type(a) in (float,int) and np.isfinite(a) and 0<a<=d.H.values[i],"amount")
    V=b.total(d);T=b.temp(d.E_sensible_J.values,b.capacity(V,d.W.values,d.H.values),d.core.values.astype(bool))
    energy=float(b.CW*a*(T[i]-b.TR));n=d.copy(deep=True)
    n.H.values[i]-=a;n.H.values[j]+=a;n.E_sensible_J.values[i]-=energy;n.E_sensible_J.values[j]+=energy
    dh=n.H.values-d.H.values;de=n.E_sensible_J.values-d.E_sensible_J.values
    req(abs(float(n.H.sum()-d.H.sum()))<=1e-10 and abs(float(n.E_sensible_J.sum()-d.E_sensible_J.sum()))<=.001,"global transfer")
    ex=np.zeros_like(dh);ex[i]=-a;ex[j]=a;ee=np.zeros_like(de);ee[i]=-energy;ee[j]=energy
    req(np.max(np.abs(dh-ex))<=1e-12 and np.max(np.abs(de-ee))<=.001,"local transfer")
    req(n.attrs==d.attrs and all(np.array_equal(n[x].values,d[x].values) for x in d.variables if x not in ("H","E_sensible_J")),"unchanged fields")
    k.validate(n,int(d.attrs["step"]));before=digest(d);after=digest(n);req(before!=after,"no effect")
    event={"request":json.loads(canonical(r)),"before":before,"after":after,"step":int(d.attrs["step"]),"amount_m3":float(a),"energy_J":energy}
    model.ds=n;events.append(event);return event
def rejects(model,k,b,events,r):
    d=model.ds;current=client_a(d);current["id"]="invalid"
    tests={"duplicate":dict(current,id=ID),"stale_owner":dict(current,owner="0"*64),"stale_step":dict(current,step=current["step"]-1),"halo":dict(current,source=[0.,20.]),"same":dict(current,destination=current["source"]),"nan":dict(current,amount=float("nan")),"excess":dict(current,amount=float(d.H.values[index(d,current["source"])])+1),"negative":dict(current,amount=-1.),"zero":dict(current,amount=0.),"unit":dict(current,unit="L"),"version":dict(current,version="bad"),"op":dict(current,op="bad")}
    if not events:tests.pop("duplicate")
    for n,q in tests.items():reject(model,events,lambda:apply(model,k,b,events,q))
    return sorted(tests)
def checkpoint(model,b,events,folder):
    folder.mkdir();m=b.snap(model.ds,folder/"owner.nc");write(folder/"events.json",events)
    m.update(step=int(model.ds.attrs["step"]),events_sha256=sha(folder/"events.json"),event_id=events[0]["request"]["id"])
    write(folder/"manifest.json",m);return m
def load_checkpoint(k,b,folder,expected):
    m=json.loads((folder/"manifest.json").read_text());req(m==expected and m["step"]==124,"manifest expected")
    req(sha(folder/"events.json")==m["events_sha256"],"event hash")
    events=json.loads((folder/"events.json").read_text());req(len(events)==1 and events[0]["request"]["id"]==m["event_id"]==ID and events[0]["step"]==120,"event identity")
    d=b.read(folder/"owner.nc",m,124);return d,events
def evolve(model,k,b,events,folder,first,last,observe=False,save_checkpoint=False):
    folder.mkdir();rows=[];traces=[]
    try:
        for step in range(first,last+1):
            if observe:queries(model,b,events)
            row,trace=model.advance(step);rows.append(row);traces.append(trace)
            if save_checkpoint and step==124:checkpoint(model,b,events,folder/"checkpoint")
    finally:
        b.series(rows,folder/"series.npz")
        if traces:np.savez_compressed(folder/"trace.npz",**{n:np.stack([v[n] for v in traces]) for n in traces[0]})
        write(folder/"events.json",events);b.snap(model.ds,folder/"final.nc" if len(rows)==last-first+1 else folder/"last_valid.nc")
    return rows,traces
def producer(out):
    out.mkdir();rep={"experiment":"E8.2","gates":{},"cases":{}}
    try:
        k,b,_,_=s.configure(32,26061111,"scale32");parent,ref=load_parent(k);RBD=b.load_provider(out);runs={}
        for name in ("control","query","A","B"):
            model=k.Candidate(parent,RBD);events=[];before=signature(model,events)
            if name=="query":
                rep["gates"]["query_rejections"]=queries(model,b,events);rep["gates"]["sham_rejections"]=rejects(model,k,b,events,client_a(parent))
            if name in ("A","B"):
                r=client_a(parent) if name=="A" else client_b(parent);e=apply(model,k,b,events,r)
                req(equal_arrays(cache(model),before[2]),"cache changed by transaction")
                rep["cases"][name]={"event":e,"rejections":rejects(model,k,b,events,r)}
            runs[name]=evolve(model,k,b,events,out/name,121,128,name=="query",name=="A")
        def same(a,z):return a[0]==z[0] and all(all(np.array_equal(x[n],y[n]) for n in x) for x,y in zip(a[1],z[1]))
        rep["gates"]["query_trajectory_exact"]=same(runs["control"],runs["query"])
        rep["gates"]["clients_exact"]=same(runs["A"],runs["B"]) and rep["cases"]["A"]["event"]==rep["cases"]["B"]["event"]
        rep["archive_reference_exact"]=[r["owner_sha"] for r in runs["control"][0]]==ref
        h=float(np.max(np.abs(runs["A"][1][0]["H"]-runs["query"][1][0]["H"])));e=float(np.max(np.abs(runs["A"][1][0]["E"]-runs["query"][1][0]["E"])))
        rep["effect"]={"H_m3":h,"E_J":e};rep["gates"]["causal_effect"]=h>1e-6 and e>.01
        rep["checkpoint"]=json.loads((out/"A/checkpoint/manifest.json").read_text())
        req(all(rep["gates"].values()),"producer gates");rep["status"]="passed"
    except Exception as e:traceback.print_exc();rep.update(status="failed_or_inconclusive",error=repr(e))
    write(out/"result.json",rep);print("WORLD_E82_PRODUCER "+canonical(rep),flush=True);return int(rep["status"]!="passed")
def consumer(inp,out):
    out.mkdir();rep={"experiment":"E8.2-restart","gates":{}}
    try:
        import shutil
        k,b,_,_=s.configure(32,26061111,"scale32");expected=json.loads((inp/"manifest.json").read_text());d,events=load_checkpoint(k,b,inp,expected);RBD=b.load_provider(out);model=k.Candidate(d,RBD)
        for name in ("owner.nc","events.json","manifest.json"):
            bad=out/("bad-"+name);shutil.copytree(inp,bad)
            p=bad/name
            if name=="manifest.json":
                m=json.loads(p.read_text());m["step"]=123;write(p,m)
            else:
                raw=bytearray(p.read_bytes());raw[len(raw)//2]^=1;p.write_bytes(raw)
            try:load_checkpoint(k,b,bad,expected)
            except ValueError:rep["gates"][name+"_rejected"]=True
            else:raise ValueError("corruption accepted "+name)
        current=client_a(d);reject(model,events,lambda:apply(model,k,b,events,current));rep["gates"]["restart_duplicate_rejected"]=True
        rows,traces=evolve(model,k,b,events,out/"suffix",125,128)
        rep["status"]="passed";rep["checkpoint"]=expected
    except Exception as e:traceback.print_exc();rep.update(status="failed_or_inconclusive",error=repr(e))
    write(out/"result.json",rep);print("WORLD_E82_CONSUMER "+canonical(rep),flush=True);return int(rep["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text())
    req(a["status"]==b["status"]=="passed" and a["checkpoint"]==b["checkpoint"],"run status")
    for name in ("series.npz","trace.npz"):
        with np.load(prod/"A"/name,allow_pickle=False) as x,np.load(cons/"suffix"/name,allow_pickle=False) as y:
            req(set(x.files)==set(y.files) and all(np.array_equal(x[n][4:],y[n]) for n in x.files),"restart "+name)
    req((prod/"A/events.json").read_bytes()==(cons/"suffix/events.json").read_bytes(),"event restart")
    with xr.open_dataset(prod/"A/final.nc",engine="scipy") as x,xr.open_dataset(cons/"suffix/final.nc",engine="scipy") as y:req(digest(x)==digest(y),"final owner")
    rep={"status":"passed","suffix_exact":True,"producer":a,"consumer":b};write(out,rep);print("WORLD_E82_JSON "+canonical(rep),flush=True);return 0
if __name__=="__main__":
    start=time.monotonic();mode=sys.argv[1];paths=[pathlib.Path(x) for x in sys.argv[2:]]
    rc={"producer":producer,"consumer":consumer,"compare":compare}[mode](*paths)
    print("WALL_SECONDS",time.monotonic()-start,flush=True);raise SystemExit(rc)
