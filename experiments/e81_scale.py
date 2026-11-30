"""E8.1: isolated scale adapters and bounded same-host benchmark; no new physics."""
import hashlib, io, json, pathlib, subprocess, sys, time, traceback, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
CASES=(("legacy",17,26061110),("adapter",17,26061110),("scale17",17,26061111),("scale32",32,26061111),("scale47",47,26061111))
STEPS=240
ARCH=ROOT/"evidence/P7/P72K"
ARCH_SHA="87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe"
def write(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n")
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def configure(n,seed,kind):
    import numpy as np
    from scipy.ndimage import gaussian_filter
    from landlab import RasterModelGrid,NodeStatus
    import p72k_integration as k
    import p6_horizon_r as b
    import p62_territory as t
    import p3_reciprocal as hydro
    import p3_pore as pore
    k.configure()
    mode=f"seed{seed}_live"
    if kind=="legacy":return k,b,mode,t.fractions
    core=(n-2)**2
    def grid():
        g=RasterModelGrid((n,n),xy_spacing=b.DX)
        g.set_closed_boundaries_at_grid_edges(True,True,True,True)
        g.status_at_node[n//2]=NodeStatus.FIXED_VALUE
        g.at_node["topographic__elevation"]=1.+.025*g.node_y+.003*g.node_x
        c=np.asarray(g.status_at_node)==NodeStatus.CORE
        ta=np.asarray(g.node_at_link_tail);hd=np.asarray(g.node_at_link_head)
        act=np.zeros(g.number_of_links,dtype=bool);act[g.active_links]=True
        bs=c[ta].astype(int)-c[hd].astype(int);bs[~act]=0
        req(c.sum()==core and np.count_nonzero(bs)==1 and bs[bs!=0][0]==-1,"topology")
        return g,c,act,ta,hd,bs
    def fractions(ds):
        return np.where(ds.core.values.astype(bool),np.where(ds.x.values<=b.DX*(n-1)/2,.25,.75),.5)
    def initial(m):
        req(m==mode,"mode")
        ds=t.old_initial("periodic");c=ds.core.values.astype(bool)
        noise=gaussian_filter(np.random.Generator(np.random.PCG64(seed)).standard_normal((n-2,n-2)),2.,mode="reflect").ravel()
        noise-=noise.mean();noise*=.04/np.max(np.abs(noise))
        ds.z0.values[c]+=noise
        ds.bedrock.values[c]=ds.z0.values[c]-.2
        ds.attrs.update(thermal_schema=k.SCHEMA if kind=="adapter" else "E8.1-G-v1",thermal_mode=m,terrain_seed=seed,terrain_amplitude_m=.04,terrain_nx=n,terrain_ny=n,**k.META)
        return ds
    def forcing(m,step):
        req(m==mode,"mode forcing")
        return tuple(x*(core/25) for x in t.old_total("periodic",min(step,240)))
    hydro.grid=pore.grid=b.grid=grid
    b.frac_initial=fractions
    k.initial=b.initial=initial
    k.MODES=b.MODES=(mode,)
    k.forcing_total=b.forcing_total=forcing
    return k,b,mode,fractions
def worker(kind,n,seed,out,deadline):
    import resource
    import numpy as np
    from p3_water import digest,sha
    start=time.monotonic();cpu=time.process_time()
    out.mkdir();rows=[];dur=[];snaps={};m=None;attempt=0
    rep={"case":kind,"n":n,"seed":seed,"status":"instrument_error","steps":0}
    try:
        k,b,mode,fractions=configure(n,seed,kind)
        req(b.DX==2. and b.A==4. and b.DT==.1,"profile")
        RBD=b.load_provider(out)
        ds=k.initial(mode);c=ds.core.values.astype(bool);z=1.+.025*ds.y.values+.003*ds.x.values
        core=(n-2)**2;delta=ds.z0.values-z
        req(digest(ds)==digest(k.initial(mode)),"generation")
        req(len(c)==n*n and int(c.sum())==core and len(ds.link)==2*n*(n-1),"shape")
        req(np.flatnonzero(ds.status.values==1).tolist()==[n//2],"outlet")
        req(np.array_equal(ds.z0.values[~c],z[~c]) and abs(delta[c].sum())<=1e-10 and abs(np.max(np.abs(delta[c]))-.04)<=1e-12,"terrain")
        req(np.max(np.abs(b.zphys(ds)-ds.z0.values))<=1e-12,"derived terrain")
        V=b.total(ds)
        req(np.allclose(V[c],.2*(1-b.PHI)*b.A,rtol=0,atol=1e-12) and np.all(V[~c]==0),"solid inventory")
        req(all(np.all(x[c]==.04*b.A) and np.all(x[~c]==0) for x in (ds.W.values,ds.H.values)),"water inventory")
        req(np.allclose(b.fraction(ds),fractions(ds),rtol=0,atol=1e-12),"composition")
        req(np.max(np.abs(b.temp(ds.E_sensible_J.values,b.capacity(V,ds.W.values,ds.H.values),c)[c]-300.))<=1e-12,"temperature")
        for step in range(1,STEPS+1):
            rr,sw=k.forcing_total(mode,step)
            r=sum(k.rate(mode,i)*b.DT*b.A*core for i in range(1,step+1))
            s=sum(.8*600*b.A*b.DT*core for i in range(1,step+1) if k.sun(mode,i))
            req(abs(rr-r)<=1e-10 and abs(sw-s)<=1e-6,"forcing")
        k.validate(ds,0);m=k.Candidate(ds,RBD);b.observe(m.ds)
        rep.update(nodes=len(c),links=len(ds.link),core=core,area_m2=core*b.A,setup_s=time.monotonic()-start)
        st=time.monotonic();snaps["0"]=b.snap(m.ds,out/"step0000.nc");serial=time.monotonic()-st
        rep["status"]="budget"
        for step in range(1,STEPS+1):
            if time.monotonic()>=deadline:break
            attempt=step
            st=time.monotonic()
            try:row,_=m.advance(step)
            except Exception as e:
                rep["status"]="guard_or_runtime_failure";rep["error"]=repr(e);traceback.print_exc();break
            dur.append(time.monotonic()-st);rows.append(row)
            if step in (120,240):
                st=time.monotonic();b.observe(m.ds);snaps[str(step)]=b.snap(m.ds,out/f"step{step:04d}.nc");serial+=time.monotonic()-st
        if len(rows)==STEPS:
            a=m.ds.attrs
            mm={"max_dz_m":float(np.max(np.abs(b.zphys(m.ds)-m.ds.z0.values))),"fine_change":float(np.max(np.abs(b.fraction(m.ds)-fractions(m.ds))))}
            rep["measures"]=mm
            rep["status"]="passed" if mm["max_dz_m"]>1e-4 and mm["fine_change"]>1e-5 and all(a[x]>0 for x in ("infiltration","erosion","vapor_kg","out")) else "evolution_gate_failed"
        elif str(int(m.ds.attrs["step"])) not in snaps:
            st=time.monotonic();snaps["last_valid"]=b.snap(m.ds,out/"last_valid.nc");serial+=time.monotonic()-st
        st=time.monotonic();b.series(rows,out/"series.npz")
        if dur:np.save(out/"step_seconds.npy",np.array(dur),allow_pickle=False)
        serial+=time.monotonic()-st
        rep["serialization_s"]=serial
    except Exception as e:
        rep["status"]="instrument_error";rep["error"]=repr(e);traceback.print_exc()
        if m is not None:
            try:snaps["last_valid"]=b.snap(m.ds,out/"last_valid.nc")
            except Exception:traceback.print_exc()
        if rows:b.series(rows,out/"series.npz")
    rep.update(steps=len(rows),attempted_step=attempt,snapshots=snaps,wall_s=time.monotonic()-start,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:rep.update(last=rows[-1],max_residuals={x:max(abs(row[x]) for row in rows) for x in ("class_res","solid_res","water_res","energy_res","max_energy_op")},limited_steps=sum(row["limited_nodes"]>0 for row in rows))
    if dur:rep.update(step_median_s=float(np.median(dur)),step_p95_s=float(np.percentile(dur,95)))
    rep["outputs"]={p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in out.iterdir() if p.is_file()}
    write(out/"result.json",rep)
    return 0 if rep["status"] in ("passed","budget") else 1
def archived_prefix():
    import numpy as np
    p=ARCH/"p72k-integration.zip";manifest=json.loads((ARCH/"archive_manifest.json").read_text())
    req(p.stat().st_size==925119 and hashlib.sha256(p.read_bytes()).hexdigest()==ARCH_SHA and manifest["zip_sha256"]==ARCH_SHA,"archive")
    with zipfile.ZipFile(p) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==43 and set(names)==set(manifest["members"]),"archive members")
        for name,meta in manifest["members"].items():
            raw=z.read(name);req(len(raw)==meta["bytes"] and hashlib.sha256(raw).hexdigest()==meta["sha256"],"archive member "+name)
        for a,b in (("reference/result.json","readback.json"),("consumer/seed26061110_live/result.json","restart.json"),("compare.json","comparison.json")):
            req(json.loads(z.read(a))==json.loads((ARCH/b).read_text()),"archive report "+a)
        old=json.loads(z.read("reference/result.json"))
        req(not old["failed_preregistered_gates"],"prior gates")
        mode="seed26061110_live";snap=old["cases"][mode]["snapshots"]["240"]["owner_sha"]
        req(snap=="f9145811f1ba774d2f46a12d822ce0f0eede9bee962abee5ff0abb68c4cee68c","prior owner")
        with np.load(io.BytesIO(z.read("reference/"+mode+"/series.npz")),allow_pickle=False) as a:
            prefix={x:a[x][:STEPS].copy() for x in a.files}
        req(len(prefix["owner_sha"])==STEPS and prefix["owner_sha"][-1]==snap,"prior prefix")
        return prefix
def compare_series(path,prefix):
    import numpy as np
    with np.load(path,allow_pickle=False) as a:
        return set(a.files)==set(prefix) and all(np.array_equal(a[x],prefix[x]) for x in a.files)
def run(out,budget=240.):
    import numpy as np
    out.mkdir();start=time.monotonic();budget=min(240.,max(0.,budget));hard=start+budget;soft=hard-20
    rep={"experiment":"E8.1","cases":{},"status":"instrument_error","archive_sha256":ARCH_SHA,"budget_s":budget}
    try:
        prefix=archived_prefix();rep["archive_verified"]=True
        for kind,n,seed in CASES:
            if soft-time.monotonic()<15:
                rep["status"]="budget";break
            work=out/("work-"+kind);work.mkdir()
            for name in ("research","evidence"):(work/name).symlink_to(ROOT/name,target_is_directory=True)
            dest=out/kind
            cmd=[sys.executable,str(pathlib.Path(__file__).resolve()),"worker",kind,str(n),str(seed),str(dest),str(soft)]
            started=time.monotonic()
            with (out/(kind+".log")).open("w") as log:
                try:proc=subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT,timeout=max(.01,hard-time.monotonic()))
                except subprocess.TimeoutExpired:
                    rep["status"]="budget_hard_timeout";rep["timeout_case"]=kind;break
            if not (dest/"result.json").exists():
                rep["status"]="instrument_error";rep["missing_report"]=kind;break
            r=json.loads((dest/"result.json").read_text());r["process_wall_s"]=time.monotonic()-started;rep["cases"][kind]=r
            if proc.returncode!=0 or r["status"]!="passed":
                rep["status"]=r["status"];break
            if kind=="legacy":
                with np.load(dest/"series.npz",allow_pickle=False) as a:
                    rep["archive_owner_prefix_exact"]=bool(np.array_equal(a["owner_sha"],prefix["owner_sha"]))
                rep["archive_full_prefix_exact"]=bool(compare_series(dest/"series.npz",prefix))
            if kind=="adapter":
                orig=rep["cases"]["legacy"]
                with np.load(out/"legacy"/"series.npz",allow_pickle=False) as a:ref={x:a[x].copy() for x in a.files}
                exact=compare_series(dest/"series.npz",ref) and all(orig["snapshots"][s]["owner_sha"]==r["snapshots"][s]["owner_sha"] for s in ("0","240"))
                rep["same_host_regression_exact"]=bool(exact)
                if not exact:rep["status"]="adapter_regression_failed";break
        else:rep["status"]="passed"
    except Exception as e:
        traceback.print_exc();rep.update(status="instrument_error",error=repr(e))
    rep["wall_s"]=time.monotonic()-start
    write(out/"summary.json",rep)
    print("WORLD_E81_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    return 0 if rep["status"] in ("passed","budget") else 1
if __name__=="__main__":
    if sys.argv[1]=="worker":
        _,_,kind,n,seed,dest,deadline=sys.argv
        raise SystemExit(worker(kind,int(n),int(seed),pathlib.Path(dest),float(deadline)))
    if sys.argv[1]=="run":raise SystemExit(run(pathlib.Path(sys.argv[2]).resolve(),float(sys.argv[3]) if len(sys.argv)>3 else 240.))
    raise SystemExit("unknown command")
