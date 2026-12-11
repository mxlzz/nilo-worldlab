# W4.2 — referencia física reversible
Pin 6595022972a6b9a4896e1e9cdc8a8ccec93ed2fc; perfil Python3.13.18, dependencias evidence/W4/W4_2/pip-freeze.txt, host y logs en ese directorio. Desde raíz del checkout fijado, instalar dependencias según freeze, exportar NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR y OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1.
```sh
python -m pip install --only-binary=:all: -r evidence/W4/W4_2/pip-freeze.txt
python experiments/wl_w42_cli.py --seed 2606120901 --size 47 init /tmp/w42-init
python experiments/wl_w42_cli.py --seed 2606120901 --size 47 advance /tmp/w42-init/checkpoint.json /tmp/w42-240 --steps 240
python experiments/wl_w42_cli.py --seed 2606120901 --size 47 advance /tmp/w42-240/checkpoint.json /tmp/w42-270 --steps 30
python experiments/wl_w42_cli.py --seed 2606120901 --size 47 inspect /tmp/w42-270/checkpoint.json
```
Rutas inexistentes y separadas. CP270 archivado evidence/W4/W4_2/scale270/checkpoint.json blob 820a0dff02c20bc27dd784982ca9f66de9776d31. --observe en replay30, --profile opcional. No cambiar parámetros, ley, tamaño ni seed de checkpoint. Estado único por ejecución, filas científicas completas, checkpoint atómico, reinicio causal, sin daemon. 2025 core/8100m², 270 pasos probados, horizonte de ley480; no afirmar 480 grande ya probado. W2.2 sigue pin independiente 225/480 dos semillas; W5.1 función causal sólo en ese dominio. [Dictamen](WL_W4_2_DICTAMEN.md).
