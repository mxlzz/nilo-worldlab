"""P3RC: fixed disjoint reservoirs, native GDP, integrated seepage, sensible heat."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import GroundwaterDupuitPercolator
assert landlab.__version__=="2.11.0"
VERSION="P3RC-v1";N=25;A=4.;DX=2.;PHI=.4;L=.2;K=.001;KI=.0001;KR=.00005;REG=.01;DT=1.;CS=2120000.;CW=4180000.;TR=273.15
IDS=np.array([6,7,8,11,12,13,16,17,18]);CORE=np.zeros(N,bool);CORE[IDS]=True
B=np.ones(N);B[12]=.2
UC=np.where(CORE,PHI*A*L,0.);SC=np.where(CORE,PHI*A*B,0.);V=np.where(CORE,(1-PHI)*A*(B+L),0.)
MODES=("active","no_infil","no_recharge","K0")
PARAMS={"version":VERSION,"core":IDS.tolist(),"A_m2":A,"dx_m":DX,"phi":PHI,"upper_m":L,"lower_m":B.tolist(),"K_m_s":K,"Ki_m_s":KI,"Kr_m_s":KR,"r":REG,"dt_s":DT,"CS":CS,"CW":CW,"TR":TR}
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,s):p.write_text(json.dumps(s,indent=2,sort_keys=True,allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def cap(U,S,H):return CS*V+CW*(U+S+H)
def temp(E,C):return TR+np.divide(E,C,out=np.zeros_like(E),where=C>0)
def initial(mode="active"):
    U=np.where(CORE,.16,0.);U[12]=UC[12]
    S=np.where(CORE,PHI*A*.6,0.);S[12]=PHI*A*.199
    H=np.zeros(N);H[7]=.02
    T=np.where(CORE,300.,TR);T[12]=290.;E=cap(U,S,H)*(T-TR)
    return {"version":VERSION,"mode":mode,"epoch":0,"U":U.tolist(),"S":S.tolist(),"H":H.tolist(),"E":E.tolist()}
def validate(s,epoch=None):
    assert set(s)=={"version","mode","epoch","U","S","H","E"} and s["version"]==VERSION and s["mode"] in MODES
    assert type(s["epoch"]) is int and 0<=s["epoch"]<=20 and (epoch is None or s["epoch"]==epoch)
    U,S,H,E=(np.asarray(s[n],float) for n in ("U","S","H","E"))
    assert all(x.shape==(N,) and np.all(np.isfinite(x)) and np.all(x>=0) and np.all(x[~CORE]==0) for x in (U,S,H,E))
    assert np.all(U<=UC) and np.all(S<=SC)
    T=temp(E,cap(U,S,H));assert np.all(T[CORE]>=290-1e-10) and np.all(T[CORE]<=300+1e-10)
    init=initial(s["mode"]);assert abs(math.fsum(U.tolist()+S.tolist()+H.tolist())-math.fsum(init["U"]+init["S"]+init["H"]))<=1e-9 and abs(math.fsum(E)-math.fsum(init["E"]))<=.001
    return U,S,H,E,T
def observe(s):
    d=digest(s);U,S,H,E,T=validate(s);T[:]=-1;assert digest(s)==d
def advance(s,observed=False):
    U,S,H,E,T=validate(s);old=digest(s)
    if observed:observe(s)
    ki=0. if s["mode"]=="no_infil" else KI;kr=0. if s["mode"]=="no_recharge" else KR;k=0. if s["mode"]=="K0" else K
    Ui=np.minimum(UC,U+np.minimum(H,np.where(CORE,ki*A*DT,0.)));I=Ui-U;Hi=H-I
    prop=np.divide(Ui,UC,out=np.zeros_like(Ui),where=UC>0)*kr*A*DT
    Sr=np.minimum(SC,S+np.minimum(Ui,prop));D=Sr-S;Ur=Ui-D
    assert all(np.all(x>=0) for x in (I,Hi,D,Ur)) and np.all(I<=H+1e-14) and np.all(D<=Ui+1e-14)
    h=Sr/(PHI*A)
    g=RasterModelGrid((5,5),xy_spacing=DX);g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    assert np.array_equal(g.core_nodes,IDS)
    g.add_field("topographic__elevation",B.copy(),at="node");g.add_field("aquifer_base__elevation",np.zeros(N),at="node");g.add_field("water_table__elevation",h.copy(),at="node")
    p=GroundwaterDupuitPercolator(g,hydraulic_conductivity=k,porosity=PHI,recharge_rate=0.,regularization_f=REG)
    links=np.asarray(g.nodes_at_link);act=np.asarray(g.active_links);assert len(act)==12
    refq=np.zeros(g.number_of_links);net=np.zeros(N);gross=np.zeros(N);de=np.zeros(N);edgeE=np.zeros(g.number_of_links)
    for lid in act:
        i,j=links[lid];assert CORE[i] and CORE[j]
        q=-k*max(h[i],h[j])*(h[j]-h[i])/DX;refq[lid]=q;v=q*DX*DT
        net[i]-=v;net[j]+=v
        donor=i if v>=0 else j;gross[donor]+=abs(v);e=v*CW*(T[donor]-TR);edgeE[lid]=e;de[i]-=e;de[j]+=e
    assert np.all(gross<=Sr+1e-12)
    a=net/(A*DT);hh=h+a*DT/PHI;assert np.all(hh>=0)
    R=np.zeros(N)
    for i in IDS:
        if a[i]>0:
            J=math.log1p(math.exp((h[i]/B[i]-1)/REG)*math.expm1(a[i]*DT/(PHI*B[i]*REG)));hh[i]-=B[i]*REG*J;R[i]=A*PHI*B[i]*REG*J
    ep=np.maximum(a,0)*np.exp((hh/B-1)/REG)
    p.run_one_step(DT);hn=g.at_node["aquifer__thickness"].copy();q=g.at_link["groundwater__specific_discharge"].copy();qs=g.at_node["surface_water__specific_discharge"].copy()
    errors={"head_m":float(np.max(np.abs(hn-hh))),"q_m2s":float(np.max(np.abs(q-refq))),"endpoint_m_s":float(np.max(np.abs(qs-ep)))}
    assert all(np.isfinite(x) and x<=1e-12 for x in errors.values()) and np.all(hn>=0) and np.all(hn<=B) and np.all(R>=0)
    assert np.array_equal(g.at_node["topographic__elevation"],B) and np.all(g.at_node["aquifer_base__elevation"]==0)
    Sn=PHI*A*hn;Un=np.minimum(UC,Ur+R);O=R-(Un-Ur);Hn=Hi+O;En=E+de
    assert np.all(O>=-1e-14)
    # The accepted transfer is explicitly bounded by remaining pore capacity.
    # Roundoff can make R-(Un-Ur) tiny negative when the full R was accepted;
    # compute overflow from the capacity excess directly, not a balance residual.
    O=np.maximum(Ur+R-UC,0.);Hn=Hi+O
    n={"version":VERSION,"mode":s["mode"],"epoch":s["epoch"]+1,"U":Un.tolist(),"S":Sn.tolist(),"H":Hn.tolist(),"E":En.tolist()}
    _,_,_,_,Tn=validate(n)
    local=float(np.max(np.abs(Un+Sn+Hn-U-S-H-net)));glob=abs(math.fsum(Un.tolist()+Sn.tolist()+Hn.tolist())-math.fsum(initial(s["mode"])["U"]+initial(s["mode"])["S"]+initial(s["mode"])["H"]))
    eres=abs(math.fsum(En)-math.fsum(initial(s["mode"])["E"]));eloc=float(np.max(np.abs(En-E-de)))
    assert local<=1e-10 and glob<=1e-9 and eres<=.001 and eloc<=.001
    if observed:observe(n)
    assert digest(s)==old
    return n,{"step":n["epoch"],"before":old,"owner":digest(n),"state":n,"I_m3":I.tolist(),"D_m3":D.tolist(),"R_m3":R.tolist(),"O_m3":O.tolist(),"q_m2s":q.tolist(),"links":links.tolist(),"active_links":act.tolist(),"edge_E_J":edgeE.tolist(),"h_before_GDP_m":h.tolist(),"h_after_m":hn.tolist(),"endpoint_m_s":qs.tolist(),"net_m3":net.tolist(),"T_before_K":T.tolist(),"T_after_K":Tn.tolist(),"gross_m3":math.fsum(gross),"local_water_m3":local,"global_water_m3":glob,"local_energy_J":eloc,"global_energy_J":eres,"errors":errors}
def evolve(s,last,out,observed=False,cp=None):
    out.mkdir(parents=True,exist_ok=True);rows=[];t=time.monotonic()
    while s["epoch"]<last:
        s,row=advance(s,observed);rows.append(row);write(out/"rows.json",rows)
        if cp is not None and s["epoch"]==10:write(cp,{"state":s,"sha256":digest(s),"params":PARAMS})
    write(out/"result.json",{"state":s,"owner":digest(s),"steps":len(rows),"wall_s":time.monotonic()-t})
    return s,rows
def load(p):
    z=read(p);assert set(z)=={"state","sha256","params"} and z["params"]==PARAMS and digest(z["state"])==z["sha256"];validate(z["state"],10);assert z["state"]["mode"]=="active";return z["state"]
def totals(rows):
    return {"I7_m3":math.fsum(x["I_m3"][7] for x in rows),"D7_m3":math.fsum(x["D_m3"][7] for x in rows),"I_m3":math.fsum(v for x in rows for v in x["I_m3"]),"D_m3":math.fsum(v for x in rows for v in x["D_m3"]),"R_m3":math.fsum(v for x in rows for v in x["R_m3"]),"O_m3":math.fsum(v for x in rows for v in x["O_m3"]),"O12_m3":math.fsum(x["O_m3"][12] for x in rows),"gross_m3":math.fsum(x["gross_m3"] for x in rows),"S7_final_m3":rows[-1]["state"]["S"][7],"T12_final_K":rows[-1]["T_after_K"][12]}
def produce(out,cp):
    out.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"experiment":"P3RC","params":PARAMS,"gates":{},"status":"running"};g=r["gates"]
    try:
        a,ar=evolve(initial(),20,out/"active",cp=cp);o,orr=evolve(initial(),20,out/"observed",True)
        ni,nir=evolve(initial("no_infil"),20,out/"no_infil");nr,nrr=evolve(initial("no_recharge"),20,out/"no_recharge");k,kr=evolve(initial("K0"),20,out/"K0")
        aa,ii,rr,kk=map(totals,(ar,nir,nrr,kr));allrows=ar+orr+nir+nrr+kr
        g["observation"]=ar==orr and a==o
        g["infiltration_recharge"]=aa["I7_m3"]>1e-3 and aa["D7_m3"]>1e-4 and aa["D7_m3"]-ii["D7_m3"]>1e-6 and aa["S7_final_m3"]-ii["S7_final_m3"]>1e-6
        g["lateral_return"]=aa["gross_m3"]>1e-3 and aa["O12_m3"]>1e-3
        g["controls"]=ii["I_m3"]==0 and rr["D_m3"]==0 and all(kk[n]<=1e-12 for n in ("gross_m3","R_m3","O_m3"))
        g["thermal"]=aa["T12_final_K"]>290+1e-5
        g["balances"]=all(x["local_water_m3"]<=1e-10 and x["global_water_m3"]<=1e-9 and x["local_energy_J"]<=.001 and x["global_energy_J"]<=.001 for x in allrows)
        r.update(cases={"active":aa,"no_infil":ii,"no_recharge":rr,"K0":kk},producer_advances=100,max_water_m3=max(x["global_water_m3"] for x in allrows),max_local_water_m3=max(x["local_water_m3"] for x in allrows),max_energy_J=max(x["global_energy_J"] for x in allrows),max_local_energy_J=max(x["local_energy_J"] for x in allrows),max_errors={n:max(x["errors"][n] for x in allrows) for n in ar[0]["errors"]},status="passed_limited" if all(g.values()) else "negative_under_gates")
    except Exception as e:traceback.print_exc();r.update(status="guard_or_instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);print("WORLD_P3RC_PRODUCER "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);reject=[]
    for kind in ("hash","epoch","version","negative","overcapacity"):
        z=copy.deepcopy(o)
        if kind=="hash":z["sha256"]="0"*64
        elif kind=="epoch":z["state"]["epoch"]=9
        elif kind=="version":z["state"]["version"]="wrong"
        elif kind=="negative":z["state"]["S"][12]=-1.
        else:z["state"]["U"][12]=UC[12]+.001
        if kind!="hash":z["sha256"]=digest(z["state"])
        f=out/("bad-"+kind+".json");write(f,z)
        try:load(f)
        except (AssertionError,ValueError):reject.append(kind)
        else:raise AssertionError("accepted "+kind)
    a,rows=evolve(s,20,out/"suffix");write(out/"result.json",{"corruptions_rejected":reject,"steps":len(rows),"owner":digest(a)});return 0
def compare(prod,cons,out):
    p=read(prod/"result.json");c=read(cons/"result.json");a=read(prod/"active/rows.json");b=read(cons/"suffix/rows.json");exact=a[10:]==b and a[-1]["owner"]==c["owner"]
    r={"producer":p,"consumer":c,"restart_exact":exact,"status":"passed_limited" if p["status"]=="passed_limited" and exact and c["steps"]==10 and c["corruptions_rejected"]==["hash","epoch","version","negative","overcapacity"] else "inconclusive"}
    write(out,r);print("WORLD_P3RC_JSON "+json.dumps(r,sort_keys=True),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
