"""W2 reference CLI: active porous layers on W3.1. Run as one process per command."""
import argparse, os, pathlib, shutil, tempfile, sys, math
import wl_cf02b_driver as d
import wl_w24_stratified as m
d.m=m
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=pathlib.Path("evidence/W1/W1_1R_2606120902/init/reference.json")
MODEL=pathlib.Path("experiments/wl_w24_stratified.py")
PROTOCOL=pathlib.Path("research/P2/WL_W2_4_PROTOCOLO.md")
def law(ref):
    return {"seed":ref["params"]["seed"],"params_sha256":ref["params_sha256"],"model_sha256":d.sha(MODEL),"protocol_sha256":d.sha(PROTOCOL),"mode":"active","K":m.K,"parent_owner":ref["owner"],"parent_epoch":0,"dt_s":m.DT}
def configure(seed,policy):
    os.chdir(ROOT)
    for name,h in (("wl_w2_layer.py","e72d1ecbae9987e21a8b20871c7a483b81c60cee"),("wl_w3_stratified.py","ee0ef716d7343d5d214d6fec5b4714ccd30cbb9c"),("p4ra_moisture.py","c5ef69f4baab8aef23e5a1b81ad1344b8172e960"),("p4rb_interface.py","3c0ce103852153854ee06c389a1e968284a08c8b")):
        d.req(d.blob(pathlib.Path("experiments")/name)==h,"source pin "+name)
    d.req(d.blob(BASE)=="2ca8cc8ef3ad8386db1f4b41f1a1341ee4b024f0","W1 seed B reference")
    old=pathlib.Path("experiments/wl_w2_stratified.py")
    d.req(d.blob(old)=="2d93ef96b8fa78ae6c6a37d0ad2b28caa9cf6b6a","W2 model pin")
    original=pathlib.Path("experiments/wl_w22_stratified.py")
    d.req(d.blob(original)=="c50e1d40bf80c869548ba5710e30483bf6a30b77","W2 B model pin")
    expected=original.read_text().replace("def advance(s,RBD,observed=False,disable_gw=False):","POLICY=None\ndef conductivity(M):\n    req(POLICY in (\"fixed\",\"dynamic\"),\"K policy\")\n    v=M.sum(axis=1);req(np.all(v[C]>0),\"K donor\")\n    f=np.divide(M[:,1],v,out=np.full(N,.5),where=C)\n    req(np.all(np.isfinite(f)) and np.all((f>=0)&(f<=1)),\"K composition\")\n    k=K*(1.5/(1.+f))**2\n    links=2*k[TAIL]*k[HEAD]/(k[TAIL]+k[HEAD])\n    req(np.all(np.isfinite(links)) and np.all((links>=.0005625-1e-15)&(links<=.00225+1e-15)),\"K bounds\")\n    return links\n\ndef advance(s,RBD,observed=False,disable_gw=False):").replace("    kg=K\n",'    kg=conductivity(MS0 if POLICY=="fixed" else Ms)\n').replace("qref[GA]=-kg*","qref[GA]=-kg[GA]*").replace('"gw_q_m2s":qg.tolist(),','"gw_K_m_s":kg.tolist(),"gw_q_m2s":qg.tolist(),')
    d.req(MODEL.read_text()==expected,"exact source transformation")
    m.POLICY=policy
    m.configure_s(seed);st=m.initial();orig=d.read(BASE)
    ref={"state":st,"owner":m.digest(st),"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
    d.req({**{k:v for k,v in st.items() if k not in ("air","internal")},"schema":orig["state"]["schema"]}==orig["state"],"W1 initial identity")
    p={k:v for k,v in m.PARAMS.items() if k not in ("air","layer_rule")};p.update(schema=orig["params"]["schema"],steps=orig["params"]["steps"],external=orig["params"]["external"])
    d.req(p==orig["params"],"W1 params identity")
    original=d.read(pathlib.Path("evidence/W2/W2_2_2606120902/init/reference.json"))
    d.req(ref==original,"W2 B initial identity")
    m.PARAMS={**m.PARAMS,"hydraulic_conductivity_policy":policy,"hydraulic_conductivity_formula":"K0*(1.5/(1+f_lower))**2; harmonic links"}
    ref["params"]=m.PARAMS;ref["params_sha256"]=m.digest(m.PARAMS)
    m.validate(st,0);return ref
def load(p,ref):
    x=d.read(p);return d.load(p,law(ref),x["epoch"]),law(ref)
def inspect(st):
    h=m.digest(st);m.observe(st)
    Mu,Ms,U,S,H,E,q,hl,T,bal=m.validate(st)
    z=m.z(Mu,Ms)
    ans={"owner":h,"epoch":st["epoch"],"nominal_time_s":st["epoch"]*m.DT,"horizon":m.STEPS,"water_m3":{"surface":math.fsum(H),"upper":math.fsum(U),"lower":math.fsum(S)},"solid_class_m3":(Mu+Ms).sum(axis=0).tolist(),"temperature_K":[float(T[m.C].min()),float(T[m.C].max())],"elevation_m":[float(z[m.C].min()),float(z[m.C].max())],"ledger":st["ledger"].copy(),"air":st["air"].copy(),"internal":st["internal"].copy(),"residuals":bal}
    d.req(m.digest(st)==h,"query mutation");return ans
def advance(inp,out,n,observed,ref):
    st,l=load(inp,ref)
    d.req(0<n<=m.STEPS-st["epoch"],"step budget/horizon")
    out.mkdir()
    d.write(out/"attempts.json",{"attempts":0})
    shutil.copyfile(inp,out/"parent.json")
    d.checkpoint(out/"checkpoint.json",st,l)
    with tempfile.TemporaryDirectory(prefix="worldlab-w2-") as name:
        work=pathlib.Path(name)
        for rel in ("research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE"):
            src=ROOT/rel;dst=work/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if src.is_dir():shutil.copytree(src,dst)
            else:shutil.copy2(src,dst)
        provider=out/"provider";provider.mkdir()
        os.chdir(work)
        try:
            RBD=m.load_provider(provider)
            for i in range(n):
                d.write(out/"attempts.json",{"attempts":i+1})
                old=m.digest(st);k=st["epoch"]+1
                new,row=m.advance(st,RBD,observed=observed)
                d.req(row["before"]==old and row["owner"]==m.digest(new) and new["epoch"]==k,"step identity")
                d.write(out/f"row{k:04d}.json",row)
                d.checkpoint(out/"checkpoint.json",new,l)
                st=new
        finally:os.chdir(ROOT)
    d.write(out/"result.json",{"status":"passed",**inspect(st)})
def fixture():
    import numpy as np
    def solve(h,k):
        gg=m.RasterModelGrid(m.SHAPE,xy_spacing=m.DX);gg.set_closed_boundaries_at_grid_edges(True,True,True,True)
        gg.add_field("topographic__elevation",m.B.copy(),at="node");gg.add_field("aquifer_base__elevation",np.zeros(m.N),at="node");gg.add_field("water_table__elevation",h.copy(),at="node")
        g=m.GroundwaterDupuitPercolator(gg,hydraulic_conductivity=k,porosity=m.PHI,recharge_rate=0.,regularization_f=m.REG);g.run_one_step(m.DT)
        return [gg.at_link["groundwater__specific_discharge"].copy(),gg.at_node["aquifer__thickness"].copy(),gg.at_node["surface_water__specific_discharge"].copy()]
    h=np.where(m.C,.5*m.B,0.);k=m.conductivity(m.MS0)
    a=solve(h,m.K);b=solve(h,np.full(m.NL,m.K));err=max(float(np.max(np.abs(x-y))) for x,y in zip(a,b));d.req(err<=1e-12,"scalar/array")
    c=solve(h,k);q=np.zeros(m.NL);q[m.GA]=-k[m.GA]*np.maximum(h[m.TAIL[m.GA]],h[m.HEAD[m.GA]])*(h[m.HEAD[m.GA]]-h[m.TAIL[m.GA]])/m.DX
    e=float(np.max(np.abs(c[0]-q)));d.req(e<=1e-12 and np.max(np.abs(c[0]-a[0]))>1e-10,"array oracle")
    u=solve(np.where(m.C,.1,0.),k);z=float(np.max(np.abs(u[0])));d.req(z<=1e-12,"uniform")
    print(__import__("json").dumps({"solves":4,"scalar_array_error":err,"variable_oracle_error":e,"uniform_q":z}))

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--seed",type=int,required=True,choices=(2606120902,));a.add_argument("--policy",required=True,choices=("fixed","dynamic"));sub=a.add_subparsers(dest="command",required=True)
    sub.add_parser("fixture");p=sub.add_parser("init");p.add_argument("output",type=pathlib.Path)
    p=sub.add_parser("inspect");p.add_argument("checkpoint",type=pathlib.Path)
    p=sub.add_parser("advance");p.add_argument("checkpoint",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--steps",type=int,required=True);p.add_argument("--observe",action="store_true")
    x=a.parse_args()
    for key in ("checkpoint","output"):
        if hasattr(x,key):setattr(x,key,getattr(x,key).resolve())
    ref=configure(x.seed,x.policy)
    if x.command=="fixture":fixture()
    elif x.command=="init":
        x.output.mkdir();st=m.initial();d.req(st==ref["state"],"initial reference")
        d.checkpoint(x.output/"checkpoint.json",st,law(ref));d.write(x.output/"reference.json",ref);d.write(x.output/"result.json",inspect(st))
    elif x.command=="inspect":
        import json
        st,_=load(x.checkpoint,ref);print(json.dumps(inspect(st),sort_keys=True,allow_nan=False))
    else:advance(x.checkpoint,x.output,x.steps,x.observe,ref)
if __name__=="__main__":main()
