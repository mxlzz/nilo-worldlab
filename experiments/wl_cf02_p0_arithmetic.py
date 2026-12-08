"""Algebraic single-row fixtures of the actual independent row checker, no provider calls."""
import copy,json,pathlib,sys
import numpy as np
from wl_cf02_audit import row_checker,digest,req,EXT

def fixture(ref,mode):
    P=ref["params"];n=len(P["z0"]);l=len(P["tail"]);c=np.zeros(n,bool);c[P["core"]]=True
    t=np.array(P["tail"]);h=np.array(P["head"]);ga=np.array(P["active_gw"])
    A,dx,dt,phi,CS,CW,TR=(P[k] for k in ("A_m2","dx_m","dt_s","phi","CS","CW","TR"))
    # Artificial uniform saturated lower layer: no hydraulic head gradient.
    B=np.ones(n);SC=np.where(c,phi*A,0.);Z=np.full(n,1.2)
    P.update(lower_b_m=B.tolist(),lower_capacity_representable_m3=SC.tolist(),z0=Z.tolist())
    M=np.where(c[:,None],np.full((n,2),.24),0.);L=np.where(c[:,None],np.full((n,2),1.2),0.)
    U=np.zeros(n);S=SC.copy();H=np.where(c,.16,0.);q=np.zeros(l);hl=np.full(l,P["film_m"])
    E=(CS*(M+L).sum(axis=1)+CW*(U+S+H))*(300-TR)
    zero={"rain":0.,"out":0.,"rain_J":0.,"out_J":0.,**{k:0. for k in EXT}}
    def state(k,mu,u,s,hv,e,ledger):
        return {"schema":P["schema"],"mode":mode,"epoch":k,"Mu":mu.tolist(),"Ms":L.tolist(),"U":u.tolist(),"S":s.tolist(),"H":hv.tolist(),"E":e.tolist(),"q":q.tolist(),"hl":hl.tolist(),"ledger":ledger}
    prev=state(0,M,U,S,H,E,zero)
    ref.update(state=prev,owner=digest(prev),params_sha256=digest(P))
    j=int(np.flatnonzero(ga)[0]);a,b=int(t[j]),int(h[j])
    fs=np.zeros(l);fs[j]=.001;p=np.zeros((l,2));p[j]=[.5,.5]
    ac=np.zeros_like(p);Mn=M.copy()
    ac[j]=[.0005,.0005];Mn[a]-=ac[j];Mn[b]+=ac[j]
    rawz=np.where(c,(M+L).sum(axis=1)/((1-phi)*A),Z)
    rawz[a]-=.001/((1-phi)*A);rawz[b]+=.001/((1-phi)*A)
    rain=np.where(c,72./3.6e6*dt*A,0.);Hf=H+rain
    I=np.where(c,P["Ki"]*A*dt,0.)
    # U starts empty; recharge into a full lower layer is exactly zero.
    Un=I.copy();Hn=Hf-I;En=(CS*(Mn+L).sum(axis=1)+CW*(Un+S+Hn))*(300-TR)
    Hhyd=Hn.copy();Ehyd=En.copy();ext=P["external"]
    cap=CS*(Mn+L).sum(axis=1)+CW*(Un+S+Hhyd)
    Tb=TR+np.divide(Ehyd,cap,out=np.zeros(n),where=c)
    sw=np.zeros(n);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy();vap=sw.copy();latent=sw.copy();vsens=sw.copy()
    if mode=="active":
        sw[c]=.8*600*A*dt;li[c]=.95*ext["sigma"]*285.**4*A*dt;lo[c]=.95*ext["sigma"]*Tb[c]**4*A*dt
        sense=10*(ext["air_K"]-Tb[c])*A*dt;si[c]=np.maximum(sense,0);so[c]=np.maximum(-sense,0)
        Erad=Ehyd+sw+li-lo+si-so
        Trad=TR+np.divide(Erad,cap,out=np.zeros(n),where=c);d=Trad[c]-TR
        e=.6108*np.exp(17.27*d/(d+237.3));deficit=.622*e/(101.325-.378*e)-ext["QA"]
        vap[c]=np.minimum(1.2*ext["CE"]*2.*deficit*A*dt,ext["rho_water"]*np.maximum(Hhyd[c]-A*P["film_m"],0))
        latent=vap*ext["latent_J_kg"];vsens=vap*ext["cp_water"]*(Trad-TR)
        Hn=Hhyd-vap/ext["rho_water"];En=Erad-latent-vsens
    external=dict(zip(EXT,(sw,li,lo,si,so,vap,latent,vsens)))
    rn=float(rain.sum());ledger={**zero,"rain":rn,"rain_J":rn*CW*(300-TR),**{key:float(v.sum()) for key,v in external.items()}}
    nxt=state(1,Mn,Un,S,Hn,En,ledger)
    T=np.where(c,300.,TR);h0=S/(phi*A);z0=np.zeros(n)
    keys=("class_m3","water_m3","energy_J","surface_local_m3","native_surface_local_m","raw_exner_m3","accepted_exner_m3","gw_local_m3","water_local_m3","energy_local_J","head_m","q_m2s","endpoint_m_s")
    metrics={k:0. for k in keys}
    metrics.update(infiltration_corrections=0,recharge_corrections=0,vapor_kg=float(vap.sum()),solid_gross_m3=float(ac.sum()),release_m3=0.,I_m3=float(I.sum()),D_m3=0.,gw_gross_m3=0.,R_m3=0.,O_m3=0.,out_m3=0.,rain_m3=rn)
    row={"step":1,"before":digest(prev),"owner":digest(nxt),"state":nxt,"gw_disabled":False,"metrics":metrics,
         "raw_fs_m3":fs.tolist(),"raw_p":p.tolist(),"factor":np.ones(n).tolist(),"accepted_class_m3":ac.tolist(),"native_z":rawz.tolist(),"release_m3":z0.tolist(),"I_m3":I.tolist(),"D_m3":z0.tolist(),"R_m3":z0.tolist(),"O_m3":z0.tolist(),"gw_q_m2s":q.tolist(),"gw_h_before_m":h0.tolist(),"gw_h_after_m":h0.tolist(),"gw_endpoint_m_s":z0.tolist(),"T_surface_K":T.tolist(),"T_solid_K":T.tolist(),"T_gw_K":T.tolist(),"external":{key:v.tolist() for key,v in external.items()}}
    hh=np.where(c,Hf/A,P["film_m"])
    x={"flow_proposed":q,"flow_scale":np.ones(n),"flow_G":z0,"flow_q":q,"flow_hl":hl,"flow_old":np.where(c,H/A,P["film_m"]),"flow_prev":q,"flow_u":q,"rbd_prev":q,"rbd_u":q,"rbd_hl":hl,"flow_hh":hh,"rbd_h":hh,"advance_Hf":Hf,"rbd_fine":np.full(n,.5),"advance_Urem":U,"advance_Ui":I,"advance_Sr":S,"advance_Ur":I,
       "advance_Hp":Hf,"advance_Ucap":phi/(1-phi)*Mn.sum(axis=1),"advance_S":S,
       "advance_prop":np.divide(I,phi/(1-phi)*Mn.sum(axis=1),out=np.zeros(n),where=c)*P["Kr"]*A*dt,
       "advance_I":I,"advance_D":z0,"advance_Hi":Hhyd,"advance_icorr":np.zeros(n,dtype=int),"advance_dcorr":np.zeros(n,dtype=int),"advance_Hhyd":Hhyd,"advance_Ehyd":Ehyd}
    return prev,row,x,j

def main(refpath,out):
    original=json.loads(pathlib.Path(refpath).read_text());report={"status":"passed","physical_advances":0,"cases":{}}
    for mode in ("active","no_external"):
        ref=copy.deepcopy(original);prev,row,x,j=fixture(ref,mode)
        check,audit=row_checker(ref);check(prev,0,mode);maxima={};audit(prev,row,x,False,mode,maxima)
        rejects={}
        for kind in ("accepted","ledger","vertical","external"):
            bad=copy.deepcopy(row)
            if kind=="accepted":bad["accepted_class_m3"][j][0]+=.0001
            elif kind=="vertical":bad["I_m3"][int(ref["params"]["core"][0])]+=.001
            elif kind=="external":bad["external"]["vapor_kg"][int(ref["params"]["core"][0])]+=.001
            else:
                bad["state"]["ledger"]["rain"]+=.001
                bad["owner"]=digest(bad["state"])
            try:audit(prev,bad,x,False,mode,{})
            except ValueError as e:
                message=str(e);req(({"accepted":"accepted","ledger":"ledger","vertical":"transfer","external":"external"}[kind] in message),"wrong rejection: "+message);rejects[kind]=message
            else:raise ValueError("corruption accepted "+kind)
        report["cases"][mode]={"raw_m3":sum(abs(v) for v in row["raw_fs_m3"]),"accepted_m3":row["metrics"]["solid_gross_m3"],"release_m3":row["metrics"]["release_m3"],"maxima":maxima,"rejected":rejects}
    pathlib.Path(out).write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
