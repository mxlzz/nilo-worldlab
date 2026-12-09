# Metodología experimental

Aplicar inherited/WORLD_RESEARCH/PROCEDIMIENTO_Y_AUDITORIA.md y los criterios E0–E8; no repetir 42 alternativas salvo brecha nueva. Antes de implementar, contrastar soluciones existentes, opción mínima/no implementar, evidencia original, licencias, dependencias y costo.

## Protocolo por unidad
- Pregunta vinculada al objetivo/hito, hipótesis falsable y nula, supuestos.
- Prerregistrar semillas, versiones, parámetros, entradas, controles (negativo, ablación, sham, plantilla o nulo según pregunta), métrica, umbral, presupuesto y parada. Si controles no discriminan, resultado inconcluso/no aprobado.
- Ejecutar mínima prueba y conservar código, entorno, comandos, logs, datos, resultados negativos y fallos instrumentales. No ajustar gates tras conocer resultados. CI SUCCESS no basta: cotejar criterios.
- Verificar masa, energía, identidad, geometría, causalidad, tiempo y unidades según corresponda. Distinguir unidad, laboratorio aislado, composición integrada, generalización y física calibrada. No inferir p iid de MCMC condicionado.
- Auditar valor marginal y alineación. Elegir continuar/corregir/replantear/retroceder/detener; preferir auditor distinto, declarar autoverificación si coincide.

## Contratos heredados
WorldEngine pin 3b9113ecfad884cab4b32081d138a15e6262ada8, alturas arbitrarias convertidas a nominales. Landlab 2.11 y PyBullet 3.2.7 separados, xarray propietario lógico, NetCDF y cache Bullet. No duplicar stocks. Terreno→contacto unilateral; no asumir retroacción. Relojes geomorfológico benchmark, Bullet y térmico independientes; no renombrar SI. Perfil P0-B-R: Python 3.13.18/3.11.18, NumPy 2.5.5/2.4.6, xarray 2026.9.0, SciPy 1.18.1/1.17.1; NPY_DISABLE_CPU_FEATURES=X86_V3,X86_V4,AVX512_ICL,AVX512_SPR y OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1. Exactitud solo bajo perfiles/hosts ensayados; no redondear referencias históricas.

## Persistencia
Probar restart completo sin replay del pasado, corrupción, identidad, cache y ausencia de futuro entregado al consumidor. Consultas no mutantes, replay sin instrumentación. Artefactos temporales: archivo con digest o regeneración comprobada, no URL eterna. Si faltan evidencias críticas, bloquear unidad afectada. No gasto pago sin autorización. Leer HEAD antes de cambios, resolver conflictos, verificar escrituras, actualizar STATE.json al final. No almacenar secretos.
## Alcance de reproducibilidad (ajuste aprobado 2026-11-24)
Distinguir persistencia exacta bajo entorno especificado y portabilidad numérica entre entornos. No cambiar retroactivamente dictámenes; cada nueva tolerancia requiere fundamento físico, registro anterior a nueva evaluación y controles de integridad exacta. Evidencia ya observada es retrospectiva, no confirmación independiente. Mantener estados discretos/identidad y balances exactos o con límites físicos heredados. No redondear hashes ni inferir equivalencia universal. Ver protocolo P1-C.2b-S.

## Prioridad funcional aprobada 2026-11-25
Toda unidad explica qué nueva capacidad del mundo obtiene, o por qué una precisión/invariante adicional es imprescindible para una capacidad ya prevista. Gate por entregable, costo y valor marginal; no repetir fenómeno aislado para obtener resultado favorable. Auditar mundo completo tras cada fase. P2–P7 en PLAN. Preservar clocks históricos; nuevas escalas/tiempos se justifican explícitamente en contratos prospectivos, no conversiones retrospectivas.

## Prioridad computacional ratificada 2026-11-30
El usuario confirma priorizar capacidades físicas y no optimizar prematuramente, sin olvidar viabilidad. Registrar tiempo, memoria, escala, perfil/host, parámetros y costo por unidad; comparar alternativas según riqueza física y costo. No extrapolar mediciones aisladas a mundo completo o PC doméstica; no fijar presupuesto duro de hardware sin medición. Optimización intensiva, paralelización/GPU y benchmarking local se difieren a E8 o a cuello de botella demostrado que impida una capacidad necesaria. Mantener representación multiescala y selección por actividad física independiente de observación, sin sacrificar conservación ni continuidad causal. No gasto pago ni arquitectura definitiva sin autorización. No cambia objetivo ni gates previos.

## Contribuciones reutilizables potenciales (2026-11-30)
A partir de la conversación sobre valor independiente de WorldLab, registrar en dictámenes hallazgos, contratos, contraejemplos y métodos transferibles cuando exista evidencia; distinguir antecedente conocido, adaptación y novedad comparativamente demostrada. No abrir línea comercial/publicación ni cambiar objetivos. P7.2D/I/J/K: caso reproducible de incompatibilidad de proyección de humedad ante transporte sólido y candidato conservativo nominal; no reclamar ley nueva, bug del proveedor ni validación empírica. Transiciones materiales multiescala con inventario exclusivo, activación física y continuidad causal siguen hipótesis prioritarias de interés técnico; contrastar antecedentes cuando corresponda. No crear entregables adicionales por inercia.

## Paralelismo de investigación aprobado 2026-12-04
Aplicar [WL-OP-002](research/WL_OP_002_PARALELISMO.md): hasta tres unidades independientes, ramas aisladas, main coordinador, dependencias verificadas, presupuesto cero, sin merge automático. No cambia la política de optimización de simulación.

## Consolidación y economía operativa aprobadas 2026-12-08
Aplicar [ADR-WL-0002](research/P2/ADR-WL-0002_CONSOLIDACION_FISICA.md). Unidad por capacidad/pregunta científica; agrupar preparación, implementación, controles, ejecución y readback compatibles, preservando dependencias, preregistro, presupuesto y retención. Separar sólo por bloqueo/latencia/límite real o independencia causal. Reutilizar arneses y fixtures verificados, no repetir controles no afectados ni construir infraestructura genérica por inercia. Priorizar coexistencia de capacidades, declarar valor marginal y decisión que cambiaría cada resultado; aceptar negativos válidos sin prolongar automáticamente. Una síntesis por unidad con referencias a LOG/AUDIT y STATE final verificado. No relajar gates ni sustituir auditoría. Secuencia SR09C → CF-01 referencia reversible → CF-02 evolución conjunta → CF-03 brechas multiescala justificadas. No merge/adopción definitiva.

## Desarrollo acumulativo aprobado 2026-12-09
Aplicar [ADR-WL-0003](research/P2/ADR-WL-0003_MUNDO_ACUMULATIVO.md): entregable W0–W5 con receta, estado, regresión, alcance, capacidades, costo y brecha prioritaria. Experimentos agrupados, reusar evidencia; nuevos gates prospectivos proporcionados al riesgo. No alterar gates históricos. CF02C suspendido; W0 primero. Preservar registros, negativa válida, fuente física única y límites.
