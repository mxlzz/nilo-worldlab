// W7.2 algebraic preflight; node wl_w72_packet_fixtures.mjs
function fixtures(){
 const CS=2120000,CW=4180000,TR=273.15,F=[.25,.25,.5,0],L=[0,0,0,1],H=[1,0,0,0],tol=.001,req=(v,m)=>{if(!v)throw Error(m)},sum=x=>x.reduce((a,b)=>a+b,0),clone=x=>JSON.parse(JSON.stringify(x)),eq=(a,b,t=tol)=>Math.abs(a-b)<=t;
 const cap=(s,i)=>CS*s.M[i]+CW*(s.W[i]+s.H[i]);
 const make=(T)=>{let s={M:[.12,.12,.24,1.2],W:[.04,.04,.08,.4],H:[.16,0,0,0],E:[]};s.E=T.map((t,i)=>cap(s,i)*(t-TR));return s};
 const states=[make([300,301,302,299]),make([300,300,300,300])];
 function inventory(st){return [sum(st.flatMap(s=>s.M)),sum(st.flatMap(s=>[...s.W,...s.H])),sum(st.flatMap(s=>s.E))]}
 function transfer(st,packets){
   const before=JSON.stringify(st),n=clone(st),ds=st.map(()=>({M:[0,0,0,0],W:[0,0,0,0],H:[0,0,0,0],E:[0,0,0,0]})),used=clone(ds),receipts=[];
   for(const p of packets){req(p.d>=0&&sum(p.f)===1&&sum(p.g)===1,"packet weights");const c=p.phase==="M"?CS:CW;req((p.phase==="M") === (p.dest==="M"),"phase identity");const ent=[];
     for(let j=0;j<4;j++){let v=p.d*p.f[j];used[p.a][p.phase][j]+=v;req(used[p.a][p.phase][j]<=st[p.a][p.phase][j]+1e-12,"overdraw");let e=v*c*(st[p.a].E[j]/cap(st[p.a],j));ent.push(e);ds[p.a][p.phase][j]-=v;ds[p.a].E[j]-=e}
     let total=sum(ent);for(let j=0;j<4;j++){ds[p.b][p.dest][j]+=p.d*p.g[j];ds[p.b].E[j]+=total*p.g[j]}receipts.push({phase:p.phase,from:p.a,to:p.b,volume_m3:p.d,energy_J:total,donor_layer_J:ent});
   }
   for(let i=0;i<st.length;i++)for(let k of ["M","W","H","E"])for(let j=0;j<4;j++)n[i][k][j]+=ds[i][k][j];
   req(JSON.stringify(st)===before,"mutation");const inv0=inventory(st),inv1=inventory(n),res=inv1.map((x,i)=>Math.abs(x-inv0[i]));req(res[0]<=1e-12&&res[1]<=1e-12&&res[2]<=.001,"global inventory");req(n.every(s=>["M","W","H","E"].every(k=>s[k].every(v=>v>=0&&Number.isFinite(v)))),"negative");req(n.every(s=>s.E.every((e,i)=>TR+e/cap(s,i)>=290&&TR+e/cap(s,i)<=310)),"temperature");
   return {receipts,residuals:{solid_m3:res[0],water_m3:res[1],energy_J:res[2]}};
 }
 const solid={a:0,b:1,phase:"M",dest:"M",d:.048,f:F,g:F},release={a:0,b:0,phase:"W",dest:"H",d:.016,f:F,g:H},infil={a:0,b:0,phase:"H",dest:"W",d:.01,f:H,g:F},upM={a:0,b:0,phase:"M",dest:"M",d:.024,f:L,g:F},upW={a:0,b:0,phase:"W",dest:"W",d:.008,f:L,g:F},down={a:0,b:0,phase:"W",dest:"W",d:.01,f:F,g:L};
 const tests=[["solid_release",[solid,release],[.048*CS*(301.25-TR),.016*CW*(301.25-TR)]],["infiltration",[infil],[.01*CW*(300-TR)]],["lower_to_upper",[upM,upW],[.024*CS*(299-TR),.008*CW*(299-TR)]],["upper_to_lower",[down],[.01*CW*(301.25-TR)]]];
 const out={};for(const [name,ps,oracle] of tests){const r=transfer(states,ps);req(r.receipts.every((v,i)=>eq(v.energy_J,oracle[i])),"oracle "+name);out[name]={...r,oracle_J:oracle,oracle_error_J:r.receipts.map((v,i)=>Math.abs(v.energy_J-oracle[i]))}}
 const uniform=[make([300,300,300,300]),make([300,300,300,300])],u=transfer(uniform,[solid,release]);req(eq(u.receipts[0].energy_J,.048*CS*(300-TR))&&eq(u.receipts[1].energy_J,.016*CW*(300-TR)),"uniform");
 function link(i,j,signed){return {...solid,a:signed>=0?i:j,b:signed>=0?j:i,d:Math.abs(signed)}}
 const pos=transfer(states,[link(0,1,.048)]),rev=transfer(states,[link(1,0,-.048)]);req(JSON.stringify(pos)===JSON.stringify(rev),"link orientation");
 let rejected=false;try{transfer(states,[{...solid,d:.5}])}catch(e){rejected=e.message==="overdraw"}req(rejected,"overdraw reject");
 const bulkT=TR+sum(states[0].E)/sum(states[0].E.map((_,i)=>cap(states[0],i))),bulkSolid=.048*CS*(bulkT-TR),specific=out.solid_release.receipts[0].energy_J;req(Math.abs(specific-bulkSolid)>tol,"bulk discrimination");
 return {status:"passed",physical_advances:0,tests:out,uniform_limit:true,link_reversal:true,overdraw_rejected:true,bulk_temperature_K:bulkT,solid_packet_specific_J:specific,solid_packet_bulk_J:bulkSolid,delta_packet_J:specific-bulkSolid,scope:"algebraic fixtures only; no native operator/territory validation; no separate Node execution"};
}
console.log(JSON.stringify(fixtures(),null,2));
