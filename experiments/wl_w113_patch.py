"""Bounded changes to W11.1 core; inverse audit must recover pinned original."""
import hashlib
PIN="84950e20597dbd600092380f076a30bd331a4d01"
CHANGES=[
('def validate(s,epoch=None):','DRAIN=False\nDRAIN_NODE=8\nDRAIN_LINK=24\n\ndef validate(s,epoch=None):'),
('req(set(l)=={"rain","out","rain_J","out_J","gravity_heat_J",*EXT} and','req(set(l)==({"rain","out","rain_J","out_J","gravity_heat_J",*EXT}|({"gw_out","gw_out_J"} if DRAIN else set())) and'),
('+l["out"]+ar["vapor_kg"]','+l["out"]+l.get("gw_out",0.)+ar["vapor_kg"]'),
('l["out_J"],l["longwave_out_J"]','l["out_J"],l.get("gw_out_J",0.),l["longwave_out_J"]'),
('    gg.add_field("topographic__elevation",Bstep.copy(),at="node");','    gactive=GA\n    if DRAIN:\n        req(SHAPE==(17,17) and TAIL[DRAIN_LINK]==DRAIN_NODE and HEAD[DRAIN_LINK]==25 and not C[DRAIN_NODE] and C[25] and not GA[DRAIN_LINK] and hh0[DRAIN_NODE]==0,"drain geometry")\n        gg.status_at_node[DRAIN_NODE]=gg.BC_NODE_IS_FIXED_VALUE\n        gactive=GA.copy();gactive[DRAIN_LINK]=True\n        mask=np.zeros(NL,bool);mask[gg.active_links]=True;req(np.array_equal(mask,gactive),"drain faces")\n    gg.add_field("topographic__elevation",Bstep.copy(),at="node");'),
('qref[GA]=-kg*np.maximum(hh0[TAIL[GA]],hh0[HEAD[GA]])*(hh0[HEAD[GA]]-hh0[TAIL[GA]])/DX','qref[gactive]=-kg*np.maximum(hh0[TAIL[gactive]],hh0[HEAD[gactive]])*(hh0[HEAD[gactive]]-hh0[TAIL[gactive]])/DX'),
('    a=net/(A*DT);hh=hh0+a*DT/PHI;','    a=net/(A*DT)\n    if DRAIN:a[~C]=0.\n    hh=hh0+a*DT/PHI;'),
('transfer(Sr,Tg,qg*DX*DT,TAIL,HEAD,C,GA,CW)','transfer(Sr,Tg,qg*DX*DT,TAIL,HEAD,C,gactive,CW)'),
('    req(egout==gout==0 and np.all(ggross<=Sr+1e-12),"GDP transfer")','    if DRAIN:\n        req(qg[DRAIN_LINK]<=0 and np.all(qg[~gactive]==0) and hn[DRAIN_NODE]==0 and ep[DRAIN_NODE]==0,"drain unilateral")\n        req(abs(gout+qg[DRAIN_LINK]*DX*DT)<=1e-12 and abs(egout-gout*CW*(Tg[25]-TR))<=.001,"drain export")\n    else:req(egout==gout==0,"GDP closed export")\n    req(np.all(ggross<=Sr+1e-12),"GDP transfer")'),
('    n={"schema":VERSION,','    if DRAIN:ledger.update(gw_out=s["ledger"]["gw_out"]+gout,gw_out_J=s["ledger"]["gw_out_J"]+egout)\n    n={"schema":VERSION,'),
('    row={"step":k,','    if DRAIN:metrics.update(gw_export_m3=gout,gw_export_J=egout)\n    row={"step":k,')
]
def blob(s):
    b=s.encode();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def forward(s):
    assert blob(s)==PIN
    for a,b in CHANGES:
        assert s.count(a)==1,a;s=s.replace(a,b,1)
    return s
def reverse(s):
    for a,b in reversed(CHANGES):
        assert s.count(b)==1,a;s=s.replace(b,a,1)
    assert blob(s)==PIN
    return s
