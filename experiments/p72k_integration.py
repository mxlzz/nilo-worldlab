"""P7.2K: candidate G integrated, source-derived P6.1R operators, historical unchanged."""
import json,pathlib,sys,time,resource,traceback,hashlib,zipfile
import numpy as np
import p72f_retention as f
import p72d_diagnosis as d
import p72i_closures as op
import p62_territory as t
import p6_horizon_r as b
from p6_horizon_r import *
from landlab.components import SoilInfiltrationGreenAmpt as Native
ARCH_MODES=tuple(s+"_"+k for s in f.TERRAINS for k in ("live","frozen"))
NEW=("seed26061109_live","seed26061110_live")
MODES=ARCH_MODES+NEW
STEPS=480;MID=240;RESERVED=NEW[1];PSI=.10764864104967198
SCHEMA="P7.2K-G-v1"
META={"infiltration_model":"G-dry-reference-integrated","infiltration_K_m_s":1e-6,"infiltration_psi_m":PSI,"infiltration_film_m":FILM}
capture=False;last_pre=None;last_result=None
def initial(mode):
    ds=t.initial(mode);ds.attrs.update(thermal_schema=SCHEMA,**META);return ds
def cutoff(mode):return 480 if mode in ARCH_MODES else 240
def rate(mode,k):return f.old_rate("periodic",k) if k<=cutoff(mode) else 0.
def sun(mode,k):return f.old_sun("periodic",k) if k<=cutoff(mode) else False
def forcing_total(mode,k):return tuple(x*9 for x in t.old_total("periodic",min(k,cutoff(mode))))
def verify_j():
    z=pathlib.Path("evidence/P7/P72J/p72j-transient.zip")
    m=json.loads((z.parent/"archive_manifest.json").read_text())
    req(z.stat().st_size==85685 and sha(z)=="0c3a7d628d553955b16ca43919a050bbceab00606c1ff49e8deb48f92ed0f15d" and m["zip_sha256"]==sha(z),"J archive")
    with zipfile.ZipFile(z) as zf:
        req(zf.testzip() is None and set(zf.namelist())==set(m["members"]),"J members")
        for n,v in m["members"].items():
            q=zf.read(n);req(len(q)==v["bytes"] and hashlib.sha256(q).hexdigest()==v["sha256"],"J hash")
        a=json.loads(zf.read("result.json"))
        req(a==json.loads((z.parent/"readback.json").read_text()) and a["passed"] and not a["failed_gates"] and not a["instrument_errors"],"J report")
def ga_candidate(a,halo_h,K):
    global last_pre,last_result
    req(A==op.A and DT==op.DT and K==META["infiltration_K_m_s"],"G profile")
    v,w,h,c=(a[n] for n in ("V_after","W_after","H_after","core"))
    if capture:last_pre={n:a[n].copy() for n in ("V_after","W_after","H_after","f","core")}
    r=op.solve(v,w,h,c,K,DT,PSI,"G")
    if capture:last_result={n:np.asarray(x).copy() for n,x in r.items()}
    return {"infiltration_m3":float(r["delta"].sum()),"max_local_water_residual_m3":r["local_res"]},{"GA_W_after":r["W_after"],"GA_H_after":r["H_after"]}
def validate(ds,expected=None):
    a=ds.attrs;mode=a["thermal_mode"];req(mode in MODES,"mode");ref=initial(mode)
    req(set(ds.variables)==set(ref.variables) and set(a)==set(ref.attrs),"schema/duplicate")
    req(all(np.array_equal(ds[k].values,ref[k].values) for k in ref.variables if k not in DYNAMIC),"fixed geometry")
    req(all(ds[k].dims==ref[k].dims and ds[k].shape==ref[k].shape and ds[k].attrs==ref[k].attrs for k in ref.variables),"dimensions/units")
    req(all(a[n]==ref.attrs[n] for n in ref.attrs if n not in LEDGERS+("step","time_s")),"metadata")
    c=ds.core.values.astype(bool);act=ds.active.values.astype(bool)
    M,W,H,q,hl,E=(ds[n].values for n in DYNAMIC);V=M.sum(axis=1)
    req(M.shape==(len(c),2) and np.isfinite(M).all() and np.all(M>=0) and np.all(M[~c]==0),"class stocks")
    req(np.max(np.abs(M.sum(axis=0)-ref.V_class.values.sum(axis=0)))<=1e-9,"class balance")
    req(all(np.isfinite(v).all() for v in (V,W,H,q,hl,E)) and all(np.all(v>=0) and np.all(v[~c]==0) for v in (V,W,H)),"stock bounds")
    req(np.all(V[c]>0) and np.all(W<=geometry(V,A)[1]),"positive solid/capacity G")
    req(np.all(q[~act]==0) and np.all(hl[act]>0) and np.all(hl[~act]==FILM),"hydro cache")
    T=temp(E,capacity(V,W,H),c)
    k=int(a["step"]);req(a["step"]==k and 0<=k<=(481 if mode in ARCH_MODES else STEPS) and a["time_s"]==k*DT and (expected is None or k==expected),"clock")
    req(all(np.isfinite(a[n]) and a[n]>=0 for n in LEDGERS),"ledger")
    rr,sw_expected=forcing_total(mode,k)
    req(abs(a["rain"]-rr)<=1e-10 and a["solid_out"]==a["solid_out_J"]==a["inc"]==0,"boundary/forcing")
    req(abs(a["rain_J"]-rr*CW*(300.-TR))<=.001,"rain energy")
    req(abs(a["shortwave_J"]-sw_expected)<=1e-6,"pulse")
    req(abs(a["vapor_latent_J"]-a["vapor_kg"]*L)<=.001,"latent ledger")
    sr=float(V.sum()+a["solid_out"]-total(ref).sum());wr=float((W+H).sum()+a["out"]+a["vapor_kg"]/RHOW-a["inc"]-a["rain"]-(ref.W.values+ref.H.values).sum())
    er=total_balance(E,a,a["thermal_initial_J"])+a["vapor_latent_J"]+a["vapor_sensible_J"]
    req(abs(sr)<=1e-9 and abs(wr)<=1e-8 and abs(er)<=.01,"global material/energy budget")
    return sr,wr,er

class Candidate(f.Base):
    def flow(self,k,freeze=False):
        return super().flow(k,freeze or self.ds.attrs["thermal_mode"].endswith("_frozen"))
    def advance(self,k):
        ds=self.ds;c=self.c;mode=ds.attrs["thermal_mode"]
        M=ds.V_class.values;V=total(ds);W,H,E=(ds[n].values for n in ("W","H","E_sensible_J"))
        T=temp(E,capacity(V,W,H),c)
        h,q,hl,u,prev,rr,out,inc,flowlocal=self.flow(k,False)
        req(inc==0,"undeclared liquid inflow")
        Hflow=np.where(c,h*A,0.);rv=np.where(c,rr*DT*A,0.);re=rv*CW*(300.-TR)
        ew,dw,ewout,wout,linkw,_=transfer(H,T,q*DX*DT,self.t,self.hd,c,self.act,CW)
        req(np.max(np.abs(H+rv+dw-Hflow))<=1e-10 and abs(wout-out)<=1e-10,"water material transfer")
        Eflow=E+re+ew;op1=abs(float(Eflow.sum()+ewout-re.sum()-E.sum()))
        Tf=temp(Eflow,capacity(V,W,Hflow),c)
        z=zphys(ds);fine=fraction(ds);used=fine
        qb,p,nativez=proposal(self.RBD,ds,h,hl,u,prev,used)
        fs=qb*DX*DT;frac=np.column_stack((1.-fine,fine))
        chosen=p
        Mn,dc,amount,gross,classres=move(M,fs,chosen,self.t,self.hd,c,self.act)
        fs=qb*DX*DT;es,dv,esout,sout,links,_=transfer(V,Tf,fs,self.t,self.hd,c,self.act,CS)
        rem,a=remap(V,W,Hflow,fs,self.t,self.hd,c,self.act,A)
        Vn=Mn.sum(axis=1);req(np.max(np.abs(Vn-a["V_after"]))<=1e-10,"aggregate class/remap")
        dV=Vn-V;newz=np.where(c,ds.bedrock.values+Vn/((1-PHI)*A),ds.z0.values)
        exlocal=float(np.max(np.abs(((nativez-z)*(1-PHI)*A-dV)[c])))
        req(exlocal<=1e-10 and np.max(np.abs(newz-nativez))<=1e-12 and np.max(np.abs(V+dv-Vn))<=1e-12,"Exner/geometry")
        req(rem["solid_out_m3"]==sout==esout==0,"solid boundary");req(np.all(Vn[c]>0),"positive solid G")
        gr,ga_a=ga_candidate(a,h,1e-6);Wn=ga_a["GA_W_after"];Hp=ga_a["GA_H_after"]
        Eadv=Eflow+es;op2=abs(float(Eadv.sum()+esout-Eflow.sum()));Cp=capacity(Vn,Wn,Hp);Ta=temp(Eadv,Cp,c)
        sw=np.zeros_like(E);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy()
        if sun(mode,k):sw[c]=.8*600.*A*DT
        li[c]=.95*SIGMA*285.**4*A*DT;lo[c]=.95*SIGMA*Ta[c]**4*A*DT
        sensible=10.*(AIR-Ta[c])*A*DT;si[c]=np.maximum(sensible,0.);so[c]=np.maximum(-sensible,0.)
        Ep=Eadv+sw+li-lo+si-so;op3=abs(float(Ep.sum()-Eadv.sum()-(sw+li-lo+si-so).sum()))
        Hn,En,ev=evaporate(Vn,Wn,Hp,Ep,c,ds.attrs["CE"])
        req(max(op1,op2,op3,ev["energy_error"])<=.001,"operator energy")
        nxt=ds.copy(deep=True)
        for name,val in (("V_class",Mn),("W",Wn),("H",Hn),("q",q),("hl",hl),("E_sensible_J",En)):np.copyto(nxt[name].values,val)
        at=nxt.attrs;at["step"]=k;at["time_s"]=k*DT
        add={"rain":float(rv.sum()),"out":out,"inc":inc,"solid_out":sout,"erosion":float(-dV[dV<0].sum()),"deposition":float(dV[dV>0].sum()),"release":rem["released_water_m3"],"infiltration":gr["infiltration_m3"],"rain_J":float(re.sum()),"water_out_J":ewout,"solid_out_J":esout,"shortwave_J":float(sw.sum()),"longwave_in_J":float(li.sum()),"longwave_out_J":float(lo.sum()),"sensible_in_J":float(si.sum()),"sensible_out_J":float(so.sum()),"vapor_kg":float(ev["m"].sum()),"vapor_latent_J":float(ev["latent"].sum()),"vapor_sensible_J":float(ev["sensible"].sum())}
        for name,val in add.items():at[name]+=val
        sr,wr,er=validate(nxt);self.ds=nxt
        Cn=capacity(Vn,Wn,Hn);Tn=temp(En,Cn,c)
        metrics={**self.limiter,"step":k,"class_res":float(np.max(np.abs(Mn.sum(axis=0)-initial(mode).V_class.values.sum(axis=0)))),"owner_sha":digest(nxt),**{n:at[n] for n in LEDGERS},"solid_res":sr,"water_res":wr,"energy_res":er,"flow_local":flowlocal,"exner_local":exlocal,"pore_local":rem["max_local_water_residual_m3"],"ga_local":gr["max_local_water_residual_m3"],"evap_local_K":ev["temperature_error"],"max_energy_op":max(op1,op2,op3,ev["energy_error"]),"T_mean_K":float(TR+En.sum()/Cn.sum()),"T_min_K":float(Tn[c].min()),"T_max_K":float(Tn[c].max()),"min_H_m3":float(Hn[c].min()),"min_class_m3":float(Mn[c].min()),"min_F":rem["min_F_equiv_m"],"legacy_invalid_nodes":int(np.count_nonzero(c&(a["F_equiv_m"]<=FILM))),"max_dz":float(np.max(np.abs(newz-ds.z0.values)))}
        trace={"V":Vn.copy(),"V_class":Mn.copy(),"p":p.copy(),"chosen_p":chosen.copy(),"W":Wn.copy(),"H":Hn.copy(),"q":q,"hl":hl,"flow_h":h,"qb":qb,"z":newz,"E":En.copy(),"T":Tn,"H_before_evap":Hp.copy(),"E_before_evap":Ep.copy(),"vapor_mass":ev["m"],"vapor_demand":ev["demand"],"vapor_latent":ev["latent"],"vapor_sensible":ev["sensible"],"water_link_energy":linkw,"solid_link_energy":links}
        return metrics,trace

def configure():
    req(float(Native.calc_soil_pressure(soil_type="sandy loam"))==PSI,"psi identity")
    t.MODES=MODES;t.SEEDS={m:int(m.split("_")[0][4:]) for m in MODES};t.configure()
    b.initial=initial;b.Model=Candidate;b.validate=validate;b.MODES=MODES;b.STEPS=STEPS;b.MID=MID;b.RESTART={RESERVED:MID}
    b.rate=rate;b.sun=sun;b.forcing_total=forcing_total
def migrate(parent,mode):
    before=digest(parent);ds=parent.copy(deep=True)
    ds.attrs.update(thermal_mode=mode,thermal_schema=SCHEMA,**META)
    req(all(ds[n].identical(parent[n]) for n in parent.variables),"migration fields")
    req(all(ds.attrs[k]==v for k,v in parent.attrs.items() if k not in ("thermal_mode","thermal_schema")) and digest(parent)==before,"migration ledger")
    validate(ds,480);return ds
def producer(dest,checkpoint):
    global capture,last_pre,last_result
    out=pathlib.Path(dest);out.mkdir();cp=pathlib.Path(checkpoint);cp.mkdir();start=time.monotonic()
    rep={"experiment":"P7.2K","cases":{},"regression":{},"failed_preregistered_gates":[]};fail=rep["failed_preregistered_gates"]
    try:
        verify_j();f.configure();RBD=b.load_provider(out);pp=d.parents(out)
        for seed,parent in pp.items():
            for kind in ("live","frozen"):
                mode=seed+"_"+kind;folder=out/("legacy-"+mode);folder.mkdir()
                a=d.attempt(parent,mode,RBD,folder,True)
                rep["regression"][mode]={"legacy":a}
                req(a["error"]==({"type":"ValueError","message":"pore/solid boundary"} if kind=="frozen" else None),"legacy reproduction")
                req(a["guard"]["remap"]["GA_domain_valid"]==(kind=="live"),"legacy domain")
        configure()
        for seed,parent in pp.items():
            for kind in ("live","frozen"):
                mode=seed+"_"+kind;folder=out/("candidate-"+mode);folder.mkdir()
                try:
                    ds=migrate(parent,mode);b.snap(ds,folder/"step0480.nc");m=Candidate(ds,RBD)
                    capture=True;last_pre=None;last_result=None
                    row,tr=m.advance(481);capture=False
                    with np.load(out/("legacy-"+mode)/"diagnostic.npz",allow_pickle=False) as old:
                        exact=all(np.array_equal(last_pre[n],old[n]) for n in last_pre) and all(np.array_equal(tr[n],old[n]) for n in ("q","hl"))
                        req(exact,"pre-infiltration identity")
                        expected=op.solve(old["V_after"],old["W_after"],old["H_after"],old["core"],1e-6,DT,PSI,"G")
                        req(all(np.array_equal(last_result[n],expected[n]) for n in expected),"G exact")
                        bad=old["core"]&(old["F_equiv_m"]<=FILM)
                        infil=float(last_result["delta"][bad].sum())
                        if kind=="frozen":req(np.any(bad) and infil>0,"invalid node now infiltrates")
                        np.savez_compressed(folder/"diagnostic.npz",**last_pre,delta=last_result["delta"],W_G=last_result["W_after"],H_G=last_result["H_after"],q=tr["q"],hl=tr["hl"],old_F=old["F_equiv_m"])
                    b.observe(m.ds);fin=b.snap(m.ds,folder/"step0481.nc")
                    rep["regression"][mode].update(candidate=row,final=fin,pre_infiltration_exact=exact,invalid_node_infiltration_m3=infil)
                except Exception as e:traceback.print_exc();fail.append(mode+":"+repr(e))
                finally:capture=False
        for mode in NEW:
            folder=out/mode;folder.mkdir();rows=[];snaps={};m=None;k=0;t0=time.monotonic()
            try:
                ds=initial(mode);req(digest(ds)==digest(initial(mode)),"generation");m=Candidate(ds,RBD);b.observe(m.ds)
                snaps["0"]=b.snap(m.ds,folder/"step0000.nc")
                for k in range(1,STEPS+1):
                    if mode==RESERVED and k==MID+1:
                        before=digest(m.ds)
                        live=Candidate(m.ds,RBD).flow(k,False);frozen=Candidate(m.ds,RBD).flow(k,True)
                        req(digest(m.ds)==before,"fork mutation")
                        qdiff=float(np.max(np.abs(live[1]-frozen[1])));hdiff=float(np.max(np.abs(live[0]-frozen[0])))
                    row,tr=m.advance(k);rows.append(row)
                    if mode==RESERVED and k==MID+1:
                        exact=np.array_equal(tr["q"],live[1]) and np.array_equal(tr["flow_h"],live[0])
                        rep["fork"]={"q_diff":qdiff,"h_diff":hdiff,"live_exact":bool(exact)}
                        req(qdiff>1e-7 and hdiff>1e-8 and exact,"reciprocal fork")
                    if k in (MID,STEPS):
                        b.observe(m.ds);snaps[str(k)]=b.snap(m.ds,folder/f"step{k:04d}.nc")
                    if mode==RESERVED and k==MID:
                        q=cp/mode;q.mkdir();meta=b.snap(m.ds,q/"owner.nc");meta.update(mode=mode,step=MID)
                        (q/"manifest.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
                        for name,value in (("thermal_schema","P7.2-v1"),("infiltration_model","legacy"),("infiltration_K_m_s",0.)):
                            alt=m.ds.copy(deep=True);alt.attrs[name]=value
                            try:validate(alt,MID)
                            except ValueError:rep.setdefault("schema_controls",{})[name]=True
                            else:raise ValueError("accepted bad model metadata")
                measures=t.measures(m.ds)
                req(measures["max_dz_m"]>1e-4 and measures["fine_change"]>1e-5 and all(m.ds.attrs[n]>0 for n in ("infiltration","erosion","vapor_kg","out")),"evolution")
            except Exception as e:
                traceback.print_exc();fail.append(mode+":"+repr(e))
                if m is not None:snaps["last_valid"]=b.snap(m.ds,folder/"last_valid.nc")
            finally:
                b.series(rows,folder/"series.npz")
                rep["cases"][mode]={"steps":len(rows),"snapshots":snaps,"last":rows[-1] if rows else None,"limited_steps":sum(x["limited_nodes"]>0 for x in rows),"legacy_invalid_steps":sum(x["legacy_invalid_nodes"]>0 for x in rows),"max_residuals":{n:max(abs(x[n]) for x in rows) for n in ("class_res","solid_res","water_res","energy_res","max_energy_op")} if rows else {},"wall_seconds":time.monotonic()-t0}
                if len(rows)==STEPS:rep["cases"][mode]["measures"]=t.measures(m.ds)
        req(len(rep["cases"])==2 and len(rep["regression"])==4,"coverage")
    except Exception as e:traceback.print_exc();fail.append("setup:"+repr(e))
    rep["wall_seconds"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["outputs"]={str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file()}
    (out/"result.json").write_text(json.dumps(rep,indent=2,sort_keys=True)+"\n")
    print("WORLD_P72K_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    if fail:raise SystemExit(1)
if __name__=="__main__":
    if sys.argv[1]=="produce":producer(*sys.argv[2:])
    else:
        configure()
        {"consume":b.consumer,"compare":b.compare}[sys.argv[1]](*sys.argv[2:])
