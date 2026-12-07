"""Independent SR09A-E arithmetic/causal readback. No model imports or solvers."""
import hashlib,json,math,pathlib,sys,time,traceback
import numpy as np
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not bool(x):raise ValueError(m)
def vec(x):return np.asarray(x,dtype=float)
def equal(a,b):return np.array_equal(a,b)
def maxabs(x):return float(np.max(np.abs(x)))
def audit(out):
    ref=read(out/"preflight.json");P=ref["params"];ini=ref["state"]
    req(digest(ini)==ref["owner"] and digest(P)==ref["params_sha256"],"reference digest")
    N=len(P["z0"]);NL=len(P["tail"]);c=np.zeros(N,bool);c[P["core"]]=True
    t=np.asarray(P["tail"]);h=np.asarray(P["head"]);act=np.asarray(P["active_surface"]);ga=np.asarray(P["active_gw"]);bs=np.asarray(P["boundary_sign"])
    A=P["A_m2"];dx=P["dx_m"];dt=P["dt_s"];phi=P["phi"];CS=P["CS"];CW=P["CW"];TR=P["TR"];B=vec(P["lower_b_m"]);SC=vec(P["lower_capacity_representable_m3"]);Z0=vec(P["z0"])
    req(N==289 and NL==544 and c.sum()==225 and act.sum()==421 and ga.sum()==420 and np.count_nonzero(bs)==1,"topology")
    req(equal(ga,act&(bs==0)) and equal(bs,np.where(act,c[t].astype(int)-c[h].astype(int),0)),"boundary topology")
    def stock(s):
        return [vec(s[k]) for k in ("Mu","Ms","U","S","H","E","q","hl")]
    def uc(M):return phi/(1-phi)*M.sum(axis=1)
    def z(M,S):return np.where(c,(M+S).sum(axis=1)/((1-phi)*A),Z0)
    def temp(V,U,S,H,E):
        den=CS*V+CW*(U+S+H);return TR+np.divide(E,den,out=np.zeros(N),where=c)
    def tr(f,T,cp,active):
        req(np.isfinite(f).all() and np.all(f[~active]==0),"inactive flux")
        d=np.zeros(N);e=np.zeros(N);gross=np.zeros(N);out=0.;oe=0.
        for j,v in enumerate(f):
            if v==0:continue
            a,b=(t[j],h[j]) if v>0 else (h[j],t[j]);v=abs(v)
            req(c[a],"inflow");en=v*cp*(T[a]-TR);gross[a]+=v;d[a]-=v;e[a]-=en
            if c[b]:d[b]+=v;e[b]+=en
            else:out+=v;oe+=en
        return d,e,gross,out,oe
    M0,S0,U0,W0,H0,E0,*_=stock(ini)
    def checkstate(st,k,mode):
        req(set(st)==set(ini) and st["schema"]==ini["schema"] and st["epoch"]==k and st["mode"]==mode,"state schema/epoch/mode")
        M,L,U,S,H,E,q,hl=stock(st)
        req(M.shape==L.shape==(N,2) and all(a.shape==(N,) for a in (U,S,H,E)) and q.shape==hl.shape==(NL,),"shape")
        req(all(np.isfinite(a).all() for a in (M,L,U,S,H,E,q,hl)) and all(np.all(a>=0) and np.all(a[~c]==0) for a in (M,L,U,S,H,E)),"stock/halo")
        req(equal(L,S0) and np.all(M.sum(axis=1)[c]>0) and np.all(U<=uc(M)+1e-14) and np.all(S<=SC+1e-14) and np.all(S/(phi*A)<=B),"layer/capacity")
        req(np.all(q[~act]==0) and np.all(hl[act]>0) and np.all(hl[~act]==P["film_m"]),"cache")
        T=temp((M+L).sum(axis=1),U,S,H,E);req(np.all(T[c]>=290-1e-10) and np.all(T[c]<=300+1e-10),"temperature")
        ledger=st["ledger"];req(set(ledger)==set(ini["ledger"]) and all(math.isfinite(v) and v>=0 for v in ledger.values()),"ledger")
        rain=min(k,30)*72/3.6e6*dt*A*int(c.sum()) if mode=="active" else 0.
        req(abs(ledger["rain"]-rain)<=1e-10 and abs(ledger["rain_J"]-rain*CW*(300-TR))<=.001,"forcing ledger")
        req(maxabs((M+L).sum(axis=0)-(M0+S0).sum(axis=0))<=1e-9,"class global")
        req(abs(math.fsum(list(U)+list(S)+list(H))+ledger["out"]-ledger["rain"]-math.fsum(list(U0)+list(W0)+list(H0)))<=1e-8,"water global")
        req(abs(math.fsum(E)+ledger["out_J"]-ledger["rain_J"]-math.fsum(E0))<=.01,"energy global")
    def auditrow(prev,row,x,disabled,mode,maxima):
        k=row["step"];n=row["state"];req(k==prev["epoch"]+1 and row["before"]==digest(prev) and row["owner"]==digest(n) and row["gw_disabled"]==disabled,"hash/epoch/law chain")
        checkstate(n,k,mode)
        def ck(name,a,b,tol=1e-10):
            aa=vec(a);bb=vec(b);req(aa.shape==bb.shape,name+" shape");v=maxabs(aa-bb)
            maxima[name]=max(maxima.get(name,0.),v);req(math.isfinite(v) and v<=tol,name+" residual "+str(v))
        M,L,U,S,H,E,q0,hl0=stock(prev);Mn,Ln,Un,Sn,Hn,En,q,hl=stock(n);V=(M+L).sum(axis=1);Vn=(Mn+Ln).sum(axis=1)
        T=temp(V,U,S,H,E);rain=np.where(c,72/3.6e6*dt*A if mode=="active" and k<=30 else 0.,0.);re=rain*CW*(300-TR)
        # Surface accepted transfer and inherited floating-point limiter.
        raw=x["flow_proposed"];rf=raw*dx*dt;don=np.where(rf>=0,t,h);gross=np.zeros(N);np.add.at(gross,don,np.abs(rf))
        req(np.all(rf[~act]==0) and np.all(rf[~c[don]]==0),"raw surface topology")
        scale=np.ones(N);over=gross>H;scale[over]=np.nextafter(H[over]/gross[over],0.);scale[over&(H==0)]=0.
        req(equal(scale,x["flow_scale"]) and equal(gross,x["flow_G"]),"surface limiter")
        affected=scale[don]<1;accepted=raw.copy();accepted[affected]=(rf*scale[don])[affected]/(dx*dt)
        req(equal(accepted,q) and equal(q,x["flow_q"]) and equal(hl,x["flow_hl"]),"accepted q/hl identity")
        req(equal(x["flow_old"],np.where(c,H/A,P["film_m"])),"input water")
        prevu=np.zeros(NL);prevu[act]=q0[act]/hl0[act];u=np.zeros(NL);u[act]=q[act]/hl[act]
        for key,expected in (("flow_prev",prevu),("flow_u",u),("rbd_prev",prevu),("rbd_u",u),("rbd_hl",hl),("rbd_h",x["flow_hh"])):
            req(equal(x[key],expected),"RBD input "+key)
        sw,ew,sg,outw,oute=tr(q*dx*dt,T,CW,act);req(np.all(sg<=H+1e-12),"surface donor")
        Hf=H+rain+sw;Ef=E+re+ew;Tf=temp(V,U,S,Hf,Ef)
        ck("surface",Hf,x["advance_Hf"]);ck("surface_h",Hf,np.where(c,x["flow_hh"]*A,0.));ck("Ts",T,row["T_surface_K"]);ck("Tf",Tf,row["T_solid_K"])
        req(np.all(x["flow_hh"][~c]==P["film_m"]),"halo film")
        fs=vec(row["raw_fs_m3"]);p=vec(row["raw_p"]);req(np.isfinite(p).all() and np.all(p>=0) and np.all(np.abs(p[fs!=0].sum(axis=1)-1)<=1e-12) and np.all(fs[bs!=0]==0) and np.all(fs[~act]==0),"RBD topology/fractions")
        fine=np.divide(M[:,1],M.sum(axis=1),out=np.full(N,.5),where=c);req(equal(fine,x["rbd_fine"]),"surface grain input")
        rawd=np.zeros(N);np.add.at(rawd,t,-fs);np.add.at(rawd,h,fs);ck("rawExner",(vec(row["native_z"])-z(M,L))*(1-phi)*A,rawd)
        src=np.where(fs>=0,t,h);dst=np.where(fs>=0,h,t);a=np.abs(fs)[:,None]*p;dem=np.zeros_like(M);np.add.at(dem,src,a)
        fac=np.minimum(1.,np.min(np.divide(M,dem,out=np.ones_like(M),where=dem>0),axis=1));fac=np.maximum(0.,np.where(fac<1,np.nextafter(fac,0.),fac))
        ac=a*fac[src,None];ck("class_factor",fac,row["factor"]);ck("accepted_class",ac,row["accepted_class_m3"])
        go=np.zeros_like(M);inc=np.zeros_like(M);np.add.at(go,src,ac);np.add.at(inc,dst,ac);rem=M-go
        req(np.all(rem>=0) and np.all(rem.sum(axis=1)[c]>0),"upper donor/exhaustion")
        Mnew=rem+inc;ck("Mu",Mnew,Mn);ck("Ms",L,Ln)
        sd,es,_,sout,seout=tr(np.sign(fs)*ac.sum(axis=1),Tf,CS,act);req(sout==seout==0,"solid boundary")
        ck("acceptedExner",Vn-V,sd);ck("geometry", (z(Mn,Ln)-z(M,L))*(1-phi)*A,sd)
        Ucap=uc(Mnew);Urem=np.minimum(U*np.divide(rem.sum(axis=1),M.sum(axis=1),out=np.ones(N),where=c),Ucap)
        rel=U-Urem;Hp=Hf+rel;Ep=Ef+es
        Ui=np.minimum(Ucap,Urem+np.minimum(Hp,np.where(c,P["Ki"]*A*dt,0.)));I=Ui-Urem;Hi=Hp-I
        prop=np.divide(Ui,Ucap,out=np.zeros(N),where=c)*P["Kr"]*A*dt
        Sr=np.minimum(SC,S+np.minimum(Ui,prop));D=Sr-S;Ur=Ui-D
        req(all(np.all(a>=0) for a in (rel,I,Hi,D,Ur)),"vertical bounds")
        for name,expected,retained in (("release",rel,row["release_m3"]),("I",I,row["I_m3"]),("D",D,row["D_m3"]),("Urem",Urem,x["advance_Urem"]),("Ui",Ui,x["advance_Ui"]),("Sr",Sr,x["advance_Sr"]),("Ur",Ur,x["advance_Ur"])):ck(name,expected,retained)
        Tg=temp(Vn,Ur,Sr,Hi,Ep);ck("Tg",Tg,row["T_gw_K"]);h0=Sr/(phi*A)
        K=0. if disabled else P["K"];qg=np.zeros(NL);qg[ga]=-K*np.maximum(h0[t[ga]],h0[h[ga]])*(h0[h[ga]]-h0[t[ga]])/dx
        ck("gw_q",qg,row["gw_q_m2s"],1e-12)
        gd,eg,ggross,gout,geout=tr(qg*dx*dt,Tg,CW,ga);req(gout==geout==0 and np.all(ggross<=Sr+1e-12),"groundwater donor/boundary")
        a=gd/(A*dt);hn=h0+a*dt/phi;R=np.zeros(N)
        for i in np.flatnonzero(c&(a>0)):
            J=math.log1p(math.exp((h0[i]/B[i]-1)/P["r"])*math.expm1(a[i]*dt/(phi*B[i]*P["r"])))
            hn[i]-=B[i]*P["r"]*J;R[i]=A*phi*B[i]*P["r"]*J
        O=np.maximum(Ur+R-Ucap,0.);endpoint=np.maximum(a,0)*np.exp((hn/B-1)/P["r"])
        ck("gw_h0",h0,row["gw_h_before_m"],1e-12);ck("gw_h",hn,row["gw_h_after_m"],1e-12);ck("gw_endpoint",endpoint,row["gw_endpoint_m_s"],1e-12)
        ck("R",R,row["R_m3"]);ck("O",O,row["O_m3"]);ck("S",phi*A*hn,Sn);ck("U",np.minimum(Ucap,Ur+R),Un);ck("H",Hi+O,Hn);ck("E",Ep+eg,En,.001)
        ck("water_local",Un+Sn+Hn-Urem-S-Hp,gd);ck("groundwater_local",Sn-Sr+R,gd)
        ck("energy_local",En-E-re-ew-es,eg,.001)
        l0=prev["ledger"];l=n["ledger"]
        for key,value,tol in (("rain",rain.sum(),1e-10),("out",outw,1e-10),("rain_J",re.sum(),.001),("out_J",oute,.001)):ck("ledger_"+key,l[key]-l0[key],value,tol)
        limits={"class_m3":1e-9,"water_m3":1e-8,"energy_J":.01,"surface_local_m3":1e-10,"native_surface_local_m":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-10,"water_local_m3":1e-10,"energy_local_J":.001,"head_m":1e-12,"q_m2s":1e-12,"endpoint_m_s":1e-12}
        for key,tol in limits.items():req(math.isfinite(row["metrics"][key]) and abs(row["metrics"][key])<=tol,"producer guard "+key)
        for key,value in (("solid_gross_m3",go.sum()),("release_m3",rel.sum()),("I_m3",I.sum()),("D_m3",D.sum()),("gw_gross_m3",np.abs(qg*dx*dt).sum()),("R_m3",R.sum()),("O_m3",O.sum()),("out_m3",outw),("rain_m3",rain.sum())):ck("metric_"+key,row["metrics"][key],value)
        return {"H":Hn,"q":q,"R":vec(row["R_m3"]),"O":vec(row["O_m3"]),"I":vec(row["I_m3"]),"release":vec(row["release_m3"]),"surface":sw,"rain":rain,"U":Un,"S":Sn,"gw_gross":float(np.abs(qg*dx*dt).sum())}
    cases={};records={};errors=[]
    spec={"pulse":(0,60,"active",False),"no_rain":(0,60,"no_rain",False),"pulse_K0":(30,60,"active",True),"no_rain_K0":(30,60,"no_rain",True),"observed":(30,31,"active",False),"replay":(45,60,"active",False)}
    for label,(start,end,mode,disabled) in spec.items():
        folder=out/label;maxima={};records[label]={};cases[label]={"audited":0,"max":maxima}
        try:
            prev=read(folder/"initial.json");checkstate(prev,start,mode)
            parent=ini.copy();parent["mode"]=mode
            if start:
                parent=read(out/("no_rain" if mode=="no_rain" else "pulse")/f"row{start:03d}.json")["state"]
            req(prev==parent,"same parent")
            l=read(folder/"law.json")
            req(l["seed"]==P["seed"] and l["params_sha256"]==ref["params_sha256"] and l["mode"]==mode and l["K"]==(0. if disabled else P["K"]) and l["dt_s"]==dt and l["parent_epoch"]==start and l["parent_owner"]==digest(prev) and l["model_sha256"]==sha(pathlib.Path("experiments/wl_sr09a_stratified.py")) and l["protocol_sha256"]==sha(pathlib.Path("research/P2/WL_SR_09A_PROTOCOLO.md")),"law")
            for k in range(start+1,end+1):
                row=read(folder/f"row{k:03d}.json")
                with np.load(folder/f"capture{k:03d}.npz",allow_pickle=False) as x:records[label][k]=auditrow(prev,row,x,disabled,mode,maxima)
                prev=row["state"];cases[label]["audited"]+=1
            req(read(folder/"last_valid.json")==prev,"last valid")
            if label in ("pulse","no_rain"):
                for epoch in (30,45):
                    cp=read(folder/f"checkpoint{epoch}.json");expected=read(folder/f"row{epoch:03d}.json")["state"]
                    req(cp=={"state":expected,"owner":digest(expected),"epoch":epoch,"law":l,"law_sha256":digest(l)},"checkpoint identity")
        except Exception as e:errors.append({"case":label,"error":repr(e),"traceback":traceback.format_exc()})
    r={"cases":cases,"errors":errors,"arithmetic_pass":not errors and sum(x["audited"] for x in cases.values())==196}
    if errors:return r
    def row(label,k):return read(out/label/f"row{k:03d}.json")
    def cap_equal(label1,label2,k):
        with np.load(out/label1/f"capture{k:03d}.npz",allow_pickle=False) as a,np.load(out/label2/f"capture{k:03d}.npz",allow_pickle=False) as b:
            return set(a.files)==set(b.files) and all(equal(a[x],b[x]) for x in a.files)
    controls={}
    for label in ("pulse","no_rain"):
        a=row(label,31);b=row(label+"_K0",31)
        exact=all(a["state"][key]==b["state"][key] for key in ("q","hl","Mu","Ms")) and all(a[key]==b[key] for key in ("raw_fs_m3","raw_p","factor","accepted_class_m3","release_m3","I_m3","D_m3"))
        zero=all(all(v==0 for key in ("gw_q_m2s","R_m3","O_m3") for v in row(label+"_K0",k)[key]) for k in range(31,61))
        controls[label]={"first_pre_gdp_exact":exact,"K0_zero":zero}
    r["controls"]=controls;r["control_pass"]=all(all(x.values()) for x in controls.values())
    r["observed_exact"]=row("pulse",31)==row("observed",31) and cap_equal("pulse","observed",31)
    r["replay_exact"]=all(row("pulse",k)==row("replay",k) and cap_equal("pulse","replay",k) for k in range(46,61))
    cons=read(out/"consumer.json");r["corruptions_rejected"]=cons["rejected"]
    cp=read(out/"pulse/checkpoint45.json");reject=[]
    for kind in ("hash","epoch","schema","seed","duplicate","stock"):
        x=read(out/"consumer-env/corruptions"/(kind+".json"))
        try:
            req(set(x)==set(cp) and x["law"]==cp["law"] and x["law_sha256"]==digest(x["law"]) and x["epoch"]==45 and x["owner"]==digest(x["state"]),"corrupt envelope")
            checkstate(x["state"],45,"active")
        except ValueError:reject.append(kind)
        else:raise ValueError("independent reader accepted "+kind)
    counts=read(out/"attempts.json")
    r["independent_rejections"]=reject;r["attempts"]=counts
    r["persistence_pass"]=r["observed_exact"] and r["replay_exact"] and cons["rejected"]==reject==["hash","epoch","schema","seed","duplicate","stock"] and cons["attempts"]==196 and counts=={"attempts":196,"by_case":{"pulse":60,"no_rain":60,"pulse_K0":30,"no_rain_K0":30,"observed":1,"replay":15}}
    effects={};witness=[];ambiguous=[]
    for label in ("pulse","no_rain"):
        X,Y=records[label],records[label+"_K0"];rr=np.zeros(N);prior=np.zeros(N);seen=np.zeros(N,bool);maxH=maxQ=0.;gross=0.;ret=0.
        for k in range(31,61):
            a,b=X[k],Y[k];dH=a["H"]-b["H"];dQ=a["q"]-b["q"];rr+=a["R"];gross+=a["gw_gross"];ret+=float(a["R"].sum());maxH=max(maxH,maxabs(dH));maxQ=max(maxQ,maxabs(dQ))
            dO=a["O"]-b["O"];dI=a["I"]-b["I"];drel=a["release"]-b["release"];dflow=a["surface"]-b["surface"];dr=a["rain"]-b["rain"]
            base=prior+dr+dflow+drel;res=dH-(base-dI+dO);req(maxabs(res)<=1e-10,"causal local incidence")
            for i in np.flatnonzero(c&(~seen)&(np.abs(dH)>1e-8)):
                seen[i]=True
                if k==60:continue
                nxt=X[k+1]["q"]-Y[k+1]["q"];links=np.flatnonzero(act&((t==i)|(h==i))&(np.abs(nxt)>1e-10))
                if not len(links):continue
                item={"mode":label,"epoch":k,"node":int(i),"link":int(links[0]),"dH_m3":float(dH[i]),"next_dq_m2s":float(nxt[links[0]]),"prior":float(prior[i]),"rain":float(dr[i]),"flow":float(dflow[i]),"release":float(drel[i]),"dI":float(dI[i]),"dO":float(dO[i]),"R_cumulative":float(rr[i]),"residual":float(res[i])}
                # Predeclared conservative attribution: without the local O/I term,
                # the first threshold crossing would not occur; local return precedes it.
                if abs(base[i])<=1e-8 and abs(dO[i]-dI[i])>0 and rr[i]>0:witness.append(item)
                else:ambiguous.append(item)
            prior=dH
        effects[label]={"gw_gross_post_m3":gross,"R_post_m3":ret,"max_dH_m3":maxH,"max_dq_m2s":maxQ,"dH_final_m3":float((X[60]["H"]-Y[60]["H"]).sum()),"dU_final_m3":float((X[60]["U"]-Y[60]["U"]).sum()),"dS_final_m3":float((X[60]["S"]-Y[60]["S"]).sum()),"dO_post_m3":math.fsum(float((X[k]["O"]-Y[k]["O"]).sum()) for k in range(31,61)),"d_export_post_m3":row(label,60)["state"]["ledger"]["out"]-row(label+"_K0",60)["state"]["ledger"]["out"]}
    r["effects"]=effects;r["effect_difference"]={k:effects["pulse"][k]-effects["no_rain"][k] for k in effects["pulse"]}
    r["witnesses"]=witness;r["ambiguous"]=ambiguous
    positive=effects["pulse"]["gw_gross_post_m3"]>1e-4 and effects["pulse"]["R_post_m3"]>1e-4 and any(x["mode"]=="pulse" for x in witness)
    r["H1"]="supported" if positive else "inconclusive" if any(x["mode"]=="pulse" for x in ambiguous) else "not_supported"
    r["status"]="inconclusive" if not r["control_pass"] or not r["persistence_pass"] or r["H1"]=="inconclusive" else "passed_limited" if positive else "negative_under_gates"
    return r
def main(out):
    start=time.monotonic()
    try:r=audit(out)
    except Exception as e:r={"status":"inconclusive","error":repr(e),"traceback":traceback.format_exc()}
    r.setdefault("status","inconclusive");r["wall_s"]=time.monotonic()-start
    (out/"audit.json").write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k not in ("witnesses","ambiguous")}),flush=True)
    return int(r["status"] not in ("passed_limited","negative_under_gates"))
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
