"""P3RF: prospective stratified water, sediment and sensible-energy coupling."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import GroundwaterDupuitPercolator
import p6_horizon_r as old
from p3_reciprocal import load_provider
from p3_exner import grid,DX,DT,PHI,FILM
from p4_energy import transfer,capacity,temp,CS,CW,TR
assert landlab.__version__=="2.11.0" and DX==2. and DT==.1 and PHI==.4
VERSION="P3RF-v1";A=DX*DX;KI=.0001;KR=.00005;K=.001;REG=.01;STEPS=60;MID=30
G,C,ACT,TAIL,HEAD,BSIGN=grid();N=len(C);NL=len(TAIL);Z0=G.at_node["topographic__elevation"].copy()
B=np.ones(N);B[24]=.2
VSL=np.where(C,(1-PHI)*A*B,0.)
VUL=np.where(C,(1-PHI)*A*(Z0-B),0.)
assert np.all(VUL[C]>0)
FU=np.where(G.node_x<=6,.25,.75)
MU0=VUL[:,None]*np.column_stack((1-FU,FU));MS0=VSL[:,None]*np.column_stack((FU,1-FU))
# Derive lower geometry from authoritative class volumes, retain positive halo geometry for GDP.
B=np.where(C,MS0.sum(axis=1)/((1-PHI)*A),1.)
SC=np.where(C,PHI*A*B,0.)
# Finite-stock representation: largest float not above physical capacity under inverse head map.
SC=np.where(SC/(PHI*A)>B,np.nextafter(SC,0.),SC)
GG=RasterModelGrid((7,7),xy_spacing=DX);GG.set_closed_boundaries_at_grid_edges(True,True,True,True)
GT=np.asarray(GG.node_at_link_tail);GH=np.asarray(GG.node_at_link_head);GA=np.zeros(GG.number_of_links,bool);GA[GG.active_links]=True
assert np.array_equal(GT,TAIL) and np.array_equal(GH,HEAD) and np.array_equal(GG.core_nodes,np.flatnonzero(C)) and np.count_nonzero(GA)==40
MODES=("active","no_gw","no_sediment")
PARAMS={"schema":VERSION,"core":np.flatnonzero(C).tolist(),"tail":TAIL.tolist(),"head":HEAD.tolist(),"active_surface":ACT.tolist(),"active_gw":GA.tolist(),"boundary_sign":BSIGN.tolist(),"dx_m":DX,"A_m2":A,"dt_s":DT,"phi":PHI,"K":K,"Ki":KI,"Kr":KR,"r":REG,"CS":CS,"CW":CW,"TR":TR,"z0":Z0.tolist(),"lower_b_m":B.tolist(),"lower_capacity_representable_m3":SC.tolist(),"steps":STEPS,"mid":MID,"source_RBD":"ea89ef9463a644f698cb4a91f0c0acc43d115c4f","source_RBD_zip_sha256":"b44242fead0857610603a75aec4148f3afa684f35307ca9005f9bc453a64720a","capacity_rounding":"SC lowered one ulp only if inverse head exceeds b; release limited by new geometric capacity, no residual correction"}
def req(b,msg): 
    if not bool(b):raise ValueError(msg)
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,s):p.write_text(json.dumps(s,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n")
def read(p):return json.loads(p.read_text())
def stock(s):return tuple(np.array(s[n],float) for n in ("Mu","Ms","U","S","H","E","q","hl"))
def uc(Mu):return PHI/(1-PHI)*Mu.sum(axis=1)
def z(Mu,Ms):return np.where(C,(Mu+Ms).sum(axis=1)/((1-PHI)*A),Z0)
def initial(mode="active"):
    U=uc(MU0)*.5;U[24]=uc(MU0)[24];S=np.where(C,PHI*A*.6,0.);S[24]=PHI*A*.199
    H=np.where(C,.04*A,0.);T=np.where(C,300.,TR);T[24]=290.
    E=capacity((MU0+MS0).sum(axis=1),U+S,H)*(T-TR)
    return {"schema":VERSION,"mode":mode,"epoch":0,"Mu":MU0.tolist(),"Ms":MS0.tolist(),"U":U.tolist(),"S":S.tolist(),"H":H.tolist(),"E":E.tolist(),"q":[0.]*NL,"hl":[FILM]*NL,"ledger":{"rain":0.,"out":0.,"rain_J":0.,"out_J":0.}}
def validate(s,epoch=None):
    req(set(s)==set(initial()) and s["schema"]==VERSION and s["mode"] in MODES,"schema/duplicate")
    k=s["epoch"];req(type(k) is int and 0<=k<=STEPS and (epoch is None or k==epoch),"epoch")
    Mu,Ms,U,S,H,E,q,hl=stock(s);req(Mu.shape==Ms.shape==(N,2) and all(x.shape==(N,) for x in (U,S,H,E)) and q.shape==hl.shape==(NL,),"shape")
    req(all(np.isfinite(x).all() for x in (Mu,Ms,U,S,H,E,q,hl)) and all(np.all(x>=0) and np.all(x[~C]==0) for x in (Mu,Ms,U,S,H,E)),"stock/halo")
    req(np.array_equal(Ms,MS0) and np.all(Mu.sum(axis=1)[C]>0) and np.all(U<=uc(Mu)+1e-14) and np.all(S<=SC+1e-14) and np.all(S/(PHI*A)<=B),"layer/capacity")
    req(np.all(q[~ACT]==0) and np.all(hl[ACT]>0) and np.all(hl[~ACT]==FILM),"hydraulic cache")
    T=temp(E,capacity((Mu+Ms).sum(axis=1),U+S,H),C);req(np.all(T[C]>=290-1e-10) and np.all(T[C]<=300+1e-10),"T bounds")
    l=s["ledger"];req(set(l)=={"rain","out","rain_J","out_J"} and all(math.isfinite(v) and v>=0 for v in l.values()),"ledger")
    init=initial(s["mode"]);req(abs(l["rain"]-k*72/3.6e6*DT*A*int(C.sum()))<=1e-10 and abs(l["rain_J"]-l["rain"]*CW*(300-TR))<=.001,"forcing")
    cl=float(np.max(np.abs((Mu+Ms).sum(axis=0)-(MU0+MS0).sum(axis=0))))
    wr=abs(math.fsum(U.tolist()+S.tolist()+H.tolist())+l["out"]-l["rain"]-math.fsum(init["U"]+init["S"]+init["H"]))
    er=abs(math.fsum(E)+l["out_J"]-l["rain_J"]-math.fsum(init["E"]))
    req(cl<=1e-9 and wr<=1e-8 and er<=.01,"global balance")
    return Mu,Ms,U,S,H,E,q,hl,T,{"class_m3":cl,"water_m3":wr,"energy_J":er}
def projection(s):
    Mu,Ms,U,S,H,E,q,hl=stock(s);ds=old.initial("relaxation")
    ds["bedrock"].values[:]=0.;ds["z0"].values[:]=Z0
    for name,val in (("V_class",Mu+Ms),("W",U+S),("H",H),("E_sensible_J",E),("q",q),("hl",hl)):np.copyto(ds[name].values,val)
    ds.attrs["step"]=s["epoch"];ds.attrs["time_s"]=s["epoch"]*DT
    return ds
def observe(s):
    d=digest(s);v=projection(s);v["W"].values[:]=-1;req(digest(s)==d,"observation")
def advance(s,RBD,observed=False,disable_gw=False):
    Mu,Ms,U,S,H,E,q0,hl0,T,_=validate(s);oldhash=digest(s);k=s["epoch"]+1
    if observed:observe(s)
    ds=projection(s);m=old.Model(ds,RBD)
    h,q,hl,u,prev,rr,out,inc,flowlocal=m.flow(k,False);req(inc==0,"surface inflow")
    Hf=np.where(C,h*A,0.);rain=np.where(C,rr*DT*A,0.);rainE=rain*CW*(300-TR)
    ew,dw,ewout,wout,_,_=transfer(H,T,q*DX*DT,TAIL,HEAD,C,ACT,CW)
    ferr=float(np.max(np.abs(H+rain+dw-Hf)));req(ferr<=1e-10 and abs(wout-out)<=1e-10,"surface incidence")
    Ef=E+rainE+ew;V=(Mu+Ms).sum(axis=1);Tf=temp(Ef,capacity(V,U+S,Hf),C)
    fine=np.divide(Mu[:,1],Mu.sum(axis=1),out=np.full(N,.5),where=C)
    qb,p,nativez=old.proposal(RBD,ds,h,hl,u,prev,fine)
    fs=qb*DX*DT;src=np.where(fs>=0,TAIL,HEAD);dst=np.where(fs>=0,HEAD,TAIL);raw=np.abs(fs)[:,None]*p
    rawdelta=np.zeros(N);np.add.at(rawdelta,TAIL,-fs);np.add.at(rawdelta,HEAD,fs)
    rawerr=float(np.max(np.abs((nativez-z(Mu,Ms))*(1-PHI)*A-rawdelta)));req(rawerr<=1e-10,"raw Exner")
    demand=np.zeros_like(Mu);np.add.at(demand,src,raw)
    fac=np.minimum(1.,np.min(np.divide(Mu,demand,out=np.ones_like(Mu),where=demand>0),axis=1))
    fac=np.where(fac<1,np.nextafter(fac,0.),fac);fac=np.maximum(fac,0.)
    accepted=raw*fac[src,None]
    if s["mode"]=="no_sediment":accepted=np.zeros_like(accepted)
    gross=np.zeros_like(Mu);incoming=np.zeros_like(Mu);np.add.at(gross,src,accepted);np.add.at(incoming,dst,accepted)
    rem=Mu-gross;req(np.all(rem>=0) and np.all(rem.sum(axis=1)[C]>0),"upper access/exhaustion")
    Mun=rem+incoming;gv=gross.sum(axis=1);Vu=Mu.sum(axis=1)
    uratio=np.divide(rem.sum(axis=1),Vu,out=np.ones_like(Vu),where=C)
    Urem=np.minimum(U*uratio,uc(Mun));release=U-Urem;req(np.all(release>=0),"remap release")
    Hp=Hf+release
    signed=np.sign(fs)*accepted.sum(axis=1)
    es,dv,esout,sout,_,_=transfer(V,Tf,signed,TAIL,HEAD,C,ACT,CS);req(esout==sout==0,"solid boundary")
    Ep=Ef+es;Vn=(Mun+Ms).sum(axis=1);zerr=float(np.max(np.abs((z(Mun,Ms)-z(Mu,Ms))*(1-PHI)*A-dv)));req(zerr<=1e-10 and np.max(np.abs(Vn-V-dv))<=1e-10,"accepted Exner")
    Ucap=uc(Mun);Ui=np.minimum(Ucap,Urem+np.minimum(Hp,np.where(C,KI*A*DT,0.)));I=Ui-Urem;Hi=Hp-I
    prop=np.divide(Ui,Ucap,out=np.zeros_like(Ui),where=C)*KR*A*DT;Sr=np.minimum(SC,S+np.minimum(Ui,prop));D=Sr-S;Ur=Ui-D
    req(all(np.all(x>=0) for x in (I,Hi,D,Ur)),"vertical bounds")
    Tg=temp(Ep,capacity(Vn,Ur+Sr,Hi),C);hh0=Sr/(PHI*A);req(np.all(hh0<=B),"GDP preflight")
    gg=RasterModelGrid((7,7),xy_spacing=DX);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
    gg.add_field("topographic__elevation",B.copy(),at="node");gg.add_field("aquifer_base__elevation",np.zeros(N),at="node");gg.add_field("water_table__elevation",hh0.copy(),at="node")
    kg=0. if disable_gw or s["mode"]=="no_gw" else K
    gdp=GroundwaterDupuitPercolator(gg,hydraulic_conductivity=kg,porosity=PHI,recharge_rate=0.,regularization_f=REG)
    qref=np.zeros(NL);qref[GA]=-kg*np.maximum(hh0[TAIL[GA]],hh0[HEAD[GA]])*(hh0[HEAD[GA]]-hh0[TAIL[GA]])/DX
    net=np.zeros(N);np.add.at(net,TAIL,-qref*DX*DT);np.add.at(net,HEAD,qref*DX*DT)
    a=net/(A*DT);hh=hh0+a*DT/PHI;req(np.all(hh>=0),"GDP overdraw net")
    R=np.zeros(N)
    for i in np.flatnonzero(C&(a>0)):
        J=math.log1p(math.exp((hh0[i]/B[i]-1)/REG)*math.expm1(a[i]*DT/(PHI*B[i]*REG)));hh[i]-=B[i]*REG*J;R[i]=A*PHI*B[i]*REG*J
    epoint=np.maximum(a,0)*np.exp((hh/B-1)/REG)
    gdp.run_one_step(DT);hn=gg.at_node["aquifer__thickness"].copy();qg=gg.at_link["groundwater__specific_discharge"].copy();ep=gg.at_node["surface_water__specific_discharge"].copy()
    errs={"head_m":float(np.max(np.abs(hn-hh))),"q_m2s":float(np.max(np.abs(qg-qref))),"endpoint_m_s":float(np.max(np.abs(ep-epoint)))}
    req(all(np.isfinite(x) and x<=1e-12 for x in errs.values()) and np.all(hn>=0) and np.all(hn<=B),"GDP native oracle")
    Sn=PHI*A*hn;Un=np.minimum(Ucap,Ur+R);O=np.maximum(Ur+R-Ucap,0.);Hn=Hi+O
    eg,dg,egout,gout,_,ggross=transfer(Sr,Tg,qg*DX*DT,TAIL,HEAD,C,GA,CW)
    req(egout==gout==0 and np.all(ggross<=Sr+1e-12),"GDP transfer")
    gerr=float(np.max(np.abs(Sn-Sr+R-dg)));werr=float(np.max(np.abs(Un+Sn+Hn-Urem-S-Hp-dg)));req(max(gerr,werr)<=1e-10,"GDP local stock")
    En=Ep+eg;eloc=float(np.max(np.abs(En-E-rainE-ew-es-eg)));req(eloc<=.001,"local E")
    ledger={n:s["ledger"][n]+val for n,val in (("rain",float(rain.sum())),("out",out),("rain_J",float(rainE.sum())),("out_J",ewout))}
    n={"schema":VERSION,"mode":s["mode"],"epoch":k,"Mu":Mun.tolist(),"Ms":Ms.tolist(),"U":Un.tolist(),"S":Sn.tolist(),"H":Hn.tolist(),"E":En.tolist(),"q":q.tolist(),"hl":hl.tolist(),"ledger":ledger}
    *_,bal=validate(n,k)
    if observed:observe(n)
    req(digest(s)==oldhash,"input mutation")
    metrics={"solid_gross_m3":float(gv.sum()),"max_dz_m":float(np.max(np.abs(z(Mun,Ms)-Z0))),"release_m3":float(release.sum()),"I_m3":float(I.sum()),"D_m3":float(D.sum()),"gw_gross_m3":float(np.abs(qg*DX*DT).sum()),"R_m3":float(R.sum()),"O_m3":float(O.sum()),"limited_nodes":int(np.count_nonzero(C&(fac<1))),"out_m3":out,"rain_m3":float(rain.sum()),"surface_local_m3":ferr,"native_surface_local_m":flowlocal,"raw_exner_m3":rawerr,"accepted_exner_m3":zerr,"gw_local_m3":gerr,"water_local_m3":werr,"energy_local_J":eloc,**bal,**errs}
    row={"step":k,"before":oldhash,"owner":digest(n),"state":n,"metrics":metrics,"gw_disabled":bool(disable_gw or s["mode"]=="no_gw"),"raw_fs_m3":fs.tolist(),"raw_p":p.tolist(),"factor":fac.tolist(),"accepted_class_m3":accepted.tolist(),"native_z":nativez.tolist(),"release_m3":release.tolist(),"I_m3":I.tolist(),"D_m3":D.tolist(),"R_m3":R.tolist(),"O_m3":O.tolist(),"gw_q_m2s":qg.tolist(),"gw_h_before_m":hh0.tolist(),"gw_h_after_m":hn.tolist(),"gw_endpoint_m_s":ep.tolist(),"T_surface_K":T.tolist(),"T_solid_K":Tf.tolist(),"T_gw_K":Tg.tolist()}
    return n,row
def evolve(s,last,RBD,out,observed=False,cp=None,disable_gw=False):
    out.mkdir(parents=True,exist_ok=True);rows=[];chunk=[];start=s["epoch"]+1
    while s["epoch"]<last:
        s,row=advance(s,RBD,observed,disable_gw);rows.append(row);chunk.append(row)
        # Persist each completed step even if a later guard fails.
        write(out/("rows-%03d.json"%start),chunk)
        if len(chunk)==10:start=s["epoch"]+1;chunk=[]
        if cp is not None and s["epoch"]==MID:write(cp,{"state":s,"sha256":digest(s),"params":PARAMS})
    write(out/"result.json",{"state":s,"owner":digest(s),"steps":len(rows)})
    return s,rows
def load(cp):
    o=read(cp);req(set(o)=={"state","sha256","params"} and o["params"]==PARAMS and o["sha256"]==digest(o["state"]),"checkpoint integrity");validate(o["state"],MID);req(o["state"]["mode"]=="active","mode");return o["state"]
def totals(rows):
    return {**{n:math.fsum(x["metrics"][n] for x in rows) for n in ("solid_gross_m3","release_m3","I_m3","D_m3","gw_gross_m3","R_m3","O_m3","out_m3","rain_m3","limited_nodes")},"max_dz_m":max(x["metrics"]["max_dz_m"] for x in rows),"max_residuals":{n:max(x["metrics"][n] for x in rows) for n in ("class_m3","water_m3","energy_J","surface_local_m3","raw_exner_m3","accepted_exner_m3","gw_local_m3","water_local_m3","energy_local_J","head_m","q_m2s","endpoint_m_s")}}
def produce(out,cp):
    out.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"experiment":"P3RF","params":PARAMS,"gates":{},"status":"running"};g=r["gates"]
    try:
        RBD=load_provider(out)
        a,ar=evolve(initial(),STEPS,RBD,out/"active",cp=cp)
        o,orr=evolve(initial(),STEPS,RBD,out/"observed",True)
        b,br=evolve(initial("no_gw"),STEPS,RBD,out/"no_gw")
        d,dr=evolve(initial("no_sediment"),STEPS,RBD,out/"no_sediment")
        fork=load(cp);fa,fr=evolve(fork,MID+2,RBD,out/"fork_active")
        fb,gr=evolve(fork,MID+2,RBD,out/"fork_K0",disable_gw=True)
        hd=float(np.max(np.abs(np.array(fr[0]["state"]["H"])-np.array(gr[0]["state"]["H"]))))
        qd=float(np.max(np.abs(np.array(fr[1]["state"]["q"])-np.array(gr[1]["state"]["q"]))))
        aa,bb,dd=map(totals,(ar,br,dr))
        g["G1_sediment"]=aa["solid_gross_m3"]>1e-5 and aa["max_dz_m"]>1e-6 and aa["release_m3"]>1e-6 and dd["solid_gross_m3"]==dd["release_m3"]==0 and all(x["state"]["Mu"]==initial()["Mu"] for x in dr)
        g["G2_groundwater"]=all(aa[n]>v for n,v in (("I_m3",1e-4),("D_m3",1e-4),("gw_gross_m3",1e-4),("R_m3",1e-4),("O_m3",1e-5))) and all(bb[n]==0 for n in ("gw_gross_m3","R_m3","O_m3"))
        g["G3_fork"]=hd>1e-8 and qd>1e-10 and fr==ar[MID:MID+2]
        g["G4_balances_observation"]=ar==orr and a==o
        r.update(cases={"active":aa,"no_gw":bb,"no_sediment":dd},fork_H_difference_m3=hd,fork_q_difference_m2s=qd,fork_active_exact=fr==ar[MID:MID+2],producer_advances=244,status="passed_limited" if all(g.values()) else "negative_under_gates")
    except Exception as e:traceback.print_exc();r.update(status="guard_or_instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);print("WORLD_P3RF_PRODUCER "+json.dumps({k:v for k,v in r.items() if k!="params"},sort_keys=True),flush=True)
    return 0 if r["status"] in ("passed_limited","negative_under_gates") else 1
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);s=load(cp);o=read(cp);rejected=[]
    for kind in ("hash","epoch","schema","negative","duplicate"):
        x=copy.deepcopy(o)
        if kind=="hash":x["sha256"]="0"*64
        elif kind=="epoch":x["state"]["epoch"]=MID-1
        elif kind=="schema":x["state"]["schema"]="wrong"
        elif kind=="negative":x["state"]["S"][24]=-1.
        else:x["state"]["W"]=x["state"]["U"]
        if kind!="hash":x["sha256"]=digest(x["state"])
        p=out/("bad-"+kind+".json");write(p,x)
        try:load(p)
        except (ValueError,AssertionError):rejected.append(kind)
        else:raise ValueError("corruption accepted "+kind)
    RBD=load_provider(out);n,rows=evolve(s,STEPS,RBD,out/"suffix");write(out/"result.json",{"owner":digest(n),"steps":len(rows),"corruptions_rejected":rejected});return 0
def allrows(p):return [x for f in sorted(p.glob("rows-*.json")) for x in read(f)]
def compare(prod,cons,out):
    p=read(prod/"result.json");c=read(cons/"result.json");a=allrows(prod/"active");b=allrows(cons/"suffix");exact=a[MID:]==b and a[-1]["owner"]==c["owner"]
    g5=exact and c["steps"]==30 and c["corruptions_rejected"]==["hash","epoch","schema","negative","duplicate"]
    r={"producer":p,"consumer":c,"restart_exact":exact,"G5":g5,"status":p["status"] if g5 else "inconclusive"};write(out,r)
    print("WORLD_P3RF_JSON "+json.dumps({k:v for k,v in r.items() if k!="producer"}),flush=True);return 0 if r["status"] in ("passed_limited","negative_under_gates") else 1
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
