// SR09 static generator screening only; no provider or physical time advance.
// Coordinator executed equivalent JS with both phase schemes before design.
const N=17,A=4,DX=2,DT=.1,PHI=.4,K=.001,REG=.01;
function phase(seed,old){if(old)return [2*Math.PI*((seed%997)/997),2*Math.PI*((seed%991)/991)];let s=seed>>>0;const next=()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296};next();next();return [2*Math.PI*next(),2*Math.PI*next()]}
function screen(seed,old=false){
const [a,b]=phase(seed,old),core=(i,j)=>i>0&&i<N-1&&j>0&&j<N-1,cells=[];
for(let j=0;j<N;j++)for(let i=0;i<N;i++){const x=i*DX,y=j*DX,c=core(i,j),z=1+.025*y+.003*x+.04*Math.cos(2*Math.PI*x/32+a)*Math.cos(2*Math.PI*y/32+b),B=.48+.18*Math.cos(2*Math.PI*x/16+a)*Math.cos(2*Math.PI*y/16+b),VU=(1-PHI)*A*(z-B),VS=(1-PHI)*A*B,T=295+5*Math.cos(2*Math.PI*x/32+b)*Math.cos(2*Math.PI*y/32+a);cells.push({i,j,c,z,B,VU:c?VU:0,VS:c?VS:0,U:c?PHI*A*(z-B):0,S:c?.999*PHI*A*B:0,H:c?.04*A:0,T:c?T:273.15})}
const C=cells.filter(x=>x.c),net=Array(N*N).fill(0);let gross=0;
for(const p of C)for(const [i,j] of [[p.i+1,p.j],[p.i,p.j+1]])if(core(i,j)){const id=p.j*N+p.i,l=j*N+i,q=cells[l],hp=.999*p.B,hq=.999*q.B,f=-K*Math.max(hp,hq)*(hq-hp)*DT;net[id]-=f;net[l]+=f;gross+=Math.abs(f)}
let R=0,O=0;for(const p of C){const a=net[p.j*N+p.i]/(A*DT);if(a>0){const r=A*PHI*p.B*REG*Math.log1p(Math.exp(-.001/REG)*Math.expm1(a*DT/(PHI*p.B*REG)));R+=r;O+=Math.max(0,r-.00005*A*DT)}}
const range=k=>[Math.min(...C.map(p=>p[k])),Math.max(...C.map(p=>p[k]))],sum=k=>C.reduce((s,p)=>s+p[k],0);
return {seed,old,phases:[a,b],core:C.length,z:range("z"),B:range("B"),upper:range("VU").map(v=>v/((1-PHI)*A)),T:range("T"),solid:sum("VU")+sum("VS"),U:sum("U"),S:sum("S"),H:sum("H"),initial_gross_gw_m3:gross,diagnostic_R_m3:R,illustrative_O_after_D:O,max_net:Math.max(...net.map(Math.abs)),physical_advances:0};
}
console.log(JSON.stringify([true,false].flatMap(old=>[26061203,26061204].map(s=>screen(s,old))),null,2));
