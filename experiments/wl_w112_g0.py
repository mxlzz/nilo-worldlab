"""W11.2 gate and shared arm binding; no territorial steps in preflight."""
import copy,hashlib,json,math,pathlib,sys,tempfile
import numpy as np
import wl_w111_campaign as w
import wl_w111_projection as p
import wl_w112_texture as tex
ARMS=("C","F","L")
def audit_source():
    path=w.ROOT/"experiments/wl_w111_core.py";s=path.read_text()
    s=s.replace("def groundwater_conductivity(Ms):\n    return K\n\n","",1)
    s=s.replace('    kg=groundwater_conductivity(Ms)\n    if not np.isscalar(kg):\n        req(kg.shape==(NL,) and np.all(np.isfinite(kg)) and np.all(kg>0),"conductivity links")\n    kactive=kg if np.isscalar(kg) else kg[GA]\n','    kg=K\n',1)
    s=s.replace("qref[GA]=-kactive*np.maximum","qref[GA]=-kg*np.maximum",1)
    p.req(w.blob(s.encode())=="84950e20597dbd600092380f076a30bd331a4d01","core diff")
    for name,pin in w.SOURCE_PINS.items():
        p.req(w.blob((w.ROOT/"experiments"/name).read_bytes())==pin,"source "+name)
    return True
def arm_law(c,ref,l,arm):
    p.req(arm in ARMS,"arm")
    frozen=tex.conductivity(ref["state"]["Ms"],c.C,c.TAIL,c.HEAD,c.GA)
    params={"arm":arm,"K0_m_s":tex.K0,"formula":"K_node=K0*(1.5/(1+Ms_fine/Ms_total))**2; harmonic face; inactive K0","frozen_link_sha256":p.digest(frozen.tolist()),"base":"2ccc9c3890e13e19dae62d989ec76e2d16c90e55"}
    law=copy.deepcopy(l);law["texture"]=params
    for name in ("wl_w112_texture.py","wl_w112_g0.py"):
        law["sources"][name]=w.sha((w.ROOT/"experiments"/name).read_bytes())
    return law,frozen
def bind(arm):
    c,cli,op,ref,l=w.bind("W9.3");law,frozen=arm_law(c,ref,l,arm)
    cli.law=lambda r:law
    trace={}
    def K(Ms):
        live=tex.conductivity(Ms,c.C,c.TAIL,c.HEAD,c.GA)
        actual=tex.K0 if arm=="C" else frozen.copy() if arm=="F" else live
        trace.update(actual=actual,live=live,frozen=frozen)
        return actual
    c.groundwater_conductivity=K
    return c,cli,op,ref,law,trace
def fixture_gdp():
    from landlab import RasterModelGrid
    from landlab.components import GroundwaterDupuitPercolator as GDP
    g=RasterModelGrid((5,5),xy_spacing=2.)
    g.set_closed_boundaries_at_grid_edges(True,True,True,True)
    tail=np.asarray(g.node_at_link_tail);head=np.asarray(g.node_at_link_head)
    core=np.zeros(g.number_of_nodes,bool);core[g.core_nodes]=True
    active=np.zeros(g.number_of_links,bool);active[g.active_links]=True
    ms=np.zeros((len(core),2));ms[core]=[.5,.5];ms[6]=[1.,0.];ms[7]=[0.,1.]
    ms0=ms.copy();node=tex.nodes(ms,core);p.req(np.allclose(node[[6,7,8]],[.00225,.0005625,.001],rtol=0,atol=1e-15),"grain oracle")
    kval=tex.links(node,tail,head,active)
    p.req(np.array_equal(kval,tex.links(node,head,tail,active)) and np.all(kval[~active]==tex.K0),"harmonic symmetry/halo")
    p.req(np.array_equal(ms,ms0),"input")
    b=np.ones(len(core));h=np.zeros(len(core));h[core]=np.linspace(.3,.95,9);h[6]=.99;h[7]=.4
    def run(k):
        gg=RasterModelGrid((5,5),xy_spacing=2.);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
        gg.add_field("topographic__elevation",b.copy(),at="node");gg.add_field("aquifer_base__elevation",np.zeros(len(core)),at="node");gg.add_field("water_table__elevation",h.copy(),at="node")
        native=GDP(gg,hydraulic_conductivity=k,porosity=.4,recharge_rate=0.,regularization_f=.01)
        q=np.zeros(len(tail));ka=k if np.isscalar(k) else k[active]
        q[active]=-ka*np.maximum(h[tail[active]],h[head[active]])*(h[head[active]]-h[tail[active]])/2.
        net=np.zeros(len(core));np.add.at(net,tail,-q*2*.1);np.add.at(net,head,q*2*.1)
        a=net/(4*.1);hh=h+a*.1/.4;R=np.zeros(len(core))
        for i in np.flatnonzero(core&(a>0)):
            J=math.log1p(math.exp((h[i]/b[i]-1)/.01)*math.expm1(a[i]*.1/(.4*b[i]*.01)))
            hh[i]-=b[i]*.01*J;R[i]=4*.4*b[i]*.01*J
        e=np.maximum(a,0)*np.exp((hh/b-1)/.01)
        native.run_one_step(.1)
        vals=[gg.at_link["groundwater__specific_discharge"].copy(),gg.at_node["aquifer__thickness"].copy(),gg.at_node["surface_water__specific_discharge"].copy()]
        errors=[float(np.max(np.abs(x-y))) for x,y in zip(vals,(q,hh,e))]
        p.req(max(errors)<=1e-12 and np.all(vals[0][~active]==0),"native vector oracle")
        p.req(np.max(np.abs(vals[1]*.4*4-h*.4*4+R-net))<=1e-10,"stock incidence")
        p.req(np.all(vals[1]>=0) and np.all(vals[1]<=b),"head bounds")
        return vals,errors
    scalar,se=run(tex.K0);vector,ve=run(np.full(len(tail),tex.K0));var,errors=run(kval)
    p.req(all(np.array_equal(a,b) for a,b in zip(scalar,vector)),"uniform vector scalar exact")
    p.req(np.any(var[0]!=scalar[0]),"heterogeneity signal")
    # Exchange direction follows signed potential; swap high and low head for one link in algebraic fixture.
    flow=lambda a,b,k:-k*max(a,b)*(b-a)/2
    p.req(flow(.8,.2,.001)==-flow(.2,.8,.001) and flow(.5,.5,.001)==0,"direction")
    return {"uniform_vector_exact":True,"vector_oracle_max_error":max(errors),"uniform_oracle_max_error":max(se+ve),"active_faces":int(active.sum()),"scalar_vs_variable":True}
def preflight():
    import landlab,scipy
    out={"source_audit":audit_source(),"fixture":fixture_gdp(),"physical_attempts":0,"env":{"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"landlab":landlab.__version__}}
    c,cli,op,ref,l=w.bind("W9.3")
    original=c.initial();w.check_cp(original,"W9.3",0);out["CP0_exact"]=True
    p.req(p.row_bytes(original)==p.row_bytes(c.initial()),"fresh repeat")
    hist=w.read(w.cp("W9.3",0));laws={a:arm_law(c,ref,l,a)[0] for a in ARMS}
    out["arm_law_sha256"]={a:p.digest(v) for a,v in laws.items()};p.req(len(set(out["arm_law_sha256"].values()))==3,"law distinct")
    rejected=0
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d)
        for a,v in laws.items():w.save(d/(a+".json"),op.envelope(original,v))
        w.save(d/"historical.json",hist)
        for a,v in laws.items():
            cli.law=lambda r:v
            p.req(cli.load(d/(a+".json"),ref)[0]==original,"own arm load")
            bad=copy.deepcopy(op.envelope(original,v));bad["owner"]="0"*64;w.save(d/"bad.json",bad)
            for name in [x for x in ARMS if x!=a]+["historical","bad"]:
                try:cli.load(d/(name+".json"),ref)
                except (ValueError,AssertionError):rejected+=1
                else:raise ValueError("accepted foreign/corrupt checkpoint "+name)
    out.update(rejections=rejected,G0=True,fresh_repeat_exact=True)
    return out
if __name__=="__main__":print(json.dumps(preflight(),sort_keys=True,indent=2))
