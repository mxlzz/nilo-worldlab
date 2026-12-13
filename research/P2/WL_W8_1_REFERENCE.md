# W8.1 — referencia grande operativa reversible
2026-12-13. Pin código/evidencia `b0bb4ecd63664da1342396c80ace7c77b941d714`, activación `1a11fc850406e94135e2c1e17dbd0bee45a7b177`; [dictamen](WL_W8_1R_DICTAMEN.md), [archivo](https://github.com/mxlzz/nilo-worldlab/tree/b0bb4ecd63664da1342396c80ace7c77b941d714/evidence/W8/W8_1R). W5.3 y W6.5 preservadas. Checkout separado del pin, Linux Ubuntu24.04, Python3.13.18, dependencias congeladas; no escribir en archivos históricos. Usar rutas nuevas, absolutas, fuera del checkout.
```sh
export NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pip install --only-binary=:all: -r evidence/W5/W5_3/pip-freeze.txt
root=$(mktemp -d)
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate init "$root/fresh"
python experiments/wl_w53_operational.py init "$root/fresh/checkpoint.json" "$root/world"
python experiments/wl_w53_operational.py run "$root/world" "$root/attempts120.json" --target 120
python experiments/wl_w53_operational.py run "$root/world" "$root/attempts240.json" --target 240
python experiments/wl_w53_operational.py run "$root/world" "$root/attempts270.json" --target 270 --observe
python experiments/wl_w53_operational.py inspect "$root/world"
python experiments/wl_w81_view.py "$root/fresh/reference.json" "$root/world/checkpoint.json" --law-sha256 de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c --node 48 --xy 46 46 --node 2160
```
Receta directa derivada de CLI y arnés probado en procesos aislados; no prueba independiente del bloque shell completo. Regresión integral tal como CI (sólo con presupuesto prospectivo, directorio vacío nuevo): `python experiments/wl_w81_smoke.py run /ruta/nueva`; fixture sin física: `python experiments/wl_w81_selector_fixture.py evidence/W4/W4_3/candidate-init/reference.json evidence/W5/W5_3/fresh-science/checkpoint.json`. No ejecutar por lectura de receta. No inyectar CP futuros; los históricos son oráculos. Único estado material workspace/checkpoint.json; anchor, receipts y writer.lock son metadatos imprescindibles, mantener carpeta completa. Reanudar target absoluto mayor que epoch, límite validado270 (480 sólo administrativo); no borrar confirmados, ni mezclar leyes.
## Dominio y límites
2025 core en grilla47x47 con halo, 8100m², dx2, dt.1 nominal, seed2606120901, candidato theta1. 270/270 filas históricas exactas; dos reinicios normales, CP0/240/270 exactos. Consulta experimental v1 sólo snapshot confirmado, 1..64 nodos core por ID o coordenada exacta local, orden de selectores preservado; no interpolación, intervención, presión, velocidad ni colisiones. Campos: elevación, clases sólidas, stocks U/S/H, espesor inferior, head GDP, temperatura bulk, aire global. Consulta no mutante verificada CP0/120/240/270; no promesa de concurrencia, portabilidad exacta universal, ejecución indefinida ni geofísica SI calibrada. Crash de sufijo ensayado W5.3, no nuevo ensayo crash W8.1. Smoke68.27s, RSS245276KiB, archivo3534192B (incluye metadatos y copias de CP, no sólo workspace). No nuevo resultado de emergencia o multiescala; W6.5 pequeña no se integra. Sin merge.
