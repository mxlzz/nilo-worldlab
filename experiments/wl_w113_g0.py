"""W11.3 zero-territorial-step prospective gate."""
import copy,json,math,pathlib,sys,tempfile
import numpy as np
import wl_w111_campaign as w
import wl_w111_projection as p
import wl_w113_patch as patch
ARMS=("C","D")
def audit_source():
    s=(w.ROOT/"experiments/wl_w111_core.py").read_text()
    p.req(patch.forward(patch.reverse(s))==s,"reversible exact core delta")
    for name,pin in w.SOURCE_PINS.items():
        p.req(w.blob((w.ROOT/"experiments"/name).read_bytes())==pin,"source "+name)
    return True
def apply_arm(c,cli,ref,l,original,arm):
    p.req(arm in ARMS,"arm")
    c.DRAIN=arm=="D";c._initial=copy.deepcopy(original)
    if c.DRAIN:c._initial["ledger"].update(gw_out=0.,gw_out_J=0.)
    r=copy.deepcopy(ref);r["state"]=c.initial();r["owner"]=p.digest(r["state"])
    config={"arm":arm,"halo":8,"core":25,"link":24,"head_m":0.,"outbound_only":True,"external_owner":False,"base":"2ccc9c3890e13e19dae62d989ec76e2d16c90e55"}
    r["params"]["drain"]=config;r["params_sha256"]=p.digest(r["params"])
    law=copy.deepcopy(l);law.update(drain=config,parent_owner=r["owner"],params_sha256=r["params_sha256"])
    for name in ("wl_w113_patch.py","wl_w113_g0.py"):
        law["sources"][name]=w.sha((w.ROOT/"experiments"/name).read_bytes())
    cli.law=lambda r:law
    c.validate(r["state"],0)
    return r,law
def bind(arm):
    c,cli,op,ref,l=w.bind("W9.3");r,law=apply_arm(c,cli,ref,l,c.initial(),arm)
    return c,cli,op,r,law
def fixture():
    from landlab import RasterModelGrid
    from landlab.components import GroundwaterDupuitPercolator as GDP
    from p4_energy import transfer,CW,TR
    def run(opened,wet):
        g=RasterModelGrid((5,5),xy_spacing=2.)
        g.set_closed_boundaries_at_grid_edges(True,True,True,True)
        t=np.asarray(g.node_at_link_tail);hd=np.asarray(g.node_at_link_head)
        core=np.zeros(g.number_of_nodes,bool);core[g.core_nodes]=True
        base=set(g.active_links);link=int(np.flatnonzero((t==2)&(hd==7))[0])
        if opened:g.status_at_node[2]=g.BC_NODE_IS_FIXED_VALUE
        p.req(set(g.active_links)==base|({link} if opened else set()),"fixture faces")
        active=np.zeros(len(t),bool);active[g.active_links]=True
        b=np.ones(len(core));h=np.zeros(len(core))
        if wet:h[core]=np.linspace(.3,.95,9)
        g.add_field("topographic__elevation",b.copy(),at="node");g.add_field("aquifer_base__elevation",np.zeros(len(core)),at="node");g.add_field("water_table__elevation",h.copy(),at="node")
        native=GDP(g,hydraulic_conductivity=.001,porosity=.4,recharge_rate=0.,regularization_f=.01)
        q=np.zeros(len(t));q[active]=-.001*np.maximum(h[t[active]],h[hd[active]])*(h[hd[active]]-h[t[active]])/2.
        net=np.zeros(len(core));np.add.at(net,t,-q*2*.1);np.add.at(net,hd,q*2*.1)
        a=net/.4;a[~core]=0.;hh=h+a*.1/.4;R=np.zeros(len(core))
        for i in np.flatnonzero(core&(a>0)):
            J=math.log1p(math.exp((h[i]-1)/.01)*math.expm1(a[i]*.1/(.4*.01)))
            hh[i]-=.01*J;R[i]=4*.4*.01*J
        ep=np.maximum(a,0)*np.exp((hh-1)/.01)
        native.run_one_step(.1)
        vals=[g.at_link["groundwater__specific_discharge"],g.at_node["aquifer__thickness"],g.at_node["surface_water__specific_discharge"]]
        errors=[float(np.max(np.abs(x-y))) for x,y in zip(vals,(q,hh,ep))]
        p.req(max(errors)<=1e-12 and np.all(vals[0][~active]==0) and np.all(vals[1][~core]==0) and np.all(vals[2][~core]==0),"native oracle")
        T=np.where(core,300.,TR);S=h*1.6
        ev,dv,exportJ,export,_,_=transfer(S,T,vals[0]*.2,t,hd,core,active,CW)
        p.req(abs(export+q[link]*.2)<=1e-12 and abs(exportJ-export*CW*(300.-TR))<=.001,"export")
        p.req(np.max(np.abs(vals[1]*1.6-S+R-dv))<=1e-10 and abs(ev.sum()+exportJ)<=.001,"incidence")
        p.req((export>0)==(opened and wet),"one-way wet/dry")
        return {"native_max_error":max(errors),"export_m3":export,"export_J":exportJ,"active_faces":int(active.sum())}
    return {"closed":run(False,True),"open":run(True,True),"dry":run(True,False)}
def preflight():
    import landlab,scipy
    out={"source_audit":audit_source(),"fixture":fixture(),"physical_attempts":0,"env":{"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"landlab":landlab.__version__}}
    c,cli,op,ref,l=w.bind("W9.3");original=c.initial();w.check_cp(original,"W9.3",0)
    p.req(c.SHAPE==(17,17) and c.TAIL[24]==8 and c.HEAD[24]==25 and c.BSIGN[24]!=0 and not c.GA[24] and not c.C[8] and c.C[25],"territory geometry")
    gg=c.RasterModelGrid(c.SHAPE,xy_spacing=c.DX);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
    p.req(set(gg.active_links)==set(np.flatnonzero(c.GA)),"territory closed faces")
    gg.status_at_node[8]=gg.BC_NODE_IS_FIXED_VALUE
    p.req(set(gg.active_links)==set(np.flatnonzero(c.GA))|{24},"territory one additional face")
    out["territory_faces"]={"closed":int(c.GA.sum()),"open":len(gg.active_links),"added":24}
    states={};laws={};refs={}
    for a in ARMS:
        refs[a],laws[a]=apply_arm(c,cli,ref,l,original,a);states[a]=c.initial()
        p.req(p.row_bytes(states[a])==p.row_bytes(c.initial()),"repeat")
    d=copy.deepcopy(states["D"])
    for k in ("gw_out","gw_out_J"):p.req(d["ledger"].pop(k)==0.,"initial drain zero")
    p.req(p.row_bytes(d)==p.row_bytes(states["C"])==p.row_bytes(original),"physical CP0 identity")
    out["arm_law_sha256"]={a:p.digest(v) for a,v in laws.items()};p.req(len(set(out["arm_law_sha256"].values()))==2,"law distinct")
    rejected=0
    with tempfile.TemporaryDirectory() as dd:
        dd=pathlib.Path(dd)
        for a in ARMS:w.save(dd/(a+".json"),op.envelope(states[a],laws[a]))
        w.save(dd/"historical.json",w.read(w.cp("W9.3",0)))
        for a in ARMS:
            rr,ll=apply_arm(c,cli,ref,l,original,a)
            p.req(cli.load(dd/(a+".json"),rr)[0]==states[a],"own load")
            bad=copy.deepcopy(op.envelope(states[a],laws[a]));bad["owner"]="0"*64;w.save(dd/"bad.json",bad)
            for name in [x for x in ARMS if x!=a]+["historical","bad"]:
                try:cli.load(dd/(name+".json"),rr)
                except (ValueError,AssertionError):rejected+=1
                else:raise ValueError("accepted "+name)
    out.update(G0=True,CP0_exact=True,D_physical_CP0_exact=True,fresh_repeat_exact=True,rejections=rejected)
    return out
if __name__=="__main__":print(json.dumps(preflight(),sort_keys=True,indent=2))
