# W5.2 — referencia operativa reversible
Pin d1b5c087e4a184cf5213c241a4b936fe65db18db; dependencias y perfil en evidence/W5/W5_2/{pip-freeze.txt,python.txt,lscpu.txt}. Python3.13.18, NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR, OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1, Linux.
```sh
python -m pip install --only-binary=:all: -r evidence/W5/W5_2/pip-freeze.txt
python experiments/wl_w52_operational.py init evidence/W4/W4_2/scale270/checkpoint.json /tmp/w52-world
python experiments/wl_w52_operational.py run /tmp/w52-world /tmp/w52-attempts.json --target 300
python experiments/wl_w52_operational.py inspect /tmp/w52-world
```
Workspace inexistente al init, conservar carpeta completa (anchor, receipts, lock y CP). Para reanudar mismo workspace con target absoluto > epoch actual, sin init nuevo. El CP es owner único; recibos no material. Guard ley e integridad, lock, recuperación de pendientes. Consultar sólo CP no mutante; run comprueba cadena. No borrar ni reescribir recibos confirmados. Flags de inyección fault sólo experimentales. No copiar futuro al productor. No usar para auditoría científica que requiere filas completas; CLI W4.2 sigue disponible. CP300 archivado evidence/W5/W5_2/normal/checkpoint.json, rama interrumpida misma identidad. [Dictamen](WL_W5_2_DICTAMEN.md).
