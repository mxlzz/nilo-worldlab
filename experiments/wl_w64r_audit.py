"""W6.4 separate list-based reconstruction plus adapted W4.3 native auditor."""
import math
from wl_w43_smoke import req,rows,read,digest,save
C=2.4;TARGET=.48;CRIT=2*math.tan(math.pi/6);RG=2650*9.81;CS=2120000.;CW=4180000.;TR=273.15
def potential(s):
    return math.fsum(.5*RG/C*(sum(a)+sum(b))**2 for a,b in zip(s["Mu"],s["Ms"]))
def gravity_transition(old,native,final,report,p,enabled):
    n=len(p["z0"]);width=p["shape"][1];core=set(p["core"])
    mu=[x.copy() for x in native["Mu"]];ms=[x.copy() for x in native["Ms"]];E=native["E"].copy()
    groups=[[] for _ in range(4)]
    for t,h in zip(p["tail"],p["head"]):
        if t not in core or h not in core:continue
        a,b=sorted((t,h));color=a%width%2 if b-a==1 else 2+a//width%2
        groups[color].append((a,b))
    for g in groups:g.sort()
    dry=[native["U"][i]==native["S"][i]==native["H"][i]==0 for i in range(n)]
    def proposals(group):
        for a,b in group:
            Va=sum(mu[a])+sum(ms[a]);Vb=sum(mu[b])+sum(ms[b]);hi,lo=(a,b) if Va>Vb else (b,a)
            gap=abs(Va-Vb)/C
            if dry[hi] and dry[lo] and gap>CRIT+1e-6:
                stock=max(0.,sum(mu[hi])+sum(ms[hi])-TARGET-1e-9)
                yield hi,lo,gap,min(C*(gap-CRIT)/2,.5*TARGET,stock)
    def counts():
        v=[x[3] for g in groups for x in proposals(g)]
        return [sum(x>0 for x in v),sum(x<=0 for x in v)]
    req(counts()==report["before"],"gravity eligibility before")
    trace=report["transfers"];j=0;sweeps=0;heats=[];vols=[]
    if enabled:
        while counts()[0] and sweeps<128:
            sweeps+=1
            for color,g in enumerate(groups):
                for hi,lo,gap,v in list(proposals(g)):
                    if v<=0:continue
                    req(j<len(trace),"missing transfer");x=trace[j];j+=1
                    req((x["sweep"],x["color"],x["hi"],x["lo"])==(sweeps,color,hi,lo),"transfer order")
                    d=[w*v/sum(mu[hi]) for w in mu[hi]]
                    V=sum(mu[hi])+sum(ms[hi]);T=TR+E[hi]/(CS*V)
                    heat=RG*sum(d)*(gap-sum(d)/C);enthalpy=CS*sum(d)*(T-TR)
                    req(max(abs(a-b) for a,b in zip(d,x["classes"]))<=1e-12 and abs(x["volume"]-sum(d))<=1e-12 and abs(x["gap"]-gap)<=1e-12 and abs(x["T_hi"]-T)<=1e-10 and abs(x["heat"]-heat)<=.001 and abs(x["potential_drop"]-heat)<=.001 and abs(x["enthalpy"]-enthalpy)<=.001,"gravity oracle")
                    E[hi]-=enthalpy;E[lo]+=enthalpy+heat
                    for k in range(2):mu[hi][k]-=d[k];mu[lo][k]+=d[k]
                    for i in (hi,lo):
                        vu=sum(mu[i]);vs=sum(ms[i]);delta=TARGET-vu
                        if abs(delta)<=1e-14:delta=0.
                        req(vu>0 and vs>0 and delta<vs,"gravity lower stock")
                        moved=[m*delta/vs if delta>0 else u*delta/vu for m,u in zip(ms[i],mu[i])]
                        for k in range(2):mu[i][k]+=moved[k];ms[i][k]-=moved[k]
                    vols.append(sum(d));heats.append(heat)
    req(j==len(trace) and sweeps==report["sweeps"] and counts()==report["after"] and (not enabled or counts()[0]==0),"gravity trace completeness")
    req(max(abs(x-y) for k,a in (("Mu",mu),("Ms",ms)) for rr,qq in zip(a,final[k]) for x,y in zip(rr,qq))<=1e-10 and max(abs(x-y) for x,y in zip(E,final["E"]))<=.001,"gravity state reconstructed")
    req(all(native[k]==final[k] for k in native if k not in ("Mu","Ms","E","ledger")),"gravity unrelated state")
    heat=math.fsum(heats);volume=math.fsum(vols)
    req(all(native["ledger"][k]==final["ledger"][k] for k in native["ledger"] if k!="gravity_heat_J") and abs(final["ledger"]["gravity_heat_J"]-native["ledger"]["gravity_heat_J"]-heat)<=.001,"gravity ledger")
    Pn=potential(native);Pf=potential(final);Po=potential(old)
    req(abs(report["P_before"]-Pn)<=.001 and abs(report["P_after"]-Pf)<=.001 and abs(report["dP_native"]-(Pn-Po))<=.001 and abs(report["dP_gravity"]-(Pf-Pn))<=.001 and abs(Pn-Pf-heat)<=.001 and abs(report["heat"]-heat)<=.001 and abs(report["volume"]-volume)<=1e-10,"gravity energy")
    req(abs(math.fsum(final["E"])-math.fsum(native["E"])-heat)<=.001,"gravity sensible")
    if not enabled:req(native==final and not trace and heat==0.,"gravity control exact")
    return {"volume":volume,"heat":heat,"native_work":Pn-Po}

def audit(ref,folders,parent=None,control=False,end=240,diagnostic_path=None):
    active=True
    gravity_volume=0.;dry_fluvial=0.;native_work=0.;total_heat=0.;P0=None
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);D=p["air"]["dry_kg"];ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(ini["E"]+[ini["air"]["enthalpy_J"]])
    old=ini if parent is None else parent["state"];P0=potential(old);before=digest(old);step=old["epoch"];first=step;streak=best=0;maxima={"class":0.,"water":0.,"energy":0.,"air_kg":0.,"air_J":0.,"local_kg":0.,"local_J":0.}
    cy=[dict(solid=0.,gw=0.,evap=0.,cond=0.,sw=0.) for _ in range((end-first+239)//240)]
    moved_up=moved_down=0.;cycle_up=cycle_down=0.;mixerr=0.
    bounds={"surface_local_m3":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-12,"water_local_m3":1e-10,"energy_local_J":.001}
    for folder in folders:
        for f in rows(folder):
            row=read(f);s=row["native_state"];final=row["state"];a=s["air"];l=s["ledger"];met=row["metrics"];ex=row["air_exchange"];rep=ex["report"];step+=1
            req(row["step"]==s["epoch"]==step and row["before"]==before and row["native_owner"]==digest(s) and row["owner"]==digest(final),"chain");before=row["owner"]
            req((active or s["Ms"]==ini["Ms"]) and s["mode"]=="active" and all(l[k]==0 for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"stock/frozen boundary")
            cl=max(abs(math.fsum(s[k][i][j] for k in ("Mu","Ms") for i in range(N))-ci[j]) for j in range(2))
            wr=abs(math.fsum([*s["U"],*s["S"],*s["H"],a["vapor_kg"]/1000,l["out"],-l["rain"],-wi]))
            er=abs(math.fsum([*s["E"],a["enthalpy_J"],l["out_J"],l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-l["gravity_heat_J"],-ei]))
            req(cl<=1e-9 and wr<=1e-8 and er<=.01 and all(0<=met[k]<=v for k,v in bounds.items()),"global/local budget")
            full,rem=divmod(step,240);rain=(full*75600+720*max(0,min(rem-60,60))+540*max(0,min(rem-180,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)
            sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)
            req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")
            mass=ex["mass_kg"];me=ex["mass_enthalpy_J"];sen=ex["sensible_J"];evap=math.fsum(x for x in mass if x>0);cond=math.fsum(-x for x in mass if x<0)
            req(rep["air_initial"]==old["air"] and rep["air_final"]==a and a["dry_kg"]==D and cond<=old["air"]["vapor_kg"] and a["vapor_kg"]>=0,"air identity/donor")
            av=abs(a["vapor_kg"]-old["air"]["vapor_kg"]-math.fsum(mass));ae=abs(a["enthalpy_J"]-old["air"]["enthalpy_J"]-math.fsum(me+sen))
            lw=max(abs((s["H"][i]-ex["H_before"][i])*1000+m) for i,m in zip(core,mass));le=max(abs(s["E"][i]-ex["E_before"][i]+u+v) for i,u,v in zip(core,me,sen))
            req(av<=1e-10 and ae<=.001 and lw<=1e-10 and le<=.001,"signed local exchange")
            for k,delta in zip(("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"),(evap,cond,math.fsum(me),math.fsum(sen))):
                req(abs(s["internal"][k]-old["internal"][k]-delta)<=(1e-10 if k.endswith("_kg") else .001),"internal ledger")
            req(all(math.isfinite(x) and x>=0 for key in ("U","S","H","E") for x in s[key]) and all(math.isfinite(x) and x>=0 for key in ("Mu","Ms") for rr in s[key] for x in rr),"stock")
            maxima={k:max(maxima[k],v) for k,v in zip(maxima,(cl,wr,er,av,ae,lw,le))}
            c=cy[(step-first-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["evap"]+=evap;c["cond"]+=cond;c["sw"]+=math.fsum(row["external"]["shortwave_J"])
            # Independent signed proposal and dry evaluation, same nominal formula.
            Ta=273.15+(old["air"]["enthalpy_J"]-old["air"]["vapor_kg"]*2.5e6)/(D*1005+old["air"]["vapor_kg"]*1850)
            q=old["air"]["vapor_kg"]/(D+old["air"]["vapor_kg"])
            dry=[]
            for j,i in enumerate(core):
                T=ex["surface_T"][j];d=T-273.15;e=.6108*math.exp(17.27*d/(d+237.3));qs=.622*e/(101.325-.378*e);prop=1.2*.0013*2*4*.1*(qs-q)
                req(abs(prop-ex["proposal_kg"][j])<=1e-12 and abs(mass[j])<=abs(prop)+1e-12 and (mass[j]==0 or mass[j]*prop>=0),"proposal/limit")
                if mass[j]>=0:req(mass[j]<=max(ex["H_before"][i]*1000-4e-5,0.)+1e-12,"liquid donor")
                req(abs(me[j]-mass[j]*(2.5e6+1850*((T if mass[j]>=0 else Ta)-273.15)))<=1e-8 and abs(sen[j]-10*4*.1*(T-Ta))<=1e-8,"enthalpy law")
                dry.append(min(1.2*.0013*2*4*.1*qs,max(ex["H_before"][i]*1000-4e-5,0.)))
            Ta_new=273.15+(a["enthalpy_J"]-a["vapor_kg"]*2.5e6)/(D*1005+a["vapor_kg"]*1850);u=Ta_new-273.15;es=.6108*math.exp(17.27*u/(u+237.3));sat=.622*es/(101.325-.378*es)
            req(273.15<Ta_new<373.15 and a["vapor_kg"]/(D+a["vapor_kg"])<=sat+1e-12,"air saturation domain")
            dsum=math.fsum(dry);req(abs(dsum-ex["dry_accepted_kg"])<=1e-12 and evap<=dsum+1e-12,"dry contrast")
            sup=1.-evap/dsum if dsum>1e-12 else None
            if sup is not None:req(abs(sup-ex["suppression"])<=1e-10,"suppression")
            streak=streak+1 if sup is not None and sup>=.01 and evap>0 else 0;best=max(best,streak)
            if active:
                lx=row["layer_exchange"];mu=[v.copy() for v in old["Mu"]]
                for t,h,fs,accepted in zip(p["tail"],p["head"],row["raw_fs_m3"],row["accepted_class_m3"]):
                    src,dst=(t,h) if fs>=0 else (h,t)
                    for g in range(2):mu[src][g]-=accepted[g];mu[dst][g]+=accepted[g]
                req(lx["Ms_before"]==old["Ms"] and lx["S_before"]==old["S"] and lx["Ms_after"]==s["Ms"] and lx["Mu_after"]==s["Mu"],"layer parent/child")
                for i in core:
                    M=lx["Mu_before"][i];L=lx["Ms_before"][i];U=lx["U_before"][i];S=lx["S_before"][i];H=lx["H_before"][i]
                    req(max(abs(M[g]-mu[i][g]) for g in range(2))<=1e-12 and abs(U-old["U"][i]+row["release_m3"][i])<=1e-12,"layer input incidence")
                    vu,vs=sum(M),sum(L);x=.48-vu
                    if abs(x)<=1e-14:x=0.
                    req(vu>0 and vs>0 and x<vs,"donor")
                    mv=[l*x/vs if x>0 else m*x/vu for l,m in zip(L,M)]
                    w=S*x/vs if x>0 else U*x/vu
                    req(max(abs(v-z) for v,z in zip(mv,lx["solid_signed"][i]))<=1e-12 and abs(w-lx["water_signed"][i])<=1e-12,"independent transfer")
                    m2=lx["Mu_after"][i];l2=lx["Ms_after"][i];u2=lx["U_after"][i];s2=lx["S_after"][i];h2=lx["H_after"][i]
                    ru=lx["roundoff_upper"][i];rs=lx["roundoff_lower"][i]
                    err=max([abs(m2[g]-M[g]-mv[g]) for g in range(2)]+[abs(l2[g]-L[g]+mv[g]) for g in range(2)]+[abs(u2-U-w+ru),abs(s2-S+w+rs),abs(h2-H-ru-rs),abs(sum(m2)+sum(l2)-vu-vs),abs(sum(m2)-.48)])
                    req(err<=1e-12 and 0<=ru+rs<=1e-12 and min(u2,s2,h2)>=0,"mix local")
                    bb=sum(l2)/(2.4);cap=.4*4*bb
                    req(abs(bb-lx["lower_b"][i])<=1e-12 and abs(cap-lx["lower_cap"][i])<=1e-12 and u2<=.4/.6*sum(m2)+1e-14 and s2<=cap+1e-14 and s["S"][i]/1.6<=bb+1e-14,"dynamic capacity")
                    mixerr=max(mixerr,err);moved_up+=max(x,0.);moved_down+=max(-x,0.)
                    if step<=240:cycle_up+=max(x,0.);cycle_down+=max(-x,0.)
            r=gravity_transition(old,s,final,row["gravity"],p,not control)
            gravity_volume+=r["volume"];total_heat+=r["heat"];native_work+=r["native_work"]
            if step<=60:
                dry_fluvial+=met["solid_gross_m3"]
                req(l["rain"]==0.,"dry forcing")
            old=final
    req(dry_fluvial<=1e-12,"dry fluvial contamination")
    req(abs(potential(old)-P0-native_work+total_heat)<=.01,"solid potential telescope")
    req(abs(old["ledger"]["gravity_heat_J"]-ini["ledger"]["gravity_heat_J"]-total_heat)<=.001,"heat cumulative")
    if diagnostic_path is not None:
        save(diagnostic_path,{"steps":step,"cycles":cy,"gravity_volume":gravity_volume,"gravity_heat":total_heat,"native_work":native_work,"dry_fluvial":dry_fluvial,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"cycle1_exposed_m3":cycle_up,"cycle1_buried_m3":cycle_down,"gates":{"activity":step==end and all(c["solid"]>1e-9 and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"finite_feedback":best>=10 and old["air"]["vapor_kg"]>0,"layer_activity":cycle_up>1e-4 and cycle_down>1e-4}})
    req(step==end and all(c["solid"]>1e-9 and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    req(cycle_up>1e-4 and cycle_down>1e-4,"layer activity")
    return {"steps":step,"gravity_volume":gravity_volume,"gravity_heat":total_heat,"native_work":native_work,"dry_fluvial":dry_fluvial,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"exposed_m3":moved_up,"buried_m3":moved_down,"mix_residual":mixerr,"cycle1_exposed_m3":cycle_up,"cycle1_buried_m3":cycle_down}
