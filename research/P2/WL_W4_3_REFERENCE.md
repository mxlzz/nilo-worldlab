# W4.3 — referencia científica reversible
Pin 032275e9a83fc9f7e6e9946999b94c0bb7a30259. Python3.13.18, dependencias evidence/W4/W4_3/pip-freeze.txt, perfil NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR; OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1. Desde raíz checkout fijado:
```sh
python -m pip install --only-binary=:all: -r evidence/W4/W4_3/pip-freeze.txt
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate init /tmp/w43-init
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate advance /tmp/w43-init/checkpoint.json /tmp/w43-210 --steps 210
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate advance /tmp/w43-210/checkpoint.json /tmp/w43-240 --steps 30
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate inspect /tmp/w43-240/checkpoint.json
```
Para baseline usar regime baseline desde init y rutas nuevas. No mezclar CP ni leyes; CP240 candidate evidence/W4/W4_3/candidate-tail/checkpoint.json blob a960d4eb7f107ef91773e4d7bfb2f705e0eedfce; baseline evidence/W4/W4_3/baseline/checkpoint.json blob90fabd43c38f7db084add500a904ca3a975848fe. Estado único, filas completas, consulta no mutante, restart exacto mismo host en candidato. 2025/240 probado, horizonte480 administrativo, no claim exactitud interhost ni W5.2 operativo integrado. [Dictamen](WL_W4_3_DICTAMEN.md).
