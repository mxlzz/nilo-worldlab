"""Synthetic instrument checks only: no native flow, RBD, GDP or advance call."""
import ast,copy,inspect,json,pathlib,sys,tempfile,traceback
import numpy as np
import wl_sr09a_e as d
import wl_sr09a_e_audit as a
import wl_sr09a_stratified as m
def main(out):
    out.mkdir(parents=True,exist_ok=True)
    report={"physical_advances":0,"checks":{},"status":"failed"}
    try:
        m.configure_s(26061203)
        ref=d.read(d.P/"26061203/initial.json");P=ref["params"]
        d.req(ref["state"]==m.initial() and ref["params"]==m.PARAMS,"retained reference")
        report["checks"]["reference"]=True
        # Verify captured names are actual arguments/locals in the unchanged source.
        for fn,names in ((m.old.Model.flow,("proposed","q","hh","hl","prev","u","scale","G","old")),(m.old.proposal,("h","hl","u","prev","fine")),(m.advance,("Hf","Urem","Ui","Sr","Ur","R","O"))):
            actual=set(fn.__code__.co_varnames)
            d.req(set(names)<=actual,"capture names "+fn.__name__)
        report["checks"]["capture_names"]=True
        # Exercise checkpoint loader without physical evolution.
        st=copy.deepcopy(ref["state"]);st["mode"]="no_rain";st["epoch"]=30
        m.validate(st,30)
        law=d.law(ref,"no_rain",True,st)
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/"checkpoint.json";d.checkpoint(p,st,law)
            d.req(d.load(p,law,30)==st,"checkpoint exact")
            x=d.read(p);x["law"]["seed"]=0;x["law_sha256"]=m.digest(x["law"]);d.write(p,x)
            try:d.load(p,law,30)
            except ValueError:pass
            else:raise ValueError("wrong seed accepted")
        report["checks"]["checkpoint"]=True
        # Construct one algebraic row with zero horizontal flux and K0.
        # This fixture is NOT a physical trajectory or a candidate advance.
        M,L,U,S,H,E,q,hl=m.stock(st);N=len(U);NL=len(q);c=m.C;zero=np.zeros(N);zl=np.zeros(NL)
        V=(M+L).sum(axis=1);cap=m.uc(M)
        T=m.TR+np.divide(E,m.CS*V+m.CW*(U+S+H),out=np.zeros(N),where=c)
        Ui=U.copy();Sr=np.minimum(m.SC,S+np.minimum(Ui,np.divide(Ui,cap,out=np.zeros(N),where=c)*m.KR*m.A*m.DT));D=Sr-S;Ur=Ui-D;hn=Sr/(m.PHI*m.A);Sn=m.PHI*m.A*hn
        Tg=m.TR+np.divide(E,m.CS*V+m.CW*(Ur+Sr+H),out=np.zeros(N),where=c)
        n=copy.deepcopy(st);n.update(epoch=31,U=Ur.tolist(),S=Sn.tolist())
        m.validate(n,31)
        z=m.z(M,L);fine=np.divide(M[:,1],M.sum(axis=1),out=np.full(N,.5),where=c);hh=np.where(c,H/m.A,m.FILM)
        met={k:0. for k in ("class_m3","water_m3","energy_J","surface_local_m3","native_surface_local_m","raw_exner_m3","accepted_exner_m3","gw_local_m3","water_local_m3","energy_local_J","head_m","q_m2s","endpoint_m_s","solid_gross_m3","release_m3","I_m3","gw_gross_m3","R_m3","O_m3","out_m3","rain_m3")}
        met["D_m3"]=float(D.sum())
        row={"step":31,"before":d.m.digest(st),"owner":d.m.digest(n),"state":n,"metrics":met,"gw_disabled":True,"raw_fs_m3":zl.tolist(),"raw_p":np.zeros((NL,2)).tolist(),"factor":np.ones(N).tolist(),"accepted_class_m3":np.zeros((NL,2)).tolist(),"native_z":z.tolist(),"release_m3":zero.tolist(),"I_m3":zero.tolist(),"D_m3":D.tolist(),"R_m3":zero.tolist(),"O_m3":zero.tolist(),"gw_q_m2s":zl.tolist(),"gw_h_before_m":hn.tolist(),"gw_h_after_m":hn.tolist(),"gw_endpoint_m_s":zero.tolist(),"T_surface_K":T.tolist(),"T_solid_K":T.tolist(),"T_gw_K":Tg.tolist()}
        arrays={"flow_proposed":zl,"flow_q":q,"flow_hh":hh,"flow_hl":hl,"flow_old":hh,"flow_prev":zl,"flow_u":zl,"flow_scale":np.ones(N),"flow_G":zero,"advance_Hf":H,"advance_Urem":U,"advance_Ui":Ui,"advance_Sr":Sr,"advance_Ur":Ur,"advance_R":zero,"advance_O":zero,"rbd_h":hh,"rbd_hl":hl,"rbd_u":zl,"rbd_prev":zl,"rbd_fine":fine}
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);d.write(p/"preflight.json",ref)
            (p/"no_rain").mkdir();d.write(p/"no_rain/row030.json",{"state":st})
            folder=p/"no_rain_K0";folder.mkdir();d.write(folder/"initial.json",st);d.write(folder/"law.json",law)
            d.write(folder/"row031.json",row);np.savez_compressed(folder/"capture031.npz",**arrays)
            result=a.audit(p)
            d.req(result["cases"]["no_rain_K0"]["audited"]==1,"synthetic row: "+repr(result["errors"]))
            # One intentional data corruption must fail the audit before row accepted.
            bad=copy.deepcopy(row);bad["R_m3"][int(np.flatnonzero(c)[0])]=.001;d.write(folder/"row031.json",bad)
            result=a.audit(p);d.req(result["cases"]["no_rain_K0"]["audited"]==0 and any(x["case"]=="no_rain_K0" and "R residual" in x["error"] for x in result["errors"]),"corruption rejection: "+repr(result["errors"]))
        report["checks"]["synthetic_arithmetic"]=True;report["checks"]["synthetic_corruption"]=True
        report["status"]="passed"
    except Exception as e:report["error"]=repr(e);report["traceback"]=traceback.format_exc()
    d.write(out/"fixture.json",report);print(json.dumps(report),flush=True)
    return int(report["status"]!="passed")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
