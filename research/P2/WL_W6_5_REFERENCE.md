# W6.5 — referencia operativa pequeña reversible
2026-12-13. Pin de código y evidencia: fa9f2c6b1b3fa89de72c3a7647d42f4a7b803378; activación 5b76094ac6a59fb0ea9003e05c0a1ae7872c8341; [dictamen](WL_W6_5_DICTAMEN.md). W5.3 cf9d485c533197eafea9712fcfd3cc849b29c10e sigue referencia grande; dos perfiles alternativos, nunca dos propietarios en una ejecución. W6.4-S científico a0e791e5729fc9440374de89627a12be2f98a29f.
## Receta headless
Linux Ubuntu24.04, Python3.13.18, entorno y freeze del archivo. Desde checkout separado del pin (no modificar históricos), directorios de salida nuevos y absolutos fuera del checkout:
```sh
export NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pip install --only-binary=:all: -r evidence/P2/WL_CF_02B/live-run/pip-freeze.txt
python experiments/wl_w64s_cli.py --arm live init /tmp/w65-fresh
python experiments/wl_w65_operational.py init /tmp/w65-fresh/checkpoint.json /tmp/w65-world
python experiments/wl_w65_operational.py run /tmp/w65-world /tmp/w65-first.json --target 120
python experiments/wl_w65_operational.py inspect /tmp/w65-world
python experiments/wl_w65_operational.py run /tmp/w65-world /tmp/w65-resume.json --target 240 --observe
python experiments/wl_w65_operational.py inspect /tmp/w65-world
```
Usar rutas realmente nuevas, no relanzar sobre evidencia existente. El único estado material autoritativo es workspace/checkpoint.json; anchor.json, receipts/ y writer.lock son metadatos operativos imprescindibles para continuidad, no segundos inventarios. CP inicial debe corresponder a la ley live, verificar blob f3c8aa84472279cd5b482e3abca81a50ae6cdcc4. CP120/240 y recibos en evidencia del pin sólo comparación; no alimentar futuros al proceso. Regresión completa: `python experiments/wl_w65_smoke.py run /ruta/nueva` (crear directorio vacío previamente) y `... pack /ruta/nueva`, únicamente bajo presupuesto/autorización prospectiva. No ejecutar por lectura de receta.
## Alcance
225 celdas/900 m², seed2606120922, theta1, reloj nominal dt=.1s, 240 pasos probados desde init; horizonte administrativo 480 no probado >240. Lluvia nominal y gradiente acuífero inicial explícito, relajación seca gravitatoria casi toda inicial, sin ley húmeda ni tasa física calibrada. Un reinicio normal entre procesos, no prueba específica de crash abrupto en esta ley (wrapper intacto W5.3 sí ensayado). Consulta no mutante, rechazo cooperativo lock/corrupción/ley ajena, 240/240 recibos exactos mismo host; no resistencia universal a fallas ni exactitud interhost general. Escritos 12,956,541B, retenidos 150,621B (comparativo crudo); workspace real 150,873B. Recibos lineales, recover O(n), no benchmark de velocidad. No integración, merge, organismos ni E7/E8 cierre.
