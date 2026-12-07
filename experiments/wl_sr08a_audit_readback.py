"""SR08A read-only arithmetic auditor, independent of producer operators."""
import json,math,pathlib,sys,traceback,time
from fractions import Fraction
import numpy as np
import xarray as xr
A=4.;DX=2.;DT=.1;PHI=.4;CS=800.*2650.;CW=4180.*1000.;TR=273.15;FILM=1e-8
def req(x,m):
    if not bool(x):raise ValueError(m)
def read(p):return json.loads(p.read_text())
def load(p):
    with xr.open_dataset(p,engine="scipy") as x:return x.load()
def arr(p):
    with np.load(p,allow_pickle=False) as x:return {k:x[k].copy() for k in x.files}
def maxabs(x):return float(np.max(np.abs(x)))
def incidence(f,t,h,c):
    v=np.zeros(len(c));np.add.at(v,t,-f);np.add.at(v,h,f);return v
def gross(f,t,h,n):
    src=np.where(f>=0,t,h);g=np.zeros(n);np.add.at(g,src,np.abs(f))
    exact=[Fraction(0)]*n
    for i,v in zip(src,f):exact[int(i)]+=Fraction(float(abs(v)))
    return src,g,exact
def energy(f,T,t,h,c,cp):
    src=np.where(f>=0,t,h);ef=f*cp*(T[src]-TR);return ef,incidence(ef,t,h,c)
def audit(folder,k):
    p=load(folder/f"step{k-1}.nc");n=load(folder/f"step{k}.nc");x=arr(folder/f"step{k}.npz");a=arr(folder/f"capture{k}.npz");r=read(folder/f"row{k}.json");co=read(folder/f"correction{k}.json")
    c=p.core.values.astype(bool);active=p.active.values.astype(bool);t=p["tail"].values;h=p["head"].values
    M=p.V_class.values;V=M.sum(axis=1);W=p.W.values;H=p.H.values;E=p.E_sensible_J.values
    N=n.V_class.values;Vn=N.sum(axis=1);Wn=n.W.values;Hn=n.H.values;En=n.E_sensible_J.values
    q=n.q.values;hl=n.hl.values;f=q*DX*DT;raw=a["flow_proposed"];scale=a["flow_scale"]
    src,g,ex=gross(f,t,h,len(c));rs=np.where(raw>=0,t,h);affected=scale[rs]<1
    req(np.all(g<=H) and all(x<=Fraction(float(y)) for x,y in zip(ex,H)),"exact donor")
    req(np.all(q[~active]==0) and np.all(f[~c[src]]==0) and np.array_equal(q[~affected],raw[~affected]),"accepted identity")
    req(np.all(np.abs(q)<=np.abs(raw)+1e-30) and np.all((q==0)|(np.signbit(q)==np.signbit(raw))),"accepted direction")
    req(co["removed_m3"]<=1e-12 and all(scale[z["node"]]<1 and z["decrements"]<=64 for z in co["changes"]),"roundoff")
    rain=a["advance_rv"];dv=incidence(f,t,h,c);hf=np.where(c,H+rain+dv,0.)
    req(maxabs(hf-x["flow_h"]*A*c)<=1e-10,"local surface")
    delta=lambda key:float(n.attrs[key]-p.attrs[key])
    req(abs(-dv[~c].sum()+delta("out"))<=1e-10 and delta("inc")==0,"boundary")
    T=TR+np.divide(E,CS*V+CW*(W+H),out=np.zeros_like(E),where=c)
    ef,ew=energy(f,T,t,h,c,CW)
    req(maxabs(ef-x["water_link_energy"])<=.001,"water link energy")
    req(abs(ew[~c].sum()-delta("water_out_J"))<=.001,"water energy export")
    re=rain*CW*(300.-TR);Ef=E+re+np.where(c,ew,0.)
    Tf=TR+np.divide(Ef,CS*V+CW*(W+hf),out=np.zeros_like(E),where=c)
    fs=x["qb"]*DX*DT;sf,es=energy(fs,Tf,t,h,c,CS)
    req(maxabs(sf-x["solid_link_energy"])<=.001,"solid link energy")
    req(maxabs(Vn-V-incidence(fs,t,h,c))<=1e-10,"solid incidence")
    for j in range(2):req(maxabs(N[:,j]-M[:,j]-incidence(fs*x["chosen_p"][:,j],t,h,c))<=1e-9,"class incidence")
    z=np.where(c,p.bedrock.values+Vn/((1-PHI)*A),p.z0.values)
    req(maxabs(z-x["z"])<=1e-12,"geometry")
    req(np.all(N>=0) and np.all(Vn[c]>0) and np.all(Wn>=0) and np.all(Hn>=0),"stock bounds")
    req(np.all(Wn<=a["remap_capacity_after"]),"pore capacity")
    req(maxabs(a["remap_W_after"]+a["remap_H_after"]-W-hf)<=1e-10,"remap local")
    req(maxabs(Wn+x["H_before_evap"]-a["remap_W_after"]-a["remap_H_after"])<=1e-10,"infiltration local")
    req(maxabs(Hn-x["H_before_evap"]+x["vapor_mass"]/1000.)<=1e-10,"evap water")
    req(maxabs(En-x["E_before_evap"]+x["vapor_latent"]+x["vapor_sensible"])<=.001,"evap energy")
    req(maxabs(a["advance_u"][active]-q[active]/hl[active])<=1e-12 and maxabs(a["advance_prev"][active]-p.q.values[active]/p.hl.values[active])<=1e-12,"RBD velocity input")
    req(np.array_equal(a["advance_q"],q) and np.array_equal(x["q"],q) and np.array_equal(x["hl"],hl),"accepted cache")
    req(abs(float((Wn+Hn-W-H).sum())+delta("out")+delta("vapor_kg")/1000.-delta("rain"))<=1e-8,"step water")
    req(maxabs(N.sum(axis=0)-M.sum(axis=0))<=1e-9,"step class")
    e_in=sum(delta(v) for v in ("rain_J","shortwave_J","longwave_in_J","sensible_in_J"))
    e_out=sum(delta(v) for v in ("water_out_J","solid_out_J","longwave_out_J","sensible_out_J","vapor_latent_J","vapor_sensible_J"))
    req(abs(float((En-E).sum())-e_in+e_out)<=.01,"step energy")
    req(maxabs(x["E_before_evap"]-Ef-np.where(c,es,0.)-a["advance_sw"]-a["advance_li"]+a["advance_lo"]-a["advance_si"]+a["advance_so"])<=.001,"energy local")
    V0=np.where(c,.2*(1-PHI)*A,0.)
    fine=np.where(p.x.values<=DX*46/2,.25,.75)
    M0=V0[:,None]*np.column_stack((1.-fine,fine))
    at=n.attrs
    req(maxabs(N.sum(axis=0)-M0.sum(axis=0))<=1e-9,"cumulative class")
    req(abs(float(Vn.sum())+at["solid_out"]-float(V0.sum()))<=1e-9,"cumulative solid")
    req(abs(float((Wn+Hn).sum())+at["out"]+at["vapor_kg"]/1000.-at["inc"]-at["rain"]-.08*A*int(c.sum()))<=1e-8,"cumulative water")
    Ein=sum(at[v] for v in ("rain_J","shortwave_J","longwave_in_J","sensible_in_J"))
    Eout=sum(at[v] for v in ("water_out_J","solid_out_J","longwave_out_J","sensible_out_J","vapor_latent_J","vapor_sensible_J"))
    req(abs(float(En.sum())+Eout-Ein-at["thermal_initial_J"])<=.01,"cumulative sensible energy")
    req(n.attrs["time_s"]==k*DT and n.attrs["step"]==k,"clock")
    req(all(abs(r[key])<=lim for key,lim in (("class_res",1e-9),("solid_res",1e-9),("water_res",1e-8),("energy_res",.01),("max_energy_op",.001),("flow_local",1e-10),("exner_local",1e-10),("pore_local",1e-10),("ga_local",1e-10))),"retained guards")
    wet=active&(hl>FILM);fr=np.abs(q[wet]/hl[wet])/np.sqrt(9.81*hl[wet])
    return {"step":k,"flow_gross_m3":float(np.abs(f).sum()),"froude_links":int(wet.sum()),"froude_max":float(fr.max()) if len(fr) else None,"local_water_m3":maxabs(hf-x["flow_h"]*A*c),"step_energy_J":float((En-E).sum())-e_in+e_out}
def main(out):
    start=time.monotonic();r={"windows":{},"differences":{},"errors":[]}
    for label in ("baseline","candidate","consumer"):
        for folder in sorted((out/label).glob("*")):
            if not folder.is_dir():continue
            key=label+folder.name;r["windows"][key]=[]
            for row in sorted(folder.glob("row*.json")):
                k=int(row.stem[3:])
                try:r["windows"][key].append(audit(folder,k))
                except Exception as e:r["errors"].append({"window":key,"step":k,"error":repr(e),"traceback":traceback.format_exc()})
    for p in (120,234,240,360):
        a=out/"baseline"/str(p);b=out/"candidate"/str(p);rows=[]
        for f in sorted(b.glob("row*.json")):
            k=int(f.stem[3:])
            if not (a/f"step{k}.npz").exists():continue
            x=arr(a/f"step{k}.npz");y=arr(b/f"step{k}.npz")
            rows.append({"step":k,"deltas":{n:{"max":maxabs(y[n]-x[n]),"L1":float(np.abs(y[n]-x[n]).sum())} for n in ("q","H","W","V_class","z","E")},"baseline":read(a/f"row{k}.json"),"candidate":read(b/f"row{k}.json")})
        r["differences"][str(p)]=rows
    r["audited_steps"]=sum(map(len,r["windows"].values()))
    r["pass"]=not r["errors"] and r["audited_steps"]==44 and read(out/"producer.json")["status"]=="producer_passed" and (out/"consumer.json").exists() and read(out/"consumer.json")["status"]=="passed" and read(out/"attempts.json")["attempts"]==48
    r["limits"]="Arithmetic local incidence and step/cumulative budgets; initial stocks derived from fixed seed profile and initial energy ledger. No independent constitutive calibration or convergence claim."
    r["wall_s"]=time.monotonic()-start;(out/"audit.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n");print(json.dumps({k:r[k] for k in ("pass","audited_steps","errors","wall_s")},indent=2))
    return int(not r["pass"])
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
