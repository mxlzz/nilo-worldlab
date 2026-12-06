# Auditoría de continuidad — 2026-11-24

Autoverificación documental del diseñador, no nueva reproducción científica. Origen fijado 0448ea6e5e02d77142cec270ea99ac0773493fc1; el corte dc1fdff166f75311ffcb7b72a3ac67c0f99cdb06 quedó superado por 12 commits. Revisión inicial: 42 alternativas, 18 ADR, cierres y resultados críticos; no revisión línea por línea de todos los archivos.

## Estado consolidado
E0: selección modular experimental (42 alternativas, seis familias ensayadas). E1: materia/owner, balances y calor/fase aislados. E2: dos leyes locales. E3: agregado granular causal H26/H28 contra nulo condicionado. E4: generación 2.5D. E5: suelo→contacto unilateral; H32 no pasó contacto aguas abajo. E6: reinicio de subsistemas y P0 bajo perfil limitado. Todos cierres provisionales. E7 abierta; E8 no iniciada.
Negativos: H19 nulo explica patrón; H21–23 estructura no validada; H36 soporte no robusto; H41 control de cruce inválido; H42 original no repetible, H42b geometría positiva contra nulo, no calor. P0-B nativa falló hashes por entorno, B-R aprobada con perfil común.
P0-C CI 45445405808; P0-D CI 45447643891: 4 casos, 125 granos, siete épocas, 12 estados de sufijo exactos Intel→AMD, consulta no mutante en caso probado, rechazo de petición duplicada. El workflow posterior 61866343 no tiene CI propia; evidencia corresponde a 9e1a6540. P0-E completo, GO condicional capacidad nueva y NO-GO motor final. Usuario aprobó P1.
P1-A original CI 45449986939 FAILURE por instrumento antes de FiPy. P1-A-R CI 45488606315 SUCCESS y WORLD_EVAL_JSON con gates vacíos, ver evidence/P1-A-R_READBACK.md. No afirmar energía integrada ni retroacción viva.

## Brechas
Tiempo/unidades nominales, falta de retroacción ambiental y diversidad funcional, portabilidad restringida, acople unilateral, 2.5D y ROI, rendimiento solo en escenarios pequeños, arneses específicos y artefactos temporales. Priorizar P1-B contrato material/energético. No crear scheduler, GUI, motor completo ni nuevos montículos sin evidencia. Chrono, BMI/HELICS, FiPy, modelos de agua o DEM/CFD solo si una necesidad demostrada lo justifica. Revisión heredada no exhaustiva.

La migración no valida automáticamente la física. Verificar cobertura, hashes, evidencia y exclusividad antes de habilitar ciencia. Si binarios no se recuperan, no afirmar preservación íntegra.

## Cierre WL-M
Ver [verificación](evidence/MIGRATION_VERIFICATION.md): 314/314 blobs heredados, 58/58 artefactos con digest, 487 ejecuciones inventariadas y 481 ZIP de logs. Seis fallos históricos sin jobs devuelven 404; se preservan metadatos y no bloquean P1-B.1. Simulación documental satisfactoria; no auditoría científica independiente. Siguiente tarea P1-B.1.
## P1-B.1 — autoverificación documental
Alineación: P1/E7, consecuencia ambiental atribuida a materia existente. Rechazada proyección gruesa como única solución espacial y lámina duplicada; propuesta partición fija de ROI con energía de columna completa. Flujos brutos nativos existen en fuente etiquetada Landlab 2.11.0; compatibilidad y balances no comprobados en ejecución. Conservación de entalpía no puede deducirse del delta masa. B.2a debe verificar campos, rutas, masas y export contra P0-D, sin modificar ley de erosión. Supuestos de mezcla/aislamiento y tiempos nominales declarados. GO documental únicamente, P1-B no aprobada; E7 abierta. Sin auditor independiente. Ver protocolo.

## P1-B.2a — GO instrumental
# P1-B.2a — Resultado y auditoría

CI [45502145469](https://github.com/mxlzz/nilo-worldlab/actions/runs/45502145469), job 138827906462, commit 41d52b3a00e16276c8f504d5d283292f8f22f2cb. SUCCESS y lectura WORLD_EVAL_JSON: cero gates fallidos, 72 pasos, 28/28 hashes de suelo exactos, K0 sin flujos, control H33 sin instrumentación exacto. Cuatro archivos NPZ con digests en JSON. Tiempo Python 1.384 s, job 40 s. Máximo residual nodal de masa 7.28e-10 kg; de flujo 5.03e-10 kg; rutas 4.66e-10 kg; residual export cero. Export total en casos activos 32.52 y 34.06 millones kg nominales; no equivale a energía transferida. Versiones y perfil correctos. Aceptación instrumental, no prueba de transporte energético.

Autoverificación: cumple P1-B.2a, sin modificación de física heredada. El protocolo no exige auditor externo para unidad. B.2b puede iniciarse solamente tras retención durable de NPZ y verificación de su digest. No usar tracker como verdad si no coincide con datos efectivos. Artefacto 14969549342, digest sha256:60028665102c3eb233b3c9d7ad15048be157e39d20189b69f831448bc76e635c, 782522 bytes, vence 2026-12-24T22:34:52Z. Se conserva JSON íntegro y se archiva ZIP/log en evidencia. No confundir success CI con éxito de P1-B.

## P1-B.2b — GO transporte reducido
# P1-B.2b — Resultado y autoverificación

CI [45503529832](https://github.com/mxlzz/nilo-worldlab/actions/runs/45503529832), job 138832700033, commit be379a9f626930d1c4b37f1f84060a22fb43808d. WORLD_EVAL_JSON leído: gates vacíos, ocho casos (dos seeds, K0/.1, concentración uniforme/heterogénea), 144 pasos de transporte. Error máximo tracker 4.191e-9 J/nodo frente a .01 J; residual máximo por operación 2.3842e-7 J; K0 sin export, transporte activo positivo, cadena analítica 1000 J removidos, 600 J depositados, 400 J exportados; segundo caso convergente, dos cadenas, masa cero, energía cero, remapeos 30/60/120, controles de corrupción y NetCDF roundtrip pasaron. Tiempo del script 4.069 s. Entradas archivadas B.2a verificadas por digest; los flujos de contraste se regeneraron solo para comparación del tracker, sin mecánica ni térmica.

Dictamen: B.2b pasa los gates registrados en propietario reducido. No valida integración con owner P0-D, transferencia física térmica real, restart causal ni E7. El esquema de prueba utiliza IDs de grano sintéticos 0..124 y masas .025 kg; la validación de identidad contra referencia externa se prueba en corrupción analítica, no en el owner completo; B.2c deberá usar IDs reales del snapshot y comprobar su proyección P0-D. El rechazo de step repetido también puede activarse por predecesor de masa inválido; no extrapolar a idempotencia del mundo vivo. No se modifican tolerancias. Autoverificación propia, tracker nativo como contraste de modelo de transporte, no auditor independiente.

Artefacto 14972836210, SHA256 c6fe9dd45be37cef2d420aa90825b53756105cb2572178959ec40a35c5000d6e, 664976 bytes. Archivo durable antes de B.2c.

## P1-B.2c — GO limitado
# P1-B.2c — Resultado y cierre condicionado de P1-B

CI [45504052684](https://github.com/mxlzz/nilo-worldlab/actions/runs/45504052684), job 138834510925, commit 694fb7e7647f364f01860023be0d515a3327f266. WORLD_EVAL_JSON leído: 4 casos, gates vacíos, 44 outputs, 34.867 s script. Perfil heredado Python 3.11.18, FiPy 4.0.3, Bullet 3.2.7. Dos activos y K0; controles de igual dosis, 32 permutaciones por caso, flujo cero, conducción cero, replay bit-exacto seed7321, proyección P0-D exacta, roundtrip y corrupción. 324000 J de entrada; residual radiativo máximo 1.1642e-10 J; residual transporte máximo 5.821e-11 J. El mayor componente frío (>=.025 K) a 60×60 fue 521 y 478 celdas frente a P95 9 y 12, respectivamente; 0/32 igualan o exceden cada activo. Ambos conservan tamaño de componente tras tres pasos sedimentarios, pero déficit máximo baja de .25 K a .146/.0655 K, promedio .03951→.02307 y .03840→.01009 K. Export energético 32807.5/20538.9 J; suelo fuera del nodo ROI 105287.2/102714.5 J; K0 mapa y energía idénticos. Sensibilidad 30/120 vs 60: área fría inicial -1.63% a +4.75%, energía suelo -0.495% a +0.296%. A 120, componente posterior menor que inicial (1.400→1.2925 y 1.325→1.241875 m² nominales), por tanto no afirmar invariancia de área a toda resolución. Los nulos de igual dosis son permutaciones de carga, no geometrías físicamente realizables; 1/33 es rango de referencia no inferencia universal.

## Auditoría de alcance
B.2a/b/c satisfacen sus criterios. P1-B demuestra contabilidad material-energética y consecuencia térmica de geometría autoformada en snapshots, con transporte de entalpía por flujos archivados. No se ejecutó mecánica nueva ni se realimentó calor a fuerzas, erosión o química. El control desnudo solo elimina oclusión, conserva el inventario granular como stock inactivo en la contabilidad. El estado epoch1 se usa como referencia retenida, no como reinicio causal. El modelo mezcla toda la columna, no es suelo calibrado; la preservación del área a 60 es en parte consecuencia algebraica del reparto uniforme de erosión y deposición, no evidencia de protección dinámica. Relojes independientes, radiación sin emisión ni acople térmico con roca/agua. El operador es una clausura pasiva de laboratorio y no prueba acoplamiento bidireccional. La prueba de corrupción es de energía total, no toda corrupción compensada; el siguiente protocolo debe cubrir integridad vía digest y referencia externa. Autoverificación propia; no auditor independiente. P1-C habilitable después de archivar datos, con protocolo específico; E7 sigue abierta y E8 pendiente.

Artefacto 14973541094, 5810261 bytes, digest 4a763034d7b43416e37db5d4bc56e382cb67a8534425bc6c4f1884cb680a1789. No considerar duradero hasta archivo verificado.

## P1-B cierre y P1-C.1
Archivo B.2c íntegro comprobado en CI 45516061554. GO P1-C conforme al plan original, con separación producer/consumer sin futuro, test de independencia de observación y control de pose congelada. E7 abierta. No cambia objetivo ni arquitectura definitiva. Autoverificación documental propia, no ejecución de C.

# C.2a primer intento — fallo instrumental
CI 45516385783, job 138876785621, commit 510f99fb5a5768052bbb5a76a3913720ec33145b, FAILURE. Cuatro casos detenidos por ValueError('three native steps') en compare_flux tras epoch0, sin checkpoints/controles ni resultado científico C.2a. Los campos reales por paso son before, after, erosion, deposition, influx, outflux, bedrock, receiver, order, active, core (11), tanto en B.2a como en el worker vivo. El comparador exigía 36 en lugar de 33 aunque los valores comparados no habían fallado. Fallo anticipado en STATE antes de lectura del resultado. Corregir por igualdad de conjuntos de nombres exactos, sin cambiar gates de masa, energía, hashes ni dinámica. Un único reintento instrumental autorizado por C.1. Revisar estáticamente el resto antes de relanzar. Job 112 s, cuatro propietarios epoch0 archivados; no extrapolar a evolución. Artefacto 14977782549, 126628 bytes, digest 3c964d5c0e344804450b7485ee774221433390dd8506a0080c57d879a1b200bf. Autoverificación.

# P1-C.2a — resultado del reintento instrumental
CI 45516933103, job 138878664062, commit 9602e498ba8c01af456e6ac719b5976e33498078. SUCCESS; WORLD_EVAL_JSON sin gates fallidos. Cuatro escenarios, siete épocas, 28 proyecciones y huellas mecánicas históricas exactas, 72 pasos sedimentarios, todos los campos de flujo comparados con diferencia cero. Controles observerless, zero_flux y frozen, siete épocas cada uno: trayectoria idéntica; observerless también owner térmico y mapas exactos; zero_flux energía cero; frozen diferencia máxima de campo 0,450,990,1530,2160,2700,3240 J (épocas 0–6), igual dosis. Se verificó igualdad de epoch0 con B.2c. 2268000 J incidentes por caso principal; máximo residual global por operación 5.588e-9 J frente a .01 J. Activos: export 262751/191454 J, resto del suelo 1193397/1404684 J, ROI 429442/310422 J, granos 382410/361440 J. Temperatura máxima nominal de granos finales 538.5/552 K activos, 547.5/556.5 K K0; advertencia de modelo sin emisión ni cambio de fase, no clima real. 147 outputs y 12 archivos checkpoint; script 212 s, job 277 s, RSS productor por caso ~225–227 MiB (no medida total simultánea). Fallo anterior conservado, reparación de comparador única, no cambio de física ni criterio. GO C.2b solo tras archivo durable; todavía no se validó restart térmico. Comparación frozen identifica sensibilidad a geometría, no retroacción sobre fuerzas o erosión. Auditoría propia. Artefactos 14977708755 (3748368 bytes, fd0ba07f97a2e0f9121bc5cdf6b19ba37d2dcd06a1c751a193fa60d40b271d7d), 14977883611 (406952 bytes, a81ecf3bb6091b2e4a0578baaa3b84702a1e40f2ee8db93e7a91f1577e1f5be6).

# P1-C.2b — comparación exacta fallida, diagnóstico pendiente
CI 45518264979 (commit 3f69867d02821b2f987a48d6f8b8882319dda08f). Consumer 138883242535 SUCCESS, sin gates fallidos, 4 casos, 12 sufijos, 2160 pasos Bullet + 9 suelo + 18 térmicos por caso, 28/28 controles de corrupción, aislamiento inputs raw/checkpoint y ausencia de git confirmados. Comparador 138884215130 FAILURE por epoch logical mismatch 7321_0.0:4. Lectura cruzada logs: historias mecánicas y checkpoint hash exactos 4/4, proyección/flujo/rayos exactos 12/12, owner hash distinto 12/12. Diferencias numéricas adicionales en ledger/transport seed7321 K=.1 orden 1e-10 J, no cambiar tolerancias: criterio exige exactitud. Productor Intel Xeon 6975P-C, consumidor AMD EPYC 7763, perfil NumPy heredado; hipótesis diferencia de backend numérico y/o layout, aún sin demostrar. Diagnóstico de arrays retenidos únicamente, no repetir evolución, no declarar P1-C aprobada ni habilitar P1-D. Autoverificación.

# C.2b — dictamen diagnóstico de archivos retenidos

Archivo 45519166290 SUCCESS, commit 630e99ab2bff3541611542ae7ddc43070539fbd8, manifiesto y diagnostic.json verificados. 12/12 E_roi difieren (50–299 celdas, máximo 9.095e-13 J y 9 ULP); dos estados 7321 activo con E_coarse_rest distinto (hasta 7.276e-12 J y 2 ULP) y export (hasta 5.821e-11 J). Resto de campos, flujos y rayos exactos; evidencia negativa del criterio de exactitud, no pérdida material ni fallo de integridad. No atribuir causa a Intel/AMD sin mismo input probado. Mantener P1-C no aprobada, P1-D bloqueada. D2 protocolo mínimo para aislar operación y comprobar perfil OpenBLAS, no reintento científico. No redondear ni relajar tolerancia. Fallo YAML de archivo resuelto sin física. Autoverificación.

# P1-C.2b-D2 — Resultado inconcluso entre arquitecturas

CI 45519386325 SUCCESS, jobs 138887077348, 138887077749, commit b1eb87a408e6f5629f9198c1ec961a3b0ee3f7f8. Ambos runners asignados Intel Xeon 6975P-C, no AMD. Cuatro procesos por job (dos native, dos fixed); dos casos por proceso. Perfiles verificados por threadpoolctl: NumPy OpenBLAS 0.3.31.188.0 y SciPy OpenBLAS 0.3.30, ambos un hilo; native SkylakeX, fixed Nehalem. Inputs, transporte y rayos idénticos entre perfiles y repeticiones. Native reproduce exactamente los hashes del productor Intel en los dos casos; fixed genera hashes diferentes de native pero idénticos en las cuatro ejecuciones fixed en Intel. Diferencia máxima E_roi respecto a referencia 3.411e-13 J (K0) y 1.422e-13 J (activo); E_rest exacto. Esto demuestra sensibilidad a la selección del backend durante el bloque térmico, no identifica todavía la causa completa de la divergencia AMD ni prueba corrección interhost Intel/AMD. No se reejecutó mecánica ni Landlab.

**Dictamen: inconcluso según protocolo D2; NO-GO C.2b-R y P1-D.** Se agotaron los dos jobs de diagnóstico prerregistrados, no el reintento científico C.2b. No seleccionar perfiles adicionales ni lanzar repetidamente runners al azar. Alternativas: (1) conservar criterio exacto y autorizar una única verificación D2 adicional en AMD con el mismo código/entradas/perfiles, mediante runner ya disponible o ejecución local verificable; (2) redefinir explícitamente alcance de portabilidad, sin borrar resultado negativo ni considerar C.2b originalmente aprobada; (3) detener P1 en su estado validado parcial. Se recomienda (1), con presupuesto acotado, sin repetir evolución del mundo. La disponibilidad de runner AMD controlable no se ha demostrado. Requiere decisión de alcance/presupuesto diagnóstico, no gasto pago. Autoverificación propia.

# D2-AMD — asignación no disponible

Autorización del usuario registrada. CI 45521624938, job 138894645543, commit e2d6b8e0b3bdbc130c46834775ebbc2591df8a43. Una asignación gratuita estándar: GenuineIntel Xeon 6975P-C, el filtro AMD falla correctamente antes de checkout, instalación y diagnóstico. No se ejecutó cálculo científico ni se consumió reintento C.2b. Artefacto CPU 14979774311 (1365 bytes, sha256 71a2e3bcc681048c3e4581b5350b2620583959caa9ba18d19cca48dc14b1b96a). GitHub no ofrece selector de fabricante CPU para runner estándar documentado. No se verificó acceso gratuito dirigido a AMD. NO-GO C.2b-R/P1-D según gates vigentes. No repetir asignaciones aleatorias; conservar todos resultados. Próxima decisión: disponer de AMD x86_64 Linux verificable o revisar explícitamente alcance de reproducibilidad (preferible preservar criterio estricto en perfil y hardware especificados, y distinguir portabilidad numérica como criterio separado antes de nuevos ensayos). No reinterpretar C.2b como aprobada. Autoverificación propia.

# S1/S2 — ejecución inconclusa por asignación
 
CI 45531989960, commit b215075b8693c5bc01fd58d318ce5e4424f41f1a. Consumer job 138929304996 GenuineIntel Xeon Platinum 8573C, no 6975P-C. Guard detuvo antes de checkout/instalación; comparador y S2 omitidos. No artefactos, no cálculos ni resultado científico nuevo. Log íntegro recuperado por API y job metadata archivados. S1 original inconclusa, S2 no ejecutada, C.2b original negativa. No repetir selección aleatoria.
 
Alternativa operativa dentro del alcance ya aprobado: referencia continua nueva y consumidor en procesos separados del mismo runner, publicación remota y eliminación local de futuro antes de consumidor, comparación en job posterior. No seleccionar CPU a priori; ejecutar todos gates C.2a sin cambiar referencias, si falla detener. Nueva unidad S1-H, no reetiquetar S1. Mayor costo (regenerar referencia) justificado por bloqueo de asignación y prueba de persistencia en un entorno único. No extrapolar portabilidad; S2 seguirá comparando los archivos históricos Intel→AMD. Autoverificación.

# P1-C.2b-S1-H / S2 — resultados CI
 
CI 45539671147 SUCCESS, commit 714ff70d7e96b831ddf1e8899c6318a8daae92ad. same_host 138954816297, compare 138956898635, portability 138957013645. Productor y consumidor Intel Xeon 6975P-C, mismo host, procesos separados, referencia/checkpoint publicados y futuro local retirado. Nueva referencia cumple todos gates C.2a (4x7 épocas, controles frozen/observerless/zero_flux, 147 outputs, 12 checkpoint files). S1-H consumidor 4 casos, 36 outputs, 12 estados exactos por digest y archivos epoch/flux/ray todos byte-exactos; 28 controles de corrupción, 2160 Bullet +9 soil+18 térmicos nuevos por caso, no replay. Comparador externo verificó perfiles runtime iguales. Productor por caso 28.99–32.97 s, RSS 230552–233352 KiB, consumidor 10.37–10.60 s, RSS 227520–227784 KiB (no total simultáneo). No afirmar aislamiento adversarial ni restart entre máquinas. Hashes de los 12 owners nuevos coinciden con los del productor histórico según logs; archivo histórico intacto.
 
S2 retrospectiva sobre Intel→AMD original, 12/12 estados compatibles, 24/24 controles adicionales (1J y 1J compensado), exactitud de campos discretos/no energéticos y E_grain, flujos/rayos, métricas y balance. Máximo delta local E_roi 9.095e-13 J, E_coarse_rest 7.276e-12 J (<1e-7 J); máximo L1 combinado 1.000102e-10 J (<1e-4 J); export 5.821e-11 J; residual ledger 5.588e-9 J (<.01 J). No prueba prospectiva independiente ni causa AMD resuelta; C.2b original sigue negativa y S1 original inconclusa. No ajustar tolerancias, no redondear hashes. Gate S1-H y S2 satisfecho según logs; cierre P1-C condicionado a archivo durable y readback. P1-D siguiente auditoría con alcance same-host. E7 abierta E8 pendiente. Autoverificación, no auditor independiente.

# P1-D.1 — Resultado del contraste térmico acumulado
 
CI 45541091512 SUCCESS, job 138959500098, commit d4a952c23cf353566769d4d6abe3c70a500df8d0. AMD EPYC 7763, perfil heredado, script 1.864 s; no nueva mecánica ni solución FiPy, solo transporte sobre flujos archivados y control analítico. Gates vacíos, 28/28 estados, controles epoch0 B2c correctos, conservación y hashes validados. No corresponde reabrir D2 por asignación AMD: otro problema y D2 terminó inconcluso.
 
| Caso | Componente frío inicial/final (celdas, .0025 m² nominal/celda) | Déficit máximo final K | Déficit medio final K |
|---|---:|---:|---:|
| 7321_0.0 | 521/916 | 1.749970 | 0.294167 |
| 7321_0.1 | 521/921 | 3.335612 | 0.579773 |
| 8128_0.0 | 478/861 | 1.749912 | 0.279444 |
| 8128_0.1 | 478/847 | 2.759749 | 0.445516 |
 
0/28 estados con celdas significativamente más cálidas que bare (umbral -1e-7 K); residuales bare por estado <=4.657e-10 J. Frozen 7321 activo al final 850 celdas frente a 921 actual; déficit medio .527281 vs .579773 K, máximo prácticamente igual; delta campo ROI actual/frozen máximo 143.194 J por celda. Dosis total igual, pero interceptación acumulada difiere: efecto combina dosis interceptada y distribución, no aisla ventaja espacial a igual dosis sobre todo el horizonte. K0 acumula déficit por ausencia de emisión; activos mayor máximo final en parte por reducción de capacidad térmica de columna bajo erosión, no mayor refrigeración absoluta. La temperatura máxima actual está casi igual a bare (diferencia final 0.0000896/0.0003158 K activos). El área fría significa déficit relativo, no temperatura inferior a inicial. El stock granos captura energía que no llega al suelo; menor export térmico activo frente a bare (262751 vs315156 J /191454 vs227520 J), pero export material igual y no retroacción en fuerzas ni erosión. No clima calibrado, no ventaja biológica, no demostrar función frente a plantilla óptima ni novedad abierta. Archivo 14989690672, digest b580ea10b0acfdf5edb1da10118fc8faf6a17984b27155bd82af096e585416f9; gate durable pendiente. Autoverificación.

# P1-D.2 — Auditoría integral y decisión de continuidad
 
2026-11-25. P1-D.1 CI 45541091512 y archivo 45541914771 SUCCESS; ZIP, JSON y log verificados, blobs/tamaños releídos en ccfffd693bcf58c30dd2e707b324edd92369079f. P1 completa **como laboratorio finito de consecuencia ambiental causal**, no como retroacción bidireccional. C.2b original negativa; D2 interhost inconcluso; S1 original inconclusa; S1-H exacta y S2 compatible retrospectiva. E7 abierta, E8 no iniciada.
 
## Evidencia y falsabilidad
- P1-A original fallo instrumento; A-R corrige rayos exactos sin alterar mecánica. P1-B demuestra partición material única y conservación de energía, transporte nativo contrastado con ConcentrationTrackerForSpace, contraste espacial estático y resolución limitada. P1-C integra flujos vivos, geometría dinámica y energía acumulada, 28 proyecciones y trazas exactas, 72 pasos de suelo, control sin observador y flujo cero, 12 sufijos/36 archivos exactos same-host. S2 no constituye validación prospectiva interhost. No generalizar a otros regímenes/CPU.
- D.1 control analítico bare: 28/28 coherentes, componente frío final 916/921/861/847 celdas de .0025 m² nominal; activo 2.3025/2.1175 m² frente a inicial 1.3025/1.195 m²; déficit local máximo 3.3356/2.7597 K y medio .57977/.44552 K. Dosis acumulada 2268000 J por caso; activo granos 382410/361440 J. Export térmico disminuye frente a bare, no export de masa. No celdas significativamente más cálidas en el ROI bajo este modelo; no inferir enfriamiento por debajo de temperatura inicial.
- Frozen activo 7321: 850 vs 921 celdas, déficit medio .52728 vs .57977 K, captura 358470 vs 382410 J; diferencia de campo ROI hasta143.194 J, no aisla distribución de dosis porque cambia interceptación total. La organización geométrica afecta ambiente, pero la evolución ambiental no retroactúa mediante calor sobre mecánica ni erosión.
- P1-A-R plantilla final en proxy superficial: actual 579/529 celdas conectadas vs monocapa 178 y stack 30 en ambas semillas; monocapa intercepta 880 frente a627/581 del actual (mayor captura y déficit medio que actual). Nulos de carga P95 15/11, 0/32 igualan; B2c en columna integrada inicial P95 9/12, 0/32 igualan. Comparadores de P1-A son plantillas estáticas prescritas con dosis interceptada diferente y proxy distinto, no óptimos ni validación de toda la evolución. H42b MCMC condicionado distinto, no iid. No deducir superioridad general; H36/H41 siguen negativos, no repetición.
 
## Alineación, límites y retorno
Reglas híbridas y consecuencia ambiental ahora integradas, evolución finita y no mutación por observación demostradas bajo escenarios concretos. Una sola familia de organizaciones, dos terrenos y dos semillas de fuente acopladas (no factorial independiente); K0/activo son tratamientos, no réplicas. Geometría 2.5D con patch rígido, escala nominal, clocks separados, modelo térmico sin pérdidas, columna instantáneamente mezclada, sin realimentación térmica, granos supercalentados nominalmente. La caída de capacidad de la columna por erosión contribuye al mayor déficit K; no atribuirlo a una estructura más eficaz. El área fría crece también por acumulación, no prueba capacidad de autorregulación. La fuente termina, el sistema carece de ciclo material sostenido, y no hay diversidad funcional ni evolución abierta. No se justifica motor nuevo, GUI, arquitectura definitiva ni E8 por este resultado.
 
Costo medido: 1196 s (~19.9 min) de suma de duración jobs no omitidos en B2a/B2b/B2c/C2a fallida y exitosa/C2b/D2/D2-AMD/S1/S1-H/S2/D1 (excluye archivo, cola, origen P1-A-R y trabajo de agente; no CPU-segundos exactos, sin pago). Mayor costo C2a 281s y S1-H 325s, el diagnóstico numérico y asignaciones agregaron 111s; D1 solo 1.864s de script/36s job. Coste científico marginal de más irradiaciones sobre mismos estados es bajo, valor también bajo. Retener P1 como baseline y dejar de ajustar esta función con los mismos datos.
 
## Dictamen
**GO acotado E7.1: diseño de una validación prospectiva discriminante; NO-GO para ampliar P1, motor definitivo, E8 o integración.** El criterio E7 requiere diversidad, estabilidad, función no trivial frente a catálogo/plantillas y casos negativos; no se cumple todavía. El plan E7 ya aprobado autoriza investigar semillas/configuraciones reservadas, sin nuevas leyes ni cambios de alcance. Próximo trabajo: evaluar factibilidad de un único experimento prospectivo de generalización funcional y variedad estructural, con factores independientes (terreno/fuente), control de plantillas físicas fuertes, dosis interceptada explícita y criterio de salida negativo permitido. No escoger mejores casos, no optimizar umbral para aprobar. Si el diseño solo repite la sombra trivial, no ejecutar: elevar decisión entre nueva interacción física causal (investigar alternativas existentes primero), cierre negativo E7 o congelar investigación. No adoptar un nuevo mecanismo sin justificarlo y prerregistrar. Autoverificación propia, sin auditor independiente.

# E7.1 diseño — GO condicionado
Nueva pregunta de dependencia de historia y transferencia de carga, no ventaja térmica. Dos antecedentes científicos y proveedores existentes revisados; no cambio leyes ni motor. Regla de transferencia frente a proyección de pesos y comparación con plantillas físicas, costo limitado; terreno retenido impide afirmar generalización a territorios nuevos o avance Landlab vivo. E7.1a instrumentación previa; E7.1b no ejecutar antes de gate. Autoverificación propia.

# E7.1a — Calibración aprobada en CI
 
CI 45595575928 SUCCESS, job 139140632979, commit c36500138e984faa1258ed19da106ac19d235367. AMD EPYC 9V45, Python3.11.18, Bullet3.2.7, perfil heredado. WORLD_FORCE_JSON gates vacíos, CDF controles aprobados, cuatro fixtures 240 muestras cada una. Grano .025kg, peso .24525N: reacción single .24525N; separated dos apoyos .24525N cada uno; stacked único apoyo .49050N, segundo sin apoyo directo. Inclinado: reacción vertical .24524999967N, componente tangencial media .01224719N, residual vectorial relativo 2.6923543e-8 (<.01), P90 velocidad .0000132058 nominal/s; demás residual 3.735e-15. Consultas no mutantes, control sin contacto, identidad y geometría válidas. Script .151s, cuatro NPZ, artefacto 15013321366 18162 bytes sha256 52bc1574cd114416a171579a542b35366f1736b3d2fbfbe4855d13044c330b88. No hay datos de formaciones prospectivas. Esto verifica instrumento para fixtures y signo/fuerza tangencial, no generalización automática a agregados; verificar balance/estabilidad en cada ventana real. Gate durable pendiente de archivo. Autoverificación.

# E7.1b — Resultado científico negativo válido

CI 45596252199 SUCCESS, job 139142985179, commit b4b3e6fe7d5cfe86782ea03769b3e5a0cba9f460. AMD EPYC 9V45, perfil heredado. 15/15 escenas, 105/105 ventanas válidas, replay exacto, 4/4 pares evaluables, 0/4 pasan gate (requería 3/4). Residual relativo máximo de reacción .00097105 (<.01), P90 máxima .028501 (<.08). Manipulación efectiva 19.17–19.86 ranks (>=15). No fallo instrumental. 
| Par | L1 diferencia inicial/final nominal | Diferencia granos altos inicial/final | Diversidad estructural |
|---|---:|---:|---|
| 7321/2026112501 | .031772/.028318 | 11/8 | No |
| 7321/2026112502 | .038815/.036362 | 12/16 | Sí |
| 8128/2026112501 | .039575/.036902 | 16/13 | Sí |
| 8128/2026112502 | .034469/.036028 | 7/5 | No |

Ninguna historia supera redistribución .15 nominal ni distancias .075 a ambas plantillas; máximo distancia plantilla .061659, máximo redistribución endpoint .030265. Hay diferencias estructurales persistentes en 2/4, no función no trivial a la escala elegida. No afirmar ausencia de toda dependencia histórica ni ajustar umbrales. No probar otra variante de orden/forma por inercia. Script 166.721s; artefacto 15012774805 24728758 bytes, sha256 91c5da5b3883898da626dc9da35774bf4ce73d03f1b0b6f19f071a0775132231. Archivo duradero pendiente. E7.1 negativa; E7 general abierta, no cerrar por este ensayo; E8 pendiente. Autoverificación propia.

# Reorientación P2
Archivo E7.1b verificado, evidencia negativa retenida. Usuario autoriza plan y representación multiescala; no motor final ni conversión física general validada. P2 auditoría documental GO P3.1. Antecedentes H5/H6/H11c/H12b/H15/H16 y documentación de Landlab revisados; priorizar bucle agua/relieve/sedimento, evitar repetir pruebas y no integrar solvers sin necesidad. Autoverificación. P3 aún no ejecutada.

# P3.1 — Incidencia instrumental 1, antes de nueva ejecución

CI 45605745963 FAILURE, job 139176024762, commit 2233d6b1ddef6ed795998bdb48f9724ff328775e. Cinco owners iniciales serializados/restaurados correctamente. Ningún paso hidráulico ejecutado: todos fallan en Model.__init__, al asignar máscara self.bsign derivada de self.core (subclase de array de status_at_node de Landlab), AttributeError: 'array' object has no attribute 'grid', traceback landlab/grid/decorators.py __setitem__. No es fallo de conservación, estabilidad, solver ni resultado científico. Consumidor y comparación omitidos. Script .169s, job ~33s, artifact 15017074351, 14190 bytes SHA256 ec4173ddfd24930b8fbe09eca06c6502d4fbadcd83db6edafc09d6cf6aa805a8.

Corrección preregistrada antes del retry: geometry devuelve máscara core como ndarray base mediante np.asarray(status_at_node) == NodeStatus.CORE; bsign se calcula a partir de ndarray base, preservando idénticos valores. No modificar escenario, ecuaciones, dt, parámetros, controles, tolerancias ni gates. Retener primer ZIP/log/JSON. Una corrección instrumental; verificar y no pasar P3.2 sin gate P3.1. Autoverificación.

# P3.1 — Agua superficial, almacenamiento finito y restart aprobados

CI 45606950182 SUCCESS job 139180177272 commit 515e851b98d6a7d79bba3fa8369e3dae05124c38. Intel Xeon6975P-C, Python3.13.18, Landlab2.11.0, perfil fijado. Primera CI negativa instrumental antes de física (archivo 45606846131), no se alteraron gates ni escenario. WORLD_WATER_JSON gates vacíos; 5×960 pasos de .25s. 
| Caso | Lluvia m³ | Export m³ | Superficie final m³ | Subsuelo final m³ | Rechazo capacidad m³ |
|---|---:|---:|---:|---:|---:|
| activo | .72 | .7025148901 | 1.6622777744 | 16.3552073355 | 0 |
| cerrado | .72 | 0 | 2.3632560878 | 16.3567439122 | 0 |
| K0 | .72 | .7922906800 | 1.9277093200 | 16 | 0 |
| sin lluvia | 0 | .4604803075 | 1.1928526255 | 16.3466670669 | 0 |
| saturado | .72 | .7922906800 | 1.9277093200 | 32 | .1503151827 |

Entrada por frontera cero en todos, salida medida directamente por enlace. Inicial superficial 2m³, subsuelo 16m³ (saturado32m³); caso sin lluvia infiltra parte del stock inicial, no creación. Residual máximo acumulado 1.4211e-14m³ (<1e-8), divergencia local max3.463e-18m, transferencia nativa max3.470e-18m, profundidades no negativas. Diferencia max h closed/active .013309898m, noinf/active .001724908m. Saturado conserva stock y rechaza propuesta de infiltración manteniendo exceso en superficie. Modelo de almacenamiento finito impermeable a fondo, no acuífero ni humedad vertical resuelta.
 
Checkpoint 480; consumidor proceso separado ejecuta 481..960, 5/5 corrupciones rechazadas, owner lógico final exacto b548d39818213ec8d83a837e0ae28077d13bba7f2e56b2c7f061e38ee0f4dca2 y 480 registros/hash exactos. Bytes NetCDF final distintos entre productor/consumidor (837803ea... vs ddf6b314...), no se exige igualdad de serialización ni inferir causa; los hashes lógicos, arrays y serie sí coinciden. No aislamiento adversarial ni portabilidad interhost ensayada. Productor 2.704s y RSS pico210972KiB. Artefacto 15018181616 589627bytes sha256 77decdc094b3b2fbbb54eacb5e4221f2b72d4b23ab7b83f638720b97d3aa10e9. Archivo pendiente. 
GO P3.2 tras retención y cotejo. Sin erosión ni retorno al relieve aún. Se halló RiverBedDynamics (Monsalve et al 2025 DOI 10.5194/gmd-18-3427-2025), acople directo con OverlandFlow y Exner, candidato a contrastar; no figura en árbol oficial v2.11.0; fuente distribución DOI 10.5281/zenodo.14159914, compatibilidad, licencia, stock finito, porosidad y contabilidad de borde pendientes. No adoptar ni desarrollar física aún. Autoverificación.

# P3.2 selección GO condicional
# P3.2 — Selección provisional de proveedor de transporte conservativo

2026-11-25. P3.1 aprobada y archivada 45607198410; HEAD previo e82d2a92. Se conserva proveedor hidráulico Landlab2.11. Pregunta: transportar sedimento en dos dimensiones según hidráulica local, con depósitos, stock finito y frontera explícita, como base del bucle P3.3.

## Alternativas contrastadas
- SPACE / ErosionDeposition: nativos y conocidos (H7/H33/P1-B2a). Conservación de sedimento en red dirigida por receptores/orden topológico, leyes de descarga y pendiente; SPACE distingue lecho y aluvión, pero no representa directamente intercambio bidireccional por cada enlace hidráulico, zonas de almacenamiento y múltiples direcciones. Un adaptador de grafo basado en topografía no puede atribuir causalidad a q real sin comprobar que coincide; mantener como alternativa en régimen de drenaje dirigido. https://landlab.csdms.io/generated/api/landlab.components.erosion_deposition.erosion_deposition.html
- DetachmentLtdErosion / DepthSlopeProductErosion: leen hidráulica local, pero incisión sin destino de masa no satisface P3. https://landlab.csdms.io/generated/api/landlab.components.detachment_ltd_erosion.generate_detachment_ltd_erosion.html
- NetworkSedimentTransporter: parcelas sobre red definida, no raster libre sin red previa. ParFlow/DRYP son hidrología, no resolverían por sí solos este requisito. CFD/DEM aumenta dimensión y costo injustificados para este gate.
- RiverBedDynamics (Monsalve et al., 2025, https://doi.org/10.5194/gmd-18-3427-2025): solución existente específica para flujo superficial + Exner, usa tensión no estacionaria, sedimento por ancho de enlace y divergencia local. Publicación MIT; distribución v1 Zenodo 10.5281/zenodo.14159914 (no se pudo abrir registro en consulta actual). Se inspeccionó **fork GitHub distinto, no afirmar igualdad con release publicado**: angelmons/landlab commit ea89ef9463a644f698cb4a91f0c0acc43d115c4f, branch RiverBedDynamics_V2/V3, 10 módulos Python, LICENSE.md MIT Landlab Team. No incluido en árbol oficial v2.11.0. Los imports usan NumPy/SciPy/Pandas/Landlab y relativos internos. No instalar fork completo ni cambiar perfil: probar paquete aislado exacto recuperado con hashes Git, importando Component de Landlab2.11 instalado. No copiar física al repo; conservar licencia y manifest/receta, upstream pin. Reutilización experimental reversible, no decisión de licencia del proyecto.

## Hallazgos del código
- RBD recibe h de enlace y velocidad actual y anterior; Landlab2.11 OverlandFlow tiene q en m²/s y _h_links nativo, ya no expone h at-link como la versión antigua del tutorial. Adaptador de campos h_link y u=q/h_link, actualizar u_prev y dt explícitos, no confundir con caudal volumétrico. 
- RBD calculate_net_bedload suma qb*m de ancho con signos; update_bed_elevation aplica Exner y fija halo. Porosidad .4 y rho_s2650 compatibles con densidad aparente1590 de P3.1. No tiene lecho rocoso como límite: no aceptar candidato que consuma stock inexistente ni compensar con clipping. Controlar salida bruta de cada celda y saldo final.
- Fuente inspeccionada _nodes_and_links_info.links_at_border enumera enlaces normales al borde, shear_stress los pone en cero, incluso enlace a outlet; en MPM no hay flujo allí a menos que se imponga explícitamente. No afirmar export natural por la descripción de artículo: contrastar con medición nativa. Se puede ensayar frontera de agua abierta pero sedimento retenido (filtro) o export prescrito como control contable; si mundo requiere salida natural habrá que elegir otra ruta o adaptador explícito validado, no suponer efecto. 
- Empezar con MPM total, GSD uniforme, sin estratigrafía, no convertir clases de grano en stocks no verificados. La referencia tiene variante de profundidad local sin avance de reloj; no usar para maquillar balance. P3.2a no acopla todavía al suelo húmedo: si se cambia espesor, la capacidad de agua porosa y su destino deberán resolverse antes de P3.3. 
**GO P3.2a compatibilidad y balance con nativo sin modificaciones; NO-GO instalar fork completo, ajustar leyes, motor propio o declarar P3 completa.** Si incompatibilidad de API, separar instrumental de hipótesis y corregir solo adaptador. Si falla stock/flujo físicamente, retener negativo y evaluar alternativas. Autoverificación.

# P3.2a — Resultado: compatibilidad nativa Exner aprobada limitada

2026-11-25. CI 45615897598 SUCCESS, job 139211081026, código 41409ec5d42a51a4650c814d14125b76a2087f0a. Intel Xeon Platinum8573C, Python3.13.18, Landlab2.11.0, perfil heredado. RBD fork ea89ef9463a644f698cb4a91f0c0acc43d115c4f; 10 módulos + licencia MIT obtenidos con verificación SHA1 Git/tamaño antes de import. No se instaló fork ni modificó Landlab. Gates vacíos. 
| Caso | Erosión neta sólido m³ | Deposición neta sólido m³ | Salida sólido m³ | Aceptado |
|---|---:|---:|---:|---|
| active | .000555510796 | .000555510796 | 0 | sí |
| flat/dry | 0 | 0 | 0 | sí |
| imposed_export | .000555510796 | .000535510796 | .00002 | sí |
| depleted | .000555510796 | .000555510796 | 0 | NO (control correcto) |
| live40 | .000377789670 | .000377789670 | 0 | sí |
| live80 | .000807016729 | .000807016729 | 0 | sí |
| live120 | .000819538300 | .000819538300 | 0 | sí |

Replay active exacto, incluso NPZ. Masa seca inicial/final31800kg salvo export prescrito .053kg, y depleted1.59g (se conserva original, candidato espesor mínimo −.00007223499m rechazado). Máx error local2.657e-16m³, máx residual absoluto global1.066e-15m³, equivalentes <=2.825e-12kg global, q inactivos0, halo/hidráulica inmutados. Flat/dry sin transporte, active sí. Live 120 pasos .1s, salida agua .5552654422m³, entrada0, residual máx1.333e-15m³, tres propuestas Exner independientes desde misma geometría congelada: movimientos equivalentes a 1.0011/2.1386/2.1718kg netos erosionados y redepositados, no sumarlos como trayectoria continua. No se devuelve z a hidráulica. Salida natural sólido cero como predicho por código; export solo control impuesto, no prueba de frontera libre. 
Costo script1.142s, RSS210060KiB, job39s. Artefacto15021698022 45826bytes SHA256 8e75c09ac396d2635dd79e36d67d5a5c13c19f7d427f2f6d18e2d82961d2cd37. Retención durable pendiente. 
GO P3.2b contrato agua porosa ante movimiento sólido (grosor, capacidad, agua liberada, nueva deposición; no F acumulada duplicada); evaluar sin nueva física de transporte, y P3.3 solo si compatible. No declarar mundo integrado, calibración, clasificación granulométrica dinámica ni salida natural. Autoverificación.

# P3.2b — Incidencia 1: comparación de inventario y flujo de borde

CI 45619612376 FAILURE, job 139223940453, commit 359e8fe66a8c0b9d0455ae77f1c010f838f40b46. Intel Xeon6975P-C. 5 analíticas y 8 controles válidos; 4/5 muestras retenidas completas. live40/80/120 y dry pasan; imposed_export falla antes de llamada GA por stock candidate mismatch; gate global incompleto. P3.2b no aprobada en esta ejecución. Artefacto15024525090 20032bytes SHA256 53f14cf8cbda1b7b97dc7d5c5fbb63e78be4f124ca939dc7940b9162c0852979; script .04593s, job43s. 
Diagnóstico por código: P3.2a lines86–89 candidate=stock0+delta incluye flujo entrante al halo; owner[core]=candidate[core] deja halo cero. P3.2b line47 vp=V-gross+incoming; vp[~core]=0; line147 compara vp contra stock_candidate en todos nodos. Referencia imposed_export tiene .00002m³ transferidos al halo sin stock autoritativo; por contrato previo halo no posee materia. No es evidencia de pérdida real de inventario. La comparación de arreglos semánticamente distintos fue error de instrumento propio. 
Corrección prospectiva antes de retry: comparar V_after contra stock_candidate en core y contra stock_accepted en todos nodos (tol1e-12 original); exigir V_after y stock_accepted halo exactamente cero; comparar stock_candidate halo contra incoming halo (tol1e-12); comparar suma del candidate halo contra solid_out_m3 y contra salida registrada en P3.2a (tol1e-12). Mantener gross, geometría, balances, controles, escenarios, física y umbrales originales. Guardar métricas explícitas de todas estas comparaciones. No modificar evidencia P3.2a ni su contrato. Si los datos no confirman diagnóstico, no aprobar. Retener intento negativo y archivo antes de retry. Autoverificación.

# P3.2b — Resultado: remapeo agua porosa aprobado limitado
2026-11-25. CI45624348735 SUCCESS, job139240479939, commit 1d0c0fcede102e510e52b4b8169158edb42a5d9d. Intel Xeon6973P-C. Gates vacíos: 5 analíticas, 5 muestras, 8 controles. Original 45619612376 conserva fallo instrumental y archivo. Nuevo comparador coteja core/owner y halo/flujo: máximo error owner5.5511e-17m³, halo sum y export error0 exactos; imposed_export halo candidato .00002m³, owner halo cero, confirma diagnóstico. Los 9 NPZ del intento previo tienen SHA256 idéntico, no cambió física. 
Live40/80/120 libera .335930836/.334291439/.285098518 L de agua porosa, infiltración posterior .046550388/.046061798/.045537352 L (propuestas independientes, no acumulación de trayectoria). Imposed export libera .537765374L, infiltra .046933184L; dry zero. Residuos agua global0, local máx5.5512e-17m³; sólido global máximo4.441e-16m³ en fixture through y0 en todas muestras. GA F-equivalente min .0099601655m entre live, dominio válido; depósito fuerte y agotamiento bloquean GA como previsto. K0 exacto. 
Modelo de columna bien mezclada, liberación al donante, depósito sin agua propia y F equivalente; no frente físico, ni porosidad variable, ni transporte de agua por sólidos. No integrar sin guard. Costo script .05149s, RSS207076KiB, job36s. Artifact15028176864 23846bytes SHA256 2a3b9131de3cad78e7e6bfe68bacc3684397028e72a6d1a113d6b83159b70606. Archivo pendiente. GO P3.3 tras archivo verificado. Autoverificación.

# P3.3 — Incidencia 1: disponibilidad de código externo
CI 45625952812 FAILURE job139246064654 commit2e88d0ce415c1267c4ac5757bd91e85962823cf3. Intel Xeon6975P-C; instalación completada. HTTP429 en urllib urlopen de load_provider, antes de crear escenas; no WORLD_RECIPROCAL_JSON ni artefactos. Job41s. No resultado físico ni fallo de gate. Se conserva log completo. 
Corrección prospectiva: almacenar **solo como evidencia reproducible** ZIP exacto de 10 módulos y LICENSE.md MIT de RBD pin ea89ef9463a644f698cb4a91f0c0acc43d115c4f, obtenidos mediante blobs Git API y validados contra manifest preexistente (SHA1 Git/tamaño), retener SHA256 ZIP y miembros. No vendor activo ni licencia nueva ni modificación de código externo; conservar aviso. En retry P3.3 extraer temporalmente paquete desde ZIP verificado, importando Landlab2.11 instalado, verificando cada miembro; productor/consumidor usan mismo pin. No cambiar escenarios, parámetros, gates o ecuaciones. P3.2a histórico y load_provider histórico intactos. Si no puede recuperarse pin, bloqueo real de infraestructura, no cambiar versión silenciosamente. Autoverificación.

# P3.3 — Resultado: evolución recíproca agua–relieve aprobada en laboratorio nominal

CI45626406906 SUCCESS, job139247667461, código58da137e82303c76b30871377cd9aed377887ca4, Intel Xeon6975P-C. Primera CI45625952812 sin física HTTP429, archivo y fuente exacta recuperados en CI45626242896, no ecuaciones/gates modificados. 4×240 pasos de .1s, 25 core/100m², pin RBD MIT archivado. Gate original vacío.
| Modo | Erosión neta acumulada (m³ sólido) | Deposición (m³ sólido) | Δz máx m | Agua salida m³ | Liberación porosa m³ | Infiltración m³ |
|---|---:|---:|---:|---:|---:|---:|
| active | .09882948468 | .09882948468 | .02754766466 | 1.05308036321 | .04367266673 | .01118160120 |
| frozen | .07667394646 | .07667394646 | .01917934297 | 1.15083262861 | .03642433078 | .01113438109 |
| no_sediment | 0 | 0 | 0 | 1.13977020149 | 0 | .01088040357 |
| no_rain | .09823392023 | .09823392023 | .02739711465 | 1.04806377405 | .04343070514 | .01117336385 |

Activo 18L lluvia sobre stock inicial4000L superficial y4000L poroso, entrada lateral0, salida1053.08L; liberación43.67L e infiltración11.18L son transferencias internas, no sumar fuentes. Erosión neta por paso acumulada equivalente261.898kg y deposición igual, no masa única desplazada (puede repetir materia). Frontera sólida retenida, sin exportación libre. Residuo global agua y sólido max3.553e-15m³ todos casos; local Exner3.109e-16m³, agua flujo1.388e-17m, GA y pore1.111e-16m³. Guard GA mínimo .006010522m activo >film; no extrapolar fuera dominio. Frozen ablación de arista relieve→agua, no mundo autónomo válido. Q max diferencias finales active/frozen .0050174754m²/s, active/no_sediment .0047068661m²/s; lluvia/no lluvia max h diferencia .0003754962m, no atribuir toda erosión a lluvia (stock inicial domina). 
Bifurcación paso121 mismo owner paso120 c88cac4d...: solo cambiar z hidráulica física por z0, q diff .001337452913m²/s y h diff .000154011975m, rama física exacta a continua. Evidencia de causalidad bidireccional bajo condiciones ensayadas; no emergencia ni calibración. 
Restart consumidor mismo host pasos121..240 exactos arrays completos/series/hash lógico65b0bb019d7aeb4b809c513a3a40ae2b8ddf3e11688a47d1599272b041d2da16, 5 controles rechazados. NC bytes distintos, estado lógico exacto, no interhost/adversarial. Observación de snapshots no mutante. Script productor15.344s RSS212648KiB, job58s. Artefacto15028222831 1705348bytes SHA256 36814182ed6d793d1d0a40a0b2745601605e1171f08b45ace5a47df29bc2c16c. Retención pendiente. Cerrar P3 solo tras archivo. 
Límites: escala nominal, 24s y geometría prescrita, GSD uniforme, bedload MPM, no estratos, depósito con agua liberada local, GA equivalente no frente, solo agua sale naturalmente; no energía/momento/atmósfera ni constitutivos calibrados, ni terreno WorldEngine en este ensayo. P4 deberá transportar entalpía de cada stock por flujos brutos nativos, no sumar calor a un owner separado; no acoplar P1 por obligación. Autoverificación.

# P3 — Dictamen integral de hidrología y transformación territorial

2026-11-25. P3.3 CI45626406906 y archivo45626732836 SUCCESS; 30 archivos internos ZIP/CRC/SHA/JSON/log y blobs/tamaños verificados en 662906bb3513e29110bd0b0460938ce829dc9dc6. P3.1, P3.2a/b y P3.3 aprobadas limitadamente. P3 completa **como laboratorio nominal de evolución recíproca agua–relieve**, no cuenca calibrada ni ciclo hidrológico cerrado atmosférico.

## Gate y evidencia
- P3.1: frontera abierta de agua con medida q*ancho*dt independiente, 5×960 pasos y restart480 exacto en mismo host; 720L lluvia, 702.5L export, 355.2L infiltración activa. Almacenamiento finito, sin acuífero.
- P3.2a: RBD nativo compatible con Landlab2.11 sin instalar fork. Exner usa flujos por enlace, erosión/deposición, rechazo de agotamiento, controles flat/dry y export prescrito. Código upstream exacto archivado con licencia MIT tras HTTP429 de P3.3. No hay salida sólida natural (borde bloqueado), no fingir que existe.
- P3.2b: stock sólido/agua porosa/superficial único, remapeo y capacidad dinámica, liberación de agua local; 5+5 casos y 8 controles. Primer fallo comparador halo conservado, 9 NPZ previos idénticos tras corrección; guard GA equivalente bloquea dominio de agotamiento/deposición fuerte. No resolver frente real.
- P3.3: 4×240 pasos 24s nominales, activo erosión/deposición neta acumulada .0988295m³ sólido, Δz .0275477m, 43.67L agua porosa liberada, 11.18L infiltración; residual agua/sólido <=3.553e-15m³. Bifurcación mismo estado paso121: solo z cambia, q y h cambian, rama física exacta continua. Controles frozen/no_sediment/no_rain. Restart120 exacto mismo host sin prefijo, cinco corrupciones rechazadas y observación no mutante. Cumple loop causal previsto, no solo incisión. No generalizar a toda topografía/semilla ni export sólida libre.
- Costo suma de duración jobs experimentales P3: 299s (34+48+39+43+36+41+58, incluye 3 incidencias, excluye cola, archivos, agente; no CPU-segundos). Gratuito. Script P3.3 productor15.344s RSS212648KiB, 25 core; recrear RBD/GA por paso deliberadamente simple, no costo escalable demostrado.
 
## Límites y dirección
Malla 2.5D, geometría prescrita (no generador integrado), escalas nominales 24s, condición inicial con agua domina sobre lluvia, GSD uniforme, capacidad/porosidad fija, sin estratos, sin transporte de suspensión ni agua por sedimento, GA aproximada. Estado material y causal persiste, pero sin atmósfera dinámica, balance de energía/momento o ciclo prolongado. No se alteró origen ni otras líneas. No nuevas pruebas de sedimentación por inercia. E7 abierta, E8 pendiente.
**GO P4**: añadir energía a owner P3.3 con advección de entalpía por agua/sólido, fuentes/pérdidas y evaporación como fase/exportación con balance. P1/H14–H16 quedan referencias reutilizables; no confundir relojes ni superponer inventarios de P1. Probar primero transferencia energética y calentamiento/enfriamiento sobre flujos P3.3 retenidos (unidireccional), luego evaporación que retroactúa sobre agua, con parámetros nominales y dominio explícito; no afirmar meteorología ni ciclo completo hasta evidencia. Comparar soluciones existentes antes del protocolo P4.1. Autoverificación, sin auditor independiente.

# P4.1 — Incidencia 1: acceso a campos xarray

CI45627361465 FAILURE job139251016164 commit df1fb0543a7fbb116d62f3f64bc18ee125dd1743. Intel Xeon6975P-C. Fixture analítico y cinco controles correctos, archivo y hashes P3 retenidos verificados e inmutados. Cuatro modos fallan en run línea89 al usar ini.tail.values/ini.head.values; ambos nombres colisionan con métodos Dataset.tail/head. Ningún paso de transporte ejecutado; no resultado científico. Script .0342s job40s. Artefacto15029411268 1141 bytes SHA256 9965d6031ae72218082b0e7a48c75b3fba1283fe5d5c006f4c7ddf5fd13ac07f.
Corrección prospectiva: acceder a variables como ini["tail"].values e ini["head"].values. Sin cambio de datos, escenarios, coeficientes, operadores, tolerancias o gates; preservar original y verificar fixture idéntico. Autoverificación.

# P4.1 — Energía sensible y pulso radiativo aprobados sobre trayectoria retenida
CI45627810769 SUCCESS job139252586408 commit cd9a64fa7c8c5a12e4fb8dc8f1d279805f5f30ed Intel Xeon6975P-C. Primera CI45627361465 instrumental xarray, archivada, fixture idéntico tras corrección. 4×240 pasos, 5 controles, gates vacíos, 12 NC roundtrip, datos P3.3 inmutados. 
Forced T media 300→300.0072448708K a12s→300.0044255013K a24s. Dark final299.9944354805K. Transport_only error uniformidad1.7053e-13K; heterogeneous cambio máx .260206758K y sin nuevos extremos. Absorbido576000J, longwave entrante852954.812J saliente1047272.116J, sensible saliente120115.793J; energía lluvia2020194J y export agua118210509.324J forced (referencia 273.15K), salida sólida0. Residuo máximo global1.1683e-5J (gate .01J), operador6.066e-7J (gate .001J). Fixture delta−12540000/+4180000J y export8360000J exactos. No alterar masa/hidráulica en P4.1, energía advectada usa misma transferencia material y temperatura de columna. No confundir pulso12s con ciclo día/noche, magnitudes pequeñas esperables por capacidad y duración. No evap/realimentación térmica aún, no atmósfera, conducción omitida en prueba y no energía mecánica. Script .547s, RSS209036KiB, job39s. Artefacto15029581633 975994bytes SHA256 4dc457f9f04458353b560e651cd2e2cce7535ffec0a10e0d2eb9e9c812322d01; archivo pendiente. GO P4.2 tras retención, acople evaporativo vivo con agua y calor exportados. Autoverificación.

- P4 autoverificación: P4.1 y P4.2 cumplen gates y evidencia archivada; P4.2 ZIP 27 miembros y log/JSON coinciden, hash/bytes verificados. Error P4.1 instrumental conservado. Cierre limitado: no atmósfera cerrada ni estabilidad prolongada. GO P5, E7 abierta/E8 pendiente. [Dictamen](research/P4/P4_DICTAMEN.md).

- P5.1 autoverificación: ZIP/hash/log/fuente verificados, 9 propuestas y 6 controles pasan; límites de GSD mezclada y ausencia de estratigrafía. [Resultado](research/P5/P5.1_RESULTADO.md). GO P5.2 tras prerregistro.

- P5.2 autoverificación: hashes/ZIP/JSON/log/source y checkpoint verificados; 3 casos y gates pasan, 7 controles. P5 cierre limitado de granulometría móvil (no estratos, química o 3D viva). GO P6. [Dictamen](research/P5/P5_DICTAMEN.md).

- P6.1 negativo conservado con ZIP/hash/log y último owner válido. P6 no cerrada; P6.2 bloqueada. No se atribuye causa exacta sin diagnóstico. [Resultado](research/P6/P6.1_RESULTADO.md).

- P6.1-D diagnóstico reproducido exacto y archivos verificados; dt/2,dt/4,steep_slopes negativos. P6.1 sigue negativa; nuevo ensayo aislado P6.1-L, no propietario mutado. [Resultado](research/P6/P6.1D_RESULTADO.md).

- P6.1-L ZIP/hash/log verificados, 3 estados/fixtures pasan; no integración ni conservación de momento declaradas. [Resultado](research/P6/P6.1L_RESULTADO.md). P6.1-R prospectiva, mismos gates y restart adicional.


- ARCH-01 autoverificación documental: objetivo y gates E/P intactos, A referencia, negativos H13A/P6.1 preservados; fuentes y límites explícitos; no inferir superioridad ni integración. GO ARCH-02 técnico acotado, no adoptar motor/licencia. Sin auditor independiente.


- ARCH-02A: prerregistro técnico, HAIL ejemplo hidrológico sin atribuir morfodinámica, restart pendiente, Delft3D bloqueo de entorno. Autoverificación.


- Reconciliación P6.1-R: detectado estado desactualizado; log y JSON leídos, no inferir archivo durable. Autoverificación, no auditor separado. Preservar negativo P6.1 y ARCH-02A en curso.


- P6.1-R autoverificación: archivo durable, cotejo 50 miembros, gates y negativo intactos; P6.2 habilitada pero retenida. ARCH-02A fallo instrumental, preservar log/ZIP, corregir sólo clasificación de tabla Grainz con verificación previa sobre original y repetir dentro de presupuesto; no aprobar ni inferir física fallida.

- ARCH-02A-R autoverificación de logs: gate técnico positivo, no física comparada ni restart; falta archivo durable. Original preservado. No repetir.

- ARCH-02 autoverificación archivo y logs, límites explícitos, no sustitución. ARCH-04A prerregistro exactitud y restart, beneficio no supuesto. B3 reserva por valor marginal, no descartado.

- ARCH-04A incidencia sin runner: no resultado físico ni aprobación. Preservar workflow y metadata; retry único prospectivo, no ajustar gates.

- ARCH dictamen autoverificado: HAIL smoke positivo no restart/inventario, Delft entorno bloqueado, B3 reserva, BMI inconclusa por infraestructura, no superioridad experimental ni ahorro. Cerrar inversión comparativa por ahora; P6.2 GO diseño prospectivo. Sin auditor independiente.

- P6.2A diseño prospectivo: reutilización P6.1-R y SciPy, sin nueva física ni afirmar emergencia; H29/H26/P0-D antecedentes y escalas distintos. Costo <=5min; autoverificación. BMI disparos automáticos adicionales sin investigación nueva.

- P6.2A autoverificación logs: gates vacíos, diferencias de respuesta y conservación positivas, continuidad exacta mismo host. No inferir emergencia, horizonte largo ni formación granular. Cierre condicionado al archivo durable.

- P6.2A archivo durable verificado mediante CI, blob/tamaño en árbol; no rehash postpush. P6.2B prospectivo, prioridad territorio frente a granular, escala 9x sin cambiar leyes/gates de conservación, no emergencia; control plano y fork local. Presupuesto 5min. Autoverificación.

- P6.2B autoverificación logs: todos gates, diversidad y retroacción positivas, conservación y restart limitado. Concentración no distingue control, no E7. Min H casi seco y limitador activo; no horizonte largo ni momento. Cierre P6 condicionado a archivo; P7.1 debe evaluar función con nulos adecuados, no incrementar escala por inercia.

- IDEA-WL-001 registro documental: hipótesis diferida, fricción sola insuficiente, referencia a representación híbrida y antecedentes, no gates ni afirmación experimental. Sin ejecución ni cambio de alcance. Autoverificación.

- Extensión IDEA-WL-001: registrar hipótesis de resolución adaptativa sin asumir superioridad; conservar estado e interfaces, controlar intercambio entre resoluciones y comparar alternativas antes de implementar. Autoverificación documental, ningún gate experimental ni cambio de objetivo.

- P6 cierre autoverificado: archivo P6.2B confirmado, horizonte limitado y E7/E8 no cerradas. P7.1 preregistro con nulo hidráulico congelado, semilla reservada, gates estructural/funcional independientes de integridad, plano diagnóstico no negativo obligatorio; no inferir cauce ni significancia estadística. Presupuesto 5min; idea adaptativa diferida. Sin auditor independiente.

- P7.1 autoverificación: integridad positiva y función negativa conforme prerregistro; conservar ambos y E7 abierta. Diferencia exportación agua no preregistrada como gate alternativo, nueva hipótesis P7.2 pendiente; no afirmar almacenamiento persistente. Archivo antes de nuevo ensayo. Mantenimiento BMI reversible, defecto YAML reproducido, sin física ni retry.

- P7.1 cierre negativo archivado, no rehash postpush; P7.2 nuevo protocolo, no ajustar gates anteriores. Control outlet artificial y posible efecto limitador explícitos, métricas de H/W y presupuesto separados; no prueba cuenca ni significancia. Autoverificación, sin auditor independiente.

- P7.2 autoverificación: fallo propio de instrumento por contradicción de máscaras; coordenada(16,6) comprobada, ninguna respuesta seca observada. Preservar original y recuperar padres, corregir ROI conforme exclusión declarada, 120 nodos, gates intactos. No dictamen físico, único retry condicionado al archivo. Sin auditor independiente.

- P7.2R autoverificación documental: archivo original confirmado, enmienda previa a respuesta seca, máscara disjunta; prefijo exacto archivado y checkpoint original, no extrapolar exactitud interhost. Gates y forcing intactos. Sin auditor independiente; no retry adicional.

- P7.2R autoverificación: recuperación y ROI positivas, control frozen inválido, guard compuesto sin operandos registrados; posible dominio GA, no causa aislada. Live/outlet completos pero contraste parcial inferior a gates; no dictamen negativo válido ni nuevo restart. No relajar guards/tercer intento. Auditoría provisional P7 y cierre condicionado a archivo; E7 abierta. Sin auditor independiente.

- P7.2R archivo verificado; P7.2F excepción explícita a decisión anterior por solicitud del usuario, repetición técnica no independiente, corrección ROI anterior, diagnóstico de sólo lectura, sin cambiar guard ni física. Preservar fallos y no insistir automáticamente. Autoverificación.

- P7.2F defecto propio de retención de diagnóstico seco detectado postlanzamiento; no afirmar causa aislada, no cancelar ni duplicar corrida autorizada. Gates intactos.

- P7.2F autoverificación: repetición desde0 reproduce estados y fallo; recuperación no es condición necesaria. stops vacío, causa de guard compuesto no aislada, no cambio de criterios ni dictamen. No tercer diseño ni nueva repetición; cierre de línea condicionado a archivo. Sin auditor independiente.

- P7.2D autoverificación de diseño: reutilización exacta de operadores y padres, comparación instrumentada/no instrumentada; identidad algebraica de remap y contraejemplo sintético no prueban alcanzabilidad natural. No modificar dictamen P7.2 ni adoptar corrección; E8 suspendida hasta diagnóstico. Sin auditor independiente.

- P7.2D autoverificación: causa guard aislada, comparación exacta, contraejemplo algebraico/fixture no implica alcanzabilidad natural; P3.2b ya había previsto esta limitación, omisión de antecedente en decisión previa. No reinterpretar P7.2 ni invalidar resultados limitados P3–P6. Evaluar alternativas tras archivo sin clipear F/crear agua. Sin auditor independiente.

- P7.2I autoverificación de diseño: elección reversible de dos candidatos, G referencia seca es cierre efectivo no historia real; B baseline sin capilaridad. Fuente Landlab latest no revisión exacta, pin runtime2.11. No adoptar ni integrar por éxito numérico. No alterar dictámenes previos. Sin auditor independiente.

- P7.2I autoverificación: contrato aislado válido, referencias numéricas independientes no validan física, fuerte transitorio seco G y diferencia histórica explícitos; costo aislado no benchmark mundo. No integración/adopción. Preservar P7.2 inconclusa. Sin auditor independiente.

- P7.2J autoverificación de diseño: referencia de ecuaciones no valida naturaleza, historial idéntico en stocks implica limitación no resoluble sin representación adicional. G provisional sólo si pasa, B control, sin elección por P7.2. Búsqueda acotada sin serie compatible verificada; no afirmar inexistencia. Sin auditor independiente.

- P7.2J autoverificación: gates positivos, sólo referencia matemática/numérica, no calibración. Ratio costo aislado ~67, no costo de mundo; limitación de historia retenida. G seleccionado provisionalmente para prueba integrada acotada, no adopción; cerrar brecha y retomar E8 si pasa. Prioridad computacional ratificada, sin cambio de objetivos. Sin auditor independiente.

- P7.2K autoverificación de diseño: funciones validate/advance derivadas de P6.1R, cambio explícito de dominio físico y operador, frontera sólida intacta; control pre-infiltración exacto, estrés artificial no calibrado. Nuevas semillas, restart y metadatos; G sigue candidato. No inferir aprobación P7.2/E7 ni adopción definitiva. Sin auditor independiente.

- P7.2K autoverificación: gates positivos, G integrado en alcance nominal y restart lógico exacto (no bytes NetCDF); 423 pasos bajo G no demuestran alcanzabilidad en trayectoria GA histórica, congelación artificial no validada. Reservada sin limitador; no generalizar restart a toda condición. P7.2 inconclusa intacta. Cierre brecha específico tras archivo, E7 abierta, GO E8. Sin auditor independiente. No novedad ni calibración demostradas.

- E8 diseño autoverificado: archivo P7.2K cotejado con manifiesto y tamaño blob, SHA256 verificado antes de push por archivador, no rehash independiente; criterios históricos y ADR conservados, E7 abierta y resultados negativos/inconclusos intactos. E8.1 mide extensión a DX fijo, no refino, no rendimiento PC; E8.2 contrato no mutante y transferencia interna con registro; E8.3 evalúa IDEA-WL-001 sin adopción. Sin física nueva ni costo CI, no auditor independiente. No iniciar CI sin verificar cola y disponibilidad gratuita; GO preparación técnica.

- E8.1 autoverificación estática: malla, semilla, fracciones, forcing y nombres adaptados exclusivamente en proceso aislado; reutilizar Candidate.advance/flow/validate sin modificación de fuente, regresión 240 pasos mismo host frente a original antes de nuevas escalas. Comparación archivada interhost informativa; gates absolutos intactos, no inferir escala máxima ni rendimiento local. RBD pin y tres blobs cotejados. Presupuesto acotado por tiempo restante de job y retención explícita sin directorios de trabajo. Archivos releídos, sin compilación ni prueba runtime en este entorno, sin auditor independiente. Lanzamiento bloqueado por imposibilidad de verificar cola/runner gratuito; solicitar comprobación del usuario, no incurrir en gastos. E7 abierta.

- E8.1 autorización operativa: usuario informa que no ve bloqueos y pide ejecutar; se cumple precondición por comprobación del usuario, no verificación independiente de facturación/cola. Activación única del workflow y lectura posterior comprobadas. No se afirma job iniciado ni gate aprobado hasta recuperar run/logs. Autoverificación; sin cambio de arnés, leyes, presupuesto o alcance.

- E8.1 autoverificación: controles y prefijo archivado exactos, 225/900 core pasan, 2025 falla al235, no cambiar dictamen por CI ni tolerancias. Costo favorable en rango medido, sin inferir asintótica o PC; guard compuesto no identifica causa. Diagnóstico localizado después de retención, no repetir campaña. Retención en curso, sin auditor independiente. API GET Actions ahora accesible vía fetch GitHub; no se requiere intervención para consultar run.

- E8.1D autoverificación de diseño: archivo E8.1 exitoso y tamaño/manifiesto verificados, ZIP no rehasheado independientemente en esta lectura, se exige rehash antes de diagnóstico. Control positivo y fallo reproducido desde owners, copia de locales con sys.settrace y equivalencia de resultados/cache, aritmética racional de floats sin reparar stocks. No atribuir causa antes de resultados; reanudación desde checkpoint no garantiza reproducir una falla en otro host. No alterar E8.1 ni optimizar, costo 5 min runner gratuito, sin auditor independiente.

- E8.1D autoverificación: falla atribuible al inspector propio por nombre de variable tail que coincide con método Dataset, no a física. Cotejo de archivo E8.1 pasó al alcanzar control121, exacto sin/con instrumentación; no hay evidencia de causa del paso235. Preservar primer resultado inconcluso y corregir acceso explícito por clave sólo tras archivo. Un retry instrumental, sin alterar criterio. Sin auditor independiente.

- E8.1D-first archivo: conflicto de escritura causado por actualizaciones propias concurrentes con el archivador, no pérdida del artefacto ni fallo de integridad. Registrar y actualizar estado antes de rerun; evitar toda escritura en main mientras job de archivo activo. No force push ni repetir diagnóstico. Autoverificación.

- E8.1D recuperación: éxito archivo intento2, tamaño remoto y manifiesto cotejados; no rehash independiente en esta lectura. Diff inspector limitado a acceso explícito tail/head/active/x/y; no modificar física ni captura/criterios. Un retry, no repetir E8.1. Sin auditor independiente; no escrituras concurrentes con futuros archivadores.

- E8.1D autoverificación: H1 diagnóstico aprobada limitada, archivo E8.1 rehash/CRC/miembros cotejados por ejecución, control121 exacto, guard235 y owner intacto, única violación negativa por roundtrip ff posterior a limitación exacta. No demuestra estabilidad general, no cambiar resultado E8.1. Corrección diferida a bloqueo real, base900 E8.2. Archivo diagnóstico pendiente, sin auditor independiente. No escribir mientras archivador activo; activar con STATE y workflow en commit atómico.

- E8.1D archivo confirmado por CI y tamaño/manifiesto remotos (SHA256 verificado por archivador, no rehash independiente). Cierre limitado a causa inmediata, no corregida; E8.2 dominio900 válido. E8.2 prerregistro anterior a implementación, reutiliza xarray y modelo G, transferencia interna sin momento, consulta no mutante y proceso restart con checkpoint, no prueba aislamiento de filesystem ni concurrencia distribuida. Código revisado estáticamente, compilación/ejecución pendientes; no ajustar gates. Sin auditor independiente.

- E8.2 autoverificación parcial: productor pasó gates, consulta/control y clientes exactos, conservación y causalidad comprobadas en dominio local; no probar restart ni aislamiento productivo aún. Error propio de cwd compartido al inicializar proveedor; una corrección instrumental de directorio permitida. No cambiar leyes ni umbrales, retener datos antes de repetir 4×8 mismo host para contraste restart. Sin auditor independiente ni gasto pago.

- E8.2 recuperación autoverificada: archivo primer intento confirmado por CI/listado/manifiesto (hash verificado por archivador, no rehash independiente); diff exclusivo del paso consumidor en workflow, no arnés ni gates. Proceso separado y cwd limpio, no aislamiento de seguridad. Único retry conforme protocolo, sin auditor independiente.

- E8.2 autoverificación: todos gates originales positivos, control interhost retrospectivo exacto, intervención conservativa y causal, restart mismo host en proceso/cwd separado sin replay ni futuro entregado; sin prueba aislamiento de seguridad o simultaneidad. No modificar física ni concluir producto. Archivo antes de cierre. E8.3 antecedentes H4–H8 releídos para no duplicar representación; falta mecánica lateral real. Sin auditor independiente.

- E8.2 cierre limitado confirmado por archivo/manifest y CI; no rehash independiente en esta lectura. E8.3 M1 autoverificación prospectiva: revisión fuentes externas y antecedentes H4–H8/ADR, distingue geometría/elasticidad/fractura y costos; referencia viga analítica y seis condiciones fijadas antes del código. No prueba soporte real de roca ni colapso; graduación vertical comparada a igual DOF, no adaptación dinámica. Código sin prueba runtime previa; no cambiar gates. Sin auditor independiente.

- M1 primer intento: error propio de serialización de métricas; no confundir NPZ parcial con aprobación ni fallo físico. Corregir sólo tipos de conteo después de retención, un retry, no ajustar criterios. Autoverificación; no auditor independiente. Activación archivador+STATE atómica, sin escrituras durante archivo.

- M1 recuperación autoverificada: archivo primero confirmado por CI, tamaño y manifiesto (hash verificado por archivador, no rehash independiente). Diff exclusivamente 5 conversiones int en reporte, sin variar cálculo/criterios. Único retry según protocolo. Sin auditor independiente.

- M1 autoverificación: gates originales positivos, seis casos nominales, equilibrio y sensibilidad corroborados con viga analítica. Grilla graduada no prueba ventaja vs gruesa ni activación adaptativa; no inferir fractura o estabilidad global. Archivo antes de nueva unidad, no repetir M1. Sin auditor independiente.

- M1 cierre limitado confirmado por CI/listado/manifiesto (no rehash independiente; M2 exige rehash). M2 autoverificación prospectiva: comparación de alternativas hanging nodes/MPC/mortar, usa restricción fuerte de trazas P2 con QR de redundancias, posible locking declarado. Patch analítico y ablación, referencia archivada M1; no prueba fractura, adaptatividad, owner dinámico ni arquitectura definitiva. Código revisado estáticamente, ejecución pendiente. Sin auditor independiente.

- M2 autoverificación: M1 archivo rehash/miembros verificados en ejecución, 45 gates positivos, patch independiente y ablación discriminante. Interfaz fuerte no anidada conserva 10 modos comunes de 36 DOF de traza, potencial locking no descartado; en ablación rank sólo candidato, no aplicado. No prueba adaptación dinámica, transferencia de stock, daño ni arquitectura. Archivo antes de avance. Sin auditor independiente.

- M2 cierre limitado confirmado por CI/listado/manifiesto, sin rehash independiente. M3 prospectivo autoverificado: AMReX/FiPy/SciPy comparados; conducción 1D aislada, regla térmica de activación, fusión exacta, contraejemplo de pérdida causal, controles y restart fijados antes de código. No prueba adaptación mecánica ni historia arbitraria, referencia fina mismo operador. Código sin ejecución previa, no cambiar gates. Sin auditor independiente.

- M3 autoverificación: 19 gates positivos, conservación y causalidad limitadas a conducción vertical nominal; restart proceso fresco mismo host, sin replay, consulta no mutante. 0 fusiones en trayectoria gradiente, fusión exacta sí en uniforme; no afirmar coarsening general ni humedad dinámica (agua trazador). Referencia fina mismo operador, no calibración. Archivo antes de nuevo ensayo; auditar M1–M3 y evitar desarrollo de motor por inercia. Sin auditor independiente.

- M3 cierre limitado confirmado por CI/listado/manifiesto, sin rehash independiente. Auditoría M1–M3: evidencia aislada, no integración, no fractura ni adaptación mecánica. M4a prospectivo: alternativas YADE/Peridigm/FEM/MPM/Bullet/LAMMPS; elegido ejecutable externo sin distribución ni adopción GPLv2, dos masas nominales, controles analíticos de rotura y ledger de enlace eliminado, restart binario antes/después. No identificar ledger con calor, no roca calibrada, no cambio de clocks. Código revisado estáticamente sin ejecución previa. Sin auditor independiente.

- M4a primera ejecución: fallo runtime sin resultado de gates, causa concreta pendiente de screen.log contenido en ZIP. Defecto de observabilidad propio: arnés sólo reportó exit error y dejó detalle en artefacto. No inferir falla física ni corregir por conjetura. Retener y diagnosticar, único retry instrumental si justificado; no variar hipótesis ni gates. Autoverificación sin auditor independiente.

- M4a recuperación: CI/listado/manifiesto confirman archivo; screen.log original confirma omisión vel yes, documentación comm_modify revisada. Diff sólo 2 ajustes de comunicación y exposición de error CLI, sin alterar casos ni criterios. Único retry instrumental. Autoverificación; no auditor independiente.

- M4a autoverificación: gates originales positivos, error de configuración corregido exclusivamente, referencia analítica independiente y reinicio antes/después exacto en observables. Ledger aproximado de enlace eliminado no calor ni conservación termodinámica global. No red, gravedad, contacto, material calibrado o transferencia de stock; proveedor externo no adopción de licencia. Retener antes de avance. Sin auditor independiente.

- M4a archivo confirmado por CI/listado/manifiesto; M4b rehash exigido en ejecución. M4b autoverificación prospectiva: misma ley nativa sin rotura prescrita, gravedad y soporte ideal, referencia modal antes de falla, impulso externo y caída COM, aristas reales y controles. No prueba contacto, techo, transición de owner ni roca calibrada; ledger no calor. Código revisado estáticamente, ejecución pendiente. Sin auditor independiente.

- M4b primera ejecución: falla de entorno previa a integración; raíz UCX no comprobada. Corrección prospectiva restringe transporte para rank único, pin MPICH observado, sin alterar física. No atribuir fallo al material ni deducir gates. Archivo antes de retry. Sin auditor independiente.

- M4b recuperación autoverificada: archivo confirmado por CI/listado/manifiesto (digest por archivador), diff exclusivo de workflow de entorno, arnés y física intactos. Causa raíz UCX no establecida. Único retry permitido; sin auditor independiente.

- M4b autoverificación: M4a hash/48 miembros verificados en ejecución, 33 gates originales positivos, referencia modal/controles discriminantes, impulso y ledger nominal, reinicio exacto mismo host. No prueba cavidad, contacto, roca, transferencia de propiedad, rigidez del componente ni termodinámica. Recuperación UCX exitosa sin diagnóstico raíz; no cambiar criterios. Sin auditor independiente.

- M4b cierre limitado confirmado por CI/listado/manifiesto; M5 exige rehash. M5 prospectivo autoverificado: partir sólo componentes desconectados sin interacción cruzada, conservar referencias nativas en restart, comparar propietarios separados con monolítico, no simple etiqueta. Staging y referencias no autoritativos; no prueba transacción distribuida, acople a G, contacto ni conversión continuo-rígido. Código sin ejecución previa. Sin auditor independiente.

- M5 autoverificación: M4b rehash y readback positivos, separación ejecutable sin interacción cruzada, inventario disjunto y trayectoria exacta; no mera etiqueta, pero exclusión lógica por manifest, no autoridad distribuida ni sandbox. No conversión entre representaciones, contacto, reintegración ni G. Archivo antes de auditoría global E8.3. Sin auditor independiente.

- M5 archivo confirmado por CI/listado/manifiesto, M6 exige rehash. Auditoría E8.3: evidencia aislada, no techo colapsable, no acople entre representaciones. M6 prospectivo: distingue colisión recíproca de Bullet estático H7/H8; contacto conservativo nominal y sham con referencia independiente ODE, rechazar separación sin intercambio si fuerza cruzada activa. Reutiliza binario padre como nueva condición inicial, no fusión de propietarios M5. No deposición, ni disipación, ni integración G; sin auditor independiente. Código no ejecutado previamente.

- M6 autoverificación: M5 rehash/68 miembros, 25 gates originales, contacto recíproco y sham, referencia ODE, restart exacto. Predicado de rechazo de independencia por fuerza cruzada no es prueba de transacción de owner; padre M5 recuperado como condición inicial, no fusionar estados. No calor, disipación, depósito, cavidad ni acople G. Retener y reevaluar brecha original de IDEA-WL-001. Sin auditor independiente.

- M6 archivo confirmado por CI/listado/manifiesto; M7 exige rehash. M7 prospectivo: retomar brecha original de IDEA-WL-001, distinguir geometría abierta de cavidad geológica, resistencia/soporte/gravedad controlados, referencia intacta previa y ledger aproximado. No ley propia, no corte impuesto; dependencia retícula/tamaño y calibración no evaluadas, sin deposición ni G. Código sin ejecución previa, autoverificación sin auditor independiente.

- M7 autoverificación: 47 gates físicos originales positivos, comparación restart negativa; conservar resultado global negativo/inconcluso. No identificar techo nominal con cavidad geológica ni contacto/deposición. Causa restart desconocida, diagnosticar first divergence en arrays y logs, no atribuir sin evidencia a proveedor o arnés, no relajar criterios. Sin auditor independiente.

- M7 archivo y diagnóstico retrospectivo confirmados; M7D rehash exigido. Hipótesis separadas historia visible/orden/anomalía de evaluación; control de reproducción histórica e intervención sorting off no altera leyes. No declarar recuperación M7 aunque diagnóstico positivo; nueva prueba full si justificada. Autoverificación, no auditor independiente.

- M7D autoverificación: diagnóstico válido y regresión histórica, evidencia contra hipótesis sorting suficiente, referencia observable alterada. b1 lee arrays perátomo, compute usa cache; raíz exacta no probada, no afirmar defecto upstream confirmado. M7 negativo sin cambio de gates. Archivar y revisar primer error/serialización antes de corregir; sin auditor independiente.

- M7D archivo confirmado por CI/manifiesto, M7R rehash exigido. Evidencia retrospectiva y fuente upstream convergen en hipótesis de inicialización de lista de historiales; run0 nativo candidato causal, no confirmado. M7R negativo y control continuo discriminan; preservar referencias, reloj y gates físicos originales. No generalizar a otros checkpoints, proveedores ni versiones. Sin auditor independiente.

- M7R autoverificación: evidencia positiva de intervención run0 y control negativo, pero arnés usa nombre A y evaluator selecciona strong. Defecto instrumental propio; conservar reporte negativo, reevaluar con selector weak original y cotejar métricas/arrays. No ajustar gates ni reivindicar recuperación global antes de cotejo. Sin auditor independiente.

- M7R archivador autoverificado: fallo exacto de igualdad no-gates tras validaciones previas; causa del campo desconocida. Se conserva evidencia original independientemente del resultado de evaluación, sin alterar criterios; diagnóstico explícito. Sin auditor independiente.

- M7R cierre limitado confirmado por CI/listado/manifiesto, no rehash independiente; igualdad estricta de métricas retrospectivas y 12/12 gates, sin nueva dinámica. Primera discrepancia del archivador no explicada. M7V prospectivo: checkpoints fijos antes/durante rotura, no exigir fallo directo en ambos, gate de regresión y fase, sin adopción. Sin auditor independiente.

- M7V activada conforme prerregistro1fd7e6db68018ba497e7e16b6e8685584a7e7b17; arnés reutiliza parser, sufijo, métricas y ejecución M7R, START explícito; 16 gates, 2 controles directos descriptivos, 28900 pasos presupuestados. No nueva ley ni versión. Código revisado estáticamente, sin ejecución previa; autoverificación.

- M7V autoverificación: 16/16 gates, controles directos discriminantes en ambas fases, tres checkpoints con recuperación limitada. No bit exact, SHA3000 diferente descriptivo, no inferir causa ni portabilidad, no calibración ni acople territorial. Archivo antes de avance. Sin auditor independiente.

- M7V archivo confirmado por CI/listado/manifiesto, sin rehash independiente. Auditoría M1–M7V: cierre mecánico limitado, brecha causal/constitutiva SI-LJ no resuelta; M8A testigos analíticos separados del estado real, no duplicar H6 ni M3. Revisión específica ALE/FEM-DEM/CG; no adopción. Sin auditor independiente.

- M8A arnés y workflow activados conforme prerregistro8b2a415546b0b433c76c7f5ba2f4e275f6137d6e; 15 gates de diagnóstico, cero pasos físicos; perfil heredado, lectura sólo de E82/M7V. Revisión estática, sin ejecución previa ni auditor independiente.

- M8A autoverificación: 15/15 gates; testigo hídrico basado en inventario real pero perfiles hipotéticos, mecánico analítico LJ independiente; no inferir tasa, alcanzabilidad, historia verdadera, validación constitutiva ni conversión. Rehash positivos, fuente inmutable. Archivo antes de avance. Sin auditor independiente.

- M8A archivo confirmado por CI/manifiesto/listado, sin rehash independiente. M8B prioriza una nueva interacción térmica lateral con transferencia real de autoridad sobre perfil conocido, no inferencia de microestado ni repetición de H6/M3/M5; reutiliza FV y solape de caras. Sin arquitectura definitiva ni auditor independiente.

- M8B arnés y workflow activados conforme prerregistro4b9a0a0ec0c3459e2976086c29099d1cd852ca1c; SciPy FV, owner exclusivo, promoción exacta B, perfiles completos A, controles y consumidor nuevo. Revisión estática, sin ejecución previa; sin gasto pago ni auditor independiente.

- M8B autoverificación: 15/15 productor y restart10 exacto; transferencia exclusiva y recíproca limitada, no ahorro de tiempo, flujo neto casi cero. 91 avances principales más20 regresión M3; no ocultar costo. Referencia fina mismo operador; no acople G/BPM ni calibración, no inferir emergencia. Retención antes de avance. Sin auditor independiente.

- M8B archivada y cierre limitado; E7/E8 auditoría de dirección, E83 pausa reversible, robustez G prioridad por contraejemplo E81D. Corrección representable aislada preregistrada, no nueva ley ni tolerancia. Sin auditor independiente.

- E81RA arnés y workflow activados conforme prerregistro7010bd65f723b68ce8fd4ce86b6e4478e71ac52e; Fraction como oráculo, nextafter acotado, cero dinámica, entradas archivadas. M8B conteo de miembros corregido a 15 en auditoría. Revisión estática, sin ejecución previa ni auditor independiente.

- 2026-12-04 — usuario aprueba paralelismo selectivo máximo3. [WL-OP-002](research/WL_OP_002_PARALELISMO.md). E81RA run47195525856 instrumental: Dataset.tail método, padres/fixtures positivos; archivo+retry único en rama A. [E7S1](research/E7/E7S1_PROTOCOLO_CRIBADO_COMPOSICION.md) cribado retrospectivo independiente en rama B. Tercer cupo libre. Sin merge ni cambio de objetivo/gates.

Autoverificación; no se ha medido aceleración. E7S1 retrospectiva, no gate confirmatorio E7.

- Piloto paralelo activado desde 6c6c282cd723cbcd4b6b5d01dbaf65b6bcb99dd2: A research/e81ra-recovery commit3ad8366933df98af8e9fa6f854b799baf3e6e921 run47320199800 in_progress (archivo antes de retry); B research/e7s1-composition commit275fe279fd2abf800c5688ae8365964cfda518de run47320205128 queued. Ramas y runs comprobados; no solape efectivo medido todavía. Tercer cupo libre, sin gasto pago. Base científica original cfac7e19, base de ramas commit de coordinación.

- Observación de auditoría estática E81RA: local_residual_m del caso reconstruido compara hh*A con Hn derivado de mismos flujos, no prueba independiente de continuidad. Preservar gate original, no alterar retry; antes de dictamen exigir cotejo independiente de divergencia por enlace con tolerancia heredada, documentar limitación si no procede. E7S1 cribado retrospectivo, no confirmatorio. Autoverificación.

- 2026-12-04 — piloto paralelo: A run47320199800 SUCCESS, original archivado en 88cb17475fd8ba13aa033434ddd251acddf8bd45, retry10/10, corrección aislada nodo609 un ULP, control121 idéntico; B run47320205128 SUCCESS, 6/6 integridad, 4/4 cortes candidatos, Moran I .323/.363/.342/.400, correlación .985/.978, retrospectivo. Solape observado47s: A archivo10:54:00–20 UTC, A retry10:54:23–10:55:01, B10:54:01–51; 108 job-s en 61s de intervalo conjunto, no benchmark causal de aceleración. Archivos/auditorías suplementarias activados A47325123873 B47325131445, rutas separadas. No merge, cero pasos físicos nuevos.

- A: gate continuidad local original no independiente, auditoría suplementaria de incidencia firmada racional desde NPZ con tolerancia heredada 1e-10m, no cambio de gate. B: correlación de cambios acumulados comparte prefijo; no equivale a persistencia independiente; nulo condicionado no elimina toda tendencia topográfica/forcing. Recalcular Moran escalar y cuantiles en archivo, no prueba confirmatoria. Ambos archivadores retienen ZIP/manifiesto aunque auditoría adicional falle si integridad base pasa. Autoverificación. No abrir tercera unidad por cupo.

- 2026-12-04 — A archive47325123873 SUCCESS, commit77634bc8afbc10d4d1588cedf48d00d0ba1043c9, 7 miembros, auditoría incidencia racional positiva (máx2.7051e-17m), enlace1160 único. E81RA cerrada limitada. [E81RB prerregistro](research/E8/E8.1R_B_PROTOCOLO_INTEGRACION.md). B archive47325131445 FAILURE por colisión p ruta/percentil; corrección instrumental en rama commit07909e638e0c9ca2a56f011145115df17fe42d9b, log guardado; no repetir cribado. C libre.

Autoverificación: criterio suplementario A superado; B retención no comprobada, fallo exclusivamente instrumental observado; no afirmar cierre. Integración aislada reversible en rama, no merge. Preservar negativos y coste.

- 2026-12-04 — B archive recovery47327471500 SUCCESS, commit4286ea14a2f66aad785bb9c031d7168e711c7ce4, 9 miembros, auditoría escalar positiva; E7S1 cierre retrospectivo limitado, no E7 confirmada. [E7S2A diseño](research/E7/E7S2A_DISENO_CONTRASTE_CAUSAL.md): contraste espacial material con inventarios iguales, preparación pendiente de protocolo, no ejecutar si depende A. A E81RB activada en rama research/e81ra-recovery commit74764e4c51ef355ab4338d4e60b61b8f4089186e run47327984330 in_progress; primer create_tree rechazado 422, HEAD intacto, recuperación vía contents API verificada. No merge.

Autoverificación: A revisión estática de subclase y workflow, sin ejecución previa; primer rechazo árbol no dejó escritura; 19 intentos máximos (2 legado +2 control candidato +12 sufijos +3 consumidor), protocolo contiene errata inicial 18 corregida por suma explícita. B sólo diseño, no alterar criterios históricos ni afirmar persistencia independiente. C libre por valor marginal.

- 2026-12-04 — A E81RB run47327984330 SUCCESS, 7/7 productor, 16 intentos +3 consumidor, control121 exacto, fallo235 reproducido/corregido, 236..240 sin corrección, restart exacto y 3 corrupciones rechazadas. Archivo pendiente rama commitb98b4d45cf8d4721739664948badd9ef7c10503a. [E7S2A prerregistro de instrumento](research/E7/E7S2A_PROTOCOLO_CONTROL_CONSERVATIVO.md): 16 controles retrospectivos, permutación restringida y offset ponderado, cero dinámica, independiente de A. No horizonte ni confirmación hasta archivo/protocolo.

A: CPU no medida separadamente y controles121 candidatos cotejados en memoria, no snapshots separados; reportar limitación. B: intervención algebraica, no trayectoria natural; no afirmar función ni causalidad. Autoverificación.

- 2026-12-04 — A E81RB archive47388949421 SUCCESS, commit e09fb45aff526e017c8f2c1a8974178727b8e777, 60 miembros, auditoría arrays/owners/sufijo exacta. Cierre limitado. [E81RC prerregistro](research/E8/E8.1R_C_PROTOCOLO_HORIZONTE.md): 2025 core desde240 hasta480 sin lluvia/SW, restart360, 361 intentos, mismo operador y gates. B E7S2A control conservativo activado commit1cb621c1fb9ff1c0c2adb22ae23192a880048243 run47389283219 in_progress. Sin merge ni nuevo motor.

Autoverificación: E81RB cierre limitado prefijo histórico+sufijo corregido, horizonte no evaluado aún; extensión prospectiva conserva forcing y clocks. B instrumento independiente sin dinámica.

- 2026-12-04 — A E81RC activado commit414e4d87ccdd1a87a7dc713bcfbf5c24b2e35b41 run47389667130 in_progress; 2025 core, 241..480 secos, restart360, 361 intentos, operador G corregido intacto. B E7S2A run47389283219 SUCCESS job145237968428, 6/6 gates y 16/16 controles, cero dinámica, I control -.086899..+.059589 vs .323.. .400, varianza conservada, V local máx1.11023e-16m3 y clase6.39489e-14m3; archivo/auditoría run47389814975 queued, commitda8002de5ff9f9fe2f412d74d818b26d0a1a338b. No función ni confirmación E7; C libre.

Autoverificación: B inventarios conservados dentro límites, no bitwise de V derivado; control es intervención algebraica, no historia física ni prueba funcional. A revisión estática, horizonte pendiente. Mantener negativos históricos, no ampliar gates.

- 2026-12-04 — A E81RC run47389667130 SUCCESS, 240+1+120 avances, restart exacto, 4 correcciones, dz adicional .07753m y fine .15110, wall35.56s, 2025 core; archivo activado commit e17007e74103cfeb6d6a21833f3aeb59090c952b. B E7S2A archivo47389814975 SUCCESS commit366e939b4c144ef6f01e224191edac4d44351520, 9 miembros auditoría16/16; cierre limitado. [E7S2B prerregistro](research/E7/E7S2B_PROTOCOLO_FUNCION_COMPOSICIONAL.md), dos semillas nuevas, G corregido fijado E81RB, controles de arreglo conservativo y función de transporte/relieve; no depende E81RC. No merge, C libre.

Autoverificación: A estabilidad limitada 48s nominales, atmósfera externa, no mundo cerrado; B control no trayectoria natural y umbrales prospectivos no calibrados; no confundir función instantánea con emergencia general.

- 2026-12-04 — A E81RC archivo47390830762 SUCCESS, commit925ab40a433a80acc1bd78325494f31031848f67,36 miembros, correcciones345/354/362/366 y restart exacto. [Auditoría de prioridad](research/E8/E81R_AUDITORIA_PRIORIDAD.md): pausa A, no repetir horizonte, P4R-A capacidad de retorno vapor prevista P4. B E7S2B run47391383974 FAILURE antes de física por seed int64 en NetCDF3; archivo+retry único commitadeb3ba04105f1368cf65f954499bdd6a290ecf7, mismo seed como cadena metadata. [P4R-A prerregistro](research/P4/P4R_A_PROTOCOLO_AIRE_FINITO.md), dos superficies con aire finito compartido, masa/entalpía isobárica, controles, independiente B. Sin clima ni merge.

Autoverificación: A cierre limitado, pausa reversible; P4R-A nueva capacidad no arquitectura, entalpía isobárica no energía interna cerrada; B fallo instrumental no negativo físico, no cambiar semillas ni gates. Ningún resultado nuevo de atmósfera aún.

- 2026-12-04 — B E7S2B recuperación47391934587 SUCCESS (archivo primero 14 miembros, cero pasos; retry1230 pasos), ambas semillas negative_under_metric, 7/8 controles estructuralmente válidos y 0/7 efectos, TVmáx .001512761<.01, dzmáx .000120084m, hidráulica primer paso comparable, sham/restart exactos. Archivo47392633601 SUCCESS commit46e3bda8248f36c6a31895ed3e2b9e677ba2638e, 144 miembros, auditoría TV/relieve/sufijo positiva. Cierre negativo limitado, pausa de búsqueda composicional hasta nueva capacidad o pregunta justificada; E7 abierta. C P4RA run47392419229 SUCCESS, 6/6 productor, 7/7 fixtures, 2700 pasos, retorno frío .0004520648kg desde aire inicialmente seco, evap cálida .01467703875kg, controles cero, restart300 físico exacto, 3 corrupciones. Archivo47392866541 in_progress commitc7470171992d4b88c8d601c4ce578461eb9718d7. A permanece pausada tras E81RC. Sin merge ni gasto pago.

Autoverificación: B resultado negativo no justifica repetir/relajar gates; un control no discriminante pero físicamente válido, los siete restantes ninguno pasa. C estados/flujo de sufijo exactos, residuos descriptivos se referencian a inicio local y no se comparan bitwise; presupuesto sí se verifica en ambas. Entalpía nominal isobárica, no energía interna cerrada, no lluvia/nubes/circulación. No declarar archivo C completado antes de comprobar.

- 2026-12-04 — P4RA archive47392866541 SUCCESS commit44eecc7931b2bad45cabcc6249865d39a818e68d,21 miembros, auditoría positiva. Cierre limitado. [P4RB contrato/prerregistro](research/P4/P4R_B_PROTOCOLO_INTERFAZ_TERRITORIAL.md): reemplazar en futuro sensible/evap legados, no sumar duplicados ni reinterpretar vapor exportado; interfaz N con G histórico en copia, 2 referencias/3 casos/controles, cero avances G. A/B pausadas, no merge ni clima.

Autoverificación: contrato de interfaz distinto de integración; fuente G congelada, no física histórica reinterpretada. Baseline separado y referencia de entalpía nueva; validación G original antes de evaluación, no después como si fuera owner válido.

- 2026-12-04 — P4RB activado en rama research/p4r-moisture commit9332485aacb78162f5a56ac5faf3ae7e1df37d16, run47432069791 queued. 2 referencias de P4RA, 3 casos sobre G archivado225 core, repetición/orden, presupuesto conjunto y rehash; cero avances del territorio. Sin merge. A/B pausadas, no unidades independientes adicionales justificadas.

Autoverificación: implementación revisada estáticamente, pendiente resultado. No owner integrado ni equivalencia de referencia de vapor legado; aire inicial declarado, acople futuro reemplaza operadores, no suma.

- 2026-12-04 — P4RB run47432069791 SUCCESS, 9/9, referencias P4RA exactas salvo2.84217e-14kg conversión, dry evap .00614573kg, mixed evap4.5754e-8kg/cond2.04785e-7kg, orden/sham exactos, cero G avances. Archivo47433637716 activado commitc6d13fed4a256de18f6822194e00f0abd4c39f97, auditoría diferencias firmadas. [P4RC preparación](research/P4/P4R_C_DISENO_ACOPLE_REVERSIBLE.md) documental, no ejecutar dependiente antes del archivo; owner compuesto, ledgers legados congelados y baseline conjunto. No merge.

Autoverificación: global cero a resolución de suma, no conservación matemática exacta; señal mixed muy pequeña, no función. Auditoría adicional pendiente. P4RC sólo diseño sin nueva dinámica, conserva frontera exterior y nuevos parámetros experimentales explícitos.

- 2026-12-04 — P4RB archive47433637716 SUCCESS, commit a3eefd26677aa203bdc5d9381d1f1825f31f681d,10 miembros y auditoría diferencias firmadas positiva (máx1.6563e-13kg/2.7008e-8J). Cierre limitado. [P4RC prerregistro](research/P4/P4R_C_PROTOCOLO_INTEGRACION.md): 225 core 241..260, sustitución sensible/evap, presupuesto compuesto, sham y restart250, 91 intentos, mismo G corregido fijado. No clima ni merge.

Autoverificación: P4RB residuos firmados no cero pero bajo gates; P4RC horizonte mínimo para contrato, no prueba retorno seco ni función, no relajar dominio.

- 2026-12-04 — P4RC activado rama research/p4r-moisture commit9ad8a0ea4c9a58f837eae8de8ca5b29a0f4b68e5, run47434306874 queued. Operador G fijado y flujo E81RB, nuevo owner compuesto, intercambio P4RB sustituye sensible/evap, 91 intentos, 4 casos y restart250; no merge. A/B pausadas.

Autoverificación: implementación revisada estáticamente, pendiente CI; persistencia compuesta, no atomicidad FS, nuevo ledger no stock; exposición del Dataset aislado no es checkpoint autorizado. No prueba retorno desde aire seco, clima ni efecto geomorfológico relevante.

- 2026-12-04 — P4RC run47434306874 FAILURE job145395407487 antes de física: sparse-checkout omitió evidence/P3/RBD_SOURCE/, requerido por load_provider. Artefacto15894001182 2696 bytes, SHA256 ad02fbf3dc788951774152675180b87787b594a976ffa42b7cf5094f5dd92235. Incidencia/log/readback conservados rama commit6bc8748e3e831cb810e46b723b5dd1292faa64db; recuperación47451380303 in_progress, archivo original antes del retry único, sólo ruta y preflight de dependencia; código físico blob7cd460f249fab696be55336b851634514b367f4c y protocolo blob37618dc846081f032110f2c6fd21e8364fb1b31c verificados sin cambio. No dictamen físico ni merge.

Autoverificación: dependencia existe en repositorio y loader valida su identidad. No se avanzó física ni se evaluó H1; omisión de workflow atribuible a implementación. No ampliar presupuesto físico. Archivo primero pendiente de verificación.

- 2026-12-05 — P4RC retry47451380303 SUCCESS, original instrumental archivado commit e672251604429cf903eb00777af7ff86fac62586 (5 miembros, cero física), 7/7 gates, 91 avances, restart exacto y4 corrupciones rechazadas. Dry evap .1201553183kg, mixed evap8.0528e-7kg/cond4.9901e-6kg, max agua global1.36424e-11kg y entalpía1.32248e-5J; 2s nominales por caso. Archivo47528953857 activado commit2af846f7ccc0a48296a8fd613ea14a86a9f55d02. [P4RD prerregistro](research/P4/P4R_D_PROTOCOLO_MEZCLA_ESPACIAL.md) independiente de C, sólo P4RA archivado: mezcla finita recíproca entre dos cajas, 2700 pasos de banco, no G ni clima. Segundo cupo por valor científico, A/B históricas pausadas. Sin merge.

Autoverificación: C positivo nominal limitado y pendiente auditoría durable; D mezcla de cajas nominal, no distancia ni coeficiente físico calibrado; alternativa de trazadores revisada, no repetir banco para obtener positivo. No recirculación desde aire seco probada en G.

- 2026-12-05 — P4RC archive47528953857 SUCCESS commit784b7f5ce99edde676cd985c821f558ddcf5fdeb,416 miembros, auditoría balances/sufijo positiva. Cierre limitado. P4RD activado rama research/p4r-air-transport commit6b952907facc76b6f77d82b45d8782d60ab1296b run47529253029 in_progress. [P4RE prerregistro](research/P4/P4R_E_PROTOCOLO_RETROALIMENTACION.md): extensión 261..480, retroalimentación humedad medida frente a evaluación seca sobre mismos stocks, sin modificar aire ni modelo y sin depender D. 771 intentos máximo. No clima, merge ni gasto pago.

Autoverificación: C sólo 2s nominales y aire homogéneo; E pregunta nueva de retroalimentación, no sólo repetir horizonte. D capacidad espacial separada; no asumir física integrada de mezcla. Conservar negativos y no seleccionar parámetros por resultados.

- 2026-12-05 — P4RD run47529253029 SUCCESS,6/6 gates y7/7 fixtures,2700 avances, mezcla finita alpha .01: condensación454 vs386 límite compartido, separado ninguna; frío .000205308kg, neto vapor hacia frío .006689532kg, max diferencia q .0021716684; reinicio exacto y3 corrupciones. Archive47529547129 SUCCESS commit825f4a786db55b5af46bd14ada2c6a0125519529,21 miembros ZIP810139 bytes SHA256 cc3d6b62e4b4b358ca554fda04144ed204b3117a1384dd944d7908022b29a93b, auditoría incidencia positiva. Cierre limitado dos cajas. P4RE activado rama research/p4r-moisture commitf6183f788f8ca0536aedf6997d22088b5067a41a run47529673486 in_progress: 771 intentos, sólo límite administrativo ampliado y diagnóstico seco no mutante. Sin merge ni pago.

Autoverificación: D evidencia retenida, rehash por archivador no coordinador; no calibración ni viento, diferencia de inicio dependiente del coeficiente nominal. E no resultado aún, code diff administrativo y diagnóstico contra mismo estado no trayectoria contrafactual. No ampliar por inercia.

- 2026-12-05 — P4RE run47529673486 SUCCESS job145703826285,5/5 gates,771 avances, dry 220 consecutivos supresión>=1%, de .04045156 a .38530712, vapor1.1563838556kg y cond0, restart exacto; archivo47536994712 activado commit66cf8b601167ecbb65c846c97533808af7da5922. [P4RF prerregistro](research/P4/P4R_F_PROTOCOLO_GRAFO_AIRE.md), independiente de E, sólo D archivado: grafo conservativo con capacidades distintas y presupuesto por donante, referencia SciPy, 600 evaluaciones retrospectivas y270 nuevos pasos. Sin G, clima, merge ni pago.

Autoverificación: E contraste instantáneo, no trayectoria contrafactual, no retorno seco; auditoría de trazas muestreadas pendiente. F grafo nominal sin superficie ni viento, no velocidad física ni cierre climático.

- 2026-12-05 — P4RE archive47536994712 SUCCESS commit899130b7db09a068046465dd9d274609bf868344,131 miembros ZIP1922895 bytes SHA256 042782f9c309adcbfb5b97956f4a68e9357ad601dd63740eefe23fe3ab4f2b8e, auditoría todas filas/trazas muestreadas y sufijo positiva. Cierre limitado: acople 24s nominales, supresión dry38.53%, sin condensación seca; no afirmar ciclo hídrico, ni efecto geomorfológico relevante. Pausa reversible del aire homogéneo: no extender horizonte por inercia. P4RF activado rama research/p4r-air-transport commit1b6444c05630d3b1a7a98e194a92629e93499647 run47537266417 in_progress, 600 evaluaciones retrospectivas +270 nuevos pasos, grafo de225 reservas, sin G. Sin merge ni gasto pago.

Autoverificación: E auditoría de todas filas y muestras, no reconstrucción independiente de cada array no guardado. F prueba aislada de difusión nominal, no calibración de distancias o viento. No interpretar un resultado aún activo.

- 2026-12-05 — P4RF run47537266417 SUCCESS,6/6 gates y8/8 fixtures,225 nodos/420 aristas, derecha3.06158e-6kg conectado vs0 cortado, restart exacto; archive47537451499 SUCCESS commitd3a43be000865289066d344865608218b45ab8d9,22 miembros, auditoría incidencia positiva. Cierre limitado. [P4RG prerregistro](research/P4/P4R_G_PROTOCOLO_INTERFAZ_LOCAL.md): interfaz celda-aire local y mezcla conservativa, dos evaluaciones de frontera sin avanzar G, reducción a B y contraste de mezcla/no mezcla. No merge, clima ni gasto pago.

Autoverificación: F todos flujos e inventarios auditados, referencia/saturación por readback; no viento ni velocidad física. G hipótesis de interfaz, no trayectoria territorial; estado local de prueba no checkpoint G. Sin rehash independiente coordinador.

- 2026-12-05 — P4RG activado rama research/p4r-air-transport commit5e02e74510bcbf5c655bfd5170d390a64c4bfa3e run47537768960 queued. B y F fuentes fijadas, B evidencia por checkout adicional exacto, 225 core y420 aristas, 4x2 evaluaciones de frontera/reverso, 0 avances G. Sin merge ni gasto pago.

Autoverificación: G sólo interfaz congelada, no dinámica ni nuevo owner persistente; resultado aún pendiente. Fuentes fijadas y preflight declarado. No afirmar clima ni calibración.

- 2026-12-05 — P4RG run47537768960 SUCCESS job145728935897, 7/7 gates, cero avances G; primera superficie equivale B, máximo feedback5.706175822e-10kg, balances firmados5.89345e-13kg/4.08218e-8J, orden exacto. Archivo47558799188 activado commit963128f873a46dc151abeadfade8b2d572aaf675. [Preparación P4RH](research/P4/P4R_H_DISENO_ACOPLE_LOCAL.md): propietario compuesto y grafo, sustituir sólo intercambio P4RC, no ejecutar dependiente hasta archivo G verificado. No merge ni clima.

Autoverificación: señal de feedback de G nominal e instrumental, no relevancia geomorfológica; retención pendiente. H diseño documental, no nuevo owner validado ni ejecución. No alterar gates.

- 2026-12-05 — P4RG archive47558799188 SUCCESS commit9bc26544d12ef2ba18b23d9489f894e750239c9b,15 miembros y auditoría incidencia positiva. Cierre limitado. [P4RH prerregistro](research/P4/P4R_H_PROTOCOLO_INTEGRACION_LOCAL.md): 113 avances, 3 referencias C mismo host, 5 casos locales, restart dry250, rechazo grafo semántico, no G legado modificado. Sin merge ni clima.

Autoverificación: G archivado y positivo limitado, sensibilidad instrumental. H conserva relojes y operadores territoriales, nueva representación experimental no arquitectura definitiva; no gate de relevancia geomorfológica.

- 2026-12-05 — P4RH activado rama research/p4r-air-transport commitb32d2c0c85f774b9aab5ff31ed765104552dc5a3 run47559235533 queued. C fuente literal y reemplazos versionados, G stage/mapping y proveedores fijados, 3 referencias homogéneas mismo host, 5 casos locales, restart dry250 y rechazo de grafo aun con hashes recalculados, 113 avances máximos. Sin merge, clima ni gasto pago.

Autoverificación: implementación derivada por reemplazos explícitos y diff previsto en artefacto, preflight de dependencias. No resultado H todavía; no afirmar relevancia geomorfológica, cierre hídrico o viento. Estado experimental compuesto no arquitectura aprobada.

- 2026-12-06 — P4RH run47559235533 SUCCESS job145796386549, 9/9 productor, restart exacto, cinco corrupciones rechazadas; 113 avances, 225 reservas/420 aristas, 20 pasos por caso. Archivo inicial47575751366 falló por protección de escapes gh CLI, log e incidencia retenidos; único retry47575817869 SUCCESS commit1ae2c1a4af7a9e8237e8fb0bf9940643e6bb5d61, 508 miembros, ZIP11986230 bytes SHA256 80852ea987d4fe91d6aef6dc01922ca5bc08f42673ededbec77bf57002c504c5. Auditoría suplementaria positiva 110 pasos. Cierre limitado P4RH: feedback local5.70617e-10kg, dry/no_mix evaporación acumulada0.1201416426/0.1201398510kg, condensación dry cero, mixed4.96424e-6kg. Relevancia geomorfológica no demostrada (max diferencia relieve dry/no_mix1.41465e-12m). [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/1ae2c1a4af7a9e8237e8fb0bf9940643e6bb5d61/evidence/P4/P4RH). Próxima unidad: diseño P4RI condicionado a valor causal de retorno o heterogeneidad, no extender horizonte por inercia; revisar P4RE y H, controles y costo antes de lanzar. Sin merge, clima ni gasto pago.

Autoverificación (mismo investigador): máximos globales agua1.36425e-11kg, energía1.37985e-5J, sólido1.42109e-14m³ según productor; auditoría adicional reconstruyó incidencias locales y sufijo a partir de arrays retenidos, no nueva ejecución física ni calibración SI. Fallo de archivo no invalidó física; se verificó digest y persistencia. Tiempo productor10.2316s y pico229024KiB, no extrapolar a mundo completo.

- 2026-12-06 — P4RI diseño/prerregistro [protocolo](research/P4/P4R_I_PROTOCOLO_HORIZONTE_LOCAL.md): 551 avances máximos, mismo horizonte E, dry/no_mix H260, hipótesis independientes efecto funcional>=1% y retorno dry>1e-8kg. No forzar condensación ni modificar física; sin lluvia/SW, guards H, restart y observación. Resultado negativo válido si horizonte completo. Sin merge/pago. Próximo implementar y lanzar en rama aislada.

- 2026-12-06 — P4RI activado en research/p4r-air-transport commitb808e9388daa6d6a5aa17bfa61c7aed594478cc8 run47637737381 queued. Fuente H fijada y copia con único cambio de horizonte, comparación dry/no_mix, diagnóstico seco local no mutante, 551 avances máximos, restart y cinco corrupciones. Prerregistro previo f85d251c7044842ec94c031a1e7bad937cb62d7f; sin merge ni gasto pago. Pendiente resultado, archivo y auditoría.

- 2026-12-06 — P4RI run47637737381 SUCCESS job146044722716, 3/3 producer gates, 551 avances incluyendo fork observado y restart; ambas hipótesis no respaldadas, cierre experimental válido limitado. Evap dry1.0348131712450384/no_mix1.0336014437880217kg, delta relativo.001172335298387226<.01; retorno0 ambos. Diagnóstico no mutante dry supresión .04070458855499115..38646934012247913 durante220 pasos, transporte bruto .0200471145570516kg. Efectos max H5.153766531679205e-5m3, E4038.171928226948J, relieve1.3162160054536187e-5m (diferencia nominal, no relevancia geomorfológica probada). Agua global<=2.09184e-11kg, entalpía<=.00015986J, sólido<=2.84218e-14m3; 5 corrupciones rechazadas, restart exacto. Productor28.35196s, consumidor6.80314s, pico242376KiB. Archive47641339777 SUCCESS job146056218564 commite2367557afafb567c5c69bc9caeab576c0159102, 102 miembros, ZIP5799256 bytes SHA256 7a70e054704d993fa0da2c895948e4a20b57e49bb1f7551ee7ce132031fa4867. Auditoría complementaria550 filas, hashes de arrays muestreados, bytes snapshots, fork y sufijo; no rerun físico ni arrays de todos los pasos. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/e2367557afafb567c5c69bc9caeab576c0159102/evidence/P4/P4RI). Autoverificación. Pausa reversible P4R horizonte seco; no prolongar ni cambiar umbrales. Revisar prioridad de capacidad física transversal (gradiente térmico superficial y representación vertical; o brecha alternativa justificada) antes de nueva ejecución. E7/E8 abiertas, sin merge, clima, arquitectura definitiva ni gasto pago.

- 2026-12-06 — P4R-J [prerregistro](research/P4/P4R_J_PROTOCOLO_CRIBADO_TERMICO.md): prioridad transversal tras I negativo, diagnóstico de capacidad térmica superficial vs bulk sobre muestras archivadas, 2250 evaluaciones celda-muestra, cero avances; sensibilidad nominal y margen de saturación, no afirmar perfil real ni causa de I. Revisión PALM/TERRA/ISBA/WHETGEO/ERF; no nuevo solver, sin merge ni pago. IDEA-WL-001 mecánica diferida.

- 2026-12-06 — P4RJ activado run47641885099 rama research/p4r-air-transport commit5d4c04ef97f85edcf0fdd129fec7deb1d97cef48 queued, protocolo previo4595e7a9df5363aa0d283e1c7039057a6ac55862. 0 avances, 2250 filas objetivo, rehash P4RI y pines de fuentes, contraste capacidad y margen saturación sin mutación ni nuevo estado. CSV/result/entorno/log retenidos por runner en rama; pendiente cotejo, archivo de log de job y dictamen. Sin merge ni pago.
