"""WorldLab v0: one local entrypoint; no new physical law or mutable observer."""
import argparse, html, json, os, pathlib, sys, tempfile, time
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"experiments"))
# Historical numerical settings; must precede NumPy/Landlab import.
for key,value in {"NPY_DISABLE_CPU_FEATURES":"X86_V3,X86_V4,AVX512_ICL,AVX512_SPR","OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}.items():
    os.environ[key]=value
import numpy as np
import wl_w113_g0 as g
import wl_w111_campaign as w
import wl_w111_projection as p
HORIZON={"C":2400,"D":1200}
def bind(arm):
    g.audit_source()
    return g.bind(arm)
def init(world,arm):
    c,cli,op,ref,law=bind(arm)
    world.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        parent=pathlib.Path(td)/"parent.json"
        w.save(parent,op.envelope(c.initial(),law));op.create(parent,world,ref)
    report=cli.inspect(c.initial());report.update(arm=arm,validated_horizon_ticks=HORIZON[arm]);return report
def opened(world):
    meta=w.read(world/"checkpoint.json")
    arm=meta["law"]["drain"]["arm"]
    p.req(arm in HORIZON,"unknown scenario")
    c,cli,op,ref,law=bind(arm)
    st,_=cli.load(world/"checkpoint.json",ref)
    return arm,c,cli,op,ref,st
def advance(world,steps,verify):
    arm,c,cli,op,ref,st=opened(world)
    p.req(1<=steps<=600 and st["epoch"]+steps<=HORIZON[arm],"step limit (1–600 per call, validated horizon C2400/D1200)")
    if verify:
        p.req(arm=="C","historical comparison only for C")
        oracle=w.indexes("W9.3");native=c.advance
        def checked(s,RBD,observed=False):
            n,row=native(s,RBD,observed=observed)
            p.req(w.sha(p.row_bytes(p.row(row,s,"W9.3")))==oracle[n["epoch"]],"historical row divergence")
            return n,row
        c.advance=checked
    target=st["epoch"]+steps
    start=time.monotonic()
    # Separate receipt of attempts; unique filename per operational call.
    with tempfile.TemporaryDirectory() as td:
        result=op.run(world,target,ref,pathlib.Path(td)/"attempts.json",False,observed=True)
    result.update(steps=steps,wall_seconds=time.monotonic()-start,verified_historical=verify,arm=arm,validated_horizon_ticks=HORIZON[arm])
    return result
def view(world,out=None):
    before=(world/"checkpoint.json").read_bytes()
    arm,c,cli,op,ref,st=opened(world)
    report=cli.inspect(st);report.update(arm=arm,validated_horizon_ticks=HORIZON[arm])
    if out:
        p.req(not out.is_relative_to(world),"viewer must be outside world")
        p.req(not out.exists() or out.is_file(),"viewer output")
        export(out,c,st,report)
    p.req((world/"checkpoint.json").read_bytes()==before,"observation changed checkpoint")
    return report
def export(out,c,st,report):
    Mu,Ms,U,S,H,E,q,hl,T,_=c.validate(st)
    core=c.C
    z=c.z(Mu,Ms)
    z0=c.Z0[core];low=float(z0.min());high=float(z0.max())
    layers=[
      ("Relieve","m",z,low,max(low+.001,high),("#d7e6ba","#79513a")),
      ("Agua superficial","m",H/c.A,0,.08,("#edf5f5","#075aa8")),
      ("Agua subterránea","m³/m²",S/c.A,0,1.,("#f3eed9","#125b7b")),
      ("Temperatura","K",T,290.,310.,("#2879a6","#d96639")),
      ("Sedimento fino (fracción)","",np.divide(Ms[:,1],Ms.sum(1),out=np.zeros(c.N),where=core),0.,1.,("#e7d1ab","#8a4631")),
      ("Cambio de relieve","m",z-c.Z0,-.02,.02,("#2768ab","#da6a32"))]
    def color(v,lo,hi,cols):
        f=float(np.clip((v-lo)/(hi-lo),0,1))
        a,b=([int(s[i:i+2],16) for i in (1,3,5)] for s in cols)
        return "#"+"".join(f"{round(x+(y-x)*f):02x}" for x,y in zip(a,b))
    def panel(spec):
        name,unit,values,lo,hi,cols=spec
        values=np.asarray(values);tiles=[]
        for i in range(15,0,-1):
            for j in range(1,16):
                idx=i*17+j;v=float(values[idx])
                tiles.append(f'<span style="background:{color(v,lo,hi,cols)}" title="Celda {idx}: {v:.6g} {unit}"></span>')
        return f'<section><h2>{name}</h2><div class="map">{"".join(tiles)}</div><div class="legend" style="background:linear-gradient(90deg,{cols[0]},{cols[1]})"></div><div class="bounds"><span>{lo:.4g} {unit}</span><span>{hi:.4g} {unit}</span></div><p>Rango observado: {values[core].min():.5g} — {values[core].max():.5g} {unit}</p></section>'
    ledger=st["ledger"]
    metrics=[("Agua superficial",f"{report['water_m3']['surface']:.3f} m³"),("Agua subterránea",f"{report['water_m3']['lower']:.3f} m³"),("Agua capa superior",f"{report['water_m3']['upper']:.3f} m³"),("Lluvia acumulada",f"{ledger['rain']:.3f} m³"),("Salida superficial",f"{ledger['out']:.3f} m³"),("Salida subterránea",f"{ledger.get('gw_out',0):.3f} m³")]
    cards="".join(f"<div><small>{label}</small><strong>{val}</strong></div>" for label,val in metrics)
    rows="".join(f"<tr><td>{html.escape(str(k))}</td><td>{float(v):.8g}</td></tr>" for k,v in report["residuals"].items())
    doc=f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WorldLab • {st['epoch']}</title><style>
*{{box-sizing:border-box}}body{{margin:auto;max-width:1160px;padding:32px 20px;font:15px system-ui;color:#dce7e7;background:#111c21}}
header{{border-bottom:1px solid #405359;padding-bottom:20px}}h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:16px;margin:0 0 14px}}p,small{{color:#a7bbc0}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:22px 0}}.cards div,section{{background:#203038;border:1px solid #3c5059;border-radius:10px;padding:16px}}strong{{display:block;font-size:19px;margin-top:6px}}.maps{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}}.map{{display:grid;grid-template-columns:repeat(15,1fr);aspect-ratio:1;gap:1px;background:#142329}}.map span{{display:block}}.legend{{height:8px;margin-top:12px;border-radius:8px}}.bounds{{display:flex;justify-content:space-between;font-size:12px;color:#a7bbc0;margin-top:4px}}table{{width:100%;border-collapse:collapse}}td{{border-bottom:1px solid #405359;padding:6px}}code{{overflow-wrap:anywhere}}footer{{margin-top:20px;color:#a7bbc0}}@media(max-width:500px){{body{{padding:18px 12px}}}}
</style></head><body><header><h1>WorldLab · terreno físico</h1><p>Época {st['epoch']} / {report['validated_horizon_ticks']} · {report['nominal_time_s']:.1f} s simulados · 30 × 30 m · malla 15 × 15 · drenaje {'abierto' if c.DRAIN else 'cerrado'}</p></header><div class="cards">{cards}</div><main class="maps">{''.join(panel(x) for x in layers)}</main><h2 style="margin-top:24px">Balances residuales</h2><table>{rows}</table><footer>Lectura estática del checkpoint físico; paletas fijas, extremos saturados. No controla reloj ni altera stocks. No representa una geofísica calibrada.<p>Identidad: <code>{report['owner']}</code></p></footer></body></html>"""
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=out.parent,delete=False) as f:
        tmp=pathlib.Path(f.name);f.write(doc)
    try:os.replace(tmp,out)
    finally:tmp.unlink(missing_ok=True)
def main():
    a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest="cmd",required=True)
    i=sub.add_parser("init");i.add_argument("world",type=pathlib.Path);i.add_argument("--drain",action="store_true")
    r=sub.add_parser("advance");r.add_argument("world",type=pathlib.Path);r.add_argument("--steps",type=int,default=30);r.add_argument("--verify-reference",action="store_true")
    v=sub.add_parser("inspect");v.add_argument("world",type=pathlib.Path)
    v=sub.add_parser("view");v.add_argument("world",type=pathlib.Path);v.add_argument("output",type=pathlib.Path)
    args=a.parse_args();world=args.world.resolve();out=args.output.resolve() if args.cmd=="view" else None;os.chdir(ROOT)
    try:
        if args.cmd=="init":report=init(world,"D" if args.drain else "C")
        elif args.cmd=="advance":report=advance(world,args.steps,args.verify_reference)
        else:report=view(world,out)
        print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    except (ValueError,AssertionError,OSError,KeyError) as err:
        print(f"WorldLab: {err}",file=sys.stderr);return 2
    return 0
if __name__=="__main__":sys.exit(main())
