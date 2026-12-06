"""P5RA dry finite rock/regolith bench. Native weathering proposals, exclusive stock."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import ExponentialWeathererIntegrated
assert landlab.__version__=="2.11.0"
VERSION="P5RA-v1";A=4.;PHI=.4;RHO=2650.;EXP=1/(1-PHI);W0=.0001;STAR=.1;DT=5.;N=25
IDS=np.array([6,7,8,11,12,13,16,17,18]);HALO=np.ones(N,dtype=bool);HALO[IDS]=False
B0=np.zeros(N);S0=np.zeros(N)
B0[IDS]=A*np.array([.2,.2,.2,.001,0,.2,.2,.2,.2])
S0[IDS]=(1-PHI)*A*np.array([0,.2,.4,0,0,.1,.05,.2,.1])
TOTAL=math.fsum((B0+S0).tolist())
PARAMS={"A_m2":A,"phi":PHI,"rho_kg_m3":RHO,"expansion":EXP,"w0_m_year":W0,"decay_m":STAR,"dt_year":DT,"core":IDS.tolist(),"version":VERSION}
def canon(s):return json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(s):return hashlib.sha256(canon(s)).hexdigest()
def write(p,s):p.write_text(json.dumps(s,indent=2,sort_keys=True,allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def initial(mode="active"):return {"version":VERSION,"mode":mode,"epoch":0,"B":B0.tolist(),"S":S0.tolist()}
def validate(s,epoch=None):
    assert set(s)=={"version","mode","epoch","B","S"} and s["version"]==VERSION and s["mode"] in ("active","control")
    assert type(s["epoch"]) is int and 0<=s["epoch"]<=20 and (epoch is None or s["epoch"]==epoch)
    B,S=(np.asarray(s[n],dtype=float) for n in ("B","S"))
    assert B.shape==S.shape==(N,) and all(np.all(np.isfinite(x)) and np.all(x>=0) and np.all(x[HALO]==0) for x in (B,S))
    res=abs(math.fsum((B+S).tolist())-TOTAL)
    assert res<=1e-9 and res*RHO<=1e-5
    return B,S
def geometry(s):
    B,S=validate(s);b=B/A;h=S/((1-PHI)*A);return b,h,b+h
def observe(s):
    old=digest(s);b,h,z=geometry(s);z[:]=-999
    assert digest(s)==old
def oracle(h,dt,w):return STAR/EXP*np.log1p(EXP*w*np.exp(-h/STAR)*dt/STAR)
def advance(s,observed=False):
    B,S=validate(s);old=digest(s);b,h,z=geometry(s)
    if observed:observe(s)
    w=W0 if s["mode"]=="active" else 0.
    g=RasterModelGrid((5,5),xy_spacing=2.)
    assert np.array_equal(g.core_nodes,IDS)
    gridh=g.add_field("soil__depth",h.copy(),at="node")
    p=ExponentialWeathererIntegrated(g,soil_production__maximum_rate=w,soil_production__decay_depth=STAR,soil_production__expansion_factor=EXP)
    p.run_one_step(DT)
    d=g.at_node["soil_production__dt_weathered_depth"].copy();prod=g.at_node["soil_production__dt_produced_depth"].copy();rate=g.at_node["soil_production__rate"].copy()
    ref=np.zeros(N);ref[IDS]=oracle(h[IDS],DT,w);ref_rate=np.zeros(N);ref_rate[IDS]=w*np.exp(-h[IDS]/STAR)
    err=float(np.max(np.abs(d-ref)));err2=float(np.max(np.abs(prod-EXP*ref)))
    assert np.array_equal(gridh,h) and np.all(d>=0) and np.all(d[HALO]==0) and np.all(prod[HALO]==0) and np.all(rate[HALO]==0)
    assert err<=1e-12 and err2<=1e-12 and np.max(np.abs(rate-ref_rate))<=1e-12
    demand=A*d;accepted=np.minimum(B,demand);Bn=B-accepted;Sn=S+accepted
    n={"version":VERSION,"mode":s["mode"],"epoch":s["epoch"]+1,"B":Bn.tolist(),"S":Sn.tolist()}
    validate(n);bb,hh,zz=geometry(n);local=float(np.max(np.abs((Bn-B)+(Sn-S))));glob=abs(math.fsum((Bn+Sn).tolist())-TOTAL)
    assert local<=1e-10 and local*RHO<=1e-6 and glob<=1e-9 and glob*RHO<=1e-5
    assert np.all(Bn<=B) and np.all(Sn>=S) and np.all(np.abs((zz-z)-(EXP-1)*accepted/A)<=1e-12)
    if observed:observe(n)
    assert digest(s)==old
    row={"epoch":n["epoch"],"before":old,"owner":digest(n),"state":n,"B_before":B.tolist(),"S_before":S.tolist(),"h_before":h.tolist(),"z_before":z.tolist(),"z_after":zz.tolist(),"rate":rate.tolist(),"proposal_m3":demand.tolist(),"accepted_m3":accepted.tolist(),"limited_ids":np.flatnonzero(demand>B).tolist(),"local_res_m3":local,"global_res_m3":glob,"oracle_error_m":err,"product_error_m":err2}
    return n,row
def evolve(s,last,out,observed=False,checkpoint=None):
    out.mkdir(parents=True,exist_ok=True);rows=[];t=time.monotonic()
    while s["epoch"]<last:
        s,row=advance(s,observed);rows.append(row);write(out/"rows.json",rows)
        if checkpoint is not None and s["epoch"]==10:write(checkpoint,{"state":s,"sha256":digest(s),"parameters":PARAMS})
    write(out/"result.json",{"last":s,"owner":digest(s),"steps":len(rows),"wall_s":time.monotonic()-t})
    return s,rows
def load(p):
    o=read(p);assert set(o)=={"state","sha256","parameters"} and o["parameters"]==PARAMS
    assert digest(o["state"])==o["sha256"];validate(o["state"],10);assert o["state"]["mode"]=="active"
    return o["state"]
def produce(out,cp):
    out.mkdir(parents=True,exist_ok=True);t=time.monotonic();rep={"experiment":"P5RA","parameters":PARAMS,"gates":{},"status":"running"};g=rep["gates"]
    try:
        a,ar=evolve(initial(),20,out/"active",checkpoint=cp)
        o,orr=evolve(initial(),20,out/"observed",True)
        c,cr=evolve(initial("control"),20,out/"control")
        g["observation"]=ar==orr and a==o
        g["control"]=all(row["state"]["B"]==B0.tolist() and row["state"]["S"]==S0.tolist() and max(row["accepted_m3"])==0 for row in cr)
        g["finite_stock"]=a["B"][11]==0 and any(11 in x["limited_ids"] for x in ar) and all(x["accepted_m3"][12]==0 for x in ar)
        m=ar[0]["accepted_m3"];g["cover"]=m[6]>1e-4 and m[7]/m[6]<.2 and m[8]<m[7]
        converted=math.fsum(x for row in ar for x in row["accepted_m3"])
        g["conversion"]=converted>.001 and any(x>y for x,y in zip(ar[-1]["z_after"],ar[0]["z_before"]))
        p=load(cp);assert p==ar[9]["state"];f=copy.deepcopy(p);move=.5*f["S"][7];f["S"][7]-=move;f["S"][8]+=move;validate(f);assert f["B"]==p["B"] and digest(p)==ar[9]["owner"]
        _,fr=advance(f);_,sr=advance(p);assert sr==ar[10]
        write(out/"fork.json",{"before":p,"event":{"donor":7,"receiver":8,"solid_m3":move},"after":f,"live":fr,"sham":sr})
        ratio=fr["accepted_m3"][7]/sr["accepted_m3"][7]
        g["causal_removal"]=ratio>=1.5 and fr["accepted_m3"][8]<sr["accepted_m3"][8] and 7 not in fr["limited_ids"] and 7 not in sr["limited_ids"] and 8 not in fr["limited_ids"] and 8 not in sr["limited_ids"]
        ref=np.zeros(N);ref[IDS]=A*oracle(S0[IDS]/((1-PHI)*A),DT*20,W0);ref=np.minimum(B0,ref)
        horizon_error=max(float(np.max(np.abs(np.asarray(a["B"])-(B0-ref)))),float(np.max(np.abs(np.asarray(a["S"])-(S0+ref)))))
        g["horizon_oracle"]=horizon_error<=1e-10
        rep.update(converted_m3=converted,converted_kg=converted*RHO,initial_cover_ratio=m[7]/m[6],fork_donor_ratio=ratio,horizon_error_m3=horizon_error,rock_remaining_m3=math.fsum(a["B"]),active_steps=20,producer_advances=62,max_local_res_m3=max(x["local_res_m3"] for x in ar+orr+cr+[fr,sr]),max_global_res_m3=max(x["global_res_m3"] for x in ar+orr+cr+[fr,sr]),max_oracle_error_m=max(x["oracle_error_m"] for x in ar+orr+cr+[fr,sr]))
        rep["status"]="passed_limited" if all(g.values()) else "negative_under_gates"
    except Exception as e:traceback.print_exc();rep.update(status="instrument_or_guard_failure",error=repr(e))
    rep.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",rep)
    print("WORLD_P5RA_PRODUCER "+json.dumps(rep,sort_keys=True),flush=True);return int(rep["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);p=load(cp);orig=read(cp);reject=[]
    for kind in ("byte","epoch","version","negative"):
        o=copy.deepcopy(orig)
        if kind=="byte":o["sha256"]="0"*64
        elif kind=="epoch":o["state"]["epoch"]=9
        elif kind=="version":o["state"]["version"]="wrong"
        else:o["state"]["B"][6]=-1.
        if kind!="byte":o["sha256"]=digest(o["state"])
        q=out/("bad-"+kind+".json");write(q,o)
        try:load(q)
        except (AssertionError,ValueError):reject.append(kind)
        else:raise AssertionError("accepted corruption "+kind)
    a,rows=evolve(p,20,out/"suffix");write(out/"result.json",{"corruptions_rejected":reject,"steps":len(rows),"owner":digest(a)})
    return 0
def compare(prod,cons,out):
    p=read(prod/"result.json");q=read(cons/"result.json");a=read(prod/"active/rows.json");b=read(cons/"suffix/rows.json")
    exact=a[10:]==b and a[-1]["owner"]==q["owner"];r={"producer":p,"consumer":q,"restart_exact":exact,"status":"passed_limited" if p["status"]=="passed_limited" and exact and q["steps"]==10 and q["corruptions_rejected"]==["byte","epoch","version","negative"] else "inconclusive"}
    write(out,r);print("WORLD_P5RA_JSON "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
