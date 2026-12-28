"""Zero-advance screen for preregistered exposed aquifer boundary."""
import hashlib,json,pathlib,math
import wl_w111_projection as p
ROOT=pathlib.Path(__file__).resolve().parents[1]
FIX=ROOT/"evidence/W11/W11_1/fixtures/W9.3"
PINS={0:"0920b09d580524887bcc81ac01b6a5a1460d1051",1200:"f89cdf13c8bc9bb1a83d09dcef4e4788e14544c2"}
def run():
    report={}
    for k,pin in PINS.items():
        raw=(FIX/f"{k}.json").read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==pin
        cp=json.loads(raw);s=cp["state"]
        assert cp["epoch"]==s["epoch"]==k and p.digest(s)==cp["owner"] and p.digest(cp["law"])==cp["law_sha256"]
        assert s["S"][8]==s["U"][8]==s["H"][8]==sum(s["Ms"][8])==sum(s["Mu"][8])==0
        stock=s["S"][25];h=stock/(.4*4);b=sum(s["Ms"][25])/((1-.4)*4)
        assert math.isfinite(h) and 0<h<=b
        Q=.001*h*h
        report[k]={"S_m3":stock,"h_m":h,"B_m":b,"Q_m3_s":Q,"frozen_120s_m3":Q*120}
    M=max(.01,.01*report[0]["S_m3"])
    passed=all(x["frozen_120s_m3"]>=M for x in report.values())
    return {"status":"GO_design" if passed else "defer_negative_screen","M_m3":M,"checkpoints":report,"pins":PINS,"physical_attempts":0,"jobs":0,"limitation":"frozen instantaneous proxy; not predicted drainage trajectory"}
if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True))
