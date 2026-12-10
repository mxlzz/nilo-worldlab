# W5.1 — Persistencia funcional, PASS limitado
2026-12-10. Protocolo 503ebf265867cbcfd2394f89a1634a960faa9504 intacto. [Run 48630153090](https://github.com/mxlzz/nilo-worldlab/actions/runs/48630153090), ambos jobs SUCCESS (149451563687,149453015144). Activación afa00710d5345642f364dc4dc595712438231e3c, archivo final 3e48df90f14baf68bd1b061791992e0bbe58f502; dos commits de evidencia exclusivamente (95f63e08 y 3e48df90). Resultados A 2943dd7f09cf4dd48c5cbd478b1b0716902610d1, B 8a32efbfc0d1c1dfcd43f6307e3ab6fc20307a55. Relectura coordinador independiente de los resúmenes, no auditor independiente humano.

## Gates
- G0 PASS limitado: auditor temporal previo a física verifica ZIP/CRC/hashes y cadena/ley de 480 activas A +480 activas B y 240 control B históricos. Retained proofs A ed4d9eeb (24 entradas), B25b8b0f9 (25 entradas). Fixtures, igualdad de init y primera propuesta exacta A, control B init exacto y continuación CP240, rechazo cruzado, stock fijo, actividad no sedimentaria, auditor aritmético y guard íntegros según ejecución; 510+270 intentos exactos confirmados por attempts. No repetir activos. Máx agua A5.5842e-13/B9.3209e-13m³; energía .000474113/.000487468J; clase0 en ambos. A AMD EPYC9V74, B Intel Xeon6975P-C; no generalizar exactitud interhost.
- G1 PASS 4/4 ventanas, 12/12 gates; 240/240 pasos de las ventanas cumplen umbrales de capacidad y subcota, 4/4 de reducción export. Se recalcularon mínimos, recuentos, sumas y gates a partir de las 240 filas compactas de resultados, no de ZIP físicos nuevos.

| Seed | Ventana | min delta C y B m³ | mediana delta C y B m³ | out control m³ | out live m³ | reducción m³ | reducción % |
|---|---|---:|---:|---:|---:|---:|---:|
|A|181..240|1.558290|2.092195|.862784|.707153|.155631|18.038|
|A|421..480|6.769059|7.265207|1.093075|.558406|.534670|48.914|
|B|181..240|1.500294|1.984655|1.013575|.819096|.194479|19.187|
|B|421..480|6.302836|6.823507|1.259778|.637908|.621870|49.363|

C/B deltas numéricamente iguales en ventanas, agua superficial bajo cota ocupada en diferencia, no prueba edad de agua ni mediación exclusivamente geométrica. B primer ciclo es retrospectivo; A dos ciclos y B segundo son comparaciones con control nuevo y activa conocida, no confirmación ciega. Hipótesis acotada respaldada; no cierre E7, no generalización a semillas nuevas, ni permanencia de una depresión individual (métrica global), ni persistencia más allá de 480 pasos nominales (.1 s), ni calibración. No ajustar gates.
- G2 PASS: 30/30 replay por seed, índices SHA256 de miembros coinciden y blob CP480 idéntico al replay; consulta no mutante y rechazo cruzado según productor. Exactitud por host, no universal.
- G3 PASS limitado: manifiestos A67/B54 entradas +2 manifiestos =123 rutas nuevas exclusivamente evidence/W5, diff 2 commits sin cambios a fuente. 11 ZIP (7+4), 780 miembros (510+270), 60959943 bytes ZIP. Índices de ZIP y manifest SHA256 concordantes, pack productor CRC+SHA256 roundtrip y verificación manifest CI exitosos, exit0 ambos. Coordinador no descargó ni recalculó independientemente los bytes de ZIP nuevos: no confundir readback de metadatos con rehash remoto. Retención durable por Git y pin, sin nuevos jobs de auditoría por rutina (no promoción de modelo nuevo; revisar bytes si se usan como insumos). Wall runner A65.6418/B33.5738s, RSS210828/211540KiB, dos jobs públicos gratuitos, pago0.

## Decisión
Mantener W2.2 pin físico d0aceb9de5c5c8d93ab07469b1d8bd00f0729845 y ampliar evidencia funcional W5.1 mediante pin de archivo 3e48df90f14baf68bd1b061791992e0bbe58f502. No nueva ley ni merge. W5 parcial, E7/E8 abiertas, CF02C suspendido; no insistir en más semillas ni trazadores por inercia. Siguiente inversión: [W4.2 consolidación de capacidades materiales a escala territorial](WL_W4_2_PRIORIDAD.md), elección reversible por ADR-WL-0003. Autoverificación.
