"""W7.3 G0 algebraic checks using actual ten-pool implementation."""
import numpy as np, math
import wl_w73_heat as h
def fixtures():
    C=np.array([True,True,False]);ids=np.array([0,1])
    Mu=np.array([[.24,.24],[.24,.24],[0.,0.]])
    Ms=np.array([[.6,.6],[.6,.6],[0.,0.]])
    U=np.array([.16,.16,0.]);S=np.array([.4,.4,0.]);H=np.array([.16,.16,0.])
    m=h.aggregate(Mu,Ms,U,S,H);t=np.array([[300,301,302,300,301,302,300,301,302,299],[300]*10,[h.TR]*10],float)
    E=h.capacity(m)*(t-h.TR)
    def fresh():return h.Heat(E,Mu,Ms,U,S,H,C)
    def near(a,b):h.req(abs(a-b)<=.001,"fixture energy")
    def packet(x,label,a,b,i,j,v):return x.packet(label,a,b,[i],[j],[v])
    Tmean=math.fsum(a*b for a,b in zip(h.F,t[0,:9]))
    x=fresh();x.batch("solid_release",[packet(x,"solid","Mu","Mu",0,1,.048),packet(x,"release","U","H",0,0,.016)])
    near(x.records["solid_release"]["solid"]["energy_J"],.048*h.CS*(Tmean-h.TR));near(x.records["solid_release"]["release"]["energy_J"],.016*h.CW*(Tmean-h.TR))
    near(math.fsum(x.E.ravel()),math.fsum(E.ravel()))
    h.req(np.array_equal(E,h.capacity(m)*(t-h.TR)),"fixture no mutation")
    x=fresh();x.batch("I",[packet(x,"I","H","U",0,0,.01)]);near(x.records["I"]["I"]["energy_J"],.01*h.CW*(300-h.TR))
    x=fresh();x.batch("up",[packet(x,"m","Ms","Mu",0,0,.024),packet(x,"w","S","U",0,0,.008)]);near(x.records["up"]["m"]["energy_J"],.024*h.CS*(299-h.TR));near(x.records["up"]["w"]["energy_J"],.008*h.CW*(299-h.TR))
    x=fresh();x.batch("D",[packet(x,"D","U","S",0,0,.01)]);near(x.records["D"]["D"]["energy_J"],.01*h.CW*(Tmean-h.TR))
    # Lateral groundwater, then return uses post-lateral donor, including overflow to H.
    x=fresh();x.batch("GDP",[packet(x,"gw","S","S",1,0,.02)])
    Tlower=h.TR+(E[0,-1]+.02*h.CW*(300-h.TR))/(h.CS*1.2+h.CW*.42)
    x.batch("return",[packet(x,"upper","S","U",0,0,.015),packet(x,"overflow","S","H",0,0,.005)])
    near(x.records["return"]["upper"]["energy_J"],.015*h.CW*(Tlower-h.TR));near(x.records["return"]["overflow"]["energy_J"],.005*h.CW*(Tlower-h.TR))
    h.req(abs(x.m["S"][0]-.4)<=1e-12 and abs(x.m["H"][0]-.165)<=1e-12,"GDP return incidence")
    x=fresh();x.batch("roundoff",[packet(x,"ru","U","H",0,0,1e-13),packet(x,"rs","S","H",0,0,2e-13)]);near(math.fsum(x.E.ravel()),math.fsum(E.ravel()))
    x=fresh();out=x.batch("export",[packet(x,"out","H","H",0,2,.01)]);near(out,.01*h.CW*(300-h.TR));near(math.fsum(x.E.ravel())+out,math.fsum(E.ravel()))
    x=fresh();a=x.lateral("f","Mu",np.array([.048]),np.array([0]),np.array([1]));x.batch("f",[a]);y=fresh();y.batch("f",[y.lateral("f","Mu",np.array([-.048]),np.array([1]),np.array([0]))]);h.req(np.array_equal(x.E,y.E),"orientation")
    try:
        fresh().batch("bad",[packet(fresh(),"over","Mu","Mu",0,1,.5)])
    except ValueError as exc:h.req(str(exc)=="thermal donor overdraw","overdraw reason")
    else:raise ValueError("overdraw accepted")
    uni=h.initialize(Mu,Ms,U,S,H,np.array([300.,300.,h.TR]));x=h.Heat(uni,Mu,Ms,U,S,H,C);x.batch("uniform",[packet(x,"solid","Mu","Mu",0,1,.048)]);near(x.records["uniform"]["solid"]["energy_J"],.048*h.CS*(300-h.TR))
    x=h.Heat(uni,Mu,Ms,U,S,H,C);j,st,err=x.conduct(4.,.4,.1);h.req(np.max(np.abs(j))<=1e-8 and st<=1.,"uniform conduction")
    x=fresh();j,st,err=x.conduct(4.,.4,.1);near(j[0,0],.1*2*4*(300-301)/.001);near(math.fsum(x.E.ravel()),math.fsum(E.ravel()))
    return {"packets":True,"GDP_return_overflow":True,"roundoff":True,"export":True,"orientation":True,"uniform":True,"overdraw":True,"conduction":True,"physical_advances":0}
