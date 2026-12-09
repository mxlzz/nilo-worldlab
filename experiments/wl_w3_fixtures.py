"""P4RA exact controls plus P4RB adapter fixtures; zero territorial solves."""
import json,math,pathlib,sys
import numpy as np
import p4ra_moisture as a
import p4rb_interface as b
from p4_energy import capacity,TR
def req(x,m):
    if not x:raise ValueError(m)
g=a.fixtures();req(all(g.values()),"RA fixtures")
V=np.full(2,.48);W=np.full(2,.16);H=np.array([.16,0.]);T=np.array([303.,285.]);E=capacity(V,W,H)*(T-TR)
q=.5*(a.qsat(303.)+a.qsat(285.));ar=b.air(1.2,1.2*q/(1-q),304.)
t,r=b.exchange(V,W,H,E,ar);rev,rr=b.exchange(V[::-1],W[::-1],H[::-1],E[::-1],ar)
req(r["evaporated_kg"]>0 and r["condensed_kg"]>0 and all(np.array_equal(t[k],rev[k][::-1]) for k in t) and r["air_final"]==rr["air_final"],"signed and order")
dry,rd=b.exchange(V,W,H,E,b.air(1.2,0.,304.));req(rd["evaporated_kg"]>0 and rd["condensed_kg"]==0,"dry")
sh,rs=b.exchange(V,W,H,E,ar,ce=0.,hs=0.);req(np.array_equal(sh["H_new"],H) and np.array_equal(sh["E_new"],E) and rs["air_final"]==ar,"sham")
def sat(t):
    z=t-273.15;e=.6108*math.exp(17.27*z/(z+237.3));return .622*e/(101.325-.378*e)
Ta=273.15+(ar["enthalpy_J"]-ar["vapor_kg"]*2.5e6)/(ar["dry_kg"]*1005+ar["vapor_kg"]*1850)
for j,m in enumerate(t["mass"]):
    want=1.2*.0013*2*4*.1*(sat(float(T[j]))-ar["vapor_kg"]/(ar["dry_kg"]+ar["vapor_kg"]))
    req(abs(want-t["proposal"][j])<=1e-12 and abs(m-want)<=1e-12,"independent signed proposal")
    req(abs(t["mass_enthalpy"][j]-m*(2.5e6+1850*((float(T[j]) if m>=0 else Ta)-273.15)))<=1e-8,"independent enthalpy")
req(abs(math.fsum((*(H*1000),ar["vapor_kg"]))-math.fsum((*(t["H_new"]*1000),r["air_final"]["vapor_kg"])))<=1e-10,"fixture mass")
req(abs(math.fsum((*E,ar["enthalpy_J"]))-math.fsum((*t["E_new"],r["air_final"]["enthalpy_J"])))<=.001,"fixture enthalpy")
pathlib.Path(sys.argv[1]).write_text(json.dumps({"status":"passed","RA":g,"signed":r,"dry":rd,"sham":rs,"independent_arithmetic":True,"physical_advances":0},sort_keys=True,indent=2)+"\n")
