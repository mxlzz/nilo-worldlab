// W6.3 retrospective geometry/stock screen; no solver. Node >=18.
// Usage: node wl_w63_screen.mjs REF_W43 CP_W43 REF_W62 CP_W62
import fs from 'node:fs';
function screen(ref,cp){
 const p=ref.params,C=new Set(p.core),sum=x=>x.reduce((a,b)=>a+b,0),angle=x=>Math.atan(x)*180/Math.PI,n=p.shape[1];
 const check=(v,msg)=>{if(!v)throw Error(msg)};
 check(p.shape[0]*n===p.z0.length&&p.dx_m===2&&p.phi===.4&&p.A_m2===4,"profile");
 check(ref.state.epoch===0&&cp.state.epoch===240,"epochs");
 return [ref.state,cp.state].map(s=>{
 const z=p.z0.map((v,i)=>C.has(i)?(sum(s.Mu[i])+sum(s.Ms[i]))/((1-p.phi)*p.A_m2):v);
 let g=[],diag=[],g2=[],wet=0,minU=Infinity,maxU=-Infinity,minS=Infinity,maxS=-Infinity;
 for(let i of C){
 let uc=p.phi/(1-p.phi)*sum(s.Mu[i]),sc=p.phi/(1-p.phi)*sum(s.Ms[i]);check(uc>0&&sc>0,"pore capacity");let u=s.U[i]/uc,ss=s.S[i]/sc;
 minU=Math.min(minU,u);maxU=Math.max(maxU,u);minS=Math.min(minS,ss);maxS=Math.max(maxS,ss);if(s.H[i]>0||s.U[i]>0)wet++;
 for(let j of [i+n+1,i+n-1])if(C.has(j)&&Math.abs(i%n-j%n)===1)diag.push(Math.abs(z[i]-z[j])/(Math.SQRT2*p.dx_m));
 for(let j of [i+1,i+n])if(C.has(j)&&(j===i+n||Math.floor(j/n)===Math.floor(i/n)))g2.push(Math.abs(z[i]-z[j])/p.dx_m);
 }
 for(let l=0;l<p.tail.length;l++){let i=p.tail[l],j=p.head[l];if(C.has(i)&&C.has(j))g.push(Math.abs(z[i]-z[j])/p.dx_m);}
 g.sort((a,b)=>a-b);g2.sort((a,b)=>a-b);check(g.length===g2.length&&g.every((x,i)=>x===g2[i]),"independent raster vs link slopes");
 return {epoch:s.epoch,core:C.size,cardinal_links:g.length,diagonal_pairs:diag.length,max_card_deg:angle(Math.max(...g)),max_diag_deg:angle(Math.max(...diag)),n_card_ge_15:g.filter(x=>x>=Math.tan(Math.PI/12)).length,n_card_ge_30:g.filter(x=>x>=Math.tan(Math.PI/6)).length,upper_pore_saturation:[minU,maxU],lower_pore_saturation:[minS,maxS],wet_cells:wet,independent_raster_link_exact:true};
 });
}
const paths=process.argv.slice(2);if(paths.length!==4)throw Error('four inputs required');
const inputs=paths.map(x=>JSON.parse(fs.readFileSync(x,'utf8')));console.log(JSON.stringify([screen(inputs[0],inputs[1]),screen(inputs[2],inputs[3])],null,2));
