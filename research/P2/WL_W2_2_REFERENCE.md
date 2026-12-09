# W2.2 — referencia física reversible
Pin ejecutable: d0aceb9de5c5c8d93ab07469b1d8bd00f0729845. Auditoría de archivo: 2029bc7928228ace6b7133a39b7b42f3d4205342. Entorno y perfil por seed en evidence/W2/W2_2_260612090{1,2}/pip-freeze.txt, python.txt y lscpu.txt. Reproducir con Python 3.13.18, dependencias fijadas y variables NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR; OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1. Desde raíz del checkout fijado, instalar con python -m pip install --only-binary=:all: -r evidence/W2/W2_2_2606120901/pip-freeze.txt.

A (2606120901) usa experiments/wl_w2_cli.py, B (2606120902) usa experiments/wl_w22_cli.py; no intercambiar checkpoints ni fusionar propietarios. Ejemplo A:
```sh
python experiments/wl_w2_cli.py --seed 2606120901 init /tmp/w22-A-init
python experiments/wl_w2_cli.py --seed 2606120901 advance /tmp/w22-A-init/checkpoint.json /tmp/w22-A-240 --steps 240
python experiments/wl_w2_cli.py --seed 2606120901 advance /tmp/w22-A-240/checkpoint.json /tmp/w22-A-480 --steps 240
python experiments/wl_w2_cli.py --seed 2606120901 inspect /tmp/w22-A-480/checkpoint.json
```
Para B sustituir CLI y seed por los indicados, usar rutas propias inexistentes. El ensayo A real partió de CP240 histórico exacto y ambas semillas avanzaron 210+30 desde CP240 con replay30 desde450 (opción --observe); B inició desde0. La receta fresca A está respaldada por W2.1 + continuidad W2.2, no una nueva prueba monolítica. También se pueden inspeccionar los CP480 retenidos en evidence/W2/W2_2_<seed>/phase480/checkpoint.json. Horizon480, dt nominal .1s, 225 celdas core, 900m2; balances, consulta no mutante y replay exacto bajo perfil probado. No inferir portabilidad universal ni evolución más allá del horizonte. Ver dictamen y protocolo.
