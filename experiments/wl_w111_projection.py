"""Read-only W11.1 projections; no physical imports or oracle feedback."""
import copy, hashlib, json

SCHEMA = "WL-W11.1-S-v1"
PROFILES = {"W6.5": "W64S-S-v1", "W9.3": "W2-S-v1", "W10.1-R": "W2-S-v1"}
STATE_KEYS = set("schema mode epoch Mu Ms U S H E q hl ledger air internal".split())

def req(ok, msg):
    if not ok:
        raise ValueError(msg)

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()

def row_bytes(value):
    return encode(value) + b"\n"

def state(s, profile):
    req(profile in PROFILES and set(s) == STATE_KEYS and s["schema"] == SCHEMA, "projection schema")
    p = copy.deepcopy(s)
    p["schema"] = PROFILES[profile]
    if profile != "W6.5":
        req(p["ledger"]["gravity_heat_J"] == 0, "unexpected gravity heat")
        del p["ledger"]["gravity_heat_J"]
    return p

def checkpoint(s, profile, historical_law):
    p = state(s, profile)
    return {"state": p, "owner": digest(p), "epoch": p["epoch"],
            "law": historical_law, "law_sha256": digest(historical_law)}

def row(r, before, profile):
    req(r["before"] == digest(before) and r["owner"] == digest(r["state"])
        and r["native_owner"] == digest(r["native_state"]), "native owner identity")
    p = copy.deepcopy(r)
    p["before"] = digest(state(before, profile))
    p["state"] = state(r["state"], profile)
    p["owner"] = digest(p["state"])
    intermediate = state(r["native_state"], profile)
    if profile == "W6.5":
        p["native_state"] = intermediate
        p["native_owner"] = digest(intermediate)
    else:
        g = r["gravity"]
        req(g["volume"] == g["heat"] == g["dP_gravity"] == 0
            and not g["transfers"] and encode(intermediate) == encode(p["state"]),
            "gravity active in historically wet profile")
        for key in ("native_state", "native_owner", "gravity"):
            del p[key]
    return p
