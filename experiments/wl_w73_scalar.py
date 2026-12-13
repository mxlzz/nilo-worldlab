"""Independent scalar replay of W7.3 energy from native mass receipts; no dynamics."""
import math
F=[x/200 for x in (1,1,2,4,8,16,32,64,72)]+[0.]
L=[0.]*9+[1.]
H=[1.]+[0.]*9
W={"Mu":F,"U":F,"Ms":L,"S":L,"H":H}
CS=2120000.;CW=4180000.;TR=273.15
CP={"Mu":CS,"Ms":CS,"U":CW,"S":CW,"H":CW}
def req(ok,msg):
    if not ok:raise ValueError(msg)
def audit_row(p,old,row):
    s=row["state"];core=p["core"];C=set(core);N=len(p["z0"]);A=p["A_m2"];dt=p["dt_s"];phi=p["phi"]
    E=[r.copy() for r in old["E"]]
    def stocks(Mu,Ms,U,S,H):return {"Mu":[sum(x) for x in Mu],"Ms":[sum(x) for x in Ms],"U":list(U),"S":list(S),"H":list(H)}
    m=stocks(old["Mu"],old["Ms"],old["U"],old["S"],old["H"]);r=row["thermal"];maxerr=0.
    def near(a,b,tol,msg):
        nonlocal maxerr
        err=abs(a-b);req(err<=tol,msg)
        return err
    def caps(i):return [math.fsum(m[k][i]*CP[k]*W[k][j] for k in W) for j in range(10)]
    def T():
        t=[[TR]*10 for _ in range(N)]
        for i in core:
            c=caps(i);req(min(c)>0,"audit capacity")
            t[i]=[TR+v/b for v,b in zip(E[i],c)]
            req(min(t[i])>=290-1e-10 and max(t[i])<=310+1e-10,"audit T")
        return t
    def lateral(label,pool,flux):
        return label,pool,pool,[(a,b,v) if v>=0 else (b,a,-v) for a,b,v in zip(p["tail"],p["head"],flux)]
    def local(label,src,dst,vol):
        return label,src,dst,[(i,i,vol[i]) for i in core]
    def batch(name,packets):
        t=T();delta=[[0.]*10 for _ in range(N)];dm={k:[0.]*N for k in W};used={k:[0.]*N for k in W};out=0.
        req(set(r["receipts"][name])=={x[0] for x in packets},"audit receipt inventory")
        for label,source,target,items in packets:
            by=[0.]*10;total=0.;ex=0.;volsum=0.
            for i,j,v in items:
                req(v>=0 and math.isfinite(v),"audit packet sign")
                if v==0:continue
                req(i in C,"audit inflow")
                volsum+=v;used[source][i]+=v;dm[source][i]-=v
                ent=[v*CP[source]*f*(tj-TR) for f,tj in zip(W[source],t[i])]
                value=math.fsum(ent);total+=value
                for k,e in enumerate(ent):delta[i][k]-=e;by[k]+=e
                if j in C:
                    dm[target][j]+=v
                    for k,f in enumerate(W[target]):delta[j][k]+=value*f
                else:ex+=value
            receipt=r["receipts"][name][label]
            near(volsum,receipt["volume_m3"],1e-10,"audit packet volume");near(total,receipt["energy_J"],.001,"audit packet enthalpy");near(ex,receipt["export_J"],.001,"audit export")
            for a,b in zip(by,receipt["by_donor_layer_J"]):near(a,b,.001,"audit layer receipt")
            out+=ex
        for k in W:
            for i in core:
                req(used[k][i]<=m[k][i]+1e-12,"audit donor")
                m[k][i]+=dm[k][i]
        near(math.fsum(x for i in core for x in delta[i])+out,0.,.001,"audit internal energy")
        for i in core:E[i]=[a+b for a,b in zip(E[i],delta[i])]
        return out
    def check(expected):
        nonlocal m
        for k in W:
            for i in core:near(m[k][i],expected[k][i],1e-10,"audit native phase")
        m=expected;T()
    k=row["step"];phase=(k-1)%240+1
    tt=T()
    for i in core:near(tt[i][0],row["T_surface_K"][i],1e-8,"surface donor temperature")
    out=batch("surface",[lateral("H","H",[q*p["dx_m"]*dt for q in s["q"]])])
    near(out,s["ledger"]["out_J"]-old["ledger"]["out_J"],.001,"boundary export")
    rain=(72. if phase<=60 else 36. if 121<=phase<=180 else 0.)/3.6e6*dt*A
    for i in core:m["H"][i]+=rain;E[i][0]+=rain*CW*(300-TR)
    tt=T()
    for i in core:near(math.fsum(f*t for f,t in zip(F,tt[i])),row["T_solid_K"][i],1e-8,"solid donor temperature")
    flux=[math.copysign(sum(v),f) if f!=0 else 0. for f,v in zip(row["raw_fs_m3"],row["accepted_class_m3"])]
    batch("solid_release",[lateral("solid","Mu",flux),local("release","U","H",row["release_m3"])])
    lx=row["layer_exchange"]
    check(stocks(lx["Mu_before"],lx["Ms_before"],lx["U_before"],lx["S_before"],lx["H_before"]))
    sm=[sum(x) for x in lx["solid_signed"]];wm=lx["water_signed"]
    batch("mix",[local("solid_up","Ms","Mu",[max(x,0.) for x in sm]),local("solid_down","Mu","Ms",[max(-x,0.) for x in sm]),local("water_up","S","U",[max(x,0.) for x in wm]),local("water_down","U","S",[max(-x,0.) for x in wm])])
    batch("roundoff",[local("upper_overflow","U","H",lx["roundoff_upper"]),local("lower_overflow","S","H",lx["roundoff_lower"])])
    check(stocks(lx["Mu_after"],lx["Ms_after"],lx["U_after"],lx["S_after"],lx["H_after"]))
    batch("infiltration",[local("I","H","U",row["I_m3"])])
    batch("recharge",[local("D","U","S",row["D_m3"])])
    tt=T()
    for i in core:near(tt[i][-1],row["T_gw_K"][i],1e-8,"GDP donor temperature")
    batch("GDP",[lateral("groundwater","S",[q*p["dx_m"]*dt for q in row["gw_q_m2s"]])])
    batch("return",[local("R_upper","S","U",[a-b for a,b in zip(row["R_m3"],row["O_m3"])]),local("R_surface","S","H",row["O_m3"])])
    ex=row["air_exchange"];check(stocks(s["Mu"],s["Ms"],s["U"],s["S"],ex["H_before"]))
    tt=T();sigma=5.670374419e-8
    for n,i in enumerate(core):
        sw=.8*600*A*dt if phase<=120 else 0.;li=.95*sigma*285**4*A*dt;lo=.95*sigma*tt[i][0]**4*A*dt
        for val,key in ((sw,"shortwave_J"),(li,"longwave_in_J"),(lo,"longwave_out_J")):near(val,row["external"][key][i],1e-7,"audit radiative flux")
        E[i][0]+=sw+li-lo;near(E[i][0],ex["E_before"][i],.001,"radiation incidence")
        near(TR+E[i][0]/caps(i)[0],ex["surface_T"][n],1e-8,"atmosphere surface T")
        E[i][0]-=ex["mass_enthalpy_J"][n]+ex["sensible_J"][n]
        near(E[i][0],r["E_air_top"][i],.001,"air top incidence")
        m["H"][i]-=ex["mass_kg"][n]/1000
    check(stocks(s["Mu"],s["Ms"],s["U"],s["S"],s["H"]))
    tt=T();vertical=0.;stability=0.
    for i in core:
        dz=[m["Mu"][i]/((1-phi)*A)*x for x in F[:9]]+[m["Ms"][i]/((1-phi)*A)]
        g=[dt*2*A/((a+b)/2) for a,b in zip(dz,dz[1:])]
        flux=[x*(a-b) for x,a,b in zip(g,tt[i],tt[i][1:])]
        cc=caps(i);rates=[g[0]]+[a+b for a,b in zip(g,g[1:])]+[g[-1]]
        stability=max(stability,max(a/b for a,b in zip(rates,cc)))
        for j,v in enumerate(flux):
            near(v,r["surface_flux_J"][i][j],1e-5,"conduction flux")
            E[i][j]-=v;E[i][j+1]+=v;vertical+=abs(r["surface_flux_J"][i][j])
        for a,b in zip(E[i],s["E"][i]):maxerr=max(maxerr,near(a,b,.001,"final layer energy"))
    near(stability,r["stability"],1e-10,"audit stability")
    req(stability<=1. and 0<=r["conduction_local_J"]<=1e-6,"conduction guard")
    return {"max_layer_energy_residual_J":maxerr,"vertical_abs_J":vertical,"stability":stability}
