"""One bounded campaign for the preregistered W11.2 question."""
import argparse,json,pathlib,subprocess,sys,time
import numpy as np
import wl_w111_campaign as w
import wl_w111_projection as p
import wl_w112_g0 as g
LIMITS={"C":(30,),"F":(600,1200),"L":(600,1200)}
def gate():
    a=w.read(w.ROOT/"evidence/W11/W11_2/g0.json")
    s=w.read(w.ROOT/"evidence/W11/W11_2/screen.json")
    p.req(a["G0"] is True and a["physical_attempts"]==0 and s["status"]=="GO_design","preflight gate")
    g.audit_source()
    return a
def segment(arm,root,end):
    c,cli,op,ref,l,trace=g.bind(arm)
    p.req(end in LIMITS[arm],"target")
    start=0 if end==LIMITS[arm][0] else LIMITS[arm][LIMITS[arm].index(end)-1]
    world=root/"world";metrics=root/"metrics"
    if not start:
        root.mkdir();metrics.mkdir();parent=root/"fresh.json"
        w.check_cp(c.initial(),"W9.3",0);w.save(parent,op.envelope(c.initial(),l));op.create(parent,world,ref)
    st,_,_=op.recover(world,ref);p.req(st["epoch"]==start,"restart epoch")
    prior={x.name:w.sha(x.read_bytes()) for x in (world/"receipts").glob("*.json")}
    hist=w.indexes("W9.3");native=c.advance
    def wrapped(s,RBD,observed=False):
        n,row=native(s,RBD,observed=observed);k=n["epoch"]
        p.req(row["before"]==p.digest(s) and row["owner"]==p.digest(n),"identity")
        q=np.asarray(row["gw_q_m2s"]);h=np.asarray(row["gw_h_before_m"]);actual=trace["actual"]
        ka=actual if np.isscalar(actual) else actual[c.GA]
        expected=-ka*np.maximum(h[c.TAIL[c.GA]],h[c.HEAD[c.GA]])*(h[c.HEAD[c.GA]]-h[c.TAIL[c.GA]])/c.DX
        p.req(np.max(np.abs(q[c.GA]-expected))<=1e-12 and np.all(q[~c.GA]==0),"independent q")
        p.req(row["gravity"]["heat"]==0 and not row["gravity"]["transfers"],"wet gravity guard")
        m={"epoch":k,"row_sha256":w.sha(p.row_bytes(row)),"K_min_m_s":float(np.min(ka)),"K_max_m_s":float(np.max(ka)),"K_live_vs_frozen_max_m_s":float(np.max(np.abs(trace["live"]-trace["frozen"]))),"GDP_gross_m3":float(np.abs(q*c.DX*c.DT).sum()),"return_m3":float(sum(row["R_m3"])),"owner":row["owner"],"metrics":row["metrics"]}
        if arm=="C":
            hsh=w.sha(p.row_bytes(p.row(row,s,"W9.3")));m["projected_sha256"]=hsh
            if hsh!=hist[k]:
                w.save(root/"mismatch.json",m);(root/"mismatch-row.json").write_bytes(p.row_bytes(p.row(row,s,"W9.3")));raise ValueError("C regression")
        w.save(metrics/f"{k:04d}.json",m)
        return n,row
    c.advance=wrapped
    op.run(world,end,ref,root/f"attempts-{end}.json",False,observed=True)
    p.req(all(w.sha((world/"receipts"/n).read_bytes())==v for n,v in prior.items()),"prefix mutation")
    st,_,_=op.recover(world,ref);before=(world/"checkpoint.json").read_bytes();cli.inspect(st)
    p.req((world/"checkpoint.json").read_bytes()==before,"query mutation")
    for k in range(start+1,end+1):
        m=w.read(metrics/f"{k:04d}.json");b=op.uncheck(world/"receipts"/f"{k:04d}.json")
        p.req(m["row_sha256"]==b["row_sha256"] and m["owner"]==b["owner"] and m["epoch"]==b["epoch"]==k,"receipt")
    w.save(root/f"CP{end}.json",op.envelope(st,l));w.save(root/f"segment-{end}.json",{"start":start,"end":end,"attempts":end-start,"prefix_unchanged":True,"query_unchanged":True})
def evaluate(root):
    import wl_w112_texture as tex
    C=w.read(w.cp("W9.3",1200))["state"]
    F=w.read(root/"F/CP1200.json")["state"];L=w.read(root/"L/CP1200.json")["state"];init=w.read(root/"L/fresh.json")["state"]
    core=np.zeros(289,bool);core[[17*r+c for r in range(1,16) for c in range(1,16)]]=True
    kn=tex.nodes(L["Ms"],core);ki=tex.nodes(init["Ms"],core)
    def l1(a,b):return {k:float(np.abs(np.asarray(a[k])-np.asarray(b[k])).sum()) for k in ("U","S","H","E","Mu","Ms")}
    fs=l1(F,C);lf=l1(L,F)
    stats={}
    for arm in ("F","L"):
        rows=[w.read(x) for x in sorted((root/arm/"metrics").glob("*.json"))]
        p.req(len(rows)==1200,"population")
        stats[arm]={"GDP_gross_m3":sum(x["GDP_gross_m3"] for x in rows),"return_m3":sum(x["return_m3"] for x in rows),"maximum_K_live_vs_frozen_m_s":max(x["K_live_vs_frozen_max_m_s"] for x in rows)}
    delta=float(np.max(np.abs(kn-ki))/tex.K0)
    gates={"static":fs["S"]>=.01,"dynamic":lf["S"]>=.001 and delta>=.001 and stats["L"]["maximum_K_live_vs_frozen_m_s"]>0}
    return {"G2":gates,"F_vs_C_L1":fs,"L_vs_F_L1":lf,"final_node_K_change_relative":delta,"arms":stats,"C_baseline":"archived CP1200; C30 exact same runner; F/L same host","status":"pass_dynamic_limited" if all(gates.values()) else "valid_negative_dynamic" if gates["static"] else "valid_negative_static"}
def grouped(root,budget=600):
    gate();root.mkdir(parents=True,exist_ok=True);start=time.monotonic();completed=[];result={"status":"incomplete"}
    try:
        for arm,targets in LIMITS.items():
            for k in targets:
                left=budget-(time.monotonic()-start);p.req(left>0,"campaign timeout")
                subprocess.run([sys.executable,__file__,"segment",str(root/arm),arm,str(k)],check=True,timeout=left)
                completed.append({"arm":arm,"epoch":k})
                p.req(sum(x.stat().st_size for x in root.rglob("*") if x.is_file())<=w.CAP,"retention")
        result=evaluate(root);result["G1"]=True
    except Exception as e:result["error"]=repr(e)
    count=sum(w.read(x)["attempts"] for x in root.glob("*/attempts-*.json"));p.req(count<=2430,"attempt cap")
    if result.get("G1"):p.req(count==2430,"campaign population")
    result.update(attempts=count,completed=completed,campaign_s=time.monotonic()-start)
    w.save(root/"result.json",result)
    return 0 if result.get("G1") else 1
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("command",choices=("group","segment"));a.add_argument("root",type=pathlib.Path);a.add_argument("arm",nargs="?");a.add_argument("end",nargs="?",type=int);a.add_argument("--budget",type=float,default=600);x=a.parse_args()
    if x.command=="segment":segment(x.arm,x.root.resolve(),x.end)
    else:sys.exit(grouped(x.root.resolve(),min(x.budget,600)))
