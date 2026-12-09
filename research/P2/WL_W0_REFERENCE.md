# W0.1 — candidato de referencia física (pendiente de prueba)
Base exacta CF02B, no nuevo motor. Linux/Ubuntu 24.04, Python 3.13.18, dependencias `evidence/P2/WL_CF_02B/live-run/pip-freeze.txt`. Desde checkout de esta rama:
```bash
python -m pip install --only-binary=:all: -r evidence/P2/WL_CF_02B/live-run/pip-freeze.txt
export NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python experiments/wl_w0_cli.py init /tmp/w0-initial
python experiments/wl_w0_cli.py advance /tmp/w0-initial/checkpoint.json /tmp/w0-phase1 --steps 120
python experiments/wl_w0_cli.py inspect /tmp/w0-phase1/checkpoint.json
python experiments/wl_w0_cli.py advance /tmp/w0-phase1/checkpoint.json /tmp/w0-phase2 --steps 120
```
Cada salida debe ser nueva, el checkpoint contiene estado material único y ley; consulta no escribe. No usar el mismo directorio para escritores concurrentes. Guard máximo 720 (72s nominales), semilla fija, no ciclo atmosférico autónomo ni mundo calibrado. Uso local pendiente de validación; no prometer Windows nativo. [Contrato experimental](WL_W0_1_PROTOCOLO.md).
