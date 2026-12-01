"""E8.3 M1: isolated nominal elastic roof benchmark, not a fracture solver."""
import json,pathlib,sys,time,traceback,resource
import numpy as np
from skfem import MeshTri,Basis,ElementTriP2,ElementVector,LinearForm,asm,condense,solve
from skfem.models.elasticity import linear_elasticity
L=8.;h=.4;rho=2500.;E0=1e11;nu=.25;g0=9.81;b=1.
q=rho*g0*h*b;I=b*h**3/12;F=q*L
ref_d=q*L**4/(384*E0*I);ref_m=q*L**2/24;ref_s=6*ref_m/(b*h*h);ref_tip=q*L**4/(8*E0*I)
def req(ok,msg):
    if not ok:raise ValueError(msg)
def rel(a,b):return abs(a-b)/abs(b)
def run(name,nx,ys,E,g,right,out):
    start=time.perf_counter()
    m=MeshTri.init_tensor(np.linspace(0,L,nx+1),ys)
    basis=Basis(m,ElementVector(ElementTriP2()),intorder=4)
    mu=E/(2*(1+nu));lam=E*nu/(1-nu**2)
    K=asm(linear_elasticity(lam,mu),basis)
    @LinearForm
    def weight(v,w):return -rho*g*b*v[1]
    f=asm(weight,basis)
    D=basis.get_dofs(lambda x:np.isclose(x[0],0.) | (right & np.isclose(x[0],L))).all()
    u=solve(*condense(K,f,D=D))
    r=K@u-f;free=np.setdiff1d(np.arange(basis.N),D)
    ix,iy=basis.split_indices()
    U=basis.interpolate(u);grad=U.grad
    sx=2*mu*grad[0,0]+lam*(grad[0,0]+grad[1,1])
    sy=2*mu*grad[1,1]+lam*(grad[0,0]+grad[1,1])
    tau=mu*(grad[0,1]+grad[1,0])
    xy=basis.global_coordinates();dx=basis.dx
    band=np.abs(xy[0]-L/2)<=.1+1e-12
    M=-float(np.sum(sx[band]*(xy[1][band]-h/2)*dx[band]))*b/.2
    def displacement(x,y):
        ids=np.flatnonzero(np.isclose(m.p[0],x)&np.isclose(m.p[1],y))
        req(len(ids)==1,"nodal sample")
        return -float(u[basis.nodal_dofs[1,ids[0]]])
    mid=displacement(L/2,h/2);tip=displacement(L,h/2)
    area=float(dx.sum());mass=area*b*rho
    elastic=float(u@(K@u));work=float(u@f)
    fy=float(r[iy].sum());fx=float(r[ix].sum())
    free_res=float(np.linalg.norm(r[free])/max(np.linalg.norm(f),1.))
    force_err=abs(fy-rho*g*L*h*b)/max(abs(rho*g*L*h*b),1.)
    work_err=abs(elastic-work)/max(abs(work),1e-30)
    req(all(np.isfinite(x).all() for x in (u,r,f,sx,sy,tau,K.data)),"finite")
    data={"points":m.p,"triangles":m.t,"dofs":basis.doflocs,"u":u,"reaction":r,"load":f,"fixed_dofs":D,"quadrature_xy":xy,"quadrature_weight":dx,"sigma_xx":sx,"sigma_yy":sy,"tau_xy":tau,"K_data":K.data,"K_indices":K.indices,"K_indptr":K.indptr,"K_shape":np.array(K.shape)}
    np.savez_compressed(out/(name+".npz"),**data)
    result={"case":name,"E_Pa":E,"g_m_s2":g,"right_support":right,"nx":nx,"ys_m":ys.tolist(),"nodes":int(m.nvertices),"elements":int(m.nelements),"dofs":int(basis.N),"payload_bytes":int(sum(v.nbytes for v in data.values())),"file_bytes":int((out/(name+".npz")).stat().st_size),"area_m2":area,"mass_kg":mass,"mid_m":mid,"tip_m":tip,"mid_moment_Nm":M,"mid_bending_stress_Pa":6*M/(b*h*h),"reaction_y_N":fy,"reaction_x_N":fx,"reaction_rel_error":force_err,"free_residual_rel":free_res,"elastic_twice_J":elastic,"work_J":work,"work_rel_error":work_err,"wall_s":time.perf_counter()-start}
    result["equilibrium_pass"]=bool(force_err<=1e-7 and abs(fx)<=1e-7*F and free_res<=1e-7 and work_err<=1e-7 and rel(area,3.2)<=1e-9 and rel(mass,8000)<=1e-9)
    if g==0:result["zero_exact"]=bool(np.all(u==0) and np.all(f==0) and np.all(r==0) and elastic==work==0)
    return result
def main(out):
    out.mkdir();start=time.perf_counter()
    report={"experiment":"E8.3-M1","parameters":{"L_m":L,"h_m":h,"width_m":b,"rho_kg_m3":rho,"E_Pa":E0,"nu":nu,"g_m_s2":g0},"reference":{"mid_m":ref_d,"mid_moment_Nm":ref_m,"mid_bending_stress_Pa":ref_s,"tip_cantilever_m":ref_tip,"total_force_N":F},"cases":{},"gates":{}}
    try:
        specs=[("coarse",80,np.linspace(0,h,5),E0,g0,True),("fine",160,np.linspace(0,h,9),E0,g0,True),("graded",80,np.array([0.,.05,.2,.35,.4]),E0,g0,True),("zero",160,np.linspace(0,h,9),E0,0.,True),("double_E",160,np.linspace(0,h,9),2*E0,g0,True),("one_support",160,np.linspace(0,h,9),E0,g0,False)]
        a=report["cases"];G=report["gates"]
        for name,nx,ys,E,g,right in specs:
            a[name]=run(name,nx,ys,E,g,right,out);G[name+"_equilibrium"]=a[name]["equilibrium_pass"]
            print("CASE "+json.dumps(a[name],sort_keys=True),flush=True)
        for name,tol in (("coarse",.12),("fine",.08),("graded",.12)):
            x=a[name];x["mid_rel_error"]=rel(x["mid_m"],ref_d);x["moment_rel_error"]=rel(x["mid_moment_Nm"],ref_m)
            G[name+"_analytic"]=bool(x["mid_rel_error"]<=tol and x["moment_rel_error"]<=tol)
        x=a["fine"];z=a["graded"];d=a["double_E"];c=a["one_support"]
        G["graded_vs_fine"]=bool(rel(z["mid_m"],x["mid_m"])<=.10 and rel(z["mid_moment_Nm"],x["mid_moment_Nm"])<=.10)
        G["zero_exact"]=a["zero"]["zero_exact"]
        G["stiffness"]=bool(rel(d["mid_m"],x["mid_m"]/2)<=1e-7 and rel(d["mid_moment_Nm"],x["mid_moment_Nm"])<=1e-7)
        G["support"]=bool(rel(c["tip_m"],ref_tip)<=.08 and c["mid_m"]>10*x["mid_m"])
        G["local_strength_indicator"]=bool(.5e6<x["mid_bending_stress_Pa"]<2e6)
        report["status"]="passed_limited" if all(G.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();report.update(status="instrument_or_runtime_failure",error=repr(e))
    report["wall_s"]=time.perf_counter()-start;report["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (out/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("WORLD_E83M1_JSON "+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return int(report["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
