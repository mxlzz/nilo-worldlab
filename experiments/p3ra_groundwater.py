"""P3RA: GDP native head update with independent integrated regularized seepage."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import GroundwaterDupuitPercolator
assert landlab.__version__=="2.11.0"
VERSION="P3RA-v1";N=25;A=4.;DX=2.;PHI=.4;K=.001;R=.01;DT=1.
IDS=np.array([6,7,8,11,12,13,16,17,18]);HALO=np.ones(N,bool);HALO[IDS]=False
B=np.ones(N);B[12]=.2;BASE=np.zeros(N)
MODES=("active","uniform","K0")
PARAMS={"version":VERSION,"core":IDS.tolist(),"A_m2":A,"dx_m":DX,"porosity_drainable":PHI,"K_m_s":K,"regularization":R,"dt_s":DT,"thickness_m":B.tolist(),"base_m":BASE.tolist()}
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,s):p.write_text(json.dumps(s,indent=2,sort_keys=True,allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def initial(mode="active"):
    h=np.zeros(N);h[IDS]=.1 if mode=="uniform" else .6
    if mode!="uniform":h[12]=.199
    return {"version":VERSION,"mode":mode,"epoch":0,"W":(PHI*A*h).tolist(),"H":[0.]*N}
def validate(s,epoch=None):
    assert set(s)=={"version","mode","epoch","W","H"} and s["version"]==VERSION and s["mode"] in MODES
    assert type(s["epoch"]) is int and 0<=s["epoch"]<=20 and (epoch is None or s["epoch"]==epoch)
    W,H=(np.asarray(s[n],dtype=float) for n in ("W","H"))
    assert W.shape==H.shape==(N,) and all(np.all(np.isfinite(x)) and np.all(x>=0) and np.all(x[HALO]==0) for x in (W,H))
    h=W/(PHI*A);assert np.all(h<=B)
    total=math.fsum(W.tolist()+H.tolist());assert abs(total-math.fsum(initial(s["mode"])["W"]))<=1e-9
    return W,H,h
def observe(s):
    before=digest(s);W,H,h=validate(s);h[:]=-1.;assert digest(s)==before
def advance(s,observed=False):
    W,H,h=validate(s);before=digest(s)
    if observed:observe(s)
    k=0. if s["mode"]=="K0" else K
    g=RasterModelGrid((5,5),xy_spacing=DX);g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    assert np.array_equal(g.core_nodes,IDS)
    g.add_field("topographic__elevation",B.copy(),at="node");g.add_field("aquifer_base__elevation",BASE.copy(),at="node");g.add_field("water_table__elevation",h.copy(),at="node")
    p=GroundwaterDupuitPercolator(g,hydraulic_conductivity=k,porosity=PHI,recharge_rate=0.,regularization_f=R)
    assert np.array_equal(g.at_node["aquifer__thickness"],h)
    links=np.asarray(g.nodes_at_link);act=np.asarray(g.active_links);assert len(act)==12
    refq=np.zeros(g.number_of_links);net=np.zeros(N)
    for lid in act:
        i,j=links[lid];assert not HALO[i] and not HALO[j]
        q=-k*max(h[i],h[j])*(h[j]-h[i])/DX
        refq[lid]=q;net[i]-=q*DX;net[j]+=q*DX
    a=net/A;hh=h+a*DT/PHI;assert np.all(hh>=0)
    Rvol=np.zeros(N)
    for i in IDS:
        if a[i]>0:
            x=a[i]*DT/(PHI*B[i]*R);g0=math.exp((h[i]/B[i]-1)/R)
            j=math.log1p(g0*math.expm1(x));hh[i]-=B[i]*R*j;Rvol[i]=A*PHI*B[i]*R*j
    ep=np.maximum(a,0)*np.exp((hh/B-1)/R)
    p.run_one_step(DT)
    hn=g.at_node["aquifer__thickness"].copy();q=g.at_link["groundwater__specific_discharge"].copy();qs=g.at_node["surface_water__specific_discharge"].copy()
    assert all(np.all(np.isfinite(x)) for x in (hn,q,qs,Rvol)) and np.all(hn>=0) and np.all(hn<=B) and np.all(hn[HALO]==0) and np.all(Rvol>=0)
    errors={"head_m":float(np.max(np.abs(hn-hh))),"q_m2s":float(np.max(np.abs(q-refq))),"endpoint_m_s":float(np.max(np.abs(qs-ep)))}
    assert all(x<=1e-12 for x in errors.values())
    assert np.array_equal(g.at_node["topographic__elevation"],B) and np.array_equal(g.at_node["aquifer_base__elevation"],BASE) and np.array_equal(g.at_node["water_table__elevation"],hn)
    Wn=PHI*A*hn;Hn=H+Rvol;n={"version":VERSION,"mode":s["mode"],"epoch":s["epoch"]+1,"W":Wn.tolist(),"H":Hn.tolist()}
    validate(n);local=float(np.max(np.abs(Wn-W+Rvol-net*DT)));glob=abs(math.fsum(Wn.tolist()+Hn.tolist())-math.fsum(initial(s["mode"])["W"]))
    assert local<=1e-10 and glob<=1e-9 and np.all(Hn>=H)
    if observed:observe(n)
    assert digest(s)==before
    row={"step":n["epoch"],"before":before,"owner":digest(n),"state":n,"W_before":W.tolist(),"H_before":H.tolist(),"h_before":h.tolist(),"h_after":hn.tolist(),"links":links.tolist(),"active_links":act.tolist(),"q_m2s":q.tolist(),"net_m3_s":net.tolist(),"return_m3":Rvol.tolist(),"endpoint_m_s":qs.tolist(),"gross_lateral_m3":math.fsum(np.abs(q[act]*DX*DT).tolist()),"local_res_m3":local,"global_res_m3":glob,"errors":errors}
    return n,row
def evolve(s,last,out,observed=False,cp=None):
    out.mkdir(parents=True,exist_ok=True);rows=[];t=time.monotonic()
    while s["epoch"]<last:
        s,row=advance(s,observed);rows.append(row);write(out/"rows.json",rows)
        if cp is not None and s["epoch"]==10:write(cp,{"state":s,"sha256":digest(s),"params":PARAMS})
    write(out/"result.json",{"state":s,"owner":digest(s),"steps":len(rows),"wall_s":time.monotonic()-t})
    return s,rows
def load(p):
    o=read(p);assert set(o)=={"state","sha256","params"} and o["params"]==PARAMS and digest(o["state"])==o["sha256"];validate(o["state"],10);assert o["state"]["mode"]=="active";return o["state"]
def produce(out,cp):
    out.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"experiment":"P3RA","params":PARAMS,"gates":{},"status":"running"};g=r["gates"]
    try:
        a,ar=evolve(initial(),20,out/"active",cp=cp);o,orr=evolve(initial(),20,out/"observed",True)
        u,ur=evolve(initial("uniform"),20,out/"uniform");k,kr=evolve(initial("K0"),20,out/"K0")
        allrows=ar+orr+ur+kr
        g["observation"]=ar==orr and a==o
        g["controls"]=all(math.fsum(x["gross_lateral_m3"] for x in rows)<=1e-12 and math.fsum(s["H"])<=1e-12 for s,rows in ((u,ur),(k,kr)))
        first=ar[0];ret=math.fsum(a["H"]);delta=math.fsum(initial()["W"])-math.fsum(a["W"])
        g["flow_and_return"]=first["gross_lateral_m3"]>1e-4 and first["return_m3"][12]>1e-5 and ret>1e-3
        g["conservation"]=abs(delta-ret)<=1e-9 and all(x["local_res_m3"]<=1e-10 and x["global_res_m3"]<=1e-9 for x in allrows)
        endpoint_error=abs(first["return_m3"][12]-first["endpoint_m_s"][12]*DT*A)
        g["endpoint_not_integral"]=endpoint_error>1e-8
        rejected=[]
        for name in ("above","negative"):
            bad=initial();bad["W"][12]=PHI*A*(B[12]+.001) if name=="above" else -1.
            try:validate(bad)
            except AssertionError:rejected.append(name)
            else:raise AssertionError("invalid accepted")
        g["preflight"]=rejected==["above","negative"]
        r.update(first_lateral_m3=first["gross_lateral_m3"],first_center_return_m3=first["return_m3"][12],first_center_endpoint_volume_m3=first["endpoint_m_s"][12]*DT*A,endpoint_difference_m3=endpoint_error,return_m3=ret,W_decrease_m3=delta,producer_advances=80,max_local_res_m3=max(x["local_res_m3"] for x in allrows),max_global_res_m3=max(x["global_res_m3"] for x in allrows),max_errors={n:max(x["errors"][n] for x in allrows) for n in first["errors"]},status="passed_limited" if all(g.values()) else "negative_under_gates")
    except Exception as e:traceback.print_exc();r.update(status="guard_or_instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);print("WORLD_P3RA_PRODUCER "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);reject=[]
    for kind in ("hash","epoch","version","negative"):
        z=copy.deepcopy(o)
        if kind=="hash":z["sha256"]="0"*64
        elif kind=="epoch":z["state"]["epoch"]=9
        elif kind=="version":z["state"]["version"]="wrong"
        else:z["state"]["W"][12]=-1.
        if kind!="hash":z["sha256"]=digest(z["state"])
        f=out/("bad-"+kind+".json");write(f,z)
        try:load(f)
        except (AssertionError,ValueError):reject.append(kind)
        else:raise AssertionError("accepted "+kind)
    a,rows=evolve(s,20,out/"suffix");write(out/"result.json",{"corruptions_rejected":reject,"steps":len(rows),"owner":digest(a)});return 0
def compare(prod,cons,out):
    p=read(prod/"result.json");c=read(cons/"result.json");a=read(prod/"active/rows.json");b=read(cons/"suffix/rows.json")
    exact=a[10:]==b and a[-1]["owner"]==c["owner"]
    r={"producer":p,"consumer":c,"restart_exact":exact,"status":"passed_limited" if p["status"]=="passed_limited" and exact and c["steps"]==10 and c["corruptions_rejected"]==["hash","epoch","version","negative"] else "inconclusive"}
    write(out,r);print("WORLD_P3RA_JSON "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
