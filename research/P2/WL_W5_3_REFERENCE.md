# W5.3 — referencia operativa diversa reversible
Pin cf9d485c533197eafea9712fcfd3cc849b29c10e. Python3.13.18, Linux, perfil NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR; OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1.
```sh
python -m pip install --only-binary=:all: -r evidence/W5/W5_3/pip-freeze.txt
python experiments/wl_w43_cli.py --seed 2606120901 --regime candidate init /tmp/w53-init
python experiments/wl_w53_operational.py init /tmp/w53-init/checkpoint.json /tmp/w53-world
python experiments/wl_w53_operational.py inspect /tmp/w53-world
```
Init fresco probado CP0 exacto, sin dinámica operativa desde0 en W5.3. Para sufijo validado:
```sh
python experiments/wl_w53_operational.py init evidence/W4/W4_3/candidate-tail/checkpoint.json /tmp/w53-suffix
python experiments/wl_w53_operational.py run /tmp/w53-suffix /tmp/w53-attempts.json --target 270
python experiments/wl_w53_operational.py inspect /tmp/w53-suffix
```
Reanudar mismo workspace con target absoluto mayor al epoch, horizonte480 administrativo no validado a escala. No mezclar leyes ni convertir CP, conservar carpeta completa, único CP autoritativo, recibos no materiales. No borrar confirmados. W5.2 previo intacto; CLI W4.3 científica conserva filas completas. CP270 archivado evidence/W5/W5_3/normal/checkpoint.json, exacto mismo host vs interrumpido y científico. [Dictamen](WL_W5_3_DICTAMEN.md).
