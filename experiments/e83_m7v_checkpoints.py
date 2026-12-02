"""M7V: prospectively fixed phase checkpoints, native restart, no law change."""
import io,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
import e83_m7r_recovery as r
from e83_m7_roof3d import setup,outputs,material,parse,analyze,EDGES
from e83_m4a_bpm import execute,req,sha,write
END=6000
CHECKPOINTS=(200,350)
def suffix_at(d,start):
    # Reuse unchanged M7R analysis, with explicit timeline instead of its A special case.
    r.START=start
    return r.suffix(d)
def slice_series(a,step):
    ix=np.flatnonzero(a["step"]==step)
    req(len(ix)==1,"checkpoint timeline")
    return {k:v[int(ix[0]):] for k,v in a.items() if isinstance(v,np.ndarray)}
def same_setup(d,a,step):
    sx=parse(d/"setup-state.dump");se=parse(d/"setup-bonds.dump",True)
    return bool(set(sx)==set(se)=={step} and np.array_equal(sx[step][:,0:8],a["atoms"][0,:,0:8]) and np.array_equal(sx[step][:,11],a["atoms"][0,:,11]) and np.array_equal(se[step],a["edges"][0]) and np.max(np.abs(sx[step][:,8:11]-a["atoms"][0,:,8:11]))<=1e-10)
def main(out):
    out.mkdir();t=time.perf_counter();q={"experiment":"E8.3-M7V","gates":{},"cases":{}}
    try:
        zm=r.verify("E83M7","e83m7-roof.zip","4ff62a421655f0b3f2195b4c5635850e30199264be7b05c17c2627ec9516edc4",53,"e83m7-comparison.json")
        r.verify("E83M7R","e83m7r-restart.zip","e4b55f08111173cb63b1e39cf16d8b6890ed12cff51a4620b2538c5df148f8b2",39,"e83m7r/result.json")
        c=json.loads((r.P/"E83M7R/corrected_evaluation.json").read_text())
        diag=json.loads((r.P/"E83M7R/archive_retry_diagnostic.json").read_text())
        req(c["status"]=="passed_limited" and len(c["gates"])==12 and all(c["gates"].values()) and diag["strict_metrics_equal"] and diag["raw_arrays_equal"] and diag["new_physics_steps"]==0,"M7R corrected")
        d=out/"weak";d.mkdir();(d/"material.data").write_text(material())
        cmd=setup(.2,.005,True)+r.refs()+"run 200\nwrite_restart step200.restart\nrun 150\nwrite_restart step350.restart\nrun 2650\nwrite_restart step3000.restart\nrun 3000\n"
        elapsed=execute(d,cmd);q["producer"]=analyze(d,.2,.005,True,elapsed);a=suffix_at(d,0)
        q["gates"]["producer_physics"]=len(q["producer"]["gates"])==12 and all(q["producer"]["gates"].values())
        q["gates"]["producer_reference"]=a["summary"]["max_r0_error"]<=1e-12
        q["producer_reference"]=a["summary"]
        q["checkpoint3000_sha256"]=sha(d/"step3000.restart")
        q["checkpoint3000_matches_original"]=q["checkpoint3000_sha256"]=="d6a6931b51e4b0efa91f5fe2d70c97cc94d069073d6ba8da1aaa071f64eb92dc"
        with zipfile.ZipFile(zm) as z,np.load(io.BytesIO(z.read("e83m7-producer/weak/series.npz")),allow_pickle=False) as old:
            hist={"topology_exact":bool(np.array_equal(old["edges"],a["edges"])),"max_posvel_error":float(np.max(np.abs(old["atoms"][:,:,2:8]-a["atoms"][:,:,2:8])))}
        q["historical"]=hist;q["gates"]["historical"]=hist["topology_exact"] and hist["max_posvel_error"]<=1e-10
        init={step:slice_series(a,step) for step in CHECKPOINTS}
        q["gates"]["phase_coverage"]=bool(init[200]["edges"][0].sum()==len(EDGES) and init[350]["edges"][0].sum()<len(EDGES) and init[350]["edges"][0].sum()>a["edges"][-1].sum())
        for step in CHECKPOINTS:
            pre=init[step];p=d/f"step{step}.restart";digest=sha(p)
            q["cases"][str(step)]={"checkpoint_sha256":digest,"initial_bonds":int(pre["edges"][0].sum()),"final_producer_bonds":int(pre["edges"][-1].sum())}
            row=q["cases"][str(step)]
            bad=out/f"corrupt{step}.restart";raw=bytearray(p.read_bytes());raw[len(raw)//2]^=1;bad.write_bytes(raw)
            q["gates"][f"{step}_corrupt_rejected"]=sha(bad)!=digest
            for name in ("B","C"):
                dst=out/f"{name}{step}";dst.mkdir();f=dst/"input.restart";f.write_bytes(p.read_bytes());req(sha(f)==digest,"input digest")
                cmd=r.restart(f)+outputs(.2,True)+r.refs()
                if name=="C":
                    cmd=cmd.replace("state.dump","setup-state.dump").replace("bonds.dump","setup-bonds.dump").replace("refs.dump","setup-refs.dump")
                    cmd+="run 0\nundump state\nundump topology\nundump references\ndump state all custom 10 state.dump id mass x y z vx vy vz fx fy fz c_live\ndump_modify state sort id format float %.17g\ndump topology all local 10 bonds.dump c_edges[1] c_edges[2] c_edges[3]\ndump references all local 10 refs.dump c_edges[1] c_edges[2] c_ref[1] c_ref[2]\ndump_modify references format float %.17g\n"
                cmd+=f"run {END-step}"+(" pre yes" if name=="C" else "")+"\n"
                elapsed=execute(dst,cmd);b=suffix_at(dst,step);delta=r.cmp(pre,b)
                row[name]={"summary":b["summary"],"comparison":delta,"wall_s":elapsed}
                if name=="C":
                    q["gates"].update({f"{step}_zero_step":same_setup(dst,pre,step),f"{step}_reference":b["summary"]["max_r0_error"]<=1e-12,f"{step}_topology":delta["topology_exact"],f"{step}_trajectory":delta["max_position_velocity_error"]<=1e-10,f"{step}_energy_momentum":delta["max_energy_error"]<=1e-9 and delta["max_momentum_error"]<=1e-9})
        q["gates"]={k:bool(v) for k,v in q["gates"].items()};req(len(q["gates"])==16,"gate count")
        q["status"]="passed_limited" if all(q["gates"].values()) else "negative_or_inconclusive"
    except Exception as e:
        traceback.print_exc();q.update(status="instrument_or_runtime_failure",error=repr(e))
    q["wall_s"]=time.perf_counter()-t;q["peak_child_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(out/"result.json",q);print("WORLD_E83M7V_JSON "+json.dumps(q,sort_keys=True,allow_nan=False),flush=True);return int(q["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1]).resolve()))
