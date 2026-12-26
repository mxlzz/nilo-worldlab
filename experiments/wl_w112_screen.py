"""Preregistered zero-advance texture-conductivity demand screen, two pinned CPs."""
import hashlib,json,math,pathlib
import wl_w111_projection as p
ROOT=pathlib.Path(__file__).resolve().parents[1]
FIX=ROOT/"evidence/W11/W11_1/fixtures/W9.3"
PINS={0:"0920b09d580524887bcc81ac01b6a5a1460d1051",1200:"f89cdf13c8bc9bb1a83d09dcef4e4788e14544c2"}
K0=.001
DX=2.
CORE=[17*r+c for r in range(1,16) for c in range(1,16)]
PAIRS=[(i,i+di) for i in CORE for di in (1,17) if i+di in CORE]
assert len(CORE)==225 and len(PAIRS)==420
def digest(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(k):
    raw=(FIX/f"{k}.json").read_bytes()
    assert digest(raw)==PINS[k]
    v=json.loads(raw);s=v["state"]
    assert v["epoch"]==s["epoch"]==k and p.digest(s)==v["owner"] and p.digest(v["law"])==v["law_sha256"]
    for i in CORE:
        assert all(math.isfinite(x) and x>=0 for x in (*s["Ms"][i],s["S"][i]))
        assert 0<sum(s["Ms"][i]) and s["S"][i]<=.4/.6*sum(s["Ms"][i])+1e-14
    assert all(sum(s["Ms"][i])==s["S"][i]==0 for i in range(289) if i not in CORE)
    return s
def nodes(s):
    f={i:s["Ms"][i][1]/sum(s["Ms"][i]) for i in CORE}
    k={i:K0*(1.5/(1+v))**2 for i,v in f.items()}
    assert all(.0005625-1e-15<=x<=.00225+1e-15 for x in k.values())
    return f,k
def links(k):return [2*k[i]*k[j]/(k[i]+k[j]) for i,j in PAIRS]
def proxy(s,k):
    h=[x/(.4*4) for x in s["S"]]
    return [-v*max(h[i],h[j])*(h[j]-h[i])/DX for (i,j),v in zip(PAIRS,k)]
def l1(x):return math.fsum(abs(v) for v in x)
def delta(a,b):return l1(x-y for x,y in zip(a,b))
def screen():
    initial=read(0);f0,k0=nodes(initial);kf=links(k0)
    result={}
    for epoch in PINS:
        s=read(epoch);f,k=nodes(s);kl=links(k)
        qc=proxy(s,[K0]*len(PAIRS));qf=proxy(s,kf);ql=proxy(s,kl)
        assert l1(qc)>0
        result[epoch]={"fine_fraction_minmax":[min(f.values()),max(f.values())],"node_K_minmax_m_s":[min(k.values()),max(k.values())],"link_K_minmax_m_s":[min(kl),max(kl)],"node_K_span_relative":(max(k.values())-min(k.values()))/K0,"node_K_change_max_relative":max(abs(k[i]-k0[i]) for i in CORE)/K0,"q_C_gross_proxy_m2_s":l1(qc),"q_F_minus_C_relative":delta(qf,qc)/l1(qc),"q_L_minus_F_relative_to_C":delta(ql,qf)/l1(qc)}
    gates={"initial_K_span":result[0]["node_K_span_relative"]>=.1,"frozen_q_difference":max(v["q_F_minus_C_relative"] for v in result.values())>=.05,"texture_evolution":result[1200]["node_K_change_max_relative"]>=.001}
    return {"checkpoints":result,"pins":PINS,"gates":gates,"status":"GO_design" if all(gates.values()) else "defer_negative_screen","cells":len(CORE),"links":len(PAIRS),"physical_attempts":0,"jobs":0,"limitation":"instantaneous proxy, no dynamics, no calibrated K"}
if __name__=="__main__":print(json.dumps(screen(),indent=2,sort_keys=True))
