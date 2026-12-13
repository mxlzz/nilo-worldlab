# Reglas operativas

Al recibir «Continuá» leer README, OBJECTIVE, PLAN, METHODOLOGY, AGENTS, STATE, LOG, AUDIT, manifiestos y evidencia pertinente desde mxlzz/nilo-worldlab. Comprobar HEAD, trabajos activos, bloqueos, auditorías y duplicaciones. Nilo_public queda histórico: no escribir allí ni continuar en paralelo; si aparece avance nuevo, reconciliar antes de repetir.

1. Identificar unidad exacta, alineación, criterio de aceptación, antecedentes, hipótesis, controles y costo.
2. Ejecutar una unidad verificable; no crear infraestructura por comodidad. Consultar CI y logs de tareas lanzadas antes de repetir.
3. Cotejar gates previos, preservar positivos, negativos, fallos e inconclusos. Registrar evidencia, decisiones, parámetros, código, logs y entorno. No inventar resultados.
4. Escribir y releer GitHub, registrar LOG/plan/ADR/auditorías; solo al final actualizar STATE y verificarlo. No declarar persistencia no comprobada.
5. Al cerrar hito auditar alineación, evidencia, viabilidad y costo; decidir continuar/corregir/replantear/retroceder/detener. Auditor distinto cuando posible; de otro modo autoverificación.
6. Si usuario pide avanzar hasta intervención, encadenar unidades completas con guardado entre ellas dentro de límites de ejecución. Parar por bloqueo real, gasto no autorizado, cambio de objetivo/alcance/arquitectura definitiva/licencia/merge o finalización.

No organismos, cognición, conducta, LLM, sociedad, GUI final ni habitantes. Observación física no mutante. No duplicar stock ni fuente canónica. Mantener snapshot heredado inalterado; nuevos ensayos y modificaciones específicas versionados en research/ y experiments/ con referencias al código base. Workflows activos nuevos solo tras adaptar rutas, revisar permisos, insumos y retención. No activar históricos. Si falla la escritura, recuperar desde el último estado confirmado.
Dirección aprobada: leer ADR-WL-0001 y P2–P7 en PLAN; E7.1 negativa no bloquea P3–P6. No repetir montículos ni precisión interhost por inercia. Investigar capacidades del mundo, aplicar representación multiescala con propiedad exclusiva y selección física independiente del observador. No afirmar conversión general demostrada.

Preferencia operativa del usuario (2026-11-28): al terminar respuesta sin intervención necesaria y con próxima acción viable, incluir botón «Continúa» que envíe ese mensaje en el mismo chat, si la interfaz lo admite. No sustituye la verificación de GitHub ni implica ejecución de fondo.

## Operación paralela aprobada 2026-12-04
Aplicar research/WL_OP_002_PARALELISMO.md. Leer active_units en STATE, inspeccionar cada rama/CI y reconciliar resultados antes de nuevas unidades. Hasta tres unidades independientes, workers escriben sólo su rama, main único coordinador. Sustituye prohibición operativa de simultaneidad entre unidades independientes, no prohibición de modificar origen ni requisitos de merge.

## Cierre con Chat Monitor (2026-12-06)
Cuando el mensaje incluya marcadores de cierre de Chat Monitor, emitir exactamente uno de los proporcionados, en párrafo independiente de texto plano al final, sin texto posterior. Usar CONTINUAR si existe trabajo útil ejecutable sin intervención humana; WAITING sólo ante condición temporal comprobable en otro turno sin decisión humana (el monitor espera 1 minuto, luego 5 minutos y se detiene al tercer WAITING consecutivo); INTERVENCION si se requiere decisión, autorización, auditoría, resolver error/bloqueo o incertidumbre que impida continuar; FINALIZADO si terminó el trabajo solicitado. No usar WAITING por cuota, permisos o intervención humana. No inventar avances ni guardar identificadores de turno. Estas reglas complementan, no sustituyen, la verificación de GitHub y las reglas de investigación; no prometer ejecución de fondo.

## Agrupación y consolidación aprobadas 2026-12-08
Leer [ADR-WL-0002](research/P2/ADR-WL-0002_CONSOLIDACION_FISICA.md) junto al estado vigente. Tratar las etapas internas compatibles como una sola unidad científica, sin detenerse por cada archivo/fixture ni repetir P0 intacto. Encadenar preparación, pruebas, ejecución y cierre dentro de límites reales; si CI está pendiente, reconciliar sin relanzar ni abrir trabajo dependiente. Preservar gates, evidencia y escritura STATE al final. Priorizar referencia física conjunta tras SR09C; no abrir mejoras aisladas salvo brecha necesaria y valor marginal documentado. No integrar por decreto, no modificar G retrospectivamente ni adoptar arquitectura definitiva.

## Desarrollo acumulativo aprobado 2026-12-09
Leer ADR-WL-0003 junto a STATE. W0–W5 son la cola operativa; planes históricos conservados como evidencia, no ejecutar automáticamente. Priorizar referencia ejecutable, capacidades incorporadas, pruebas agrupadas y reutilización; aparcar brechas marginales con evidencia. CF02C suspendido, W0 inmediato. No merge, arquitectura definitiva, cambio de alcance ni pago sin autorización. No pedir aprobación para acciones reversibles rutinarias.
