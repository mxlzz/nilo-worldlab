# WorldLab v0
Primer prototipo físico ejecutable, en rama aislada. Se puede iniciar el terreno, avanzar, cerrar/reanudar e inspeccionar sus stocks y mapas sin cambiar la física. No es el producto final: un solo escenario determinista, sin habitantes ni simulación indefinida.
## Instalación (Linux/WSL)
Se verificó con Python 3.12.16; referencia histórica CI 3.13.18. Requiere Git y Python con venv. El repositorio contiene evidencias grandes: el siguiente checkout disperso evita descargar la mayoría.
```bash
git clone --depth 1 --filter=blob:none --sparse --branch prototype/worldlab-v0 https://github.com/mxlzz/nilo-worldlab.git
cd nilo-worldlab
git sparse-checkout set --no-cone '/experiments/' '/prototype/' '/research/P3/RBD_SOURCE_MANIFEST.json' '/evidence/P3/RBD_SOURCE/' '/evidence/P2/WL_CF_02B/live-run/pip-freeze.txt' '/evidence/W11/W11_1/fixtures/W9.3/'
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r evidence/P2/WL_CF_02B/live-run/pip-freeze.txt
```
En Windows usar una distribución WSL con Python y Git (el bloqueo de archivos del motor es POSIX, no Windows nativo). El HTML se abre en cualquier navegador, sin servidor ni Internet. No se probó instalación en una PC Windows/WSL real.
## Tres comandos
Desde la raíz del checkout:
```bash
python prototype/worldlab.py init mi-mundo
python prototype/worldlab.py advance mi-mundo --steps 30
python prototype/worldlab.py view mi-mundo vista.html
```
Abrí `vista.html` en el navegador. Para continuar en cualquier momento, repetí solo los comandos de avance y visor. Cada proceso reanuda el checkpoint del mismo directorio, no vuelve a generar el mundo. El archivo HTML estático es de sólo lectura y no gobierna el reloj. `inspect mi-mundo` devuelve métricas en JSON; `advance ... --verify-reference` contrasta cada fila C con el oráculo archivado (opcional, más útil en diagnóstico).
La opción `init otro-mundo --drain` activa la frontera subterránea idealizada W11.3, ya validada aparte; no se reejecutó D en el smoke v0.
## Qué incluye
- Territorio 15×15 celdas físicas, 900 m², dx2m, dt0.1s; seed fija y lluvia prescrita.
- Relieve, sedimentos, infiltración, agua superficial/subterránea, atmósfera finita y calor.
- Checkpoint, recibos encadenados y bloqueo de escritor existentes. Se guardan estados locales, sin cuenta, GPU, APIs ni pago.
- Seis mapas de diagnóstico, balances y stocks; colores con escalas fijas y saturación explícita, no representación 3D.
- Horizonte validado C2400 pasos (240s nominales) / D1200 (120s). 1–600 pasos por comando. No exceder el horizonte ni extrapolar sin un nuevo contrato.
## Verificación
[Contrato](CONTRACT.md). Smoke local de C: 60 pasos en dos procesos 30+30, 60 filas históricas exactas, 30 recibos previos intactos, verificación de hashes de todos los archivos del mundo antes/después del visor en ambas épocas; rechazo de avance fuera de límite. Evidencia: [smoke.json](smoke.json), [sample.html](sample.html) generado al paso 60. El HTML fue validado estructuralmente (6×225 celdas); no se pudo abrir Chromium local por ejecutable ausente. No es benchmark de la PC del usuario.
Siguiente prioridad: probar el flujo de uso real y reducir fricción (lanzador y visualización en vivo/acotada), antes de ampliar física; luego resolver continuidad más allá de 240s con contrato específico.
