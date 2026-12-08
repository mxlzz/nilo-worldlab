"""Independent SR09A-E arithmetic/causal readback. No model imports or solvers."""
import hashlib,json,math,pathlib,sys,time,traceback
from fractions import Fraction
EXT=("shortwave_J","longwave_in_J","longwave_out_J","sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")
import numpy as np
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not bool(x):raise ValueError(m)
def vec(x):return np.asarray(x,dtype=float)
def equal(a,b):return np.array_equal(a,b)
def maxabs(x):return float(np.max(np.abs(x)))
def reference_vertical(x,d,l,c):
    # Independent exact binary rational comparison, no producer import.
    y=[];corrected=[]
    for a,b,m,k in zip(x,d,l,c):
        a,b,m,k=map(float,(a,b,m,k))
        req(all(math.isfinite(t) and t>=0 for t in (a,b,m,k)) and a<=k,"vertical input")
        bound=min(b,m);p=min(k,a+bound);q=p
        if Fraction(p)-Fraction(a)>Fraction(bound):q=math.nextafter(p,a)
        req(a<=q<=k and Fraction(q)-Fraction(a)<=Fraction(bound) and 0<=p-q<=1e-12,"vertical exact oracle")
        y.append(q);corrected.append(int(q!=p))
    y=vec(y);delta=y-x;rem=d-delta
    req(np.all(delta>=0) and np.all(delta<=np.minimum(d,l)) and np.all(rem>=0),"vertical donor oracle")
    return y,delta,rem,np.array(corrected)

def row_checker(ref):
    P=ref["params"];ini=ref["state"]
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
        T=temp((M+L).sum(axis=1),U,S,H,E);req(np.all(T[c]>=290-1e-10) and np.all(T[c]<=310+1e-10),"temperature")
        ledger=st["ledger"];req(set(ledger)==set(ini["ledger"]) and all(math.isfinite(v) and v>=0 for v in ledger.values()),"ledger")
        rain=(72*min(k,60)+36*max(0,min(k-120,60)))/3.6e6*dt*A*int(c.sum())
        req(abs(ledger["rain"]-rain)<=1e-10 and abs(ledger["rain_J"]-rain*CW*(300-TR))<=.001,"forcing ledger")
        req(maxabs((M+L).sum(axis=0)-(M0+S0).sum(axis=0))<=1e-9,"class global")
        ext=P["external"];rho=ext["rho_water"];Lh=ext["latent_J_kg"]
        req(abs(ledger["vapor_latent_J"]-ledger["vapor_kg"]*Lh)<=.001,"latent ledger")
        sw=min(k,120)*.8*600*A*dt*int(c.sum()) if mode=="active" else 0.
        req(abs(ledger["shortwave_J"]-sw)<=1e-6,"shortwave ledger")
        if mode=="no_external":req(all(ledger[key]==0. for key in EXT),"control external ledger")
        req(abs(math.fsum(list(U)+list(S)+list(H))+ledger["out"]+ledger["vapor_kg"]/rho-ledger["rain"]-math.fsum(list(U0)+list(W0)+list(H0)))<=1e-8,"water global")
        req(abs(math.fsum([*E,ledger["out_J"],ledger["longwave_out_J"],ledger["sensible_out_J"],ledger["vapor_latent_J"],ledger["vapor_sensible_J"],-ledger["rain_J"],-ledger["shortwave_J"],-ledger["longwave_in_J"],-ledger["sensible_in_J"],-math.fsum(E0)]))<=.01,"energy global")
    def auditrow(prev,row,x,disabled,mode,maxima):
        k=row["step"];n=row["state"];req(k==prev["epoch"]+1 and row["before"]==digest(prev) and row["owner"]==digest(n) and row["gw_disabled"]==disabled,"hash/epoch/law chain")
        checkstate(n,k,mode)
        def ck(name,a,b,tol=1e-10):
            aa=vec(a);bb=vec(b);req(aa.shape==bb.shape,name+" shape");v=maxabs(aa-bb)
            maxima[name]=max(maxima.get(name,0.),v);req(math.isfinite(v) and v<=tol,name+" residual "+str(v))
        M,L,U,S,H,E,q0,hl0=stock(prev);Mn,Ln,Un,Sn,Hn,En,q,hl=stock(n);V=(M+L).sum(axis=1);Vn=(Mn+Ln).sum(axis=1)
        T=temp(V,U,S,H,E);rain=np.where(c,(72. if k<=60 else 36. if 121<=k<=180 else 0.)/3.6e6*dt*A,0.);re=rain*CW*(300-TR)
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
        ac=a*fac[src,None]
        ck("class_factor",fac,row["factor"]);ck("accepted_class",ac,row["accepted_class_m3"])
        go=np.zeros_like(M);inc=np.zeros_like(M);np.add.at(go,src,ac);np.add.at(inc,dst,ac);rem=M-go
        req(np.all(rem>=0) and np.all(rem.sum(axis=1)[c]>0),"upper donor/exhaustion")
        Mnew=rem+inc;ck("Mu",Mnew,Mn);ck("Ms",L,Ln)
        sd,es,_,sout,seout=tr(np.sign(fs)*ac.sum(axis=1),Tf,CS,act);req(sout==seout==0,"solid boundary")
        ck("acceptedExner",Vn-V,sd);ck("geometry", (z(Mn,Ln)-z(M,L))*(1-phi)*A,sd)
        Ucap=uc(Mnew);Urem=np.minimum(U*np.divide(rem.sum(axis=1),M.sum(axis=1),out=np.ones(N),where=c),Ucap)
        rel=U-Urem;Hp=Hf+rel;Ep=Ef+es
        # Surface incidence reconstructed above can differ at ulp scale; use captured operands
        # only after checking the independent reconstruction. Exact transfer check uses those operands.
        for name,expected in (("Hp",Hp),("Urem",Urem),("Ucap",Ucap),("S",S)):
            ck("vertical_operand_"+name,expected,x["advance_"+name])
        Ui,I,Hi,ic=reference_vertical(vec(x["advance_Urem"]),vec(x["advance_Hp"]),np.where(c,P["Ki"]*A*dt,0.),vec(x["advance_Ucap"]))
        prop=np.divide(Ui,vec(x["advance_Ucap"]),out=np.zeros(N),where=c)*P["Kr"]*A*dt
        req(equal(prop,x["advance_prop"]),"recharge proposal")
        Sr,D,Ur,dc=reference_vertical(S,Ui,prop,SC)
        for name,expected in (("Ui",Ui),("I",I),("Hi",Hi),("Sr",Sr),("D",D),("Ur",Ur),("icorr",ic),("dcorr",dc)):
            req(equal(expected,x["advance_"+name]),"exact vertical "+name)
        req(equal(I,vec(row["I_m3"])) and equal(D,vec(row["D_m3"])),"exact row transfer")
        req(row["metrics"]["infiltration_corrections"]==int(ic.sum()) and row["metrics"]["recharge_corrections"]==int(dc.sum()),"correction count")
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
        ck("R",R,row["R_m3"]);ck("O",O,row["O_m3"]);ck("S",phi*A*hn,Sn);ck("U",np.minimum(Ucap,Ur+R),Un)
        Hhyd=vec(x["advance_Hhyd"]);Ehyd=vec(x["advance_Ehyd"]);ck("Hhyd",Hi+O,Hhyd);ck("Ehyd",Ep+eg,Ehyd,.001)
        ck("water_local",Un+Sn+Hhyd-Urem-S-Hp,gd);ck("groundwater_local",Sn-Sr+R,gd)
        ck("energy_local",Ehyd-E-re-ew-es,eg,.001)
        ext=P["external"];rho=ext["rho_water"];Tbound=temp(Vn,Un,Sn,Hhyd,Ehyd)
        sw=np.zeros(N);li=sw.copy();lo=sw.copy();si=sw.copy();so=sw.copy()
        vapor=sw.copy();latent=sw.copy();vsens=sw.copy()
        if mode=="active":
            if k<=120:sw[c]=.8*600*A*dt
            li[c]=.95*ext["sigma"]*285.**4*A*dt;lo[c]=.95*ext["sigma"]*Tbound[c]**4*A*dt
            sens=10.*(ext["air_K"]-Tbound[c])*A*dt;si[c]=np.maximum(sens,0.);so[c]=np.maximum(-sens,0.)
        Erad=Ehyd+sw+li-lo+si-so
        if mode=="active":
            Trad=temp(Vn,Un,Sn,Hhyd,Erad);d=Trad[c]-TR
            sat=.6108*np.exp(17.27*d/(d+237.3));deficit=.622*sat/(101.325-.378*sat)-ext["QA"]
            req(np.all(deficit>=0),"noncondensing domain")
            vapor[c]=np.minimum(1.2*ext["CE"]*2.*deficit*A*dt,rho*np.maximum(Hhyd[c]-A*P["film_m"],0.))
            latent=vapor*ext["latent_J_kg"];vsens=vapor*ext["cp_water"]*(Trad-TR)
        external=dict(zip(EXT,(sw,li,lo,si,so,vapor,latent,vsens)))
        req(set(row["external"])==set(EXT),"external schema")
        for key,val in external.items():
            ck("external_"+key,val,row["external"][key],1e-10 if key=="vapor_kg" else .001)
            ck("ledger_"+key,n["ledger"][key]-prev["ledger"][key],float(val.sum()),1e-10 if key=="vapor_kg" else .001)
            if mode=="no_external":req(np.all(vec(row["external"][key])==0.),"control external flux")
        ck("H",Hhyd-vapor/rho,Hn);ck("E",Erad-latent-vsens,En,.001)
        ck("boundary_local_water",Hn+vapor/rho,Hhyd);ck("boundary_local_energy",En-Ehyd-(sw+li-lo+si-so)+latent+vsens,np.zeros(N),.001)
        ck("vapor metric",vapor.sum(),row["metrics"]["vapor_kg"])
        l0=prev["ledger"];l=n["ledger"]
        for key,value,tol in (("rain",rain.sum(),1e-10),("out",outw,1e-10),("rain_J",re.sum(),.001),("out_J",oute,.001)):ck("ledger_"+key,l[key]-l0[key],value,tol)
        limits={"class_m3":1e-9,"water_m3":1e-8,"energy_J":.01,"surface_local_m3":1e-10,"native_surface_local_m":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-10,"water_local_m3":1e-10,"energy_local_J":.001,"head_m":1e-12,"q_m2s":1e-12,"endpoint_m_s":1e-12}
        for key,tol in limits.items():req(math.isfinite(row["metrics"][key]) and abs(row["metrics"][key])<=tol,"producer guard "+key)
        for key,value in (("solid_gross_m3",go.sum()),("release_m3",rel.sum()),("I_m3",I.sum()),("D_m3",D.sum()),("gw_gross_m3",np.abs(qg*dx*dt).sum()),("R_m3",R.sum()),("O_m3",O.sum()),("out_m3",outw),("rain_m3",rain.sum())):ck("metric_"+key,row["metrics"][key],value)
        return {"H":Hn,"q":q,"R":vec(row["R_m3"]),"O":vec(row["O_m3"]),"I":vec(row["I_m3"]),"release":vec(row["release_m3"]),"surface":sw,"rain":rain,"U":Un,"S":Sn,"gw_gross":float(np.abs(qg*dx*dt).sum())}
    return checkstate,auditrow

def audit(out):
    ref=read(out/"preflight.json");P=ref["params"];ini=ref["state"]
    dt=P["dt_s"]
    checkstate,auditrow=row_checker(ref)
    cases={};records={};errors=[]
    spec={"live":(0,240,"active",False),"no_external":(0,240,"no_external",False),"observed":(120,121,"active",False),"replay":(210,240,"active",False)}
    for label,(start,end,mode,disabled) in spec.items():
        folder=out/label;maxima={};records[label]={};cases[label]={"audited":0,"max":maxima}
        try:
            prev=read(folder/"initial.json");checkstate(prev,start,mode)
            parent=ini.copy();parent["mode"]=mode
            if start:
                parent=read(out/"live"/f"row{start:03d}.json")["state"]
            req(prev==parent,"same parent")
            l=read(folder/"law.json")
            req(l["seed"]==P["seed"] and l["params_sha256"]==ref["params_sha256"] and l["mode"]==mode and l["K"]==(0. if disabled else P["K"]) and l["dt_s"]==dt and l["parent_epoch"]==start and l["parent_owner"]==digest(prev) and l["model_sha256"]==sha(pathlib.Path("experiments/wl_cf02_stratified.py")) and l["protocol_sha256"]==sha(pathlib.Path("research/P2/WL_CF_02A_PROTOCOLO.md")),"law")
            for k in range(start+1,end+1):
                row=read(folder/f"row{k:03d}.json")
                with np.load(folder/f"capture{k:03d}.npz",allow_pickle=False) as x:records[label][k]=auditrow(prev,row,x,disabled,mode,maxima)
                prev=row["state"];cases[label]["audited"]+=1
            req(read(folder/"last_valid.json")==prev,"last valid")
            if label in ("live","no_external"):
                for epoch in (0,120,210,240):
                    cp=read(folder/f"checkpoint{epoch}.json");expected=read(folder/"initial.json") if epoch==0 else read(folder/f"row{epoch:03d}.json")["state"]
                    req(cp=={"state":expected,"owner":digest(expected),"epoch":epoch,"law":l,"law_sha256":digest(l)},"checkpoint identity")
        except Exception as e:errors.append({"case":label,"error":repr(e),"traceback":traceback.format_exc()})
    r={"cases":cases,"errors":errors,"arithmetic_pass":not errors and sum(x["audited"] for x in cases.values())==511}
    if errors:return r
    def row(label,k):return read(out/label/f"row{k:03d}.json")
    def cap_equal(label1,label2,k):
        with np.load(out/label1/f"capture{k:03d}.npz",allow_pickle=False) as a,np.load(out/label2/f"capture{k:03d}.npz",allow_pickle=False) as b:
            return set(a.files)==set(b.files) and all(equal(a[x],b[x]) for x in a.files)
    a,b=row("live",1),row("no_external",1)
    r["control_pass"]=all(a["state"][key]==b["state"][key] for key in ("q","hl","Mu","Ms","U","S")) and all(a[key]==b[key] for key in ("raw_fs_m3","raw_p","factor"))
    with np.load(out/"live/capture001.npz",allow_pickle=False) as aa,np.load(out/"no_external/capture001.npz",allow_pickle=False) as bb:
        r["control_pass"]=r["control_pass"] and all(equal(aa[key],bb[key]) for key in ("advance_Hhyd","advance_Ehyd"))
    r["observed_exact"]=row("live",121)==row("observed",121) and cap_equal("live","observed",121)
    r["replay_exact"]=all(row("live",k)==row("replay",k) and cap_equal("live","replay",k) for k in range(211,241))
    cons=read(out/"consumer.json");r["corruptions_rejected"]=cons["rejected"]
    cp=read(out/"live/checkpoint210.json");reject=[]
    for kind in ("hash","epoch","schema","seed","duplicate","stock"):
        x=read(out/"consumer-env/corruptions"/(kind+".json"))
        try:
            req(set(x)==set(cp) and x["law"]==cp["law"] and x["law_sha256"]==digest(x["law"]) and x["epoch"]==210 and x["owner"]==digest(x["state"]),"corrupt envelope")
            checkstate(x["state"],210,"active")
        except ValueError:reject.append(kind)
        else:raise ValueError("independent reader accepted "+kind)
    counts=read(out/"attempts.json")
    r["independent_rejections"]=reject;r["attempts"]=counts
    r["persistence_pass"]=r["observed_exact"] and r["replay_exact"] and cons["rejected"]==reject==["hash","epoch","schema","seed","duplicate","stock"] and cons["attempts"]==511 and counts=={"attempts":511,"by_case":{"live":240,"no_external":240,"observed":1,"replay":30}}
    r["status"]="complete" if r["arithmetic_pass"] and r["control_pass"] and r["persistence_pass"] else "inconclusive"
    final={label:row(label,240)["state"] for label in ("live","no_external")}
    signal={label:{"solid_gross_m3":math.fsum(row(label,k)["metrics"]["solid_gross_m3"] for k in range(1,241)),"gw_gross_m3":math.fsum(row(label,k)["metrics"]["gw_gross_m3"] for k in range(1,241)),"ledger":st["ledger"]} for label,st in final.items()}
    signal["E_difference_J"]=abs(math.fsum(final["live"]["E"])-math.fsum(final["no_external"]["E"]))
    signal["max_H_difference_m3"]=maxabs(vec(final["live"]["H"])-vec(final["no_external"]["H"]))
    r["signal"]=signal
    r["coexistence_supported"]=r["status"]=="complete" and all(signal[l]["solid_gross_m3"]>1e-9 and signal[l]["gw_gross_m3"]>1e-8 for l in final) and signal["live"]["ledger"]["vapor_kg"]>1e-5 and signal["live"]["ledger"]["shortwave_J"]>0 and signal["E_difference_J"]>1 and signal["max_H_difference_m3"]>1e-10
    return r
def main(out):
    start=time.monotonic()
    try:r=audit(out)
    except Exception as e:r={"status":"inconclusive","error":repr(e),"traceback":traceback.format_exc()}
    r.setdefault("status","inconclusive");r["wall_s"]=time.monotonic()-start
    (out/"audit.json").write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r),flush=True)
    return int(r["status"]!="complete")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
