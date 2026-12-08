#!/usr/bin/env bash
set -euo pipefail
mode="$1"
base=evidence/P2/WL_CF_02B
parent=evidence/P2/WL_CF_02A_R
if test "$mode" = live; then d="$base/live-run"; label=live
elif test "$mode" = control; then d="$base/control-run"; label=no_external
elif test "$mode" = audit; then d="$base/audit"; label=audit
else exit 2; fi
test ! -e "$d"
mkdir -p "$d"
git rev-parse HEAD > "$d/head.txt"
python -VV > "$d/python.txt"
lscpu > "$d/lscpu.txt"
test "$(git hash-object "$parent/manifest.sha256")" = f66dfd5d8bdd4ba3c47b41d6ac7e6e1965d0aed7
test "$(git hash-object "$parent/audit.json")" = f71f12044f503fb1fd21f3421c55b5bed65815e7
test "$(git hash-object "$parent/retained/live/checkpoint240.json")" = e17b67cd17d7d2c8d7379fe9f5debbaddca2272e
test "$(git hash-object "$parent/retained/no_external/checkpoint240.json")" = 24a105d23036da0ff0db27e743da9099064114f8
test "$(git hash-object experiments/wl_cf02b_stratified.py)" = c7f366102d496660cbfaf9822cb2d58c91ae49a7
test "$(git hash-object experiments/wl_cf02b_row_audit.py)" = ee53414214b5186ba55024682fd0ac6a4cedb519
test "$(git hash-object experiments/wl_cf02b_driver.py)" = 697e9c4c6ec514430494c9d37dde42c289c692cd
test "$(git hash-object experiments/wl_cf02b_publish.py)" = 4903f0a960da7f5546af27dc6a3a38e21b996ddd
test "$(git hash-object experiments/wl_cf02b_audit.py)" = 83a237e4836995590c5b1cd115d27c770c390c03
test "$(git hash-object research/P2/WL_CF_02B_PROTOCOLO.md)" = bbb27f101b55006286134990e6c08b1eeff2faa5
sha256sum experiments/*.py research/P2/WL_CF_02{A,B}_PROTOCOLO.md research/P3/RBD_SOURCE_MANIFEST.json evidence/P3/RBD_SOURCE/* evidence/P3/P3RF/producer/active/rows-001.json "$parent/manifest.sha256" "$parent/audit.json" "$parent/retained/preflight.json" "$parent/retained/"{live,no_external}/checkpoint240.json > "$d/sources.sha256"
# Verify selected original members against the historical manifest, not only a new digest.
python - "$parent" <<'PY'
import hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]);manifest=dict((name.strip(),h) for h,name in (line.split(None,1) for line in (p/"manifest.sha256").read_text().splitlines()))
for rel in ("audit.json","retained/preflight.json","retained/live/checkpoint240.json","retained/no_external/checkpoint240.json"):
    f=p/rel;assert hashlib.sha256(f.read_bytes()).hexdigest()==manifest[str(f)]
PY
if test "$mode" = audit; then
  for x in live-run replay-run control-run; do
    test "$(cat "$base/$x/exit.txt")" = 0
    sha256sum -c "$base/$x/manifest.sha256" > "$d/$x-rehash.log"
  done
fi
mkdir cfwork
export d label mode base
status=0
timeout --kill-after=5s 220s bash -c '
  set -euo pipefail
  python -m pip install --only-binary=:all: numpy==2.5.5 scipy==1.18.1 xarray==2026.9.0 landlab==2.11.0
  python -m pip freeze > "$d/pip-freeze.txt"
  python -m py_compile experiments/wl_cf02b*.py
  if test "$mode" = audit; then
    /usr/bin/time -v python experiments/wl_cf02b_audit.py "$d"
  else
    /usr/bin/time -v python experiments/wl_cf02b_driver.py produce "$label" cfwork/producer
    if test "$mode" = live; then
      mkdir -p cfwork/isolated/{experiments,research/P2,research/P3,evidence/P3/RBD_SOURCE,restart}
      cp experiments/*.py cfwork/isolated/experiments/
      cp research/P2/WL_CF_02{A,B}_PROTOCOLO.md cfwork/isolated/research/P2/
      cp research/P3/RBD_SOURCE_MANIFEST.json cfwork/isolated/research/P3/
      cp evidence/P3/RBD_SOURCE/* cfwork/isolated/evidence/P3/RBD_SOURCE/
      cp cfwork/producer/preflight.json cfwork/producer/attempts.json cfwork/isolated/restart/
      cp cfwork/producer/live/checkpoint690.json cfwork/isolated/restart/
      cp cfwork/producer/live/law.json cfwork/isolated/restart/producer-law.json
      python - "$d" <<'"'"'PY'"'"'
import pathlib,hashlib,json,sys
root=pathlib.Path("cfwork/isolated")
files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
assert sorted(n for n in files if n.startswith("restart/"))==["restart/attempts.json","restart/checkpoint690.json","restart/preflight.json","restart/producer-law.json"]
(pathlib.Path(sys.argv[1])/"consumer-inputs.json").write_text(json.dumps(files,sort_keys=True,indent=2)+"\n")
PY
      (cd cfwork/isolated; /usr/bin/time -v python experiments/wl_cf02b_driver.py consume restart)
    fi
  fi
' > "$d/run.log" 2>&1 || status=$?
# No simulation here. The previous codec verifies round-trip at chunk creation; publish index/bytes immediately.
if test "$mode" != audit; then
  if test -d cfwork/producer; then python experiments/wl_cf02b_publish.py cfwork/producer "$d/retained" > "$d/publication.log" 2>&1 || status=1; fi
  if test "$mode" = live && test -d cfwork/isolated/restart; then
    replay="$base/replay-run"
    mkdir -p "$replay"
    python experiments/wl_cf02b_publish.py cfwork/isolated/restart "$replay/retained" > "$replay/publication.log" 2>&1 || status=1
    printf '%s\n' "$status" > "$replay/exit.txt"
    find "$replay" -type f ! -name manifest.sha256 -print0 | sort -z | xargs -0 sha256sum > "$replay/manifest.sha256"
    sha256sum -c "$replay/manifest.sha256"
  fi
else
  # Reconstructed spool is temporary; all dynamic bytes are already in producer commits.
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
if test "$mode" = live && test -d "$base/replay-run"; then git add --sparse "$base/replay-run"; fi
git commit -m "Archive CF02B $mode (status $status)"
git push origin HEAD:research/wl-cf-02b
exit "$status"
