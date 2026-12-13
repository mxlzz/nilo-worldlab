// W8.6 retrospective direct-beam geometry screen. node script.mjs ref CP0 CP120 CP240 CP270 CP360 CP480
import fs from 'node:fs';
function req(x,m){if(!x)throw Error(m)}
function sum(a){return a.reduce((x,y)=>x+y,0)}
function geometry(z,N,dx){
 const v=Array.from({length:N+1},(_,r)=>Array.from({length:N+1},(_,c)=>{const a=[];for(const y of [r-1,r])for(const x of [c-1,c])if(y>=0&&y<N&&x>=0&&x<N)a.push(z[y*N+x]);return sum(a)/a.length}));
 const slopes=[],dirs=[[1,0],[-1,0],[0,1],[0,-1]],A=dx*dx;
 for(let r=0;r<N;r++)for(let c=0;c<N;c++){const a=v[r][c],b=v[r][c+1],d=v[r+1][c],e=v[r+1][c+1];slopes.push([[(b-a)/dx,(e-b)/dx],[(e-d)/dx,(d-a)/dx]]);}
 const maxSlope=Math.max(...slopes.flat(2).map(Math.abs));req(maxSlope<1,"shadow regime unsupported");
 const trapez=a=>dx*(sum(a)-.5*(a[0]+a.at(-1)));
 const bx=trapez(v.map(row=>row[N]))-trapez(v.map(row=>row[0])),by=trapez(v[N])-trapez(v[0]);
 return {v,slopes,maxSlope,scenarios:dirs.map(([x,y])=>{let maxErr=0;const f=slopes.map(ts=>sum(ts.map(([gx,gy])=>{const derived=1-x*gx-y*gy;const u=[dx,0,gx*dx],w=[0,dx,gy*dx],cross=[-u[2]*w[1],-u[0]*w[2],u[0]*w[1]],direct=(cross[0]*x+cross[1]*y+cross[2])/A;maxErr=Math.max(maxErr,Math.abs(direct-derived));req(derived>=0,"negative incidence");return derived}))/2);const power=480*A*sum(f),boundary=480*(A*N*N-x*bx-y*by);req(maxErr<=1e-12&&Math.abs(power-boundary)<=1e-6,"projection budget");return {direction:[x,y],f,power_W:power,boundary_W:boundary,budget_error_W:power-boundary,normal_error:maxErr}})};
}
function fixtures(){
 let p=geometry(Array(9).fill(2),3,2);req(p.scenarios.every(s=>s.f.every(f=>f===1)),"flat");
 const z=Array.from({length:9},(_,i)=>(i%3)*.2),r=geometry(z,3,2);req(r.scenarios[0].f[4]===.9&&r.scenarios[1].f[4]===1.1&&r.scenarios[2].f.every(f=>f===1)&&r.scenarios[3].f.every(f=>f===1),"ramp signs/transverse");
 let rejected=false;try{geometry(Array.from({length:9},(_,i)=>(i%3)*4),3,2)}catch(e){rejected=String(e).includes("shadow regime")}req(rejected,"shadow guard");
 return {flat:true,ramp:true,opposite:true,transverse:true,budget:true,shadow_rejection:true};
}
function screen(ref,cp){
 const p=ref.params,s=cp.state,N=45,A=p.A_m2;req(p.shape[0]===47&&p.shape[1]===47&&p.core.length===2025&&p.dx_m===2&&A===4&&p.phi===.4&&p.CS===2120000&&p.CW===4180000,"profile");
 req(cp.epoch===s.epoch&&cp.law.params_sha256===ref.params_sha256&&cp.law.parent_owner===ref.owner,"identity");
 const C=new Set(p.core),z=[],cap=[];
 for(let r=1;r<=N;r++)for(let c=1;c<=N;c++){const i=r*47+c;req(C.has(i),"core");const V=sum(s.Mu[i])+sum(s.Ms[i]),w=s.U[i]+s.S[i]+s.H[i],h=p.CS*V+p.CW*w;req(Number.isFinite(V)&&V>=0&&Number.isFinite(h)&&h>0&&w>=0,"capacity");z.push(V/(A*(1-p.phi)));cap.push(h);}
 const g=geometry(z,N,p.dx_m);const p95=a=>[...a].sort((x,y)=>x-y)[Math.ceil(.95*a.length)-1];
 const scenarios=g.scenarios.map(({f,...s})=>{const d=f.map(x=>Math.abs(x-1)),t=f.map((x,i)=>Math.abs(480*A*12*(x-1)/cap[i]));const count=t.filter(x=>x>=.01).length,frac=d.filter(x=>x>=.01).length/N**2;return {...s,min_factor:Math.min(...f),max_factor:Math.max(...f),mean_abs_factor_change:sum(d)/d.length,p95_abs_factor_change:p95(d),net_extra_W:s.power_W-480*A*N*N,gross_abs_extra_W:480*A*sum(d),fraction_SW_change_ge_1pct:frac,max_abs_deltaT_K:Math.max(...t),p95_abs_deltaT_K:p95(t),cells_ge_point01K:count,selection_pass:count>=21&&p95(d)>=.01};});
 return {epoch:cp.epoch,cells:z.length,triangles:g.slopes.length*2,max_abs_axis_slope:g.maxSlope,min_capacity_J_K:Math.min(...cap),max_capacity_J_K:Math.max(...cap),scenarios};
}
const a=process.argv.slice(2);req(a.length===7,'inputs');const [ref,...cps]=a.map(p=>JSON.parse(fs.readFileSync(p,'utf8')));req(cps.every((c,i)=>c.epoch===[0,120,240,270,360,480][i]&&c.law_sha256==='de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c'),'epoch/law');console.log(JSON.stringify({fixtures:fixtures(),snapshots:cps.map(c=>screen(ref,c))},null,2));
