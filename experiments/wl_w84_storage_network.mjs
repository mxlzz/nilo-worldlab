// W8.4 preregistered isolated hydraulic storage network; Node ES module. No external solver.
function req(ok,msg){if(!ok)throw Error(msg)}

function sum(x){return x.reduce((a,v)=>a+v,0)}

function energy(g,v){return 9810*sum(v.map((x,i)=>g.z[i]*x+x*x/2))}

function geom(name){
 const columns=name==="U"?Array.from({length:6},()=>[0,0,0,0]):[[0,0,.2,.2],name==="A"?[0,0,.2,.2]:[.2,.2,0,0],[0,.2,.2,0],[0,0,0,0],[.4,.4,.4,.4],[.4,.4,.4,.4]];
 const stages=name==="U"?Array(6).fill(.1):[.15,.025,.025,0,.4,.4];
 const z=columns.flat(),groups=columns.map((_,c)=>Array.from({length:4},(_,r)=>4*c+r)),edges=[];
 for(let c=0;c<6;c++)for(let r=0;r<4;r++){const i=4*c+r;if(r<3)edges.push([i,i+1]);if(c<5)edges.push([i,i+4]);}
 const init=z.map((b,i)=>Math.max(0,stages[Math.floor(i/4)]-b));
 req(edges.length===38&&new Set(edges.map(e=>e.join(":"))).size===38,"D4");
 return {name,z,groups,edges,init,area:1,dt:.1,K:.1,rho:1000,g:9.81};
}

function lift(z,V){
 req(Number.isFinite(V)&&V>=0,"volume");
 if(V===0)return z.map(()=>0);
 const sorted=[...z].sort((a,b)=>a-b);let n=1,bed=sorted[0],eta=V+bed;
 while(n<sorted.length&&eta>sorted[n]){bed+=sorted[n];n++;eta=(V+bed)/n;}
 const x=z.map(b=>Math.max(0,eta-b));const residual=V-sum(x);
 req(Math.abs(residual)<=1e-12,"inverse volume");const j=x.findLastIndex(v=>v>0);req(j>=0&&x[j]+residual>=0,"inverse wet");x[j]+=residual;
 return x;
}

function eligible(z,v){
 const q=lift(z,sum(v)),err=Math.max(...q.map((x,i)=>Math.abs(x-v[i]))),wet=v.map((x,i)=>x>0?i:-1).filter(i=>i>=0);
 return {ok:err<=1e-12&&(wet.length===0||wet.at(-1)-wet[0]+1===wet.length),err,connected:wet.length===0||wet.at(-1)-wet[0]+1===wet.length};
}

function project(g,s){
 const v=[];for(let c=0;c<6;c++){const p=s.parts[c],z=g.z.slice(4*c,4*c+4);v.push(...(p.mode==="coarse"?lift(z,p.V):p.V));}return v;
}

function validate(g,s){
 req(["F","H","C"].includes(s.mode)&&Number.isInteger(s.epoch)&&s.epoch>=0&&s.epoch<=100&&s.parts.length===6&&s.parts.every(p=>p.mode==="coarse"?typeof p.V==="number"&&Number.isFinite(p.V)&&p.V>=0:p.mode==="local"&&Array.isArray(p.V)&&p.V.length===4&&p.V.every(v=>Number.isFinite(v)&&v>=0)),"checkpoint shape/stock");
 req(["D","projectionD","cross","artificial","E0","V0"].every(k=>Number.isFinite(s[k])),"checkpoint ledger");const v=project(g,s);req(v.length===24&&v.every(x=>Number.isFinite(x)&&x>=0)&&Math.abs(sum(v)-s.V0)<=1e-12&&Math.abs(energy(g,v)+s.D+s.projectionD-s.E0)<=1e-8,"checkpoint balance");
 if(s.mode==="F")req(s.parts.every(p=>p.mode==="local"),"fine owner");if(s.mode==="C")req(s.parts.every(p=>p.mode==="coarse"),"coarse owner");
 if(s.mode==="H")for(let c=0;c<6;c++)if(s.parts[c].mode==="coarse")req(eligible(g.z.slice(c*4,c*4+4),v.slice(c*4,c*4+4)).ok,"coarse causal integrity");
 return v;
}

function initial(g,mode){
 const parts=g.groups.map((_,c)=>{const z=g.z.slice(c*4,c*4+4),v=g.init.slice(c*4,c*4+4);return mode==="C"||mode==="H"&&eligible(z,v).ok?{mode:"coarse",V:sum(v)}:{mode:"local",V:v};});
 const s={epoch:0,mode,parts,D:0,projectionD:0,cross:0,artificial:0,E0:energy(g,g.init),V0:sum(g.init)};validate(g,s);return s;
}

function advance(g,s){
 const before=validate(g,s),eta=before.map((v,i)=>g.z[i]+v),delta=Array(24).fill(0),out=Array(24).fill(0),Q=[];
 for(const [i,j] of g.edges){const sill=Math.max(g.z[i],g.z[j]),q=g.K*(Math.max(eta[i]-sill,0)-Math.max(eta[j]-sill,0)),f=g.dt*q;Q.push(q);delta[i]-=f;delta[j]+=f;out[f>=0?i:j]+=Math.abs(f);}
 req(out.every((v,i)=>v<=before[i]+1e-12),"donor");
 const trial=before.map((v,i)=>v+delta[i]);req(trial.every(v=>Number.isFinite(v)&&v>=0),"negative trial");
 const nextEta=trial.map((v,i)=>g.z[i]+v);
 const diss=g.edges.map(([i,j],k)=>9810*g.dt*Q[k]*((eta[i]+nextEta[i]-eta[j]-nextEta[j])/2));
 req(diss.every(x=>x>=-1e-10),"negative dissipation");
 req(Math.abs(energy(g,trial)+sum(diss)-energy(g,before))<=1e-8&&Math.abs(sum(trial)-sum(before))<=1e-12,"step balance");
 const events=[],parts=s.parts.map((p,c)=>{
  const z=g.z.slice(4*c,4*c+4),v=trial.slice(4*c,4*c+4);
  if(p.mode==="local")return {mode:"local",V:v};
  const test=eligible(z,v);
  if(s.mode==="H"&&!test.ok){events.push({group:c,epoch:s.epoch+1,reason:test.connected?"nonuniform_stage":"disconnected_wet",projection_error_m3:test.err});return {mode:"local",V:v};}
  return {mode:"coarse",V:sum(v)};
 });
 const ns={...s,parts,epoch:s.epoch+1,D:s.D+sum(diss),cross:s.cross+sum(g.edges.map(([i,j],k)=>i<4&&j>=4?g.dt*Q[k]:0))};
 const v=project(g,ns),redistribution=sum(v.map((x,i)=>Math.abs(x-trial[i]))),pd=energy(g,trial)-energy(g,v);
 ns.projectionD+=pd;ns.artificial+=redistribution;
 req(s.mode==="C"||Math.max(...v.map((x,i)=>Math.abs(x-trial[i])))<=1e-12,"causal projection");
 req(Math.abs(sum(v)-s.V0)<=1e-12&&Math.abs(energy(g,v)+ns.D+ns.projectionD-s.E0)<=1e-8,"committed ledger");
 if(s.mode!=="C")req(Math.abs(energy(g,v)+ns.D-s.E0)<=1e-8,"physical energy");
 validate(g,ns);
 return {state:ns,row:{epoch:ns.epoch,V:v,Q,events,modes:parts.map(p=>p.mode),stored:sum(parts.map(p=>p.mode==="coarse"?1:4)),cross:ns.cross,D:ns.D,projectionD:ns.projectionD,redistribution,energy:energy(g,v),massResidual:sum(v)-s.V0,energyResidual:energy(g,v)+ns.D+ns.projectionD-s.E0}};
}

function fixtures(){
 req(JSON.stringify(lift([0,.2],0))==="[0,0]","dry");req(JSON.stringify(lift([0,0],.2))==="[0.1,0.1]","flat");req(Math.abs(lift([0,.2],.3)[0]-.25)<1e-12&&Math.abs(lift([0,.2],.3)[1]-.05)<1e-12,"uneven");
 req(!eligible([0,.2,.2,0],[.025,0,0,.025]).ok,"disconnected same stage");req(!eligible([0,0,0,0],[.1,.2,0,0]).ok,"nonuniform rejection");req(eligible([0,0,.2,.2],[.1,.1,0,0]).ok,"connected");
 const a=geom("A"),b=geom("B");req(a.groups.every((_,c)=>JSON.stringify(a.z.slice(c*4,c*4+4).sort())===JSON.stringify(b.z.slice(c*4,c*4+4).sort()))&&Math.abs(sum(a.init)-sum(b.init))<=1e-12,"matched terrain");return true;
}

function run(g,mode,record,cap){
 let s=initial(g,mode);const first=JSON.parse(JSON.stringify(s)),rows=record.rows;let checkpoint=null;
 for(let k=0;k<100;k++){req(++cap.count<=900,"attempt cap");const r=advance(g,s);s=r.state;rows.push(r.row);if(s.epoch===50)checkpoint=JSON.parse(JSON.stringify({geometry:g,state:s}));}
 record.initial=first;record.final=s;record.checkpoint=checkpoint;
 if(mode==="H"&&g.name!=="U"){
  const source=JSON.stringify(checkpoint),cp=JSON.parse(source);let rs=cp.state;
  const snapshot=JSON.stringify(rs);project(cp.geometry,rs);req(snapshot===JSON.stringify(rs),"query mutation");
  const corrupt=JSON.parse(source);corrupt.state.parts[0]={mode:"coarse",V:-1};let rejected=false;try{validate(corrupt.geometry,corrupt.state)}catch(e){rejected=true}req(rejected,"negative stock rejection");
  record.replay=[];for(let k=50;k<100;k++){req(++cap.count<=900,"attempt cap");const r=advance(cp.geometry,rs);rs=r.state;record.replay.push(r.row);req(JSON.stringify(r.row)===JSON.stringify(rows[k]),"restart row");}
  req(JSON.stringify(rs)===JSON.stringify(s),"restart final");
 }
 return record;
}

function campaign(){
 const cap={count:0},data={},summary={status:"inconclusive",G0:false,G1:false,G2:false,G3:false,physical_law:"isolated overdamped hydraulic storage network",worldlab_territorial_advances:0,ci_jobs:0,paid_cost:0};
 try{
  fixtures();summary.G0=true;
  for(const name of ["A","B","U"]){const g=geom(name);data[name]={geometry:g};for(const mode of ["F","H"]){data[name][mode]={rows:[]};run(g,mode,data[name][mode],cap);}}
  summary.comparisons={};
  for(const name of ["A","B","U"]){const a=data[name].F,b=data[name].H;const err=Math.max(...a.rows.flatMap((r,k)=>r.V.map((v,i)=>Math.abs(v-b.rows[k].V[i])))),cross=Math.max(...a.rows.map((r,k)=>Math.abs(r.cross-b.rows[k].cross))),energyErr=Math.abs(a.rows.at(-1).energy-b.rows.at(-1).energy),events=b.rows.flatMap(r=>r.events),mean=(sum(b.rows.map(r=>r.stored))+sum(b.initial.parts.map(p=>p.mode==="coarse"?1:4)))/101;
   req(err<=1e-11&&cross<=1e-10&&energyErr<=1e-8,"F/H fidelity "+name);
   summary.comparisons[name]={F_final_cross_m3:a.final.cross,H_final_cross_m3:b.final.cross,max_V_error_m3:err,max_cross_error_m3:cross,energy_error_J:energyErr,promotions:events,mean_stored_scalars:mean,stored_ratio:mean/24,initial_stored:sum(b.initial.parts.map(p=>p.mode==="coarse"?1:4)),final_stored:b.rows.at(-1).stored,max_mass_residual_m3:Math.max(...b.rows.map(r=>Math.abs(r.massResidual))),max_ledger_residual_J:Math.max(...b.rows.map(r=>Math.abs(r.energyResidual))),fine_max_mass_residual_m3:Math.max(...a.rows.map(r=>Math.abs(r.massResidual))),fine_max_ledger_residual_J:Math.max(...a.rows.map(r=>Math.abs(r.energyResidual)))};
  }
  const c=summary.comparisons;req(c.A.F_final_cross_m3-c.B.F_final_cross_m3>=.01&&Math.abs(c.B.F_final_cross_m3)<=1e-12,"connectivity contrast");req(data.U.F.rows.every(r=>r.Q.every(q=>q===0)&&r.V.every((v,i)=>v===data.U.geometry.init[i]))&&c.U.promotions.length===0,"uniform stationary");summary.G1=true;
  for(const name of ["A","B"]){data[name].C={rows:[]};run(data[name].geometry,"C",data[name].C,cap);const f=data[name].F,co=data[name].C;c[name].coarse_max_L1_m3=Math.max(...co.rows.map((r,k)=>sum(r.V.map((v,i)=>Math.abs(v-f.rows[k].V[i])))));c[name].coarse_artificial_redistribution_m3=co.final.artificial;c[name].coarse_projection_energy_J=co.final.projectionD;}
  req(c.A.coarse_max_L1_m3>=.001||c.B.coarse_max_L1_m3>=.001,"coarse contrast");
  req(c.A.promotions.length+c.B.promotions.length>0&&c.A.stored_ratio<=.9&&c.B.stored_ratio<=.9,"adaptive cost/activation");
  summary.G2=true;req(cap.count===900&&data.A.H.replay.length===50&&data.B.H.replay.length===50,"attempt/restart count");summary.G3=true;summary.status="passed_limited";
 }catch(e){summary.error=String(e)}
 summary.attempts=cap.count;return {summary,data};
}
const result=campaign();console.log(JSON.stringify(result));if(result.summary.status!=="passed_limited")process.exitCode=1;
