"""One bounded campaign for the preregistered W11.3 question."""
import argparse,json,pathlib,subprocess,sys,time
import numpy as np
import wl_w111_campaign as w
import wl_w111_projection as p
import wl_w113_g0 as g
LIMITS={"C":(30,),"D":(600,1200)}
def gate():
    a=w.read(w.ROOT/"evidence/W11/W11_3/g0.json")
    s=w.read(w.ROOT/"evidence/W11/W11_3/screen.json")
    p.req(a["G0"] is True and a["physical_attempts"]==0 and s["status"]=="GO_design","preflight gate")
    g.audit_source()
    return a
def segment(arm,root,end):
    c,cli,op,ref,l=g.bind(arm)
    p.req(end in LIMITS[arm],"target")
    start=0 if end==LIMITS[arm][0] else LIMITS[arm][LIMITS[arm].index(end)-1]
    world=root/"world";metrics=root/"metrics"
    if not start:
        root.mkdir();metrics.mkdir();parent=root/"fresh.json"
        initial=c.initial()
        physical={**initial,"ledger":{k:v for k,v in initial["ledger"].items() if k not in ("gw_out","gw_out_J")}}
        w.check_cp(physical,"W9.3",0);w.save(parent,op.envelope(initial,l));op.create(parent,world,ref)
    st,_,_=op.recover(world,ref);p.req(st["epoch"]==start,"restart epoch")
    prior={x.name:w.sha(x.read_bytes()) for x in (world/"receipts").glob("*.json")}
    hist=w.indexes("W9.3");native=c.advance
    def wrapped(s,RBD,observed=False):
        n,row=native(s,RBD,observed=observed);k=n["epoch"]
        p.req(row["before"]==p.digest(s) and row["owner"]==p.digest(n),"identity")
        q=np.asarray(row["gw_q_m2s"]);h=np.asarray(row["gw_h_before_m"]);active=c.GA.copy()
        if arm=="D":active[24]=True
        expected=-c.K*np.maximum(h[c.TAIL[active]],h[c.HEAD[active]])*(h[c.HEAD[active]]-h[c.TAIL[active]])/c.DX
        p.req(np.max(np.abs(q[active]-expected))<=1e-12 and np.all(q[~active]==0),"independent q")
        p.req(row["gravity"]["heat"]==0 and not row["gravity"]["transfers"],"wet gravity guard")
        m={"epoch":k,"row_sha256":w.sha(p.row_bytes(row)),"GDP_gross_m3":float(np.abs(q*c.DX*c.DT).sum()),"return_m3":float(sum(row["R_m3"])),"owner":row["owner"],"metrics":row["metrics"]}
        if arm=="D":
            export=-float(q[24])*c.DX*c.DT;energy=export*c.CW*(row["T_gw_K"][25]-c.TR)
            p.req(export>=0 and h[8]==row["gw_h_after_m"][8]==row["gw_endpoint_m_s"][8]==0,"drain halo")
            p.req(abs(n["ledger"]["gw_out"]-s["ledger"]["gw_out"]-export)<=1e-12 and abs(n["ledger"]["gw_out_J"]-s["ledger"]["gw_out_J"]-energy)<=.001,"ledger receipt")
            p.req(abs(row["metrics"]["gw_export_m3"]-export)<=1e-12 and abs(row["metrics"]["gw_export_J"]-energy)<=.001,"metrics export")
            m.update(export_m3=export,export_J=energy)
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
    import math
    C=w.read(w.cp("W9.3",1200))["state"];D=w.read(root/"D/CP1200.json")["state"]
    rows=[w.read(x) for x in sorted((root/"D/metrics").glob("*.json"))]
    p.req(len(rows)==1200,"population")
    sums={k:math.fsum(x[k] for x in rows) for k in ("export_m3","export_J","return_m3","GDP_gross_m3")}
    p.req(abs(sums["export_m3"]-D["ledger"]["gw_out"])<=1e-10 and abs(sums["export_J"]-D["ledger"]["gw_out_J"])<=.001,"aggregate receipts")
    M=w.read(w.ROOT/"evidence/W11/W11_3/screen.json")["M_m3"]
    def stock(s):return {k:math.fsum(s[k]) for k in ("U","S","H","E")}
    c,d=stock(C),stock(D);delta={k:d[k]-c[k] for k in c}
    gates={"export":sums["export_m3"]>=M,"lower_stock_reduction":-delta["S"]>=M}
    return {"G2":gates,"M_m3":M,"C_stocks":c,"D_stocks":d,"D_minus_C":delta,"D_totals":sums,"C_surface_export_m3":C["ledger"]["out"],"D_surface_export_m3":D["ledger"]["out"],"C_baseline":"archived CP1200; C30 exact same runner; not full concurrent control","status":"pass_drain_limited" if all(gates.values()) else "valid_negative_drain"}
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
    count=sum(w.read(x)["attempts"] for x in root.glob("*/attempts-*.json"));p.req(count<=1230,"attempt cap")
    if result.get("G1"):p.req(count==1230,"campaign population")
    result.update(attempts=count,completed=completed,campaign_s=time.monotonic()-start)
    w.save(root/"result.json",result)
    return 0 if result.get("G1") else 1
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("command",choices=("group","segment"));a.add_argument("root",type=pathlib.Path);a.add_argument("arm",nargs="?");a.add_argument("end",nargs="?",type=int);a.add_argument("--budget",type=float,default=600);x=a.parse_args()
    if x.command=="segment":segment(x.arm,x.root.resolve(),x.end)
    else:sys.exit(grouped(x.root.resolve(),min(x.budget,600)))
