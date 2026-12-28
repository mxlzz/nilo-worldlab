"""W11.1 shared physical core; W6.4-S operator with explicit scenario forcing."""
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
    req(mode=="active" and _initial is not None,"configured active profile")
    return copy.deepcopy(_initial)
DRAIN=False
DRAIN_NODE=8
DRAIN_LINK=24

def validate(s,epoch=None):
    req(set(s)==set(initial()) and s["schema"]==VERSION and s["mode"] in MODES,"schema/duplicate")
    k=s["epoch"];req(type(k) is int and 0<=k<=STEPS and (epoch is None or k==epoch),"epoch")
    Mu,Ms,U,S,H,E,q,hl=stock(s);req(Mu.shape==Ms.shape==(N,2) and all(x.shape==(N,) for x in (U,S,H,E)) and q.shape==hl.shape==(NL,),"shape")
    req(all(np.isfinite(x).all() for x in (Mu,Ms,U,S,H,E,q,hl)) and all(np.all(x>=0) and np.all(x[~C]==0) for x in (Mu,Ms,U,S,H,E)),"stock/halo")
    bb,sc=lower(Ms,C,PHI,A)
    req(np.all(Ms.sum(axis=1)[C]>0) and np.all(np.abs(Mu.sum(axis=1)[C]-(1-PHI)*A*.2)<=1e-12) and np.all(U<=uc(Mu)+1e-14) and np.all(S<=sc+1e-14) and np.all(S/(PHI*A)<=bb),"layer/capacity")
    req(np.all(q[~ACT]==0) and np.all(hl[ACT]>0) and np.all(hl[~ACT]==FILM),"hydraulic cache")
    T=temp(E,capacity((Mu+Ms).sum(axis=1),U+S,H),C);req(np.all(T[C]>=290-1e-10) and np.all(T[C]<=310+1e-10),"T bounds")
    l=s["ledger"];req(set(l)==({"rain","out","rain_J","out_J","gravity_heat_J",*EXT}|({"gw_out","gw_out_J"} if DRAIN else set())) and all(math.isfinite(v) and v>=0 for v in l.values()),"ledger")
    init=initial(s["mode"]);req(abs(l["rain"]-rain_total(s["mode"],k))<=1e-10 and abs(l["rain_J"]-l["rain"]*CW*(300-TR))<=.001,"forcing")
    cl=float(np.max(np.abs((Mu+Ms).sum(axis=0)-(MU0+MS0).sum(axis=0))))
    req(all(l[k]==0. for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"closed exchange boundary ledger")
    ar=s["air"];ini=init["air"];internal=s["internal"]
    atm.fields((Mu+Ms).sum(axis=1)[C],(U+S)[C],H[C],E[C],ar)
    req(ar["dry_kg"]==AIR_DRY and set(internal)==set(INTERNAL) and all(math.isfinite(x) for x in internal.values()) and internal["evaporated_kg"]>=0 and internal["condensed_kg"]>=0,"air/internal stock")
    req(abs(ar["vapor_kg"]-ini["vapor_kg"]-internal["evaporated_kg"]+internal["condensed_kg"])<=1e-10 and abs(ar["enthalpy_J"]-ini["enthalpy_J"]-internal["mass_enthalpy_J"]-internal["sensible_J"])<=.001,"internal exchange ledger")
    expected_sw=sw_prefix(k) if s["mode"]=="active" else 0.
    req(abs(l["shortwave_J"]-expected_sw)<=1e-6,"shortwave forcing")
    if s["mode"]=="no_external":req(all(l[x]==0. for x in EXT),"control boundary ledger")
    wr=abs(math.fsum(U.tolist()+S.tolist()+H.tolist())+l["out"]+l.get("gw_out",0.)+ar["vapor_kg"]/RHOW-l["rain"]-math.fsum(init["U"]+init["S"]+init["H"])-ini["vapor_kg"]/RHOW)
    er=abs(math.fsum([*E,ar["enthalpy_J"],l["out_J"],l.get("gw_out_J",0.),l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-l["gravity_heat_J"],-math.fsum(init["E"]),-ini["enthalpy_J"]]))
    req(cl<=1e-9 and wr<=1e-8 and er<=.01,"global balance")
    return Mu,Ms,U,S,H,E,q,hl,T,{"class_m3":cl,"water_m3":wr,"energy_J":er}
def projection(s):
    Mu,Ms,U,S,H,E,q,hl=stock(s);ds=old.initial("relaxation")
    ds["bedrock"].values[:]=0.;ds["z0"].values[:]=Z0
    for name,val in (("V_class",Mu+Ms),("W",U+S),("H",H),("E_sensible_J",E),("q",q),("hl",hl)):np.copyto(ds[name].values,val)
    ds.attrs["step"]=s["epoch"];ds.attrs["time_s"]=s["epoch"]*DT
    if PROFILE=="S":ds.attrs["thermal_mode"]=s["mode"]
    return ds
def observe(s):
    d=digest(s);v=projection(s);v["W"].values[:]=-1;req(digest(s)==d,"observation")
def _native_advance(s,RBD,observed=False,disable_gw=False):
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
    gross=np.zeros_like(Mu);incoming=np.zeros_like(Mu);np.add.at(gross,src,accepted);np.add.at(incoming,dst,accepted)
    rem=Mu-gross;req(np.all(rem>=0) and np.all(rem.sum(axis=1)[C]>0),"upper access/exhaustion")
    Mun=rem+incoming;gv=gross.sum(axis=1);Vu=Mu.sum(axis=1)
    uratio=np.divide(rem.sum(axis=1),Vu,out=np.ones_like(Vu),where=C)
    Urem=np.minimum(U*uratio,uc(Mun));release=U-Urem;req(np.all(release>=0),"remap release")
    Hp=Hf+release
    signed=np.sign(fs)*accepted.sum(axis=1)
    es,dv,esout,sout,_,_=transfer(V,Tf,signed,TAIL,HEAD,C,ACT,CS);req(esout==sout==0,"solid boundary")
    Ep=Ef+es;Vn=(Mun+Ms).sum(axis=1);zerr=float(np.max(np.abs((z(Mun,Ms)-z(Mu,Ms))*(1-PHI)*A-dv)));req(zerr<=1e-10 and np.max(np.abs(Vn-V-dv))<=1e-10,"accepted Exner")
    Mun,Ms,Urem,S,Hp,layer=mix(Mun,Ms,Urem,S,Hp,C,PHI,A)
    Bstep,SCstep=lower(Ms,C,PHI,A)
    Vn=(Mun+Ms).sum(axis=1)
    Ucap=uc(Mun);Ui,I,Hi,icorr=transfer_vertical(Urem,Hp,np.where(C,KI*A*DT,0.),Ucap)
    prop=np.divide(Ui,Ucap,out=np.zeros_like(Ui),where=C)*KR*A*DT
    Sr,D,Ur,dcorr=transfer_vertical(S,Ui,prop,SCstep)
    req(all(np.all(x>=0) for x in (I,Hi,D,Ur)),"vertical bounds")
    Tg=temp(Ep,capacity(Vn,Ur+Sr,Hi),C);hh0=Sr/(PHI*A);req(np.all(hh0<=Bstep),"GDP preflight")
    gg=RasterModelGrid(SHAPE,xy_spacing=DX);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
    gactive=GA
    if DRAIN:
        req(SHAPE==(17,17) and TAIL[DRAIN_LINK]==DRAIN_NODE and HEAD[DRAIN_LINK]==25 and not C[DRAIN_NODE] and C[25] and not GA[DRAIN_LINK] and hh0[DRAIN_NODE]==0,"drain geometry")
        gg.status_at_node[DRAIN_NODE]=gg.BC_NODE_IS_FIXED_VALUE
        gactive=GA.copy();gactive[DRAIN_LINK]=True
        mask=np.zeros(NL,bool);mask[gg.active_links]=True;req(np.array_equal(mask,gactive),"drain faces")
    gg.add_field("topographic__elevation",Bstep.copy(),at="node");gg.add_field("aquifer_base__elevation",np.zeros(N),at="node");gg.add_field("water_table__elevation",hh0.copy(),at="node")
    req(not disable_gw,"CF02 no groundwater ablation")
    kg=K
    gdp=GroundwaterDupuitPercolator(gg,hydraulic_conductivity=kg,porosity=PHI,recharge_rate=0.,regularization_f=REG)
    qref=np.zeros(NL);qref[gactive]=-kg*np.maximum(hh0[TAIL[gactive]],hh0[HEAD[gactive]])*(hh0[HEAD[gactive]]-hh0[TAIL[gactive]])/DX
    net=np.zeros(N);np.add.at(net,TAIL,-qref*DX*DT);np.add.at(net,HEAD,qref*DX*DT)
    a=net/(A*DT)
    if DRAIN:a[~C]=0.
    hh=hh0+a*DT/PHI;req(np.all(hh>=0),"GDP overdraw net")
    R=np.zeros(N)
    for i in np.flatnonzero(C&(a>0)):
        J=math.log1p(math.exp((hh0[i]/Bstep[i]-1)/REG)*math.expm1(a[i]*DT/(PHI*Bstep[i]*REG)));hh[i]-=Bstep[i]*REG*J;R[i]=A*PHI*Bstep[i]*REG*J
    epoint=np.maximum(a,0)*np.exp((hh/Bstep-1)/REG)
    gdp.run_one_step(DT);hn=gg.at_node["aquifer__thickness"].copy();qg=gg.at_link["groundwater__specific_discharge"].copy();ep=gg.at_node["surface_water__specific_discharge"].copy()
    errs={"head_m":float(np.max(np.abs(hn-hh))),"q_m2s":float(np.max(np.abs(qg-qref))),"endpoint_m_s":float(np.max(np.abs(ep-epoint)))}
    req(all(np.isfinite(x) and x<=1e-12 for x in errs.values()) and np.all(hn>=0) and np.all(hn<=Bstep),"GDP native oracle")
    Sn=PHI*A*hn;Un=np.minimum(Ucap,Ur+R);O=np.maximum(Ur+R-Ucap,0.);Hn=Hi+O
    eg,dg,egout,gout,_,ggross=transfer(Sr,Tg,qg*DX*DT,TAIL,HEAD,C,gactive,CW)
    if DRAIN:
        req(qg[DRAIN_LINK]<=0 and np.all(qg[~gactive]==0) and hn[DRAIN_NODE]==0 and ep[DRAIN_NODE]==0,"drain unilateral")
        req(abs(gout+qg[DRAIN_LINK]*DX*DT)<=1e-12 and abs(egout-gout*CW*(Tg[25]-TR))<=.001,"drain export")
    else:req(egout==gout==0,"GDP closed export")
    req(np.all(ggross<=Sr+1e-12),"GDP transfer")
    gerr=float(np.max(np.abs(Sn-Sr+R-dg)));werr=float(np.max(np.abs(Un+Sn+Hn-Urem-S-Hp-dg)));req(max(gerr,werr)<=1e-10,"GDP local stock")
    Ehyd=Ep+eg;Hhyd=Hn.copy();eloc=float(np.max(np.abs(Ehyd-E-rainE-ew-es-eg)));req(eloc<=.001,"local E")
    Tboundary=temp(Ehyd,capacity(Vn,Un+Sn,Hhyd),C)
    sw=np.zeros(N);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy()
    vapor=sw.copy();latent=sw.copy();vsens=sw.copy();demand=sw.copy()
    if s["mode"]=="active":
        if sw_active(k):sw[C]=.8*600.*A*DT
        li[C]=.95*SIGMA*285.**4*A*DT;lo[C]=.95*SIGMA*Tboundary[C]**4*A*DT
        # Sensible exchange belongs to the finite atmosphere, not the external ledger.
    Erad=Ehyd+sw+li-lo+si-so
    req(abs(float(Erad.sum()-Ehyd.sum()-(sw+li-lo+si-so).sum()))<=.001,"radiation operator")
    req(s["mode"]=="active","finite profile only")
    tr,arrep=atm.exchange(Vn[C],(Un+Sn)[C],Hhyd[C],Erad[C],s["air"])
    Hn=Hhyd.copy();En=Erad.copy();Hn[C]=tr["H_new"];En[C]=tr["E_new"]
    mass=tr["mass"];flow=tr["mass_enthalpy"]+tr["sensible"];air=arrep["air_final"]
    req(float(np.max(np.abs((Hn[C]-Hhyd[C])*RHOW+mass)))<=1e-10 and float(np.max(np.abs(En[C]-Erad[C]+flow)))<=.001,"surface-air incidence")
    dry_proposal=np.array([moist.DENS*CE*moist.WIND*A*DT*moist.qsat(float(t)) for t in tr["surface_T"]])
    dry_accepted=np.minimum(dry_proposal,np.maximum(Hhyd[C]*RHOW-moist.FILM,0.))
    dry_mass=math.fsum(dry_accepted.tolist());actual=arrep["evaporated_kg"]
    req(actual<=dry_mass+1e-12,"humidity monotonicity")
    internal={**s["internal"]}
    for key,value in zip(INTERNAL,(actual,arrep["condensed_kg"],math.fsum(tr["mass_enthalpy"].tolist()),math.fsum(tr["sensible"].tolist()))):internal[key]+=value
    exchange={"report":arrep,"mass_kg":mass.tolist(),"proposal_kg":tr["proposal"].tolist(),"mass_enthalpy_J":tr["mass_enthalpy"].tolist(),"sensible_J":tr["sensible"].tolist(),"surface_T":tr["surface_T"].tolist(),"H_before":Hhyd.tolist(),"E_before":Erad.tolist(),"dry_accepted_kg":dry_mass,"suppression":1.-actual/dry_mass if dry_mass>1e-12 else None}
    ledger={"gravity_heat_J":s["ledger"]["gravity_heat_J"],**{n:s["ledger"][n]+val for n,val in (("rain",float(rain.sum())),("out",out),("rain_J",float(rainE.sum())),("out_J",ewout),*((n,float(a.sum())) for n,a in zip(EXT,(sw,li,lo,si,so,vapor,latent,vsens))))}}
    if DRAIN:ledger.update(gw_out=s["ledger"]["gw_out"]+gout,gw_out_J=s["ledger"]["gw_out_J"]+egout)
    n={"schema":VERSION,"mode":s["mode"],"epoch":k,"Mu":Mun.tolist(),"Ms":Ms.tolist(),"U":Un.tolist(),"S":Sn.tolist(),"H":Hn.tolist(),"E":En.tolist(),"q":q.tolist(),"hl":hl.tolist(),"ledger":ledger,"air":air,"internal":internal}
    *_,bal=validate(n,k)
    if observed:observe(n)
    req(digest(s)==oldhash,"input mutation")
    metrics={"solid_gross_m3":float(gv.sum()),"infiltration_corrections":int(icorr.sum()),"recharge_corrections":int(dcorr.sum()),"vapor_kg":float(vapor.sum()),"max_dz_m":float(np.max(np.abs(z(Mun,Ms)-Z0))),"release_m3":float(release.sum()),"I_m3":float(I.sum()),"D_m3":float(D.sum()),"gw_gross_m3":float(np.abs(qg*DX*DT).sum()),"R_m3":float(R.sum()),"O_m3":float(O.sum()),"limited_nodes":int(np.count_nonzero(C&(fac<1))),"out_m3":out,"rain_m3":float(rain.sum()),"surface_local_m3":ferr,"native_surface_local_m":flowlocal,"raw_exner_m3":rawerr,"accepted_exner_m3":zerr,"gw_local_m3":gerr,"water_local_m3":werr,"energy_local_J":eloc,**bal,**errs}
    if DRAIN:metrics.update(gw_export_m3=gout,gw_export_J=egout)
    row={"step":k,"before":oldhash,"owner":digest(n),"state":n,"metrics":metrics,"gw_disabled":bool(disable_gw or s["mode"]=="no_gw"),"raw_fs_m3":fs.tolist(),"raw_p":p.tolist(),"factor":fac.tolist(),"accepted_class_m3":accepted.tolist(),"native_z":nativez.tolist(),"release_m3":release.tolist(),"I_m3":I.tolist(),"D_m3":D.tolist(),"R_m3":R.tolist(),"O_m3":O.tolist(),"gw_q_m2s":qg.tolist(),"gw_h_before_m":hh0.tolist(),"gw_h_after_m":hn.tolist(),"gw_endpoint_m_s":ep.tolist(),"T_surface_K":T.tolist(),"T_solid_K":Tf.tolist(),"T_gw_K":Tg.tolist(),"external":{n:a.tolist() for n,a in zip(EXT,(sw,li,lo,si,so,vapor,latent,vsens))},"air_exchange":exchange,"layer_exchange":layer}
    return n,row


import wl_w111_projection as project
import wl_w64_gravity as grav
_initial=None
SCENARIO=None
ROOT=pathlib.Path(__file__).resolve().parents[1]

def configure(profile):
    """Historical generators supply initial conditions only; exactly one live operator."""
    global _initial,SCENARIO,VERSION,PARAMS,STEPS,MID,sw_active,sw_prefix,rain_total
    req(SCENARIO is None and profile in project.PROFILES,"one scenario per process")
    if profile=="W6.5":
        import wl_w64s_native as generator
        seed=2606120922
    else:
        import wl_w12_stratified as generator
        seed=2606120901
    generator.configure_s(seed,17)
    # The historical generators configure geometry and the shared surface provider.
    for name in ("PROFILE","SHAPE","SEED","G","C","ACT","TAIL","HEAD","BSIGN","N","NL","Z0","B","MU0","MS0","SC","GG","GT","GH","GA","MODES","T0","AIR_DRY"):
        globals()[name]=getattr(generator,name)
    Original=old.Model
    class Native(Original):
        def __init__(self,ds,RBD):
            super().__init__(ds,RBD)
            req(self.of._theta==.8,"native original theta")
            self.of._theta=1.
            req(self.of._theta==1.,"native theta")
    old.Model=Native
    p=copy.deepcopy(generator.PARAMS)
    p["theta"]=1.
    st=generator.initial()
    if profile=="W6.5":
        STEPS,MID=480,120
        sw_active=lambda k: (k-1)%240+1<=120
        sw_prefix=lambda k: (k//240*120+min(k%240,120))*.8*600.*A*DT*int(C.sum())
        rain_total=generator.rain_total
    else:
        import wl_w91_event as event
        scenario="event" if profile=="W9.3" else "control"
        STEPS,MID=2400,1200
        sw_active=lambda k: 1<=k<=2400
        sw_prefix=lambda k: 43200*k
        old.rate=lambda mode,k:event.rate(scenario,k)
        rain_total=lambda mode,k:float(event.packet(scenario,0,k)[0])
        p.update(steps=2400,mid=1200,rain_schedule={"scenario":scenario,"tick_s":.1,"event_ticks":[0,1200],"event_mm_h":72 if scenario=="event" else 0,"end_tick":2400})
        p["external"]["active"]="SW 480 W/m2 throughout [0,240)s; LW prescribed; sensible/vapor internal"
        if profile=="W10.1-R":
            from wl_w101_regional import geometry
            g,new=geometry({"state":st,"params":p})
            for i in g["D"]:
                delta=new[i]-st["H"][i]
                st["H"][i]=new[i];st["E"][i]+=CW*delta*(300-TR)
            p["regional"]={"arm":"R","D":g["D"],"U":g["U"],"cuts":g["cuts"],"stage_m":g["stage_m"],"extra_m3":g["extra_m3"],"init":"finite H/E receptor at 300K; no boundary source"}
    VERSION=project.SCHEMA
    st["schema"]=VERSION
    st["ledger"]["gravity_heat_J"]=0.
    p["schema"]=VERSION
    p["gravity"]={"enabled":True,"angle_deg":30.,"g":9.81,"density":2650.,"eps_m":1e-6,"reserve_m3":1e-9,"max_sweeps":128,"order":["H0","H1","V0","V1"],"dry":"U=S=H=0 both endpoints","heat":"solid potential drop at receiver"}
    p["scenario"]=profile
    PARAMS=p;_initial=copy.deepcopy(st);SCENARIO=profile
    req(C.sum()==225 and ACT.sum()==421 and DT==.1 and A==4.,"profile")
    validate(st,0)
    return {"state":st,"params":p,"owner":digest(st),"params_sha256":digest(p)}

def advance(state,RBD,observed=False,disable_gw=False):
    req(SCENARIO is not None,"unconfigured")
    groups=grav.pairs(SHAPE,C,TAIL,HEAD)
    req(sum(map(len,groups))==420,"internal links")
    p0=math.fsum(grav.potential(np.array(state["Mu"]),np.array(state["Ms"])))
    intermediate,row=_native_advance(state,RBD,observed=observed,disable_gw=disable_gw)
    final,report=grav.relax(intermediate,C,groups,True)
    validate(final,final["epoch"])
    if observed:observe(final)
    report["dP_native"]=report["P_before"]-p0
    report["dP_gravity"]=report["P_after"]-report["P_before"]
    row.update(native_state=intermediate,native_owner=row["owner"],state=final,owner=digest(final),gravity=report)
    return final,row
