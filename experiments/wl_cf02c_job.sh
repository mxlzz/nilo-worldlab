#!/usr/bin/env bash
set -euo pipefail
base=evidence/P2/WL_CF_02C
parent=evidence/P2/WL_CF_02B
mode="$1"
p0="$base/first-run/p0"
if test "$mode" = compute; then
  mode="$2"
  python -m pip install --only-binary=:all: numpy==2.5.5 scipy==1.18.1 xarray==2026.9.0 landlab==2.11.0
  python -m pip freeze > "$d/pip-freeze.txt"
  python -m py_compile experiments/wl_cf02c*.py
  if test "$mode" = first; then
    python experiments/wl_cf02c_intervention.py "$p0"
    python experiments/wl_cf02c_audit.py p0 "$p0"
    /usr/bin/time -v python experiments/wl_cf02c_driver.py produce reference cfwork/reference "$p0"
    /usr/bin/time -v python experiments/wl_cf02c_driver.py produce opening cfwork/opening "$p0"
    mkdir -p cfwork/isolated/{experiments,research/P2,research/P3,evidence/P3/RBD_SOURCE,restart}
    cp experiments/*.py cfwork/isolated/experiments/
    cp research/P2/WL_CF_02{A,B,C}_PROTOCOLO.md cfwork/isolated/research/P2/
    cp research/P3/RBD_SOURCE_MANIFEST.json cfwork/isolated/research/P3/
    cp evidence/P3/RBD_SOURCE/* cfwork/isolated/evidence/P3/RBD_SOURCE/
    cp cfwork/reference/preflight.json cfwork/reference/attempts.json cfwork/isolated/restart/
    cp cfwork/reference/live/checkpoint930.json cfwork/isolated/restart/
    cp cfwork/reference/live/law.json cfwork/isolated/restart/producer-law.json
    python - "$d" <<'PY'
import pathlib,hashlib,json,sys
root=pathlib.Path("cfwork/isolated")
files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
assert sorted(n for n in files if n.startswith("restart/"))==["restart/attempts.json","restart/checkpoint930.json","restart/preflight.json","restart/producer-law.json"]
(pathlib.Path(sys.argv[1])/"consumer-inputs.json").write_text(json.dumps(files,sort_keys=True,indent=2)+"\n")
PY
    (cd cfwork/isolated; /usr/bin/time -v python experiments/wl_cf02c_driver.py consume restart)
  elif test "$mode" = sham; then
    python experiments/wl_cf02c_audit.py p0 "$p0" # deterministic independent check, output must be identical
    /usr/bin/time -v python experiments/wl_cf02c_driver.py produce sham cfwork/sham "$p0"
  else
    /usr/bin/time -v python experiments/wl_cf02c_audit.py "$d"
  fi
  exit 0
fi
case "$mode" in first) d="$base/first-run";; sham) d="$base/sham-run";; audit) d="$base/audit";; *) exit 2;; esac
test ! -e "$d"
mkdir -p "$d"
export d
git rev-parse HEAD > "$d/head.txt"
python -VV > "$d/python.txt"
lscpu > "$d/lscpu.txt"
test "$(git hash-object "$parent/live-run/manifest.sha256")" = 87b39471cb5753f7ffd6a8937d6af4f63b0e7de3
test "$(git hash-object "$parent/audit/manifest.sha256")" = 75a0dd308e7db43c843922adafad6fa2a9c6fa2e
test "$(git hash-object "$parent/live-run/retained/live/checkpoint720.json")" = da108dd019df8086c04f94768c29efbbf5c6669e
test "$(git hash-object "$parent/audit/geometry.json")" = c34ff7bee6cbd021f54abf788073db4dc823f747
test "$(git hash-object experiments/wl_cf02c_stratified.py)" = 66968e72b8a08cc9ffa8fd3eed21732317d38c41
test "$(git hash-object experiments/wl_cf02c_intervention.py)" = e990ff0d5f561a45754889b0f8155d2d46dea62a
test "$(git hash-object experiments/wl_cf02c_driver.py)" = d15c9043af83b86867f1711cac6029909b594aa3
test "$(git hash-object experiments/wl_cf02c_audit.py)" = 98807086cb76f8f275d21b06c7262572af44f90d
test "$(git hash-object research/P2/WL_CF_02C_PROTOCOLO.md)" = a86a07a44658dcd6caef63a5ece3042592133117
grep -E 'retained/(live/checkpoint720|preflight)\.json$' "$parent/live-run/manifest.sha256" | sha256sum -c > "$d/parent-live-rehash.log"
grep -E '/(audit|geometry)\.json$' "$parent/audit/manifest.sha256" | sha256sum -c > "$d/parent-audit-rehash.log"
sha256sum experiments/*.py research/P2/WL_CF_02{A,B,C}_PROTOCOLO.md research/P3/RBD_SOURCE_MANIFEST.json evidence/P3/RBD_SOURCE/* evidence/P3/P3RF/producer/active/rows-001.json "$parent/live-run/manifest.sha256" "$parent/live-run/retained/preflight.json" "$parent/live-run/retained/live/checkpoint720.json" "$parent/audit/"{manifest.sha256,audit.json,geometry.json} > "$d/sources.sha256"
if test "$mode" = sham; then
  grep '/p0/' "$base/first-run/manifest.sha256" | sha256sum -c > "$d/p0-rehash.log"
  sha256sum "$p0"/*.json >> "$d/sources.sha256"
elif test "$mode" = audit; then
  for x in first-run sham-run; do
    test "$(cat "$base/$x/exit.txt")" = 0
    sha256sum -c "$base/$x/manifest.sha256" > "$d/$x-rehash.log"
  done
fi
mkdir cfwork
status=0
timeout --kill-after=5s 220s bash "$0" compute "$mode" > "$d/run.log" 2>&1 || status=$?
if test "$mode" = first; then
  for arm in reference opening; do
    if test -d "cfwork/$arm"; then
      mkdir -p "$d/$arm"
      python experiments/wl_cf02b_publish.py "cfwork/$arm" "$d/$arm/retained" > "$d/$arm/publication.log" 2>&1 || status=1
    fi
  done
  if test -d cfwork/isolated/restart; then
    mkdir -p "$d/replay"
    python experiments/wl_cf02b_publish.py cfwork/isolated/restart "$d/replay/retained" > "$d/replay/publication.log" 2>&1 || status=1
  fi
elif test "$mode" = sham; then
  if test -d cfwork/sham; then
    mkdir -p "$d/sham"
    python experiments/wl_cf02b_publish.py cfwork/sham "$d/sham/retained" > "$d/sham/publication.log" 2>&1 || status=1
  fi
else
  rm -rf "$d/restored"
fi
sha256sum -c "$d/sources.sha256" > "$d/sources-after.log" || status=1
printf '%s\n' "$status" > "$d/exit.txt"
tail -n 30 "$d/run.log"
find "$d" -type f ! -name manifest.sha256 -print0 | sort -z | xargs -0 sha256sum > "$d/manifest.sha256"
sha256sum -c "$d/manifest.sha256"
git config user.name worldlab-ci
git config user.email worldlab-ci@users.noreply.github.com
git add --sparse "$d"
git commit -m "Archive CF02C $mode (status $status)"
git push origin HEAD:research/wl-cf-02c
exit "$status"
