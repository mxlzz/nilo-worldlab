# W8.2 — referencia operativa grande reversible, dos ciclos
2026-12-13. Pin código/evidencia `7c9e396f54d12578902a9fc543c09661cfd97c55`, activación `f5b99e0a190a2bac7a88f578206a8f7776fb6823`, [dictamen](WL_W8_2_DICTAMEN.md), [archivo](https://github.com/mxlzz/nilo-worldlab/tree/7c9e396f54d12578902a9fc543c09661cfd97c55/evidence/W8/W8_2). W8.1 [receta](WL_W8_1_REFERENCE.md) intacta; mismo operador/ley. Linux Ubuntu24.04, Python3.13.18. Checkout separado del pin, directorios nuevos fuera del checkout.
```sh
export NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pip install --only-binary=:all: -r evidence/W5/W5_3/pip-freeze.txt
root=$(mktemp -d)
cp -a evidence/W8/W8_1R/world "$root/world"
python experiments/wl_w53_operational.py run "$root/world" "$root/attempts360.json" --target 360
python experiments/wl_w53_operational.py run "$root/world" "$root/attempts480.json" --target 480 --observe
python experiments/wl_w53_operational.py inspect "$root/world"
python experiments/wl_w81_view.py evidence/W4/W4_3/candidate-init/reference.json "$root/world/checkpoint.json" --law-sha256 de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c --node 48 --xy 46 46 --node 2160
```
Receta directa derivada de arnés y CLI verificados, bloque shell no ejecutado independientemente. Para inicio fresco seguir W8.1 hasta270 en workspace propio y continuar targets360/480; la evidencia de W8.2 usa copia del CP270 y todos sus recibos confirmados, no prueba de ejecución integral fresca 0..480 en un host. Único estado autoritativo checkpoint.json; conservar anchor.json, receipts/ y writer.lock, no borrar confirmados. CP480 objetivo blob965f1b59f085bec80349c80d0b33a5b9b1c823f0; 480 es horizonte administrativo actual, no avanzar más sin contrato nuevo. Regresión integral presupuestada: crear directorio vacío nuevo, `python experiments/wl_w82_smoke.py run /ruta/nueva` y `python experiments/wl_w82_smoke.py pack /ruta/nueva`; no ejecutar por lectura de receta.
2025 core/8100m², dx2, dt.1 nominal, seed2606120901 theta1; 480 pasos, 2 ciclos, 48s nominales. Continuidad270→480, 210 recibos nuevos exactos vs ciencia mismo host y 270 anteriores inmutados; observación espacial experimental v1 no mutante. 129.67s smoke +15.45s pack, RSS246040KiB, 231798601B evidencia con filas científicas nuevas; no confundir con costo de operación sola. No exactitud interhost universal, clima calibrado, evolución abierta ni multiescala integrada. W6.5 pequeña alternativa no integrada; no merge.
