"""CF02B: CF02A physical operators unchanged, periodic forcing and absolute horizon720."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import landlab
from landlab import RasterModelGrid
from landlab.components import GroundwaterDupuitPercolator
import p6_horizon_r as old
from p3_reciprocal import load_provider
from p3_exner import grid,DX,DT,PHI,FILM
from p4_energy import transfer,capacity,temp,CS,CW,TR,SIGMA
from p4_evap import evaporate,CE,AIR,RHOW,L,CPW,QA
from wl_cf02_vertical import transfer_vertical
import p4rb_interface as atm
import p4ra_moisture as moist
from wl_w2_layer import mix,lower
import wl_w73_heat as heat
AIR_DRY=135.;AIR_INITIAL_K=301.
INTERNAL=("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J")
EXT=("shortwave_J","longwave_in_J","longwave_out_J","sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")
assert landlab.__version__=="2.11.0" and DX==2. and DT==.1 and PHI==.4
PROFILE="F";SHAPE=(7,7);SEED=None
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
GG=RasterModelGrid(SHAPE,xy_spacing=DX);GG.set_closed_boundaries_at_grid_edges(True,True,True,True)
GT=np.asarray(GG.node_at_link_tail);GH=np.asarray(GG.node_at_link_head);GA=np.zeros(GG.number_of_links,bool);GA[GG.active_links]=True
assert np.array_equal(GT,TAIL) and np.array_equal(GH,HEAD) and np.array_equal(GG.core_nodes,np.flatnonzero(C)) and np.count_nonzero(GA)==40
MODES=("active","no_external")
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
    if PROFILE=="F":
        U=uc(MU0)*.5;U[24]=uc(MU0)[24];S=np.where(C,PHI*A*.6,0.);S[24]=PHI*A*.199
        H=np.where(C,.04*A,0.);T=np.where(C,300.,TR);T[24]=290.
    else:
        U=np.where(C,.16,0.);S=.999*SC;H=np.where(C,.16,0.);T=T0.copy()
    E=heat.initialize(MU0,MS0,U,S,H,T)
    return {"schema":VERSION,"mode":mode,"epoch":0,"Mu":MU0.tolist(),"Ms":MS0.tolist(),"U":U.tolist(),"S":S.tolist(),"H":H.tolist(),"E":E.tolist(),"q":[0.]*NL,"hl":[FILM]*NL,"ledger":{"rain":0.,"out":0.,"rain_J":0.,"out_J":0.,**{k:0. for k in EXT}},"air":atm.air(AIR_DRY,0.,AIR_INITIAL_K),"internal":{k:0. for k in INTERNAL}}
def validate(s,epoch=None):
    req(set(s)==set(initial()) and s["schema"]==VERSION and s["mode"] in MODES,"schema/duplicate")
    k=s["epoch"];req(type(k) is int and 0<=k<=STEPS and (epoch is None or k==epoch),"epoch")
    Mu,Ms,U,S,H,E,q,hl=stock(s);req(Mu.shape==Ms.shape==(N,2) and all(x.shape==(N,) for x in (U,S,H)) and E.shape==(N,10) and q.shape==hl.shape==(NL,),"shape")
    req(all(np.isfinite(x).all() for x in (Mu,Ms,U,S,H,E,q,hl)) and all(np.all(x>=0) and np.all(x[~C]==0) for x in (Mu,Ms,U,S,H,E)),"stock/halo")
    bb,sc=lower(Ms,C,PHI,A)
    req(np.all(Ms.sum(axis=1)[C]>0) and np.all(np.abs(Mu.sum(axis=1)[C]-(1-PHI)*A*.2)<=1e-12) and np.all(U<=uc(Mu)+1e-14) and np.all(S<=sc+1e-14) and np.all(S/(PHI*A)<=bb),"layer/capacity")
    req(np.all(q[~ACT]==0) and np.all(hl[ACT]>0) and np.all(hl[~ACT]==FILM),"hydraulic cache")
    T=heat.temperature(E,heat.aggregate(Mu,Ms,U,S,H),C)[:,0]
    l=s["ledger"];req(set(l)=={"rain","out","rain_J","out_J",*EXT} and all(math.isfinite(v) and v>=0 for v in l.values()),"ledger")
    init=initial(s["mode"]);req(abs(l["rain"]-rain_total(s["mode"],k))<=1e-10 and abs(l["rain_J"]-l["rain"]*CW*(300-TR))<=.001,"forcing")
    cl=float(np.max(np.abs((Mu+Ms).sum(axis=0)-(MU0+MS0).sum(axis=0))))
    req(all(l[k]==0. for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"closed exchange boundary ledger")
    ar=s["air"];ini=init["air"];internal=s["internal"]
    atm.fields(heat.F[0]*Mu.sum(axis=1)[C],heat.F[0]*U[C],H[C],E[C,0],ar)
    req(ar["dry_kg"]==AIR_DRY and set(internal)==set(INTERNAL) and all(math.isfinite(x) for x in internal.values()) and internal["evaporated_kg"]>=0 and internal["condensed_kg"]>=0,"air/internal stock")
    req(abs(ar["vapor_kg"]-ini["vapor_kg"]-internal["evaporated_kg"]+internal["condensed_kg"])<=1e-10 and abs(ar["enthalpy_J"]-ini["enthalpy_J"]-internal["mass_enthalpy_J"]-internal["sensible_J"])<=.001,"internal exchange ledger")
    expected_sw=((k//240*120+min(k%240,120))*.8*600.*A*DT*int(C.sum())) if s["mode"]=="active" else 0.
    req(abs(l["shortwave_J"]-expected_sw)<=1e-6,"shortwave forcing")
    if s["mode"]=="no_external":req(all(l[x]==0. for x in EXT),"control boundary ledger")
    wr=abs(math.fsum(U.tolist()+S.tolist()+H.tolist())+l["out"]+ar["vapor_kg"]/RHOW-l["rain"]-math.fsum(init["U"]+init["S"]+init["H"])-ini["vapor_kg"]/RHOW)
    er=abs(math.fsum([*E.ravel(),ar["enthalpy_J"],l["out_J"],l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-math.fsum(x for rr in init["E"] for x in rr),-ini["enthalpy_J"]]))
    req(cl<=1e-9 and wr<=1e-8 and er<=.01,"global balance")
    return Mu,Ms,U,S,H,E,q,hl,T,{"class_m3":cl,"water_m3":wr,"energy_J":er}
def projection(s):
    Mu,Ms,U,S,H,E,q,hl=stock(s);ds=old.initial("relaxation")
    ds["bedrock"].values[:]=0.;ds["z0"].values[:]=Z0
    for name,val in (("V_class",Mu+Ms),("W",U+S),("H",H),("E_sensible_J",E.sum(axis=1)),("q",q),("hl",hl)):np.copyto(ds[name].values,val)
    ds.attrs["step"]=s["epoch"];ds.attrs["time_s"]=s["epoch"]*DT
    if PROFILE=="S":ds.attrs["thermal_mode"]=s["mode"]
    return ds
def observe(s):
    d=digest(s);v=projection(s);v["W"].values[:]=-1;req(digest(s)==d,"observation")
def advance(s,RBD,observed=False,disable_gw=False):
    Mu,Ms,U,S,H,E,q0,hl0,T,_=validate(s);oldhash=digest(s);k=s["epoch"]+1
    if observed:observe(s)
    th=heat.Heat(E,Mu,Ms,U,S,H,C)
    ds=projection(s);m=old.Model(ds,RBD)
    h,q,hl,u,prev,rr,out,inc,flowlocal=m.flow(k,False);req(inc==0,"surface inflow")
    Hf=np.where(C,h*A,0.);rain=np.where(C,rr*DT*A,0.);rainE=rain*CW*(300-TR)
    ew,dw,ewout,wout,_,_=transfer(H,T,q*DX*DT,TAIL,HEAD,C,ACT,CW)
    ferr=float(np.max(np.abs(H+rain+dw-Hf)));req(ferr<=1e-10 and abs(wout-out)<=1e-10,"surface incidence")
    hout=th.batch("surface",[th.lateral("H","H",q*DX*DT,TAIL,HEAD)]);req(abs(hout-ewout)<=.001,"surface energy export")
    th.rain(rain);th.check(Mu,Ms,U,S,Hf)
    V=(Mu+Ms).sum(axis=1);Tf=th.T()[:,:9]@heat.F
    fine=np.divide(Mu[:,1],Mu.sum(axis=1),out=np.full(N,.5),where=C)
    qb,p,nativez=old.proposal(RBD,ds,h,hl,u,prev,fine)
    fs=qb*DX*DT;src=np.where(fs>=0,TAIL,HEAD);dst=np.where(fs>=0,HEAD,TAIL);raw=np.abs(fs)[:,None]*p
    rawdelta=np.zeros(N);np.add.at(rawdelta,TAIL,-fs);np.add.at(rawdelta,HEAD,fs)
    rawerr=float(np.max(np.abs((nativez-z(Mu,Ms))*(1-PHI)*A-rawdelta)));req(rawerr<=1e-10,"raw Exner")
    demand=np.zeros_like(Mu);np.add.at(demand,src,raw)
    fac=np.minimum(1.,np.min(np.divide(Mu,demand,out=np.ones_like(Mu),where=demand>0),axis=1))
    fac=np.where(fac<1,np.nextafter(fac,0.),fac);fac=np.maximum(fac,0.)
    accepted=raw*fac[src,None]
    gross=np.zeros_like(Mu);incoming=np.zeros_like(Mu);np.add.at(gross,src,accepted);np.add.at(incoming,dst,accepted)
    rem=Mu-gross;req(np.all(rem>=0) and np.all(rem.sum(axis=1)[C]>0),"upper access/exhaustion")
    Mun=rem+incoming;gv=gross.sum(axis=1);Vu=Mu.sum(axis=1)
    uratio=np.divide(rem.sum(axis=1),Vu,out=np.ones_like(Vu),where=C)
    Urem=np.minimum(U*uratio,uc(Mun));release=U-Urem;req(np.all(release>=0),"remap release")
    Hp=Hf+release
    signed=np.sign(fs)*accepted.sum(axis=1)
    es,dv,esout,sout,_,_=transfer(V,Tf,signed,TAIL,HEAD,C,ACT,CS);req(esout==sout==0,"solid boundary")
    th.batch("solid_release",[th.lateral("solid","Mu",signed,TAIL,HEAD),th.localpacket("release","U","H",release)]);th.check(Mun,Ms,Urem,S,Hp)
    Vn=(Mun+Ms).sum(axis=1);zerr=float(np.max(np.abs((z(Mun,Ms)-z(Mu,Ms))*(1-PHI)*A-dv)));req(zerr<=1e-10 and np.max(np.abs(Vn-V-dv))<=1e-10,"accepted Exner")
    Mun,Ms,Urem,S,Hp,layer=mix(Mun,Ms,Urem,S,Hp,C,PHI,A)
    sm=np.asarray(layer["solid_signed"]).sum(axis=1);wm=np.asarray(layer["water_signed"]);ru=np.asarray(layer["roundoff_upper"]);rs=np.asarray(layer["roundoff_lower"])
    th.batch("mix",[th.localpacket("solid_up","Ms","Mu",np.maximum(sm,0.)),th.localpacket("solid_down","Mu","Ms",np.maximum(-sm,0.)),th.localpacket("water_up","S","U",np.maximum(wm,0.)),th.localpacket("water_down","U","S",np.maximum(-wm,0.))])
    th.batch("roundoff",[th.localpacket("upper_overflow","U","H",ru),th.localpacket("lower_overflow","S","H",rs)]);th.check(Mun,Ms,Urem,S,Hp)
    Bstep,SCstep=lower(Ms,C,PHI,A)
    Vn=(Mun+Ms).sum(axis=1)
    Ucap=uc(Mun);Ui,I,Hi,icorr=transfer_vertical(Urem,Hp,np.where(C,KI*A*DT,0.),Ucap)
    th.batch("infiltration",[th.localpacket("I","H","U",I)]);th.check(Mun,Ms,Ui,S,Hi)
    prop=np.divide(Ui,Ucap,out=np.zeros_like(Ui),where=C)*KR*A*DT
    Sr,D,Ur,dcorr=transfer_vertical(S,Ui,prop,SCstep)
    req(all(np.all(x>=0) for x in (I,Hi,D,Ur)),"vertical bounds")
    th.batch("recharge",[th.localpacket("D","U","S",D)]);th.check(Mun,Ms,Ur,Sr,Hi)
    Tg=th.T()[:,-1];hh0=Sr/(PHI*A);req(np.all(hh0<=Bstep),"GDP preflight")
    gg=RasterModelGrid(SHAPE,xy_spacing=DX);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
    gg.add_field("topographic__elevation",Bstep.copy(),at="node");gg.add_field("aquifer_base__elevation",np.zeros(N),at="node");gg.add_field("water_table__elevation",hh0.copy(),at="node")
    req(not disable_gw,"CF02 no groundwater ablation")
    kg=K
    gdp=GroundwaterDupuitPercolator(gg,hydraulic_conductivity=kg,porosity=PHI,recharge_rate=0.,regularization_f=REG)
    qref=np.zeros(NL);qref[GA]=-kg*np.maximum(hh0[TAIL[GA]],hh0[HEAD[GA]])*(hh0[HEAD[GA]]-hh0[TAIL[GA]])/DX
    net=np.zeros(N);np.add.at(net,TAIL,-qref*DX*DT);np.add.at(net,HEAD,qref*DX*DT)
    a=net/(A*DT);hh=hh0+a*DT/PHI;req(np.all(hh>=0),"GDP overdraw net")
    R=np.zeros(N)
    for i in np.flatnonzero(C&(a>0)):
        J=math.log1p(math.exp((hh0[i]/Bstep[i]-1)/REG)*math.expm1(a[i]*DT/(PHI*Bstep[i]*REG)));hh[i]-=Bstep[i]*REG*J;R[i]=A*PHI*Bstep[i]*REG*J
    epoint=np.maximum(a,0)*np.exp((hh/Bstep-1)/REG)
    gdp.run_one_step(DT);hn=gg.at_node["aquifer__thickness"].copy();qg=gg.at_link["groundwater__specific_discharge"].copy();ep=gg.at_node["surface_water__specific_discharge"].copy()
    errs={"head_m":float(np.max(np.abs(hn-hh))),"q_m2s":float(np.max(np.abs(qg-qref))),"endpoint_m_s":float(np.max(np.abs(ep-epoint)))}
    req(all(np.isfinite(x) and x<=1e-12 for x in errs.values()) and np.all(hn>=0) and np.all(hn<=Bstep),"GDP native oracle")
    Sn=PHI*A*hn;Un=np.minimum(Ucap,Ur+R);O=np.maximum(Ur+R-Ucap,0.);Hn=Hi+O
    eg,dg,egout,gout,_,ggross=transfer(Sr,Tg,qg*DX*DT,TAIL,HEAD,C,GA,CW)
    req(egout==gout==0 and np.all(ggross<=Sr+1e-12),"GDP transfer")
    gerr=float(np.max(np.abs(Sn-Sr+R-dg)));werr=float(np.max(np.abs(Un+Sn+Hn-Urem-S-Hp-dg)));req(max(gerr,werr)<=1e-10,"GDP local stock")
    th.batch("GDP",[th.lateral("groundwater","S",qg*DX*DT,TAIL,HEAD)]);th.check(Mun,Ms,Ur,Sr+dg,Hi)
    req(np.all(R>=O-1e-12),"return partition");th.batch("return",[th.localpacket("R_upper","S","U",R-O),th.localpacket("R_surface","S","H",O)]);th.check(Mun,Ms,Un,Sn,Hn)
    Ehyd=th.E.copy();Hhyd=Hn.copy();eloc=max(th.local,float(np.max(np.abs(Ehyd.sum(axis=1)-E.sum(axis=1)-rainE-ew-es-eg))));req(eloc<=.001,"local E")
    Tboundary=th.T()[:,0]
    sw=np.zeros(N);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy()
    vapor=sw.copy();latent=sw.copy();vsens=sw.copy();demand=sw.copy()
    if s["mode"]=="active":
        if phase(k)<=120:sw[C]=.8*600.*A*DT
        li[C]=.95*SIGMA*285.**4*A*DT;lo[C]=.95*SIGMA*Tboundary[C]**4*A*DT
        # Sensible exchange belongs to the finite atmosphere, not the external ledger.
    Erad=Ehyd.copy();Erad[:,0]+=sw+li-lo+si-so
    req(abs(float(Erad.sum()-Ehyd.sum()-(sw+li-lo+si-so).sum()))<=.001,"radiation operator")
    req(s["mode"]=="active","finite profile only")
    tr,arrep=atm.exchange(heat.F[0]*Mun.sum(axis=1)[C],heat.F[0]*Un[C],Hhyd[C],Erad[C,0],s["air"])
    Hn=Hhyd.copy();En=Erad.copy();Hn[C]=tr["H_new"];En[C,0]=tr["E_new"]
    mass=tr["mass"];flow=tr["mass_enthalpy"]+tr["sensible"];air=arrep["air_final"]
    req(float(np.max(np.abs((Hn[C]-Hhyd[C])*RHOW+mass)))<=1e-10 and float(np.max(np.abs(En[C,0]-Erad[C,0]+flow)))<=.001,"surface-air incidence")
    Eair=En.copy();th.E=En;th.m["H"]=Hn.copy();J,stability,cond_error=th.conduct(A,PHI,DT);En=th.E
    dry_proposal=np.array([moist.DENS*CE*moist.WIND*A*DT*moist.qsat(float(t)) for t in tr["surface_T"]])
    dry_accepted=np.minimum(dry_proposal,np.maximum(Hhyd[C]*RHOW-moist.FILM,0.))
    dry_mass=math.fsum(dry_accepted.tolist());actual=arrep["evaporated_kg"]
    req(actual<=dry_mass+1e-12,"humidity monotonicity")
    internal={**s["internal"]}
    for key,value in zip(INTERNAL,(actual,arrep["condensed_kg"],math.fsum(tr["mass_enthalpy"].tolist()),math.fsum(tr["sensible"].tolist()))):internal[key]+=value
    exchange={"report":arrep,"mass_kg":mass.tolist(),"proposal_kg":tr["proposal"].tolist(),"mass_enthalpy_J":tr["mass_enthalpy"].tolist(),"sensible_J":tr["sensible"].tolist(),"surface_T":tr["surface_T"].tolist(),"H_before":Hhyd.tolist(),"E_before":Erad[:,0].tolist(),"dry_accepted_kg":dry_mass,"suppression":1.-actual/dry_mass if dry_mass>1e-12 else None}
    ledger={n:s["ledger"][n]+val for n,val in (("rain",float(rain.sum())),("out",out),("rain_J",float(rainE.sum())),("out_J",ewout),*((n,float(a.sum())) for n,a in zip(EXT,(sw,li,lo,si,so,vapor,latent,vsens))))}
    n={"schema":VERSION,"mode":s["mode"],"epoch":k,"Mu":Mun.tolist(),"Ms":Ms.tolist(),"U":Un.tolist(),"S":Sn.tolist(),"H":Hn.tolist(),"E":En.tolist(),"q":q.tolist(),"hl":hl.tolist(),"ledger":ledger,"air":air,"internal":internal}
    *_,bal=validate(n,k)
    if observed:observe(n)
    req(digest(s)==oldhash,"input mutation")
    metrics={"solid_gross_m3":float(gv.sum()),"infiltration_corrections":int(icorr.sum()),"recharge_corrections":int(dcorr.sum()),"vapor_kg":float(vapor.sum()),"max_dz_m":float(np.max(np.abs(z(Mun,Ms)-Z0))),"release_m3":float(release.sum()),"I_m3":float(I.sum()),"D_m3":float(D.sum()),"gw_gross_m3":float(np.abs(qg*DX*DT).sum()),"R_m3":float(R.sum()),"O_m3":float(O.sum()),"limited_nodes":int(np.count_nonzero(C&(fac<1))),"out_m3":out,"rain_m3":float(rain.sum()),"surface_local_m3":ferr,"native_surface_local_m":flowlocal,"raw_exner_m3":rawerr,"accepted_exner_m3":zerr,"gw_local_m3":gerr,"water_local_m3":werr,"energy_local_J":eloc,**bal,**errs}
    row={"step":k,"before":oldhash,"owner":digest(n),"state":n,"metrics":metrics,"gw_disabled":bool(disable_gw or s["mode"]=="no_gw"),"raw_fs_m3":fs.tolist(),"raw_p":p.tolist(),"factor":fac.tolist(),"accepted_class_m3":accepted.tolist(),"native_z":nativez.tolist(),"release_m3":release.tolist(),"I_m3":I.tolist(),"D_m3":D.tolist(),"R_m3":R.tolist(),"O_m3":O.tolist(),"gw_q_m2s":qg.tolist(),"gw_h_before_m":hh0.tolist(),"gw_h_after_m":hn.tolist(),"gw_endpoint_m_s":ep.tolist(),"T_surface_K":T.tolist(),"T_solid_K":Tf.tolist(),"T_gw_K":Tg.tolist(),"external":{n:a.tolist() for n,a in zip(EXT,(sw,li,lo,si,so,vapor,latent,vsens))},"air_exchange":exchange,"layer_exchange":layer,"thermal":{"receipts":th.records,"surface_flux_J":J.tolist(),"stability":stability,"conduction_local_J":cond_error,"E_air_top":Eair[:,0].tolist()}}
    return n,row

def phase(k):return (k-1)%240+1
def rain_total(mode,k):
    full,rem=divmod(k,240)
    return (72*k if PROFILE=="F" else full*(72*60+36*60)+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*DT*A*int(C.sum())
def configure_s(seed,size=17):
    global PROFILE,SHAPE,SEED,VERSION,G,C,ACT,TAIL,HEAD,BSIGN,N,NL,Z0,B,MU0,MS0,SC,GG,GT,GH,GA,PARAMS,MODES,T0,STEPS,MID,AIR_DRY
    import p3_reciprocal as hydro
    from landlab import NodeStatus
    req(PROFILE=="F" and seed==2606120921 and size in (17,47),"one profile per process")
    PROFILE="S";SHAPE=(size,size);AIR_DRY=.6*(size-2)**2;SEED=seed;VERSION="W73-THERMAL-v1";MODES=("active",);STEPS=480;MID=120
    from scipy.ndimage import gaussian_filter
    noise=gaussian_filter(np.random.Generator(np.random.PCG64(seed)).standard_normal((size-2,size-2)),2.,mode="reflect").ravel()
    noise-=noise.mean();noise*=.04/np.max(np.abs(noise))
    # W1.2 frozen intervention: preserve lower material totals by class region.
    original_noise=noise.copy()
    left=np.tile(np.arange(1,size-1),size-2)<=((size-1)/2)
    delta=original_noise.copy()
    for mask in (left,~left):
        delta[mask]-=delta[mask].mean()
    delta*=.36/np.max(np.abs(delta))
    req(all(abs(math.fsum(delta[mask]))<=1e-12 for mask in (left,~left)),"group centered")
    noise=original_noise+delta
    def territory_grid(flat=False):
        req(not flat,"flat not configured")
        g=RasterModelGrid(SHAPE,xy_spacing=DX)
        g.set_closed_boundaries_at_grid_edges(True,True,True,True)
        g.status_at_node[size//2]=NodeStatus.FIXED_VALUE
        x,y=g.node_x,g.node_y
        z=1.+.025*y+.003*x
        z[g.core_nodes]+=noise
        g.at_node["topographic__elevation"]=z.copy()
        c=np.asarray(g.status_at_node)==NodeStatus.CORE
        t=np.asarray(g.node_at_link_tail);h=np.asarray(g.node_at_link_head)
        act=np.zeros(g.number_of_links,bool);act[g.active_links]=True
        bs=c[t].astype(int)-c[h].astype(int);bs[~act]=0
        req(c.sum()==(size-2)**2 and act.sum()==2*(size-2)*(size-3)+1 and np.count_nonzero(bs)==1,"surface topology")
        return g,c,act,t,h,bs
    G,C,ACT,TAIL,HEAD,BSIGN=territory_grid();N=len(C);NL=len(TAIL);Z0=G.at_node["topographic__elevation"].copy()
    x,y=G.node_x,G.node_y
    B=Z0-.2
    vsl=np.where(C,(1-PHI)*A*B,0.);vul=np.where(C,(1-PHI)*A*.2,0.)
    req(np.all(vul[C]>0),"upper geometry")
    fine=np.where(x<=DX*(size-1)/2,.25,.75);MU0=vul[:,None]*np.column_stack((1-fine,fine));MS0=vsl[:,None]*np.column_stack((fine,1-fine))
    B=np.where(C,MS0.sum(axis=1)/((1-PHI)*A),1.);SC=np.where(C,PHI*A*B,0.);SC=np.where(SC/(PHI*A)>B,np.nextafter(SC,0.),SC)
    T0=np.where(C,300.,TR)
    GG=RasterModelGrid(SHAPE,xy_spacing=DX);GG.set_closed_boundaries_at_grid_edges(True,True,True,True)
    GT=np.asarray(GG.node_at_link_tail);GH=np.asarray(GG.node_at_link_head);GA=np.zeros(GG.number_of_links,bool);GA[GG.active_links]=True
    req(np.array_equal(GT,TAIL) and np.array_equal(GH,HEAD) and np.array_equal(GG.core_nodes,np.flatnonzero(C)) and np.count_nonzero(GA)==2*(size-2)*(size-3),"groundwater topology")
    old.grid=territory_grid;hydro.grid=territory_grid
    old.rate=lambda mode,k:(72. if phase(k)<=60 else 36. if 121<=phase(k)<=180 else 0.)/3.6e6
    PARAMS={**PARAMS,"schema":VERSION,"seed":seed,"generator":"W1.2 original PCG64 noise plus group-centered .36m perturbation","noise_m":noise.tolist(),"steps":STEPS,"mid":MID,"shape":list(SHAPE),"core":np.flatnonzero(C).tolist(),"tail":TAIL.tolist(),"head":HEAD.tolist(),"active_surface":ACT.tolist(),"active_gw":GA.tolist(),"boundary_sign":BSIGN.tolist(),"z0":Z0.tolist(),"lower_b_m":B.tolist(),"lower_capacity_representable_m3":SC.tolist(),"initial_T_K":T0.tolist(),"theta":.8,"mannings_n":.03,"alpha":.7,"film_m":FILM,"rain_schedule":"both modes 72mm/h phase1-60; 36mm/h phase121-180; otherwise 0; phase=(epoch-1)%240+1","upper_thickness_m":.2,"external":{"active":"SW phase1..120, LW/sensible/evap all steps","no_external":"all external energy and vapor disabled; same rain","CE":CE,"air_K":AIR,"QA":QA,"sigma":SIGMA,"latent_J_kg":L,"rho_water":RHOW,"cp_water":CPW,"T_bounds_K":[290.,310.]},"vertical":"representable bounded transfer v1","units":{"Mu":"m3 solid","Ms":"m3 solid","U":"m3 water","S":"m3 water","H":"m3 water","E":"J sensible","q":"m2/s","hl":"m","epoch":"step"}}

# Experimental driver deliberately separate; no candidate execution in preflight.

    PARAMS["external"]={"active":"SW phase1..120; LW prescribed; sensible/vapor internal","sigma":SIGMA,"T_bounds_K":[290.,310.]}
    PARAMS["air"]={"dry_kg":AIR_DRY,"initial_vapor_kg":0.,"initial_T_K":AIR_INITIAL_K,"pressure_kPa":101.325,"cpd":moist.CPD,"cpv":moist.CPV,"latent_reference_J_kg":moist.L,"hs":10.,"ce":CE,"wind_m_s":moist.WIND,"rho_air_nominal":moist.DENS,"film_kg":moist.FILM,"operator":"P4RB homogeneous isobaric signed exchange"}

    PARAMS["thermal"]={"upper_fractions":heat.F.tolist(),"lower_layers":1,"k_W_mK":2.,"E":"exclusive 10 sensible energy pools per node","material":"mixed in normalized upper coordinate; H at top"}
    PARAMS["layer_rule"]="active .2m; donor-proportional class/water exchange; lower geometry derived; roundoff overflow to H <=1e-12m3"
