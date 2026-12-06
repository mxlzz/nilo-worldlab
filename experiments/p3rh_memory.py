"""P3RH: native GDP pulse memory and conservative rainfall origin substock."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import GroundwaterDupuitPercolator
assert landlab.__version__=="2.11.0"
VERSION="P3RH-v1";N=25;A=4.;DX=2.;PHI=.4;L=.2;K=.001;KI=.0001;KR=.00005;REG=.01;DT=1.;END=600;PULSE=120;MID=540
IDS=np.array([6,7,8,11,12,13,16,17,18]);CORE=np.zeros(N,bool);CORE[IDS]=True
B=np.ones(N);B[12]=.25;UC=np.where(CORE,PHI*A*L,0.);SC=np.where(CORE,PHI*A*B,0.)
G=RasterModelGrid((5,5),xy_spacing=DX);G.set_closed_boundaries_at_grid_edges(True,True,True,True);LINKS=np.asarray(G.nodes_at_link);ACT=np.asarray(G.active_links);NL=G.number_of_links
assert np.array_equal(G.core_nodes,IDS) and len(ACT)==12
MODES=("active","no_rain","no_gw");PARAMS={"schema":VERSION,"core":IDS.tolist(),"A":A,"dx":DX,"phi":PHI,"L":L,"B":B.tolist(),"K":K,"Ki":KI,"Kr":KR,"r":REG,"dt":DT,"end":END,"pulse":PULSE,"mid":MID,"links":LINKS.tolist(),"active_links":ACT.tolist(),"rain_node":7,"return_node":12,"rain_rate_m_s":72/3.6e6}
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def initial(mode="active"):
    U=np.zeros(N);U[12]=UC[12];S=np.where(CORE,PHI*A*.25,0.);H=np.zeros(N);Z=np.zeros(N).tolist()
    return {"schema":VERSION,"mode":mode,"step":0,"U":U.tolist(),"S":S.tolist(),"H":H.tolist(),"lU":Z[:],"lS":Z[:],"lH":Z[:],"rain_m3":0.}
def validate(s,step=None):
    req(set(s)==set(initial()) and s["schema"]==VERSION and s["mode"] in MODES,"schema")
    k=s["step"];req(type(k) is int and 0<=k<=END and (step is None or k==step),"step")
    U,S,H,lU,lS,lH=(np.array(s[n],float) for n in ("U","S","H","lU","lS","lH"))
    req(all(x.shape==(N,) and np.all(np.isfinite(x)) and np.all(x>=0) and np.all(x[~CORE]==0) for x in (U,S,H,lU,lS,lH)),"stock/label bounds")
    req(np.all(U<=UC+1e-14) and np.all(S/(PHI*A)<=B) and np.all(lU<=U+1e-13) and np.all(lS<=S+1e-13) and np.all(lH<=H+1e-13),"capacity/label subset")
    rain=(0. if s["mode"]=="no_rain" else min(k,PULSE)*72/3.6e6*A*DT);req(abs(s["rain_m3"]-rain)<=1e-12,"rain ledger")
    w=abs(math.fsum(U.tolist()+S.tolist()+H.tolist())-math.fsum(initial()["U"]+initial()["S"])-s["rain_m3"])
    lab=abs(math.fsum(lU.tolist()+lS.tolist()+lH.tolist())-s["rain_m3"]);req(w<=1e-9 and lab<=1e-9,"global water/label")
    return U,S,H,lU,lS,lH,w,lab
def observe(s):
    d=digest(s);U,*_=validate(s);U[:]=-1;req(digest(s)==d,"observe")
def frac(label,stock,vol):
    req(np.all(vol>=0) and np.all(vol<=stock+1e-13),"label donor")
    return label*np.divide(vol,stock,out=np.zeros_like(stock),where=stock>0)
def advance(s,observed=False,disable_gw=False):
    U,S,H,lU,lS,lH,_,_=validate(s);before=digest(s);k=s["step"]+1
    if observed:observe(s)
    rain=np.zeros(N)
    if s["mode"]!="no_rain" and k<=PULSE:rain[7]=72/3.6e6*A*DT
    H0=H+rain;lH0=lH+rain
    I=np.minimum(np.minimum(H0,np.maximum(UC-U,0.)),np.where(CORE,KI*A*DT,0.));Ui=U+I;Hi=H0-I
    lI=frac(lH0,H0,I);lHi=lH0-lI;lUi=lU+lI
    prop=np.divide(Ui,UC,out=np.zeros_like(Ui),where=UC>0)*KR*A*DT
    D=np.minimum(np.minimum(Ui,np.maximum(SC-S,0.)),prop);Sr=S+D;Ur=Ui-D
    lD=frac(lUi,Ui,D);lUr=lUi-lD;lSr=lS+lD
    req(all(np.all(x>=0) for x in (I,Hi,D,Ur,lHi,lUr)),"vertical bounds")
    h=Sr/(PHI*A);req(np.all(h<=B),"GDP preflight")
    g=RasterModelGrid((5,5),xy_spacing=DX);g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    g.add_field("topographic__elevation",B.copy(),at="node");g.add_field("aquifer_base__elevation",np.zeros(N),at="node");g.add_field("water_table__elevation",h.copy(),at="node")
    kg=0. if disable_gw or s["mode"]=="no_gw" else K
    p=GroundwaterDupuitPercolator(g,hydraulic_conductivity=kg,porosity=PHI,recharge_rate=0.,regularization_f=REG)
    qref=np.zeros(NL);net=np.zeros(N);gross=np.zeros(N);ldelta=np.zeros(N);lq=np.zeros(NL)
    for lid in ACT:
        i,j=LINKS[lid];q=-kg*max(h[i],h[j])*(h[j]-h[i])/DX;qref[lid]=q;v=q*DX*DT
        net[i]-=v;net[j]+=v;don=i if v>=0 else j;gross[don]+=abs(v)
        lv=(lSr[don]/Sr[don]*v) if Sr[don]>0 else 0.;lq[lid]=lv;ldelta[i]-=lv;ldelta[j]+=lv
    req(np.all(gross<=Sr+1e-12),"gross water")
    a=net/(A*DT);hh=h+a*DT/PHI;req(np.all(hh>=0),"head")
    R=np.zeros(N)
    for i in IDS:
        if a[i]>0:
            J=math.log1p(math.exp((h[i]/B[i]-1)/REG)*math.expm1(a[i]*DT/(PHI*B[i]*REG)));hh[i]-=B[i]*REG*J;R[i]=A*PHI*B[i]*REG*J
    endpoint=np.maximum(a,0)*np.exp((hh/B-1)/REG)
    p.run_one_step(DT);hn=g.at_node["aquifer__thickness"].copy();q=g.at_link["groundwater__specific_discharge"].copy();ep=g.at_node["surface_water__specific_discharge"].copy()
    errs={"head":float(np.max(np.abs(hn-hh))),"q":float(np.max(np.abs(q-qref))),"endpoint":float(np.max(np.abs(ep-endpoint)))}
    req(all(np.isfinite(x) and x<=1e-12 for x in errs.values()) and np.all(hn>=0) and np.all(hn<=B),"native oracle")
    Sn=PHI*A*hn;Sgross=Sr+net;lSgross=lSr+ldelta
    lR=frac(lSgross,Sgross,R);lSn=lSgross-lR
    Um=Ur+R;lUm=lUr+lR;Un=np.minimum(UC,Um);O=np.maximum(Um-UC,0.);lO=frac(lUm,Um,O);lUn=lUm-lO;Hn=Hi+O;lHn=lHi+lO
    n={"schema":VERSION,"mode":s["mode"],"step":k,"U":Un.tolist(),"S":Sn.tolist(),"H":Hn.tolist(),"lU":lUn.tolist(),"lS":lSn.tolist(),"lH":lHn.tolist(),"rain_m3":s["rain_m3"]+float(rain.sum())}
    *_,wr,lr=validate(n,k)
    wlocal=float(np.max(np.abs(Un+Sn+Hn-U-S-H-rain-net)));llocal=float(np.max(np.abs(lUn+lSn+lHn-lU-lS-lH-rain-ldelta)))
    req(wlocal<=1e-10 and llocal<=1e-10,"local balances")
    if observed:observe(n)
    req(digest(s)==before,"mutated")
    row={"step":k,"before":before,"owner":digest(n),"state":n,"disabled":bool(disable_gw or s["mode"]=="no_gw"),"I":I.tolist(),"D":D.tolist(),"R":R.tolist(),"O":O.tolist(),"lI":lI.tolist(),"lD":lD.tolist(),"lR":lR.tolist(),"lO":lO.tolist(),"q":q.tolist(),"lq":lq.tolist(),"h":hn.tolist(),"endpoint":ep.tolist(),"res":{"water":wr,"label":lr,"water_local":wlocal,"label_local":llocal,**errs}}
    return n,row
def evolve(s,last,out,observed=False,checkpoints=None,disable=False):
    out.mkdir(parents=True,exist_ok=True);rows=[];chunk=[];start=s["step"]+1
    while s["step"]<last:
        s,row=advance(s,observed,disable);rows.append(row);chunk.append(row)
        if checkpoints and s["step"] in checkpoints:write(checkpoints[s["step"]],{"state":s,"sha256":digest(s),"params":PARAMS})
        if len(chunk)==40:write(out/("rows-%03d.json"%start),chunk);chunk=[];start=s["step"]+1
        # Ensure failed prefix is durable even if interrupted within a chunk.
        if chunk:write(out/("rows-%03d.json"%start),chunk)
    write(out/"result.json",{"state":s,"owner":digest(s),"steps":len(rows)})
    return s,rows
def load(p,step):
    o=read(p);req(set(o)=={"state","sha256","params"} and o["params"]==PARAMS and o["sha256"]==digest(o["state"]),"checkpoint integrity");validate(o["state"],step);req(o["state"]["mode"]=="active","mode");return o["state"]
def totals(rows):
    a=rows[-1]["state"];post=[x for x in rows if x["step"]>PULSE]
    return {"rain_m3":a["rain_m3"],"D7_m3":math.fsum(x["D"][7] for x in rows),"R12_m3":math.fsum(x["R"][12] for x in rows),"O12_m3":math.fsum(x["O"][12] for x in rows),"post_R12_m3":math.fsum(x["R"][12] for x in post),"post_O12_m3":math.fsum(x["O"][12] for x in post),"post_rain_O12_m3":math.fsum(x["lO"][12] for x in post),"rain_H12_final_m3":a["lH"][12],"D_total_m3":math.fsum(v for x in rows for v in x["D"]),"R_total_m3":math.fsum(v for x in rows for v in x["R"]),"O_total_m3":math.fsum(v for x in rows for v in x["O"]),"q_gross_m3":math.fsum(abs(v)*DX*DT for x in rows for v in x["q"]),"max_residual":{k:max(x["res"][k] for x in rows) for k in rows[0]["res"]}}
def produce(out,cp,fc):
    out.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"experiment":"P3RH","params":PARAMS,"status":"running"}
    try:
        a,ar=evolve(initial(),END,out/"active",checkpoints={PULSE:fc,MID:cp});o,orr=evolve(initial(),END,out/"observed",True);n,nr=evolve(initial("no_rain"),END,out/"no_rain");g,gr=evolve(initial("no_gw"),END,out/"no_gw")
        start=load(fc,PULSE);fa,fr=evolve(start,PULSE+20,out/"fork_active");fk,kr=evolve(start,PULSE+20,out/"fork_K0",disable=True)
        aa,nn,gg,ff,kk=map(totals,(ar,nr,gr,fr,kr));equil=max(abs(n[key][i]-initial("no_rain")[key][i]) for key in ("U","S","H") for i in range(N))
        gates={"balance_observation":ar==orr and a==o,"controls":all(nn[k]<=1e-12 for k in ("D_total_m3","R_total_m3","O_total_m3","q_gross_m3")) and equil<=1e-12 and all(gg[k]==0 for k in ("R_total_m3","O_total_m3","q_gross_m3")),"fork_identity":fr==ar[PULSE:PULSE+20]}
        H1M=abs(aa["rain_m3"]-.0096)<=1e-12 and aa["D7_m3"]>1e-4 and aa["post_O12_m3"]>1e-6 and aa["post_R12_m3"]>1e-6 and ff["post_O12_m3"]>1e-8 and kk["post_O12_m3"]==0 and gates["controls"] and gates["fork_identity"]
        H1P=aa["post_rain_O12_m3"]>1e-12 and aa["rain_H12_final_m3"]>1e-12
        r.update(status="diagnostic_passed" if all(gates.values()) else "inconclusive",gates=gates,H1M=H1M,H1P=H1P,cases={"active":aa,"no_rain":nn,"no_gw":gg,"fork_active":ff,"fork_K0":kk},equilibrium_error=equil,producer_advances=2440)
    except Exception as e:traceback.print_exc();r.update(status="guard_or_instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);print("WORLD_P3RH_PRODUCER "+json.dumps({k:v for k,v in r.items() if k!="params"},sort_keys=True),flush=True);return int(r["status"]!="diagnostic_passed")
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);s=load(cp,MID);o=read(cp);rejected=[]
    for kind in ("hash","epoch","schema","label"):
        z=copy.deepcopy(o)
        if kind=="hash":z["sha256"]="0"*64
        elif kind=="epoch":z["state"]["step"]=MID-1
        elif kind=="schema":z["state"]["schema"]="wrong"
        else:z["state"]["lS"][12]=z["state"]["S"][12]+.001
        if kind!="hash":z["sha256"]=digest(z["state"])
        p=out/("bad-"+kind+".json");write(p,z)
        try:load(p,MID)
        except (ValueError,AssertionError):rejected.append(kind)
        else:raise ValueError("bad checkpoint accepted "+kind)
    n,rr=evolve(s,END,out/"suffix");write(out/"result.json",{"owner":digest(n),"steps":len(rr),"rejected":rejected});return 0
def allrows(p):return [x for f in sorted(p.glob("rows-*.json")) for x in read(f)]
def compare(prod,cons,out):
    p=read(prod/"result.json");c=read(cons/"result.json");a=allrows(prod/"active");b=allrows(cons/"suffix");exact=a[MID:]==b and a[-1]["owner"]==c["owner"]
    r={"producer":p,"consumer":c,"restart_exact":exact,"status":"diagnostic_passed" if exact and p["status"]=="diagnostic_passed" and c["steps"]==60 and c["rejected"]==["hash","epoch","schema","label"] else "inconclusive"};write(out,r);print("WORLD_P3RH_JSON "+json.dumps({k:v for k,v in r.items() if k!="producer"}),flush=True);return int(r["status"]!="diagnostic_passed")
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
