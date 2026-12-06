// Reproduce P5RB conditional scale screen; pass retained P4RJ cells.csv, output JSON.
import fs from "node:fs";
const lines=fs.readFileSync(process.argv[2],"utf8").trim().split(/\r?\n/),header=lines.shift().split(",");
const A=4,phi=.4,exp=1/.6,w=.0001,star=.1,Y=31557600,ts=[.1,48,240];
const d=(h,t,w0=w)=>star/exp*Math.log1p(exp*w0*Math.exp(-h/star)*(t/Y)/star);
const groups={},bare=ts.map(t=>({seconds:t,rock_m:d(0,t),relief_m:(exp-1)*d(0,t),mass_kg:A*2650*d(0,t),linear_bound:w*t/Y}));
let gates={monotonic:true,zero:true,bound:true,finite:true,groups:true},total=0;
for(const line of lines){const z=line.split(","),key=z[0]+"-"+z[1],id=Number(z[2]),V=Number(z[header.indexOf("V_m3")]),h=V/((1-phi)*A);
let g=groups[key]??={ids:new Set(),h_min:Infinity,h_max:0,results:ts.map(t=>({seconds:t,rock_min:Infinity,rock_max:0,relief_max:0,mass_kg:0,at_threshold:0}))};g.ids.add(id);g.h_min=Math.min(g.h_min,h);g.h_max=Math.max(g.h_max,h);let prev=0;
ts.forEach((t,i)=>{const v=d(h,t),dz=(exp-1)*v,m=A*2650*v,j=g.results[i];gates.monotonic&&=v>=prev&&v<=bare[i].rock_m;gates.zero&&=d(h,t,0)===0;gates.bound&&=v<=bare[i].linear_bound;gates.finite&&=Number.isFinite(v)&&v>=0&&Number.isFinite(h)&&h>=0;prev=v;j.rock_min=Math.min(j.rock_min,v);j.rock_max=Math.max(j.rock_max,v);j.relief_max=Math.max(j.relief_max,dz);j.mass_kg+=m;j.at_threshold+=Number(dz>=1e-4);total++});}
gates.groups=lines.length===2250&&Object.keys(groups).length===10&&Object.values(groups).every(g=>g.ids.size===225);
const out=Object.fromEntries(Object.entries(groups).map(([k,g])=>[k,{unique:g.ids.size,h_min:g.h_min,h_max:g.h_max,results:g.results}]));
const max48=Math.max(...Object.values(out).map(g=>g.results[1].relief_max));
console.log(JSON.stringify({gates,parameters:{A,phi,exp,w,star,Y,ts},evaluations:total,physical_advances:0,bare,groups:out,max48,H1_B:max48>=1e-4?"supported":"not_supported",ratio_to_territorial_scale:max48/1e-4,bare_years_for_1e4m:star/(exp*w)*Math.expm1(exp*(1e-4/(exp-1))/star)},null,2));
