# Bitácora

- 2026-11-24: usuario aprobó diseño y migración. Origen inspeccionado, destino inicialmente vacío; corte 0448ea6e5e02d77142cec270ea99ac0773493fc1.
- Se recuperaron 12 commits desde dc1fdff. P0-D/P0-E completos, P1 aprobada, P1-A original negativa instrumental; P1-A-R CI 45488606315 y log de 12 casos con gates satisfechos. No se ejecutó física nueva. P1-B es siguiente fase científica.
- Se inició traspaso con workflow exclusivo de copia, comprobación de blobs y archivo de evidencia. Estado requiere lectura verificada y cobertura antes de avanzar.
- WL-M2: transferencia 45491750969 SUCCESS; 314/314 blobs exactos, 58/58 artefactos digest verificado. Origen permanece en 0448ea6e5e02d77142cec270ea99ac0773493fc1.
- WL-M3: archivo de logs 45492349703 SUCCESS, 481/487 ZIP, seis 404 sin jobs. Manifiestos y archivos recuperados en evidence/. Ningún artefacto inventariado faltante.
- WL-M4: verificación de árboles, evidencia, documentos, enlaces y simulación de continuidad (evidence/MIGRATION_VERIFICATION.md). Se archivan workflows de traspaso. P1-B.1 es siguiente unidad científica; STATE se actualizará al final.
- P1-B.1: inspección de contratos y fuentes Landlab v2.11.0; identificado déficit de flujos brutos en H33. Prerregistro de receptor por partición del suelo existente, entalpía incremental y transporte sedimentario. GO documental condicionado a B.2a; sin ejecución física nueva. Ver research/P1-B/P1-B.1_CONTRATO_Y_PRERREGISTRO.md.

- P1-B.2a: implementado adaptador de solo lectura de campos nativos SPACE (tasas × dt × área/densidad según unidades), comparador de hashes P0-D, controles y CI de 15 min. Referencias archivadas con digest verificado al ejecutar. Lanzamiento por push; resultado pendiente, no habilitar B.2b.

- P1-B.2a CI 45502145469 SUCCESS, gates vacíos, 28/28 hashes exactos y 72 pasos, autoverificación. Se inicia archivo durable del artefacto y log antes de B.2b.

- Archivo B.2a run 45503207288: ZIP pasó digest; gh CLI rechazó secuencias ANSI de log (no se escribió evidencia binaria). Recuperación limitada: habilitar salida cruda exclusivamente al archivo de log, sin imprimirlo; checkout con historial para rebase. No repetir física.

- Archivo recuperado CI 45503283036 SUCCESS: ZIP, log, JSON y manifest en evidence/P1-B/B2a, digest y NPZ verificados en CI, tamaños y blobs releídos en HEAD 717caa02. B.2a cerrada, workflow temporal de archivo inactivo. GO B.2b.

- P1-B.2b: operador de energía de partición disjunta, casos analíticos, rechazo corrupción, remapeo, contraste por nodo con ConcentrationTrackerForSpace. Owner reducido de laboratorio, no integración P0-D ni dinámica térmica. Se usa entalpía específica inicial uniforme 1 J/kg y gradiente determinista con ROI heterogénea (solo si pasa uniforme); 18 pasos en cuatro casos archivados. CI limitado a 15 min.

- P1-B.2b CI 45503529832 SUCCESS, gates vacíos, ocho casos 144 pasos, tracker max 4.191e-9 J/nodo, residual 2.3842e-7 J, propietario reducido. Archivo de evidencia pendiente antes de B.2c.

- Archivo B.2b CI 45503722111 SUCCESS, ZIP/log/JSON/manifest verificados, blobs y tamaños releídos en b87b19cf. Workflow de archivo desactivado. B.2b cerrada en esquema reducido, GO B.2c.

- P1-B.2c implementada según gates prerregistrados: kernel B.2b copiado literalmente y verificado al iniciar, cuatro propietarios P0-D, rayos exactos/FiPy, control/nulos, transporte de tres pasos archivados, remapeo y resolución, owner completo de snapshot. Sin repetir mecánica ni Landlab. CI pendiente; no declarar resultado hasta lectura.

- P1-B.2c CI 45504052684 SUCCESS, 4 casos, gates vacíos, 521/478 celdas vs P95 9/12; energía exportada y retenida contabilizada. Cierre P1-B condicionado al archivo durable. No afirmar dinámica viva ni E7.

- Archivo B.2c CI 45516061554 SUCCESS, ZIP/log/JSON/manifest verificados, los 44 outputs cotejados por digest y blobs/tamaños releídos en 62ca60d5. P1-B cerrada limitada. P1-C.1 prerregistrada; C.2a siguiente unidad.

- C.2a implementado productor continuo: worker por demanda con gates B.2a, owner P1C-v1, irradiación acumulada, controles observador/flujo/pose y checkpoint epoch3. Solo referencia posterior a evolución, no modificar inherited. Lanzamiento CI 15 min; aún sin resultado.

- C.2a intento 45516385783 FAILURE: conteo incorrecto 12 vs 11 campos, confirmado en 4 casos. Archivar antes de único reintento. No gates físicos modificados.

- C.2a fallo archivado CI 45516870053 SUCCESS, ZIP/log/JSON y manifest verificados; corregido trigger de archivo sin repetir física. Revisión de comparador: reemplazo de conteo erróneo por conjunto exacto de 33 nombres para tres pasos, mantiene comparación numérica y topológica. Único reintento instrumental C.2a, sin cambiar parámetros ni criterios físicos.

- C.2a segundo intento CI 45516933103 SUCCESS; cuatro casos y tres controles, 28 proyecciones, 72 pasos, exactitud y balances; se inicia archivo separado producer/checkpoint y log antes de C.2b.

- Archivo C.2a CI 45518056825 SUCCESS, ambos ZIP, 147 outputs, 12 archivos de checkpoint, log/JSON idénticos verificados; blobs releídos en 3918169f. C.2a aprobada, GO C.2b sin entregar futuro al consumidor. Workflow temporal inactivo.

- C.2b implementada: consumer sparse checkout código/raw/checkpoint únicamente, .git removido y lista de evidencia exacta, sin datos futuros del productor. Reconstrucción nativa P0-D sin pasos previos, siete controles de corrupción, 9 soil/2160 Bullet/18 térmicos nuevos por caso. Comparador separado posterior verifica hashes lógicos, arrays bit a bit y reporta igualdad de bytes. CI 15+5 min, pendiente.

- C.2b CI 45518264979: consumidor pasa 4 casos/28 corrupciones; comparador falla exactitud owner 12/12 pese a trayectorias/flujos/rayos exactos. Archivo de ambos ZIP/logs y diagnóstico no mutante, sin nueva dinámica. NO-GO P1-D.

- Archivo C.2b intento 45519115487 sin jobs, YAML con :all: en escalar plano; corregido a bloque shell. Solo archivo/diagnóstico, no repetición científica.

- Archivo C.2b CI 45519166290 SUCCESS, ambos ZIP/log/JSON, diagnóstico 12 estados confirmado; diferencias reales E_roi hasta 9.095e-13 J, E_rest hasta 7.276e-12 J. NO-GO P1-D, prerregistro D2 mínimo sin dinámica. Archivo temporal desactivado.

- D2 implementado y lanzado: 2 jobs x 2 perfiles x 2 repeticiones en dos casos retenidos; un solo bloque térmico, sin dinámica nueva, perfil candidato Nehalem predefinido. Gate C.2b intacto.

- D2 CI 45519386325 SUCCESS técnico pero inconcluso científico: dos Intel, no AMD; native reproduce referencia, Nehalem cambia hashes reproduciblemente sin cambiar transporte. Agotado presupuesto D2; no habilitar C.2b-R. Archivo pendiente; elevar decisión de alcance.

- D2 archivo CI 45520590725 SUCCESS, ZIP/log/JSON y 16 outputs NC cotejados, blobs releídos en fff200ab. Dos runners Intel, sin AMD; API de runners no accesible desde conector, disponibilidad dirigida no confirmada. Detener en decisión D2: preservar exactitud y autorizar verificación AMD dirigida/acotada, o redefinir alcance explícitamente, o cerrar P1 parcial. No nuevo lanzamiento aleatorio ni P1-D.

- Usuario autorizó extensión única D2-AMD sin gasto. Runner público estándar sin selección de fabricante documentada; una asignación con guard AMD antes de instalar, no reintentos si Intel. Protocolo D2 intacto.

- D2-AMD CI 45521624938: Intel, filtro falló antes de ejecución científica, no AMD. Única asignación consumida, no relanzar. Archivar CPU/log y elevar disponibilidad/alcance.

- D2-AMD archivo CI 45521720220 SUCCESS, CPU/log/ZIP verificados, blobs releídos en 7a8113a9. Desactivados workflows de asignación única y archivo. Bloqueo disponibilidad AMD, no fallo científico nuevo. Requiere acceso a AMD dirigido o decisión explícita de alcance; no reintentar asignaciones aleatorias.

- Usuario aprueba separar persistencia exacta en entorno especificado y portabilidad numérica. Prerregistro S1/S2: misma referencia, mismo consumidor, CPU Intel equivalente; S2 evaluación retrospectiva explícita de AMD, límites físicos predefinidos, sin generalización. No aprobar C.2b original retrospectivamente.

- S1/S2 lanzados: consumidor y comparador originales intactos, guard CPU Intel, portabilidad retrospectiva solo después del comparador exacto, controles 1J, L1 sin cancelación. Sin repetir productor ni modificar leyes.

- S1 CI 45531989960 inconclusa: Intel 8573C distinto, guard sin física; S2 omitida. Log y jobs archivados. Prerregistro S1-H: referencia nueva y procesos separados mismo host, sin selección CPU; gates intactos, comparación posterior, S2 histórica. No repetir asignaciones aleatorias.

- S1-H lanzada: original productor/consumer/compare sin modificar; nueva referencia y checkpoint empaquetados y publicados, futuro local eliminado, consumidor separado, comparación en job posterior y S2 histórica. Sin selección CPU ni ajustes de gates.

- S1-H/S2 CI 45539671147 SUCCESS, 12/12 sufijos exactos, 36/36 archivos byte-exactos, 28 corrupciones, S2 12/12 y 24 controles; máximo L1 1.000102e-10 J. Archivo durable pendiente antes de P1-D.

- S1-H archivo CI 45540857670 SUCCESS, 5 ZIP y 3 logs, 147 producer/12 checkpoint/36 suffix hashes cotejados; blobs/tamaños releídos en 18b4d446. Nueva referencia coincide además 147/147 archivos con productor original. P1-C cerrada limitada según alcance aprobado, C2b original negativa, S1 original inconclusa, S2 retrospectiva; GO P1-D.

- P1-D.1 prerregistro de auditoría: contraste térmico de 28 snapshots vivos frente a bare analítico uniforme, mismos flujos y stock, controles B2c y frozen retenido, sin repetir mecánica ni solver térmico. Evaluación descriptiva y gate de instrumento.

- P1-D.1 lanzado: lectura de owners y flujos por digest, bare analítico uniforme con operador conservativo heredado, contraste por época y frozen. Export material cotejado con tolerancia heredada .09216 kg de C.1, sin cambios. CI 5 min, no nuevos solvers ni mecánica.

- P1-D.1 CI 45541091512 SUCCESS, 28 contrastes, 4 casos, 7 frozen. Déficit final activo 3.3356/2.7597 K máximo, 921/847 celdas conectadas, controles B2c y balance superados. Script 1.864s, archivo pendiente. Sin inferencia E7 ni retroacción bidireccional.

- P1-D.1 archivo CI 45541914771 SUCCESS, ZIP/log/JSON digest y blobs verificados. P1-D.2 dictamen: P1 cerrada como consecuencia ambiental causal finita; no retroacción bidireccional ni E7 general. GO diseño E7.1 prospectivo discriminante, no repetición de montículos por inercia, no E8. Encargo y límites registrados.

- E7.1 diseño: NO-GO nuevas sombras; GO historia de suministro con idénticos puntos y distribución de reacción basal como función distinta. Antecedentes Vanel/Atman; reutilizar Bullet/H35 y terreno retenido. E7.1a calibrar fuerza completa y CDF antes de formación prospectiva; E7.1b aún no prerregistrada ni ejecutada.

- E7.1a instrumento implementado y lanzado: cuatro fixtures de reacción basal, sumatoria normal+tangencial, CDF sintético y poses no mutadas, 240 muestras por fixture; sin escenas prospectivas. CI hasta5min gratuito.

- E7.1a CI 45595575928 SUCCESS: 4/4 fixtures, CDF sintético, reacción y fricción inclinada, residual máximo 2.693e-8 relativo. Archivo durable pendiente. No formación prospectiva.

- E7.1a archivo CI 45595753850 SUCCESS, ZIP/4 NPZ/log/JSON verificados; blobs y tamaños releídos en 4ca90002. Gate instrumento aprobado, GO cerrar prerregistro E7.1b.

- E7.1b prerregistrada: 15 escenas, 4 pares prospectivos con puntos idénticos y orden distinto, 4 plantillas relajadas, 2 K0, replay; 7 épocas y criterios estructurales/funcionales fijos (>=3/4), límites de instrumento y negativos. Presupuesto15min gratuito. No datos de formación aún.

- E7.1b implementación y CI: 15 escenas, propietarios/recetas/NPZ por época, replay exacto, CDF por ventana, pares predefinidos; resultado negativo científico separado de fallo instrumental. Perfil heredado, suelo archivado como condición exógena, sin nueva ley. Presupuesto15min.

- E7.1b CI 45596252199: resultado NEGATIVO válido, 15/15 escenas y 105/105 ventanas, 0/4 pares cumplen, replay exacto, 2/4 diversidad estructural persistente sin función fuerte. Archivo pendiente. No repetir montículos. Usuario aprueba reorientación P2–P7 y representación material híbrida multiescala.

- E7.1b archivo 45604296564 SUCCESS, 150 outputs SHA/CRC y cotejo log/JSON verificados, blobs/tamaños releídos en 36d93f5d. Resultado negativo cerrado sin modificar gates. Dirección P2–P7 aprobada; ADR-WL-0001 y P2 consolidación completos documentalmente. GO P3.1: flujo real y contrato hidrológico, no repetir H11c cerrado ni confundir acumulación con descarga real.

- P3.1 prerregistro: inspección exacta OverlandFlow/Green-Ampt 2.11, q nativo m²/s pese a metadato, dx2, borde abierto, lluvia variable, stock subsuperficial finito, 5 escenarios y restart mismo host sin futuro. Sin erosión. Presupuesto5min.

- P3.1 código y workflow: flujo nativo de Almeida por enlace, balance independiente de frontera, Green-Ampt con capacidad finita, 5 casos y consumidor separado mismo host. Sin erosión ni acoplamiento nuevo. CI5min.

- P3.1 CI 45605745963 FAILURE instrumental antes de física, cinco iniciales roundtrip; máscara heredó subclase status_at_node. Corrección np.asarray preregistrada, sin cambios de gates. Archivo pendiente.

- Archivo primera incidencia P3.1 CI 45606846131 SUCCESS: 5 NC iniciales, ZIP/JSON/log cotejados, blobs/tamaños verificados. Corrección exclusiva máscara ndarray y retry mismo protocolo.

- P3.1 retry CI 45606950182 SUCCESS, 5×960 pasos, residual máximo1.4211e-14m³, export activo .702515m³, infiltración .355207m³, 480 sufijos y 5 controles exactos. Archivo pendiente. Candidato P3.2 RiverBedDynamics (no incluido en árbol v2.11.0, verificar distribución y contrato antes de adoptar).

- P3.1 archivo CI 45607198410 SUCCESS: 27 archivos internos cotejados, 20 outputs referencia, 2 consumidor, checkpoint y resúmenes; ZIP/log/JSON/CRC y blobs/tamaños verificados. P3.1 cerrada con límites. GO P3.2 evaluación proveedor conservativo.

- P3.2 selección: RBD candidato, MIT fork exacto, no reemplazar Landlab2.11. Sin límite de bedrock y outlet nativo anulado en fuente inspeccionada; comprobar con controles, no fingir export libre. P3.2a prerregistro: fixtures, live hidráulica→Exner unidireccional, stock finito y balances, 5min.

- P3.2a implementación y CI: recuperación hash exacto de 10 módulos y licencia, sin instalar fork; Exner nativo, controles flat/dry/export/depleted/replay, 3 propuestas desde hidrodinámica viva de terreno congelado, balances y stock finito; 5min.

- P3.2a CI 45615897598 SUCCESS: 9 escenarios (6 fixtures/replay y 3 live), gates vacíos, residual sólido max1.066e-15m³, depleted rechazado, export prescrito .00002m³, natural0. Live 120 pasos, RBD compatible. Archivo pendiente.

- P3.2a archivo 45619205788 SUCCESS; 12 outputs SHA/CRC y JSON/log verificados, blob/tamaño releído, gate aprobado limitado. P3.2b prerregistro de remapeo sólido/agua porosa con liberación local, capacidad dinámica y guard GA equivalente; no nueva física ni ajuste de gates.

- P3.2b implementación: 5 casos analíticos, 5 muestras Exner retenidas, 8 controles (incluye dominio GA y K0), operador conservativo con release proporcional a salidas brutas y capacidad derivada, GA nativo solo como tasa equivalente. CI5min; no acople vivo todavía.

- P3.2b CI45619612376 FAILURE: 5 analíticas, 8 controles, 4/5 muestras; error de comparación halo candidato bruto vs stock autoritativo (imposed_export). Corrección prospectiva de comparador core/owner + flujo halo explícito, sin modificar física/umbrales. Archivo pendiente.

- P3.2b archivo fallo 45624204131 SUCCESS, ZIP/9 outputs/JSON/log verificados; tamaños releídos. Retry con comparaciones explícitas de stock core/owner y flujo halo; sin cambiar operador físico ni tolerancias.

- P3.2b retry 45624348735 SUCCESS, 5 analíticas/5 muestras/8 controles, owner error5.55e-17m³, export/halo exacto, 9 NPZ previos idénticos. Archivo pendiente. GO P3.3 tras retención.

- P3.2b archivo 45625575751 SUCCESS, 10 outputs/JSON/log cotejados y 9 hashes históricos idénticos; tamaños verificados. P3.3 prerregistro: 240 pasos, 4 modos, ablación relieve→agua y bifurcación mismo estado paso121, balances y restart. Sin export natural sólido, sin nuevo solver. 5min.

- P3.3 implementación: 4 modos ×240 pasos, RBD y GA aislados por paso, hidráulica persistente, inventario único, bifurcación paso121, owner NC y consumidor mismo host, trazas completas de arrays. CI5min.

- P3.3 CI45625952812 FAILURE antes de física: HTTP429 descarga upstream. Sin artefacto. Archivar log y recuperar fuente exacta MIT como evidencia ZIP por blob API, no vendor activo; retry solo cambio de origen de bytes verificados.

- P3.3 fuente/fallo archivados CI45626242896 SUCCESS, ZIP38429bytes SHA256 b44242fead0857610603a75aec4148f3afa684f35307ca9005f9bc453a64720a; 11 miembros Git SHA1/tamaño y SHA256, log completo y blobs/tamaños verificados. Retry desde evidencia local exacta, no cambio de física.

- P3.3 retry CI45626406906 SUCCESS, 4×240 pasos, erosión/deposición acumuladas .0988295m³, Δz .0275477m, bifurcación q diff .00133745m²/s exacta rama física, restart120 y5 controles. Archivo pendiente, GO dictamen P3 y P4 tras retención.

- P3.3 archivo45626732836 SUCCESS, 30 miembros/JSON/log/CRC/SHA, blobs/tamaños verificados. P3 dictamen completo limitado, costo299s jobs experimentales. GO P4 energía y ciclos, no repetir erosión ni integrar motor final.

- P4 selección: PET/FAO56/AquaSEBS/FLake/CTSM y antecedentes H14–H16/P1 contrastados; columna energía sensible única, advección por q/qb, pulso irradiación y disipación, P4.1 retrospectiva sobre P3.3 retenida (no replay físico), P4.2 evaporación viva después. Prerregistro 4×240 pasos y fixture, 5min.

- P4.1 implementación y CI: 4 modos ×240 pasos de P3.3 retenidos, fixture analítico y5 controles, advección agua/sólido, lluvia y export energética, pulso shortwave y pérdidas longwave/sensible; NC owner y NPZ. Sin evaporación ni acople vivo. 5min.

- P4.1 CI45627361465 FAILURE instrumental antes de física, fixture/5 controles pasan, ini.tail/head colisionan con métodos xarray. Corrección acceso por nombre preregistrada; archivo pendiente.

- P4.1 archivo primer fallo45627669512 SUCCESS, fixture/JSON/log/ZIP cotejados y tamaños releídos. Retry solo acceso variables tail/head por índice.

- P4.1 retry45627810769 SUCCESS, 4×240 pasos, 5 controles, energía residual max1.1683e-5J, pulso calentamiento/enfriamiento, uniformidad1.71e-13K, 12 snapshots exactos, P3 retenida inmutada. Archivo pendiente.

- P4.1 archivo45628092122 SUCCESS, 17 outputs/CRC/SHA/JSON/log y fixture histórico exacto, tamaños verificados. P4.2 prerregistro vapor bulk con déficit de humedad, latente/sensible y feedback en hidrología viva, 3 modos y 2 bifurcaciones, restart; atmósfera externa, 5min.

- P4.2 código/CI: 3×240 pasos vivos, reutiliza Model.flow/remap/GA/transfer y RBD pin, E única, vapor/latente/sensible exportados, fixture, bifurcaciones temperatura y agua, restart separado. 5min.

- 2026-11-25 P4.2 CI 45628538282 aprobada, archivo 45628925042 verificado; P4 completa limitada, GO P5. Vapor 0,104136 kg, latente 255133 J, fork causal y restart120 exactos. Atmósfera externa, no ciclo cerrado. [Dictamen](research/P4/P4_DICTAMEN.md).

- P5.1 prerregistro: RBD Wilcock–Crowe fraccional, conservación de clase y contraste proporcional, 9 propuestas sobre P4.2 retenida; no estratigrafía ni acople vivo aún. Comparadas alternativas y H5/H6/H16.

- P5.1 CI 45629664885 y archivo 45629899720 aprobados: 9/9, 6 controles, composición→transporte en 3/3. GO P5.2 prerregistrada: owner por clase, tres casos vivos y restart, sin motor nuevo.

- P5.2 CI 45630220328 y archivo 45630534322 aprobados, 3×240, fork causal y restart exacto 120, 7 controles. P5 completa limitada, GO P6 evolución sostenida. [Dictamen](research/P5/P5_DICTAMEN.md).

- P6.1 prerregistro: 2×2400 pasos, 10 pulsos nominales vs relajación tras primer ciclo, sin reset, mismas leyes y tolerancias, frontera explícita; prefijo y restart. Presupuesto job <=5min.

- P6.1 negativo válido: periodic 2400, relaxation 2078, guard hydraulic bounds en2079; prefijo exacto, consumidor no ejecutado. Archivo45631726210 verificado. P6.1-D prerregistro diagnóstico aislado y opciones nativas, no cambio de gates.

- P6.1-D CI45632353847 y archivo45632681102 aprobados diagnóstico, todas alternativas nativas rechazadas. Nodo17 sobreextracción, CFL no explica; floor no conserva. P6.1-L prerregistro adaptador conservativo de tiempo de drenaje, no cambiar proveedor ni gates.

- P6.1-L CI45633071167 y archivo45633469223 aprobados. Limitador aislado deja húmedos bitwise y evita sobreextracción del nodo17, sin fuente agua ni cambio owner. GO P6.1-R prerregistro dos trayectorias y restart adicional cruzando activación.


# ARCH-01 — Evaluación documental autorizada
Revisión focal de arquitecturas sobre P6.1-R pendiente; historial 42 alternativas y H13A recuperados. Delft3D FM/DIMR y HAIL-CAESAR priorizados para gate técnico; BMI/PyMT como infraestructura, preCICE reserva. Sin ejecución física nueva, coste jobs 0. [Dictamen y secuencia](research/ARCH/ARCH-01_EVALUACION_DOCUMENTAL.md). P6.1-R preservada; siguiente ARCH-02.


# ARCH-02A — Prerregistro de smoke HAIL
Delft3D acceso restringido/compilación no acotada; HAIL restart integral no identificado. Ensayo oficial hidrológico pin exacto, dos ejecuciones, costo 10 min. No ARCH-03 aún. [Protocolo](research/ARCH/ARCH-02A_PROTOCOLO_HAIL.md).


# P6.1-R — Reconciliación de CI omitida
CI45633814018 SUCCESS ya concluida antes de ARCH; log/JSON recuperados. Dos horizontes y dos restart exactos, gates vacíos. Pendiente archivo durable con workflow dedicado. No repetir P6.1-R ni cerrar hasta cotejo. ARCH-02A smoke run45662003426 activo.


- P6.1-R archivo45662193044 éxito, 50 miembros, hash/CRC/log outputs/compare cotejados, ZIP en main 28a8307. Gate aprobado limitado; P6.2 retenida por ARCH.
- ARCH-02A CI45662003426: build y primera simulación completos, KeyError nrows en validador antes de control. Artefacto15044938432. Diagnóstico Grainz tabla no raster; único retry prospectivo sin cambiar física, archivar original primero.

- ARCH-02A-R CI45756683979 SUCCESS, primer intento archivado 117 miembros, dos corridas limpias y hashes iguales. Retención retry pendiente; no ARCH-03 sin inventario/restart. [Readback](research/ARCH/ARCH-02AR_READBACK.md).

- ARCH-02 cierre: archivo45809880170 232 miembros, 109 archivos exactos por corrida y MATCH original, 144.67/144.54s. ARCH-03 diferida, HAIL no contrato causal, Delft entorno bloqueado. GO ARCH-04A sobre P3.1 sin cambiar física.

- ARCH-04A run45810627410 FAILURE sin jobs, no física, causa exacta no recuperada. Único retry instrumental con workflow simplificado y comparación separada, gates intactos.

- ARCH-04A-R sin jobs, run45810719723, original disparado también sin jobs45810718111. Sin física ni equivalencia; detener retry. Dictamen provisional retener A y reanudar P6.2; no arquitectura definitiva.

- P6.2A prerregistro diversidad material conservativa, dos semillas y control P6.1-R, 480 pasos y restart; mismo solver/gates. BMI nuevos runs automáticos45810812162/45810810317 fallidos, no física ni reapertura.

- P6.2A CI45811650794 SUCCESS, 3×480, control seis campos exactos, 3 pares respuesta pasan, 7 corrupciones rechazadas y restart 240 exacto. 43.48s, RSS212256KiB. Artefacto15113821471; archivo durable pendiente. No repetir.

- P6.2A archivo45816684679 SUCCESS, 25 miembros, rutas/reportes/checkpoint verificados. Cierre limitado. GO P6.2B 225 core, 3×240, fork causal y restart 120 reservado, usuario aprobó amplitud territorial. No nueva física.

- P6.2B CI45838934630 SUCCESS, 3×240 en 225 core, fork causal pasa, restart 120 exacto (7 controles, 67 activaciones), concentración erosión 75–77% en quintil incluso control. 23.93s, RSS211836KiB. Artefacto15125444846; archivo durable pendiente. No repetir.

- 2026-11-26: usuario solicita registrar IDEA-WL-001, columnas segmentadas y soporte mecánico lateral, para evaluación futura; sin cambiar prioridad ni estado experimental.

- 2026-11-26: usuario aprueba registrar extensión de IDEA-WL-001, refinamiento vertical hacia superficie/interfaces activas, núcleo grueso cuando posible, materia desprendible con grilla fija. Sin ejecución ni cambio de prioridad.

- P6.2B archivo45887104430 SUCCESS, 29 miembros/rutas/reportes/checkpoint verificados. P6 cierre limitado; GO P7.1, 3 pares live/frozen, 480 pasos, función sostenida en máscara erosionada seleccionada antes de ventana confirmatoria. Sin granular/voxel, sin cambiar leyes productivas.

- 2026-11-28 P7.1 CI45894768946 SUCCESS, 6×480, 240 restart exacto, 7 rechazos, 0/2 pasan gates científicos, negativa limitada. Menor descarga live 3/3 exploratoria, no cuenca demostrada. Archivo artefacto15152324701 pendiente. BMI mantenimiento sintáctico y sólo manual; sin reapertura.

- 2026-11-28 P7.1 archive46193210660 SUCCESS, 43 miembros, negativa intacta. GO P7.2 memoria hidráulica, dos semillas nuevas y tres forks desde owner común, sin lluvia posterior. BMI sin nuevos fallos automáticos en push de archive. Usuario solicita botón Continúa si no necesita intervención.

- P7.2 CI46196581058 FAILURE, ambos padres480 válidos; measure al480 falla por una celda compartida, cero pasos secos. Archivo original15284236136 en preparación; enmienda P7.2R prospectiva, no replay ni cambio de umbral.

- P7.2 archive46197207492 SUCCESS, 24 miembros, padres y checkpoint cotejados; GO único P7.2R con ROI120 y recuperación sin replay. Rehash en runner y comprobación de prefijo. No nueva física.

- 2026-11-30 P7.2R CI46203208110 FAILURE; 960 pasos recuperados, 960 nuevos válidos live/outlet, frozen falla primer paso guard pore/solid boundary en ambas semillas; restart omitido. Contraste inconcluso; no retry. Artefacto15286327243 archivo pendiente. GO condicionado auditoría E8 y brechas de representación.

- 2026-11-30 archivo P7.2R46350053611 SUCCESS, 42 miembros. Usuario autoriza repetición P7.2 desde cero; P7.2F 2×480 +6×240, sin estados previos, instrumentación guard compuesto, mismos gates. E8 diferida durante ensayo.

- P7.2F run46417070492 iniciado. Revisión postlanzamiento: guard_diag no se vuelca en except seco; limitación de diagnóstico accesorio, no de repetición. No duplicar run.

- 2026-11-30 P7.2F CI46417070492 FAILURE, 1920 pasos nuevos válidos, ambos padres exactos, estados coincidentes y mismo fallo frozen al481; inconclusa, no restart. Artefacto15376572869 archivo pendiente. Retomar E8 tras archivo.

- 2026-11-30 P7.2F archive46418105054 SUCCESS, 38 miembros. Usuario solicita diagnóstico causal; P7.2D prerregistro de 12 intentos de un paso y 3 fixtures, distinguir dominio GA y frontera sólida, sin cambio de guards.

- 2026-11-30 P7.2D CI46431004348 SUCCESS, D1 6/6 y D2 positiva, .548s. F inválida en nodos25/26 por depósito bruto seco, agua/sólido conservados. Recuperado antecedente P3.2b. Archivo15384713497 pendiente. GO evaluación de contrato infiltración; E8 suspendida.

- 2026-11-30 P7.2D archive46433748611 SUCCESS, 18 miembros. Revisión externa dirigida de GA, déficit-constante, GAR/capas y Richards; GO P7.2I dos cierres aislados B/G, sin dependencias nuevas, gates prospectivos. E8 suspendida.

- 2026-11-30 P7.2I CI46435337786 SUCCESS, B/G ambos gates positivos, 6/6 muestras y controles, .186s. G ~2.47× transferencia B, mayor costo aislado; no elegir por éxito numérico. Archivo15387201941 pendiente; siguiente benchmark físico nominal fijo y revisión historia.

- 2026-11-30 P7.2I archive46437852301 SUCCESS, 13 miembros. GO P7.2J comparación transitoria fija nominal, dos dt, referencia independiente, nativo GA, memoria de frente y costo. Sin calibración empírica ni cambio de mundo.

- 2026-11-30 P7.2J CI46438561891 SUCCESS, gates vacíos, G/B nominales y referencia nativa convergen, historia no identificable; G candidato provisional, B baseline. Artefacto15389001242 archivo pendiente. Usuario ratifica capacidad primero y medir costo sin optimización prematura. P7.2K después de archivo.

- 2026-11-30 P7.2J archive46482879616 SUCCESS 23 miembros; GO P7.2K, nuevo esquema G, migración exacta de stocks y control legado, 2×480 pasos live + restart240, prueba causal y guards. No optimización prematura.

- 2026-11-30 P7.2K CI46484213915 SUCCESS, gates vacíos, regresión G4/4 exacta preinfiltración, 960 live, 423 pasos con dominio legado inválido bajo G, restart240 exacto. Artefacto15409307143 pendiente de archivo. GO E8 tras retención. Registrar potencial reutilizable sin reclamar novedad ni desviar objetivo.

- 2026-11-30 P7.2K archivo confirmado a839e0b39526bbefd84a772135ecc3c83766d099, 43 miembros, 925119 bytes postpush. Cierre limitado de P7.2D; P7.2 inconclusa, E7 abierta. [E8 diseño](research/E8/E8_DISENO_Y_SECUENCIA.md), commit 72a24376f3db379ff0e7573b490b5166ddcc7b1d: separar escala, contrato y representación, próximo E8.1 preparación/prerregistro. Sin ejecución nueva, costo CI cero; cola completa no consultable con conector disponible.

- E8.1 preparación técnica: prerregistro 147c198a59dc55355e8fb46a9dd1f35c96b5fabe, arnés 19f6c319ab9f4d53c86c4314094c17895d7bfd5f y ajuste presupuesto/ZIP 4404beac0fdbbf85fbfc546a8bda93676c50ce9a, workflow inactivo ee5f275be349378abb0098f95b3428408449b981. Lectura posterior de tres blobs verificada. Posible cuello de botella RBD GSD por nodo, no medido; no optimizar ni modificar leyes. Actions cola no comprobable: conector no enumera runs, web/API fallaron, navegador exige contexto de origen, contenedor sin red/Landlab. No activar workflow; costo CI cero. Preparación estática, compilación/ejecución pendientes.

- E8.1 lanzamiento autorizado por usuario tras comprobación visual sin bloqueos. Workflow estándar público activado por push 20ede0a712cd09a8c1fcd949458f09c28cad2103 y releído. No se cambió arnés ni protocolo; timeout 5 min, sin pago autorizado. Conector de runs por commit sólo PR devuelve vacío y página pública no accesible desde herramienta web: run ID/estado no confirmados. No volver a lanzar sin inspección de Actions; pendiente readback de ejecución y archivo.

- E8.1 CI46493452608 FAILURE científico parcial; job142111897089, artefacto15413173080, 1194 pasos válidos y regresiones exactas, 2025 falla al235 hydraulic bounds. Readback y log persistidos; arnés59.406s. Recuperada capacidad de listar Actions mediante fetch REST del conector. Cola/in_progress0 antes de activar archive46495770949, commit42f6b348b9b0eab01897b52832367accdb08c020. Archivo pendiente. No nueva física ni gasto pago.

- E8.1 archivo46495770949 SUCCESS, 55 miembros 1075826 bytes, blob a9cff11b8386724bc0a7f17b3a5ead9ee1fdd559 cotejado con listado remoto y manifiesto. SHA256 verificado por archivador antes de push; rehash previsto en E8.1D. Prerregistro53dfb6c082a2566bb5d99a4a116d81a084e85e67, diagnóstico13092f1c5cd667e68279bd2b2df509faa136c434, CI activado a7a4fe1dc3c2cceecf9aeaed1556720296deabd2 tras cola/in_progress0. Cuatro intentos desde checkpoints, sin nueva ley ni pago.

- E8.1D CI46497451336 FAILURE instrumental, control121 exacto, AttributeError ds.tail; 235 no intentado. 0.4013s, artefacto15413649227, readback/log persistidos. Incidencia88914a3d8387fe7451057985edaa08b1e170319c; archivador2620486c5cc8cf50fc2c7711e111e61583dbc65d, workflow5474f8d8b332b75fad5d05fd5359751d761d91b0, run 46499149331. Una corrección instrumental permitida tras retención; no nueva física ni gasto pago.

- E8.1D-first archive46499149331 FAILURE de persistencia: verificación ZIP y 11 miembros positiva, commit local b538aa8, push rechazado por escritura concurrente en main durante rebase/push. No ZIP remoto confirmado. Log de archivo142132047951 retenido. Reintentar exclusivamente job de archivo sin escrituras simultáneas; no lanzar física hasta confirmación.

- E8.1D-first archive46499149331 intento2 SUCCESS, ZIP614791 bytes, blob9441fc84cebea2a83e701fc96e4b4e151d01a0f7, manifiesto11 miembros. Conflicto resuelto sin force push. Inspector corregido sólo en dos líneas (acceso por clave xarray) 87c37f74ef8b8c8cab6be01563a031faff12762a. Cola0; retry único 46504945207 activado por commit91e616e5e8c988d6e2873764ca5781636335529b. Sin modificar gates.

- E8.1D retry46504945207 SUCCESS, job142152588710, 4 intentos de un paso, control121 exacto al histórico, fallo235 exacto, gates vacíos, nodo609 único negativo; accepted racional exacto y ff excede H por 1.7686873200833423e-74 m³. Readback/log persistidos, artefacto15420331132 1243265 bytes, arnés .611545s. Dictamen839b78ad9101f3e49a89a1287f09cfa730c1ed7a, archivador da1c2d8f3f30b2c6f9a68878082ea1afd8d605da. Retener antes de E8.2. Sin cambio de física ni gasto pago.

- E8.1D archivo46511779429 SUCCESS, blob d481cb3b2f9ba0824afee16560c81e7108434101, 16 miembros, 1243265 bytes, manifiesto cotejado. Commit atómico de activación/STATE evitó conflicto; no escrituras mientras archivador activo. GO E8.2: prerregistro071df1e747802563c779645d823c0e3b08a9837c, arnés15b4cc709d9790b863d58513c3b06d11447a852c y retención parcial ae5913ff4d0bcff32027a9c0069757174e2412a6. Cola0, CI 46512261006 activado f0408b0a3538cbce098a5de2be010f62a46253c1. No gasto pago, sin cambiar operadores físicos.

- E8.2 run46512261006 FAILURE instrumental, productor PASS 32 pasos y gates, transferencia1L 112253.98482576049 J sensible, efecto121 H=.0009956616077607117m³, E=110560.03873909265J. Consumidor FileExistsError rbd-upstream, sin pasos. Artefacto15422623548 7008380 bytes, readback/log persistidos. Incidencia004f142429104680e490b0b04a93a565d197b4eb, archivador b110fd01187db987e479232a18df74b1d4239fd4. Archivar antes de retry; no escrituras concurrentes con archivador.

- E8.2-first archivo46512642861 SUCCESS, blob d04b41766e2c398a5e7d0b299175eb74fe671d6b, 7008380 bytes, 31 miembros; manifiesto cotejado. Retry único 46518523066 activado37b2361d99a939799b879c2c7d0ce7451aaf9af7 tras cola0, cambio exclusivo cwd consumidor con enlaces a proveedor y rutas absolutas. Sin nueva física ni gasto pago.

- E8.2 retry46518523066 SUCCESS, job142200621473, artefacto15424814944 8140699 bytes, 48 miembros. 4×8 pasos productor+4 restart, comparación exacta series/trace/owner/evento, todos gates positivos; productor2.160s, consumidor.290s, compare.037s. Readback/log persistidos; dictamen bad4bb0ce4ba2ca0c19ba1aaf65fdf50c2d339df y archivador b0a34eafc58d38a880dcf5ae0ed94819b25f63f3. Archivo previo intacto. Sin gasto pago.

- E8.2 archive46518934577 SUCCESS, commit ea0d9f3cf53d2000516cf36435b3c4a59135cfd8, blob ddb2c3344fc0e1cc1cac2654aa2110283e7dca9f, 48 miembros, manifiesto cotejado. E8.3 revisión/prerregistro3d2623b64fe9ccb51fb669fac218ee8cf5b4dd16, arnés a2760484a0fdd8ad75426ce162898fad126a9a5b; cola0, run 46550392104 activado4459774dbff40cb0099c3ce07d1fc4ea34c3ff4e. scikit-fem12.0.2 como oráculo independiente, sin integrar ni alterar G; costo máximo5min público, sin pago.

- E8.3 M1 run46550392104 FAILURE instrumental, job142311921426, artefacto15441385633 156737 bytes/5 miembros; error JSON int32 después de solve grueso, sin informe ni gates. Log persistido e3d8b3bc9422f17a4b5ec243433760f770c12d79, incidencia c798a6b0986ad717fce06f07198be2ca2bbe8e4b, archivador a6d18c283bf9a95a08964ec48a4069b482265912. Retener antes de retry único. No gasto pago.

- E8.3 M1-first archive46550660248 SUCCESS, blob f9a5a40a6f6c20868a13a90df8f0917c5f7359b8, 156737 bytes/5 miembros, manifiesto cotejado. Conteos convertidos a int Python en una línea, commit73fa0cceb28c3eb045be0e1a436d988c6daf7662. Cola0, retry único 46559177660 activado cfe084d6bfaac4afa6cf8f2a4d53cc3d1034dd68. Sin nueva física ni gasto pago.

- M1 retry46559177660 SUCCESS, job142341899384, artefacto15444079919 2231325 bytes/11 miembros, 14/14 gates, arnés .821922s, RSS105224 KiB. Readback/log persistidos; dictamen3164367de0e819a195c11fdc9ce3fb3df4924234, archivador ca21ae15aa5ee4d4a87f1e465585d9cff23e3283. Retener antes de avance. Sin gasto pago.

- M1 archive46559409882 SUCCESS, blob aabe79044165b7dc94684e7dc3437934d34deec9, 2231325 bytes/11 miembros, manifiesto cotejado. M2 prerregistro246cc86ebf4549dc15aac97c3e2b5a98fe940787, arnés dbfc034ba7f870359e0b8a49949bd7307eed46a5. Cola0, run 46559954453 activado b31280caa5723111df1b221299b7a481416e330f. Reutiliza scikit-fem y SciPy, 4 solves, timeout5min público, sin pago.

- M2 run46559954453 SUCCESS, job142344567609, artefacto15444393326 1324501 bytes/9 miembros. 45/45 gates, arnés .570509s, RSS103716 KiB. No anidada: flecha .201678520mm, momento26140.099Nm, gap2.17e-19m; patch400kN, ablación .593366774mm. Readback/log persistidos; dictamen75571ae9f546feb1923c349e70e1e8de20147774, archivador99c7bbc3c99cc296b02c884c2daa8a63e5d85c31. Retener antes de nueva unidad. Sin gasto pago.

- M2 archive46560203610 SUCCESS, commit b537a5d8504d68ce9b94d27e7d8ec855ca76482e, blob5787258d1563aa866449f41e91bf856150750fe9, 1324501 bytes/9 miembros, manifiesto cotejado. M3 protocolo fcedd22fcc357b454e6d0fff5088275c651b4f05, arnés69b52d7f08ba6598d56a226e165b10d342e1b479, cola0; CI 46564031722 activado071b75aa8a9122196cd8608ab83e585a920c4394. Reutiliza SciPy y FV implícito, no motor definitivo, sin gasto pago.

- M3 run46564031722 SUCCESS, job142358374199, artefacto15447231920 123110 bytes/16 miembros. 19/19 gates, 160 pasos productor y 20 restart exactos. Adaptativo8→26, media21.3, MAE final.03481845K vs fijo64, fijo8 .67154848K; contraejemplo stocks iguales diferencia18.724432K. Productor .110027s, RSS71140KiB. Readback/log persistidos, dictamen30a333257bc4db7895b4d319fc70b7f8df4aba34, archivador63c5d421cd2a646bb3eae832299cc60a1a940865. Retener antes de avance. Sin gasto pago.

- M3 archive46564282105 SUCCESS, commit b57eeed93dacaa4375890aafdba8ba9f334a33bc, blob4d28d3f7fe4ff0a7f5a177d45ba8891051a81220, 123110 bytes/16 miembros, manifiesto cotejado. Auditoría M1–M3/M4a prerregistro cf064bbae082528d646bfde804038cf9ff70f1a1, arnés f4fe3ba9e15ae7d5de11d3a8c09b6bb869c9c113. Cola0, CI 46577117814 activado e9c7d74a6a89ee448c678536413d08d20e326e6f. LAMMPS CLI BPM, wheel SHA fijado, timeout5min público, sin pago.

- M4a run46577117814 FAILURE runtime, job142402279292, artefacto15453166668 13112 bytes/11 miembros, SHA256 7fcf6e756e83d752311f5018948ad521756532afd1d084ef8b4911a4981b72d5. Instalación/wheel/BPM positivos; primer CLI retorna error, arnés .165399s, RSS hijo50320KiB; cases vacío. Readback/log persistidos c6270398fd1a85041ec4801bc563248ee7a49ab9/d641c7206615dec393064d7a6be8a92f515ba2c1, archivador06f9e92600ac078cc38cdf2eaa5fb9755f71b09f extraerá screen.log original. No gasto pago.

- M4a-first archive46577339767 SUCCESS, commit58de245894c4b711867f78058c2ca882b14edadc, blob9f3dca25d8a51391109d738a08d113ff803a5d73, 13112 bytes/11 miembros. Error nativo ghost atoms store velocity. Incidencia515a21f255d00dc6b9edabc3d81fab0795ecffeb; corrección9289ff3091215936804df096bab8ba80bd6ca4cb, cola0, retry único 46634823838 activado6b83175a45ff1a62faf5eecf2b3e34ba0eb6a556. Sin cambio físico ni gasto pago.

- M4a retry46634823838 SUCCESS, job142598437630, artefacto15481565678 177206 bytes/48 miembros. 1800 pasos, 28/28 gates, weak_high rotura133, controles intactos; restart100/300 exactos (800 pasos), SHA corrupción rechazada. Productor .667691s, RSS hijo48908KiB. Readback/log persistidos, dictamen c5334bbea19127835d44e525407a968ea5979a95, archivador e994cb60308c0e73bab47ca9ac2bc258c9df463a. Sin gasto pago.

- M4a archive46635160667 SUCCESS, commit9c60088d956843345c6e569b02716f528aa872be, blob d01d67a31b6bfef93684349a2c4756d2071081c4, 177206 bytes/48 miembros. M4b protocolo3e769fcfac4b3cd3c46b1603e996662f8ce2f2c6, arnés a922dda24dc9eb3bdfc482f45200f10bbf642f5c; cola0, run 46636378638 activado e0593216e2dae66df728df6359456a50eb5d7deb. Referencia modal calculada antes de ejecución; LAMMPS CLI probado y dump de grafo nativo. Sin gasto pago.

- M4b run46636378638 FAILURE instrumental, job142603835764, artefacto15481254673 2678 bytes/6 miembros, wheel correcto y MPICH5.0.2 instalado, lmp -h abortó MPI_Init UCX worker I/O, exit143; productor omitido. Log65e05887460911a8d6985e67b11494b618a0ac37, incidencia3eebd97c4fb8c8633e3180c4a04c42db0d974433, archivador35cdbf3fb5c79c00f2f494a9fe97538e08b52200. Retener antes de retry único; sin gasto pago.

- M4b-first archive46636697629 SUCCESS, commit78f86cf691352b3eee15e97718ad94fd98c39c31, blob e2c09e36baf9b0903deb838bde1207c1b9bb2820, 2678 bytes/6 miembros. Cola0, retry único 46637187828 activado907249e2f1bce39d684e57ce765c2e0e299915d3. Sólo configuración UCX_TLS=self,sm,tcp y mpich5.0.2 fijado, registro UCX. Sin gasto pago.

- M4b retry46637187828 SUCCESS, job142606665713, artefacto15482655658 1320306 bytes/57 miembros. 4200 pasos, 33/33 gates, corte[1,2] paso941, COM cae .15569595 LJ; controles intactos, restart500/1100 exactos 1200 pasos. Productor .996120s RSS hijo48928KiB. Readback/log/dictamen/archivador guardados juntos. Sin gasto pago.

- M4b archive46637491669 SUCCESS, commit48b59b570d24e7a20b2a096e6341c54ed3576248, blob f1d9b3b945ef50273466c61cf69bf83d9921f538, 1320306 bytes/57 miembros. M5 protocolo38eb2be8bc0f60c2360690115b204ad4556d2dda, arnés94481630e77b25544dae73879be7a6f8c3eab734; cola0, lanzamiento M5 en commit atómico siguiente. Reutiliza CLI y restart BPM con delete_atoms nativo; no arquitectura/licencia definitiva ni gasto pago.

- M5 run46639879896 SUCCESS, job142615934303, artefacto15485065659 116081 bytes/68 miembros. 6/6 gates productor, rechazos de manifests, 900 pasos totales, separación 1/3 masas, 301 estados exactos contra monolítico y regresión M4b. Productor .853617s RSS hijo48016KiB. Readback/log/dictamen/archivador guardados juntos. Sin gasto pago.

- M5 archive46640155977 SUCCESS, commit3e34414888b2d269484290ce7f22101801815323, blob565be6dc4b20c6b1c4a63d9b46cc7a448377c707, 116081 bytes/68 miembros. Auditoría M1–M5/H7/H8/P6/IDEA y M6 protocolo e832d343a3005fe7580bbadac1fc89e8a4e5375d, arnés b094ea488231f3633431ec3c60224bcd65d3915f; cola0, activación atómica. Reusar LAMMPS soft y SciPy, nuevo ensayo desde padre1100 con receptor explícito; sin gravedad para aislar contacto, sin gasto pago.

- M6 run46641704953 SUCCESS, job142622271821, artefacto15485407966 667438 bytes/45 miembros. 2000 pasos, 25/25 gates, receptor impulso .08295635 LJ vs sham0, energía residual8.4273e-8, DOP853 error6.78912e-7; restart500 exactos. Productor .914396s RSS hijo89712KiB. Readback/log/dictamen/archivador guardados juntos. Sin gasto pago.

- M6 archive46642029395 SUCCESS, commit3c446d388538386ff8b4675f27ae560d113690b0, blob026a318c809ae37474cc05e83b47ee5c571b6603, 667438 bytes/45 miembros. M7 protocolo7c853122ee36c7b01fbd161b1307852bfffff6d9, arnés2ed213da0434b728b4ff8d27f74d9ca424053958; cola0, lanzamiento atómico. Cálculo previo independiente de diseño: 54 partículas,323 enlaces, SPD, referencia intacta max strain .203, zmin -1.218, weak cruce .35. Reutiliza LAMMPS y SciPy; sin gasto pago.

- M7 run46643258869 FAILURE comparación, job142627682516, artefacto15486296588 17671222 bytes/53 miembros. Productor24000 pasos, 47/47 gates, weak72 roturas,42 masas libres, zmin-3.57356; strong/low_g sin corte y unsupported caída libre. Productor3.793425s RSS hijo172028KiB. Restart3000+3000 pasos ejecutado, error pos/vel .021412132193, fuerza .083338944568, topología discordante. Retener ZIP y diagnóstico de arrays; sin gasto pago.

- M7 archive46643637048 SUCCESS, commit4af73a2e53b1f84a1e02144b1c41ab3fcd24446a, 17671222 bytes/53 miembros. Primer grafo discordante muestreado3240, 257 vs255, paso3000 ambos259, pos/vel exactas. M7D protocolo4bba507435173c9b0b012cd2d737e4ea4ea66a89, arnés9caeb28dea5372a112996d78c1d83b08147b47ba, lanzamiento atómico; consulta docs y fuentes del tag stable_22Jul2025_update4 confirma b1 y criterio de rotura; causa no establecida. Sin gasto pago.

- M7D run46666581012 SUCCESS diagnóstico, job142710059048, artefacto15498280393 13780771 bytes/56 miembros. 7500 pasos, A SHA original, A/C regresión exacta, AB/AC/DE grafo diverge3238; r0 visible error .7320508075688772 en consumidores,0 productores, sorting off no resuelve. Fuerzas según grafo/r0 originales concuerdan hasta1.11e-16; distinguir caché y b1. 5.43025s RSS hijo128368KiB. Readback/log/dictamen/archivador juntos. Sin gasto pago.

- M7D archive46667195400 SUCCESS, commit582b69efbb3f9fc446b6888fb14c5427ed6a4ba1, 13780771 bytes/56 miembros. Primer error r0 visible3030, dos aristas; upstream c62aab0e402365bbfbe896e8e3a7dcd4e798d4ea corrige orden init; versiones update5/6 conservan código previo, stable30Sep2026 incluye corrección; no wheel posterior confirmado. M7R protocolo1111da5652d44d904877ad20c2f4803b8a3cf8a2, arnés9d9299b420c9da2708ad7278d6a89d74f6819fd6, cola0, lanzamiento atómico. Sin gasto pago ni parche propio.

- M7R run46697887814 FAILURE de selector de caso, job142822914542, artefacto15514103750 9775113 bytes/39 miembros. 12000 pasos, 11/12 gates, A/B histórico exacto, C 251 enlaces y posvel/energía/momento exactos, fuerza6.94e-18, r0 error0; A_physics mal clasificado por carpeta A. Productor3.500172s RSS173964KiB. Retener y corregir evaluación original sin nueva dinámica. Sin gasto pago.

- 2026-12-02 — M7R archivo46698399478 falló igualdad exacta de métricas no-gates después de 12 gates weak y arrays exactos. Artefacto vigente. Retry de retención independiente de reevaluación; imprimir diferencias, conservar assert original y negativo, cero física. [Incidencia](research/E8/E8.3_M7R_INCIDENCIA_ARCHIVO.md).

- 2026-12-02 — M7R archivada 46881398271 SUCCESS; 12/12 criterios corregidos y métricas estrictamente iguales, 0 nueva física; primera discrepancia archivador no explicada. [Dictamen](research/E8/E8.3_M7R_DICTAMEN.md). [M7V prerregistro](research/E8/E8.3_M7V_PROTOCOLO_CHECKPOINTS.md): epochs200/350, controles directos y run0, regresión histórica y gates intactos, 28900 pasos, sin adopción.

- M7V activada conforme prerregistro1fd7e6db68018ba497e7e16b6e8685584a7e7b17; arnés reutiliza parser, sufijo, métricas y ejecución M7R, START explícito; 16 gates, 2 controles directos descriptivos, 28900 pasos presupuestados. No nueva ley ni versión. Código revisado estáticamente, sin ejecución previa; autoverificación.

- M7V run46885941951 SUCCESS, 16/16 gates, 28900 pasos; C200/C350 grafo exacto, errores posvel1.07e-14/8.67e-19, B ambos negativos; SHA3000 diferente descriptivo. [Readback](research/E8/E8.3_M7V_READBACK.md). Archivo pendiente; sin nueva física hasta retención.

- 2026-12-02 — M7V archivo46887864865 SUCCESS, 60 miembros/24355040 bytes, cierre limitado. [Auditoría de brechas](research/E8/E8.3_AUDITORIA_M1_M7V.md) y [M8A prerregistro](research/E8/E8.3_M8A_PROTOCOLO_SUFFICiencia.md): suficiencia causal, contraejemplos hídrico y mecánico, owner E82 real, sin integración ni nueva dinámica.

- M8A arnés y workflow activados conforme prerregistro8b2a415546b0b433c76c7f5ba2f4e275f6137d6e; 15 gates de diagnóstico, cero pasos físicos; perfil heredado, lectura sólo de E82/M7V. Revisión estática, sin ejecución previa ni auditor independiente.

- M8A run46904372114 SUCCESS, 15/15 gates, cero dinámica; owner real y dos testigos no identificables, preflight rechaza activación exacta. [Readback](research/E8/E8.3_M8A_READBACK.md). Archivo pendiente; no conversión ni nueva física hasta retención.

- 2026-12-02 — M8A archivo46918993740 SUCCESS, 6 miembros/85888 bytes, cierre limitado. [M8B prerregistro](research/E8/E8.3_M8B_PROTOCOLO_TRANSFERENCIA_TERMICA.md): transferencia coarse/local exclusiva con perfil conocido y conducción lateral FV recíproca; referencia fina, sham, restart, sin G/BPM ni reloj nuevo.

- M8B arnés y workflow activados conforme prerregistro4b9a0a0ec0c3459e2976086c29099d1cd852ca1c; SciPy FV, owner exclusivo, promoción exacta B, perfiles completos A, controles y consumidor nuevo. Revisión estática, sin ejecución previa; sin gasto pago ni auditor independiente.

- 2026-12-03 — M8B run46936392637 SUCCESS, 15/15 productor, restart10 exacto, transferencia B exacta, intercambio absoluto35026.29J y neto casi cero, 12.42% menos celdas pero tiempo mayor. [Readback](research/E8/E8.3_M8B_READBACK.md). Archivo pendiente; auditar siguiente brecha antes de nueva física.

- 2026-12-03 — M8B archive47096431203 SUCCESS, cierre limitado. [Auditoría E7/E8](research/E8/E7_E8_AUDITORIA_DIRECCION.md): pausar ensayos locales, volver a robustez/horizonte integrado G; E7/E8 abiertas, no adopción. [E8.1R-A prerregistro](research/E8/E8.1R_A_PROTOCOLO_CAUDAL.md): corregir roundtrip sólo en donantes ya limitados, oráculo racional, control121/fallo235 y fixtures, cero dinámica.

- E81RA arnés y workflow activados conforme prerregistro7010bd65f723b68ce8fd4ce86b6e4478e71ac52e; Fraction como oráculo, nextafter acotado, cero dinámica, entradas archivadas. M8B conteo de miembros corregido a 15 en auditoría. Revisión estática, sin ejecución previa ni auditor independiente.

- 2026-12-04 — usuario aprueba paralelismo selectivo máximo3. [WL-OP-002](research/WL_OP_002_PARALELISMO.md). E81RA run47195525856 instrumental: Dataset.tail método, padres/fixtures positivos; archivo+retry único en rama A. [E7S1](research/E7/E7S1_PROTOCOLO_CRIBADO_COMPOSICION.md) cribado retrospectivo independiente en rama B. Tercer cupo libre. Sin merge ni cambio de objetivo/gates.

- Piloto paralelo activado desde 6c6c282cd723cbcd4b6b5d01dbaf65b6bcb99dd2: A research/e81ra-recovery commit3ad8366933df98af8e9fa6f854b799baf3e6e921 run47320199800 in_progress (archivo antes de retry); B research/e7s1-composition commit275fe279fd2abf800c5688ae8365964cfda518de run47320205128 queued. Ramas y runs comprobados; no solape efectivo medido todavía. Tercer cupo libre, sin gasto pago. Base científica original cfac7e19, base de ramas commit de coordinación.

- 2026-12-04 — piloto paralelo: A run47320199800 SUCCESS, original archivado en 88cb17475fd8ba13aa033434ddd251acddf8bd45, retry10/10, corrección aislada nodo609 un ULP, control121 idéntico; B run47320205128 SUCCESS, 6/6 integridad, 4/4 cortes candidatos, Moran I .323/.363/.342/.400, correlación .985/.978, retrospectivo. Solape observado47s: A archivo10:54:00–20 UTC, A retry10:54:23–10:55:01, B10:54:01–51; 108 job-s en 61s de intervalo conjunto, no benchmark causal de aceleración. Archivos/auditorías suplementarias activados A47325123873 B47325131445, rutas separadas. No merge, cero pasos físicos nuevos.

- 2026-12-04 — A archive47325123873 SUCCESS, commit77634bc8afbc10d4d1588cedf48d00d0ba1043c9, 7 miembros, auditoría incidencia racional positiva (máx2.7051e-17m), enlace1160 único. E81RA cerrada limitada. [E81RB prerregistro](research/E8/E8.1R_B_PROTOCOLO_INTEGRACION.md). B archive47325131445 FAILURE por colisión p ruta/percentil; corrección instrumental en rama commit07909e638e0c9ca2a56f011145115df17fe42d9b, log guardado; no repetir cribado. C libre.

- 2026-12-04 — B archive recovery47327471500 SUCCESS, commit4286ea14a2f66aad785bb9c031d7168e711c7ce4, 9 miembros, auditoría escalar positiva; E7S1 cierre retrospectivo limitado, no E7 confirmada. [E7S2A diseño](research/E7/E7S2A_DISENO_CONTRASTE_CAUSAL.md): contraste espacial material con inventarios iguales, preparación pendiente de protocolo, no ejecutar si depende A. A E81RB activada en rama research/e81ra-recovery commit74764e4c51ef355ab4338d4e60b61b8f4089186e run47327984330 in_progress; primer create_tree rechazado 422, HEAD intacto, recuperación vía contents API verificada. No merge.

- 2026-12-04 — A E81RB run47327984330 SUCCESS, 7/7 productor, 16 intentos +3 consumidor, control121 exacto, fallo235 reproducido/corregido, 236..240 sin corrección, restart exacto y 3 corrupciones rechazadas. Archivo pendiente rama commitb98b4d45cf8d4721739664948badd9ef7c10503a. [E7S2A prerregistro de instrumento](research/E7/E7S2A_PROTOCOLO_CONTROL_CONSERVATIVO.md): 16 controles retrospectivos, permutación restringida y offset ponderado, cero dinámica, independiente de A. No horizonte ni confirmación hasta archivo/protocolo.

- 2026-12-04 — A E81RB archive47388949421 SUCCESS, commit e09fb45aff526e017c8f2c1a8974178727b8e777, 60 miembros, auditoría arrays/owners/sufijo exacta. Cierre limitado. [E81RC prerregistro](research/E8/E8.1R_C_PROTOCOLO_HORIZONTE.md): 2025 core desde240 hasta480 sin lluvia/SW, restart360, 361 intentos, mismo operador y gates. B E7S2A control conservativo activado commit1cb621c1fb9ff1c0c2adb22ae23192a880048243 run47389283219 in_progress. Sin merge ni nuevo motor.

- 2026-12-04 — A E81RC activado commit414e4d87ccdd1a87a7dc713bcfbf5c24b2e35b41 run47389667130 in_progress; 2025 core, 241..480 secos, restart360, 361 intentos, operador G corregido intacto. B E7S2A run47389283219 SUCCESS job145237968428, 6/6 gates y 16/16 controles, cero dinámica, I control -.086899..+.059589 vs .323.. .400, varianza conservada, V local máx1.11023e-16m3 y clase6.39489e-14m3; archivo/auditoría run47389814975 queued, commitda8002de5ff9f9fe2f412d74d818b26d0a1a338b. No función ni confirmación E7; C libre.

- 2026-12-04 — A E81RC run47389667130 SUCCESS, 240+1+120 avances, restart exacto, 4 correcciones, dz adicional .07753m y fine .15110, wall35.56s, 2025 core; archivo activado commit e17007e74103cfeb6d6a21833f3aeb59090c952b. B E7S2A archivo47389814975 SUCCESS commit366e939b4c144ef6f01e224191edac4d44351520, 9 miembros auditoría16/16; cierre limitado. [E7S2B prerregistro](research/E7/E7S2B_PROTOCOLO_FUNCION_COMPOSICIONAL.md), dos semillas nuevas, G corregido fijado E81RB, controles de arreglo conservativo y función de transporte/relieve; no depende E81RC. No merge, C libre.

- 2026-12-04 — A E81RC archivo47390830762 SUCCESS, commit925ab40a433a80acc1bd78325494f31031848f67,36 miembros, correcciones345/354/362/366 y restart exacto. [Auditoría de prioridad](research/E8/E81R_AUDITORIA_PRIORIDAD.md): pausa A, no repetir horizonte, P4R-A capacidad de retorno vapor prevista P4. B E7S2B run47391383974 FAILURE antes de física por seed int64 en NetCDF3; archivo+retry único commitadeb3ba04105f1368cf65f954499bdd6a290ecf7, mismo seed como cadena metadata. [P4R-A prerregistro](research/P4/P4R_A_PROTOCOLO_AIRE_FINITO.md), dos superficies con aire finito compartido, masa/entalpía isobárica, controles, independiente B. Sin clima ni merge.

- 2026-12-04 — B E7S2B recuperación47391934587 SUCCESS (archivo primero 14 miembros, cero pasos; retry1230 pasos), ambas semillas negative_under_metric, 7/8 controles estructuralmente válidos y 0/7 efectos, TVmáx .001512761<.01, dzmáx .000120084m, hidráulica primer paso comparable, sham/restart exactos. Archivo47392633601 SUCCESS commit46e3bda8248f36c6a31895ed3e2b9e677ba2638e, 144 miembros, auditoría TV/relieve/sufijo positiva. Cierre negativo limitado, pausa de búsqueda composicional hasta nueva capacidad o pregunta justificada; E7 abierta. C P4RA run47392419229 SUCCESS, 6/6 productor, 7/7 fixtures, 2700 pasos, retorno frío .0004520648kg desde aire inicialmente seco, evap cálida .01467703875kg, controles cero, restart300 físico exacto, 3 corrupciones. Archivo47392866541 in_progress commitc7470171992d4b88c8d601c4ce578461eb9718d7. A permanece pausada tras E81RC. Sin merge ni gasto pago.

- 2026-12-04 — P4RA archive47392866541 SUCCESS commit44eecc7931b2bad45cabcc6249865d39a818e68d,21 miembros, auditoría positiva. Cierre limitado. [P4RB contrato/prerregistro](research/P4/P4R_B_PROTOCOLO_INTERFAZ_TERRITORIAL.md): reemplazar en futuro sensible/evap legados, no sumar duplicados ni reinterpretar vapor exportado; interfaz N con G histórico en copia, 2 referencias/3 casos/controles, cero avances G. A/B pausadas, no merge ni clima.

- 2026-12-04 — P4RB activado en rama research/p4r-moisture commit9332485aacb78162f5a56ac5faf3ae7e1df37d16, run47432069791 queued. 2 referencias de P4RA, 3 casos sobre G archivado225 core, repetición/orden, presupuesto conjunto y rehash; cero avances del territorio. Sin merge. A/B pausadas, no unidades independientes adicionales justificadas.

- 2026-12-04 — P4RB run47432069791 SUCCESS, 9/9, referencias P4RA exactas salvo2.84217e-14kg conversión, dry evap .00614573kg, mixed evap4.5754e-8kg/cond2.04785e-7kg, orden/sham exactos, cero G avances. Archivo47433637716 activado commitc6d13fed4a256de18f6822194e00f0abd4c39f97, auditoría diferencias firmadas. [P4RC preparación](research/P4/P4R_C_DISENO_ACOPLE_REVERSIBLE.md) documental, no ejecutar dependiente antes del archivo; owner compuesto, ledgers legados congelados y baseline conjunto. No merge.

- 2026-12-04 — P4RB archive47433637716 SUCCESS, commit a3eefd26677aa203bdc5d9381d1f1825f31f681d,10 miembros y auditoría diferencias firmadas positiva (máx1.6563e-13kg/2.7008e-8J). Cierre limitado. [P4RC prerregistro](research/P4/P4R_C_PROTOCOLO_INTEGRACION.md): 225 core 241..260, sustitución sensible/evap, presupuesto compuesto, sham y restart250, 91 intentos, mismo G corregido fijado. No clima ni merge.

- 2026-12-04 — P4RC activado rama research/p4r-moisture commit9ad8a0ea4c9a58f837eae8de8ca5b29a0f4b68e5, run47434306874 queued. Operador G fijado y flujo E81RB, nuevo owner compuesto, intercambio P4RB sustituye sensible/evap, 91 intentos, 4 casos y restart250; no merge. A/B pausadas.

- 2026-12-04 — P4RC run47434306874 FAILURE job145395407487 antes de física: sparse-checkout omitió evidence/P3/RBD_SOURCE/, requerido por load_provider. Artefacto15894001182 2696 bytes, SHA256 ad02fbf3dc788951774152675180b87787b594a976ffa42b7cf5094f5dd92235. Incidencia/log/readback conservados rama commit6bc8748e3e831cb810e46b723b5dd1292faa64db; recuperación47451380303 in_progress, archivo original antes del retry único, sólo ruta y preflight de dependencia; código físico blob7cd460f249fab696be55336b851634514b367f4c y protocolo blob37618dc846081f032110f2c6fd21e8364fb1b31c verificados sin cambio. No dictamen físico ni merge.

- 2026-12-05 — P4RC retry47451380303 SUCCESS, original instrumental archivado commit e672251604429cf903eb00777af7ff86fac62586 (5 miembros, cero física), 7/7 gates, 91 avances, restart exacto y4 corrupciones rechazadas. Dry evap .1201553183kg, mixed evap8.0528e-7kg/cond4.9901e-6kg, max agua global1.36424e-11kg y entalpía1.32248e-5J; 2s nominales por caso. Archivo47528953857 activado commit2af846f7ccc0a48296a8fd613ea14a86a9f55d02. [P4RD prerregistro](research/P4/P4R_D_PROTOCOLO_MEZCLA_ESPACIAL.md) independiente de C, sólo P4RA archivado: mezcla finita recíproca entre dos cajas, 2700 pasos de banco, no G ni clima. Segundo cupo por valor científico, A/B históricas pausadas. Sin merge.

- 2026-12-05 — P4RC archive47528953857 SUCCESS commit784b7f5ce99edde676cd985c821f558ddcf5fdeb,416 miembros, auditoría balances/sufijo positiva. Cierre limitado. P4RD activado rama research/p4r-air-transport commit6b952907facc76b6f77d82b45d8782d60ab1296b run47529253029 in_progress. [P4RE prerregistro](research/P4/P4R_E_PROTOCOLO_RETROALIMENTACION.md): extensión 261..480, retroalimentación humedad medida frente a evaluación seca sobre mismos stocks, sin modificar aire ni modelo y sin depender D. 771 intentos máximo. No clima, merge ni gasto pago.

- 2026-12-05 — P4RD run47529253029 SUCCESS,6/6 gates y7/7 fixtures,2700 avances, mezcla finita alpha .01: condensación454 vs386 límite compartido, separado ninguna; frío .000205308kg, neto vapor hacia frío .006689532kg, max diferencia q .0021716684; reinicio exacto y3 corrupciones. Archive47529547129 SUCCESS commit825f4a786db55b5af46bd14ada2c6a0125519529,21 miembros ZIP810139 bytes SHA256 cc3d6b62e4b4b358ca554fda04144ed204b3117a1384dd944d7908022b29a93b, auditoría incidencia positiva. Cierre limitado dos cajas. P4RE activado rama research/p4r-moisture commitf6183f788f8ca0536aedf6997d22088b5067a41a run47529673486 in_progress: 771 intentos, sólo límite administrativo ampliado y diagnóstico seco no mutante. Sin merge ni pago.

- 2026-12-05 — P4RE run47529673486 SUCCESS job145703826285,5/5 gates,771 avances, dry 220 consecutivos supresión>=1%, de .04045156 a .38530712, vapor1.1563838556kg y cond0, restart exacto; archivo47536994712 activado commit66cf8b601167ecbb65c846c97533808af7da5922. [P4RF prerregistro](research/P4/P4R_F_PROTOCOLO_GRAFO_AIRE.md), independiente de E, sólo D archivado: grafo conservativo con capacidades distintas y presupuesto por donante, referencia SciPy, 600 evaluaciones retrospectivas y270 nuevos pasos. Sin G, clima, merge ni pago.

- 2026-12-05 — P4RE archive47536994712 SUCCESS commit899130b7db09a068046465dd9d274609bf868344,131 miembros ZIP1922895 bytes SHA256 042782f9c309adcbfb5b97956f4a68e9357ad601dd63740eefe23fe3ab4f2b8e, auditoría todas filas/trazas muestreadas y sufijo positiva. Cierre limitado: acople 24s nominales, supresión dry38.53%, sin condensación seca; no afirmar ciclo hídrico, ni efecto geomorfológico relevante. Pausa reversible del aire homogéneo: no extender horizonte por inercia. P4RF activado rama research/p4r-air-transport commit1b6444c05630d3b1a7a98e194a92629e93499647 run47537266417 in_progress, 600 evaluaciones retrospectivas +270 nuevos pasos, grafo de225 reservas, sin G. Sin merge ni gasto pago.

- 2026-12-05 — P4RF run47537266417 SUCCESS,6/6 gates y8/8 fixtures,225 nodos/420 aristas, derecha3.06158e-6kg conectado vs0 cortado, restart exacto; archive47537451499 SUCCESS commitd3a43be000865289066d344865608218b45ab8d9,22 miembros, auditoría incidencia positiva. Cierre limitado. [P4RG prerregistro](research/P4/P4R_G_PROTOCOLO_INTERFAZ_LOCAL.md): interfaz celda-aire local y mezcla conservativa, dos evaluaciones de frontera sin avanzar G, reducción a B y contraste de mezcla/no mezcla. No merge, clima ni gasto pago.

- 2026-12-05 — P4RG activado rama research/p4r-air-transport commit5e02e74510bcbf5c655bfd5170d390a64c4bfa3e run47537768960 queued. B y F fuentes fijadas, B evidencia por checkout adicional exacto, 225 core y420 aristas, 4x2 evaluaciones de frontera/reverso, 0 avances G. Sin merge ni gasto pago.

- 2026-12-05 — P4RG run47537768960 SUCCESS job145728935897, 7/7 gates, cero avances G; primera superficie equivale B, máximo feedback5.706175822e-10kg, balances firmados5.89345e-13kg/4.08218e-8J, orden exacto. Archivo47558799188 activado commit963128f873a46dc151abeadfade8b2d572aaf675. [Preparación P4RH](research/P4/P4R_H_DISENO_ACOPLE_LOCAL.md): propietario compuesto y grafo, sustituir sólo intercambio P4RC, no ejecutar dependiente hasta archivo G verificado. No merge ni clima.

- 2026-12-05 — P4RG archive47558799188 SUCCESS commit9bc26544d12ef2ba18b23d9489f894e750239c9b,15 miembros y auditoría incidencia positiva. Cierre limitado. [P4RH prerregistro](research/P4/P4R_H_PROTOCOLO_INTEGRACION_LOCAL.md): 113 avances, 3 referencias C mismo host, 5 casos locales, restart dry250, rechazo grafo semántico, no G legado modificado. Sin merge ni clima.

- 2026-12-05 — P4RH activado rama research/p4r-air-transport commitb32d2c0c85f774b9aab5ff31ed765104552dc5a3 run47559235533 queued. C fuente literal y reemplazos versionados, G stage/mapping y proveedores fijados, 3 referencias homogéneas mismo host, 5 casos locales, restart dry250 y rechazo de grafo aun con hashes recalculados, 113 avances máximos. Sin merge, clima ni gasto pago.

- 2026-12-06 — P4RH run47559235533 SUCCESS job145796386549, 9/9 productor, restart exacto, cinco corrupciones rechazadas; 113 avances, 225 reservas/420 aristas, 20 pasos por caso. Archivo inicial47575751366 falló por protección de escapes gh CLI, log e incidencia retenidos; único retry47575817869 SUCCESS commit1ae2c1a4af7a9e8237e8fb0bf9940643e6bb5d61, 508 miembros, ZIP11986230 bytes SHA256 80852ea987d4fe91d6aef6dc01922ca5bc08f42673ededbec77bf57002c504c5. Auditoría suplementaria positiva 110 pasos. Cierre limitado P4RH: feedback local5.70617e-10kg, dry/no_mix evaporación acumulada0.1201416426/0.1201398510kg, condensación dry cero, mixed4.96424e-6kg. Relevancia geomorfológica no demostrada (max diferencia relieve dry/no_mix1.41465e-12m). [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/1ae2c1a4af7a9e8237e8fb0bf9940643e6bb5d61/evidence/P4/P4RH). Próxima unidad: diseño P4RI condicionado a valor causal de retorno o heterogeneidad, no extender horizonte por inercia; revisar P4RE y H, controles y costo antes de lanzar. Sin merge, clima ni gasto pago.

- 2026-12-06 — P4RI diseño/prerregistro [protocolo](research/P4/P4R_I_PROTOCOLO_HORIZONTE_LOCAL.md): 551 avances máximos, mismo horizonte E, dry/no_mix H260, hipótesis independientes efecto funcional>=1% y retorno dry>1e-8kg. No forzar condensación ni modificar física; sin lluvia/SW, guards H, restart y observación. Resultado negativo válido si horizonte completo. Sin merge/pago. Próximo implementar y lanzar en rama aislada.

- 2026-12-06 — P4RI activado en research/p4r-air-transport commitb808e9388daa6d6a5aa17bfa61c7aed594478cc8 run47637737381 queued. Fuente H fijada y copia con único cambio de horizonte, comparación dry/no_mix, diagnóstico seco local no mutante, 551 avances máximos, restart y cinco corrupciones. Prerregistro previo f85d251c7044842ec94c031a1e7bad937cb62d7f; sin merge ni gasto pago. Pendiente resultado, archivo y auditoría.

- 2026-12-06 — P4RI run47637737381 SUCCESS job146044722716, 3/3 producer gates, 551 avances incluyendo fork observado y restart; ambas hipótesis no respaldadas, cierre experimental válido limitado. Evap dry1.0348131712450384/no_mix1.0336014437880217kg, delta relativo.001172335298387226<.01; retorno0 ambos. Diagnóstico no mutante dry supresión .04070458855499115..38646934012247913 durante220 pasos, transporte bruto .0200471145570516kg. Efectos max H5.153766531679205e-5m3, E4038.171928226948J, relieve1.3162160054536187e-5m (diferencia nominal, no relevancia geomorfológica probada). Agua global<=2.09184e-11kg, entalpía<=.00015986J, sólido<=2.84218e-14m3; 5 corrupciones rechazadas, restart exacto. Productor28.35196s, consumidor6.80314s, pico242376KiB. Archive47641339777 SUCCESS job146056218564 commite2367557afafb567c5c69bc9caeab576c0159102, 102 miembros, ZIP5799256 bytes SHA256 7a70e054704d993fa0da2c895948e4a20b57e49bb1f7551ee7ce132031fa4867. Auditoría complementaria550 filas, hashes de arrays muestreados, bytes snapshots, fork y sufijo; no rerun físico ni arrays de todos los pasos. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/e2367557afafb567c5c69bc9caeab576c0159102/evidence/P4/P4RI). Autoverificación. Pausa reversible P4R horizonte seco; no prolongar ni cambiar umbrales. Revisar prioridad de capacidad física transversal (gradiente térmico superficial y representación vertical; o brecha alternativa justificada) antes de nueva ejecución. E7/E8 abiertas, sin merge, clima, arquitectura definitiva ni gasto pago.

- 2026-12-06 — P4R-J [prerregistro](research/P4/P4R_J_PROTOCOLO_CRIBADO_TERMICO.md): prioridad transversal tras I negativo, diagnóstico de capacidad térmica superficial vs bulk sobre muestras archivadas, 2250 evaluaciones celda-muestra, cero avances; sensibilidad nominal y margen de saturación, no afirmar perfil real ni causa de I. Revisión PALM/TERRA/ISBA/WHETGEO/ERF; no nuevo solver, sin merge ni pago. IDEA-WL-001 mecánica diferida.

- 2026-12-06 — P4RJ activado run47641885099 rama research/p4r-air-transport commit5d4c04ef97f85edcf0fdd129fec7deb1d97cef48 queued, protocolo previo4595e7a9df5363aa0d283e1c7039057a6ac55862. 0 avances, 2250 filas objetivo, rehash P4RI y pines de fuentes, contraste capacidad y margen saturación sin mutación ni nuevo estado. CSV/result/entorno/log retenidos por runner en rama; pendiente cotejo, archivo de log de job y dictamen. Sin merge ni pago.

- 2026-12-06 — P4RJ run47641885099 SUCCESS job146057893405, 5/5 gates, 2250 filas, 0 avances físicos. H1-J no respaldada: fracción wet ratio Cbulk/Cproxy>=2 con k4, por época261/315/370/425/480 en ambos casos .36323/.45045/.52036/.63514/.68468; criterio exige todas>=.5. L nominal1.682/4.758/6.729mm para k=.25/2/4, sin calibración ni perfil real; all-water proxy no prueba temperatura de piel. Cruce saturación dentro del dominio 0/225 celdas a261 y315; dry final225/225, mínimo15.016K mediana15.017K bajo T superficial, no flujo ni tiempo de enfriamiento. Temperatura bulk dry299.98743..299.99812K al480. Error T reconstruido5.68434e-14K, propuesta1.08420e-19kg; productor .36065s RSS119348KiB. Evidencia commit5bbd0f367717e145e00e6de0bcfda8020f61499c; auditoría coordinador all-row positiva y log job completo en 95ca89b9396ba00dd0441f480f587c55ab9a72a9, CSV blob4acb31f911f039f751d9dbed763b2505e0ec7660 SHA25671cde66dceb4942a166ffde3ade1872240a992eb3680ebc8c1a2b01b2edea96e. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/95ca89b9396ba00dd0441f480f587c55ab9a72a9/evidence/P4/P4RJ). Autoverificación, no cambio de gates. No abrir banco térmico como consecuencia de H1-J negativa; revisar siguiente capacidad sobre estado global de investigación y evitar pruebas de horizonte/repetición por inercia. E7/E8 abiertas, sin merge ni pago.

- 2026-12-06 — [Auditoría global post P4RJ](research/P2/AUDITORIA_GLOBAL_POST_P4RJ.md) y [P5RA prerregistro](research/P5/P5R_A_PROTOCOLO_ROCA_FINITA.md): roca finita→rególito por cubierta, proveedor Landlab integrado vs oráculo, conservación y fork de remoción prescrita, banco seco nominal independiente de G, 72 avances máximos. No repetir horizonte seco, no implementar IDEA-WL-001, no merge/licencia/pago. E7/E8 abiertas.

- 2026-12-06 — P5RA activado run47653219911 rama research/p5r-finite-rock commit9251c56abaf81fbd4c3c284cc31ae4a39ec72cd8 in_progress; prerregistro previo2512e35d2f95bba446e99e9c8d7b79f78b1d2d53. Landlab2.11, 72 avances máximo en banco seco nominal 9 core, 100 años de reloj independiente, inventario B/S finito, controles cubierta/agotamiento/sham/restart. Worker conserva filas, checkpoint, comparación, entorno y logs en rama; pendiente verificar y archivar job. Sin acople G/merge/pago.

- 2026-12-06 — P5RA run47653219911 SUCCESS job146093714491, 7/7 gates productor, 72 avances, restart exacto y4 corrupciones rechazadas. Conversión 0.10410938368650013m3=275.88986676922536kg, reserva11 agotada y12 sin producción, ratio cubierta/bare .13582182517248836, fork remoción .5S donor7 ratio2.7309306031620193 vs sham, receptor disminuye. Error horizonte2.22045e-16m3, residuales local5.55112e-17/global1.77636e-15m3, error oráculo6.66784e-18m. Productor .52304s RSS205508KiB. Evidence commitb06813d29e66c6ddff96c23b5d30e9d8f4c63f8c; [archivo durable y auditoría](https://github.com/mxlzz/nilo-worldlab/tree/d2c88894d4a9c97762ec3b27deba3b60d16d7036/evidence/P5/P5RA) all-row72 positiva y log completo en d2c88894d4a9c97762ec3b27deba3b60d16d7036; JS recalculó propuestas/aceptación/geometría y comparó sufijos, no rehash independiente de SHA256; autoverificación. Cierre limitado banco seco, tasa y parámetros nominales,100 años reloj propio; no transporte autónomo ni integración G, energía/momento no representados. Próximo evaluar compatibilidad de inventario, energía y escala temporal con G antes de diseñar cualquier acople. Sin merge ni gasto pago.

- 2026-12-06 — P5RB [protocolo](research/P5/P5R_B_PROTOCOLO_COMPATIBILIDAD.md) prerregistro409a00493adb8807d6d4e989d797cf3581f5cf07, 6750 evaluaciones dimensionales, 0 avances físicos, 6/6 controles. H1-B no respaldada: max relief 2.722027405996403e-11m a48s hipotéticos, ratio2.722e-7 vs referencia 1e-4m; bare upper1.0140188087636338e-10m; muestra225 core demanda máxima4.93830724148e-5kg a48s, no stock aceptado. Año juliano sólo conversión condicional, no calibración/reloj histórico. Reserva y energía de roca no identificables de G (contraejemplo bases/temperaturas), sin conversión retrospectiva. Resultado7d23d11d26d7f9e9d792ef7edf019d5b3d65491b, auditoría numérica separada passed, sin job ni pago. [Dictamen](research/P5/P5R_B_DICTAMEN.md). Pausa reversible meteorización integrada, no acelerar ni repetir. Prioridad a brecha P3 flujo lateral de agua porosa/retorno superficial, evaluar proveedor existente antes de implementar; sin merge, arquitectura ni licencia.

- 2026-12-06 — [P3RA prerregistro](research/P3/P3R_A_PROTOCOLO_ACUIFERO.md): capacidad lateral/retorno de W en banco nuevo con GDP Landlab2.11; oráculo de flujo e integral temporal de seepage, no usar endpoint*dt ni residual, sin lluvia, 90 avances max, controles/restart. Revisión fuente y alternativas Richards/MODFLOW. No transformar W histórico, no G ni GA, sin merge/pago.

- 2026-12-06 — P3RA activado run47658362929 rama research/p3r-groundwater commit0fc6b9bd37b3caa3d4357ea0d1e730907dabba0b in_progress; protocolo previo88a1810060eccf91832a12a5f0772583ea8e92a4. 90 avances máximo, GDP2.11, banco acuífero cerrado sin lluvia, integral analítica seepage, controles y restart, evidencia durable en rama. No G ni GA, sin merge/pago.

- 2026-12-06 — P3RA run47658362929 SUCCESS job146109956914, 6/6 gates productor,90 avances, restart exacto y4 corrupciones rechazadas. Retorno .01750262698165114m3 desde W inicial sin lluvia, W disminuye .01750262698165095m3; primer flujo bruto .0009624m3, retorno centro .0006174194748743195m3 vs endpoint*dt .0006501717630074212m3 (diferencia3.275228813310173e-5m3). Balances productor local1.24195e-16/global8.88178e-16m3, máximo error h2.77556e-17m, q2.71051e-20m2/s, endpoint5.23128e-18m/s; productor1.60026s RSS207856KiB. Evidencia e8fa5b58579842eb16635e6534d88763695ace3d, archivo log y auditoría all-row90 positiva en b362f48471a78766e63cf998ec6be58da852882d. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/b362f48471a78766e63cf998ec6be58da852882d/evidence/P3/P3RA). Autoverificación, JS recálculo separado, no rehash SHA256 independiente. Cierre limitado acuífero libre somero nominal, sin energía/momento ni reinfiltración, no G. Próximo evaluar contrato explícito de stock saturado y no saturado con GA sin duplicación y transporte de entalpía; no inferir W histórico ni añadir nuevo perfil retrospectivo. Sin merge ni gasto pago.

- 2026-12-06 — P3RB [protocolo](research/P3/P3R_B_PROTOCOLO_INVENTARIO_ENTALPIA.md) b6758330c586b181c7060296e5860116f52e005e, 10/10 criterios,40 replay energía y20 control diagnóstico,0 avances hidráulicos. W=.6m3 idéntico con U/S distintos da q±1.953125e-5m2/s; F histórica no identificable de stock, tasas ejemplo1.4e-6/1.13333e-6m/s. Centro290→290.32873003275853K, iso300 exacto, frozen E289.44608989480184K (control no físico), balance E4.76837e-7J, volumen1.24168e-16m3. Resultado ac1b99867bffff4aad46b090df6568a9dc8ed089, auditoría60 filas passed, autoverificación. Contrato prospectivo de estratos fijos disjuntos U/S/H, GDP retorno a interfaz y rebalse, no GA, W sólo vista. GO banco de acople mínimo, no G histórico, no arquitectura/merge/pago.

- 2026-12-06 — [P3RC prerregistro](research/P3/P3R_C_PROTOCOLO_TRES_RESERVAS.md): U/S/H fijos disjuntos, cierre conductividad/recarga nominal no GA, GDP y retorno primero a U, rebalse H, entalpía bulk, 110 avances máximo con 4 controles y restart. No G ni perfil reconstruido. Sin merge/pago.

- 2026-12-06 — P3RC activado run47662905272 rama research/p3r-three-stocks commit e9da0ef16c75491150b1433705eded70b676b2f5, prerregistro ed49bf0e06147146c0b67dc57514438e554a0e1f. 110 avances max, depósitos disjuntos U/S/H, GDP, energía sensible y controles; evidencia durable en rama. Sin merge/pago.

- 2026-12-06 — P3RC run47662905272 SUCCESS job146124258818, 6/6 gates productor,110 avances, restart exacto y5 corrupciones rechazadas. Activo I=.00800000000000023m3, D=.016880193726181714m3, lateral bruto=.019278965216692125m3, R interfaz=.018466227818868523m3 y rebalse H=.01754368216902058m3. D7 activo vs no_infil .002040462183932834/.001988169413200125m3, S7 final .9572879693638973/.9572362003508981m3. Diferencia de rebalse sólo2.3780078684e-7m3 (descriptiva, no gate causal de retorno). Centro T290→290.1672764727887K; K0 sin lateral/R/O, no_infil I cero, no_recharge D cero. Residual global agua1.77636e-15m3, E4.76837e-7J; productor1.183079s RSS209536KiB. Evidencia27ba1460636488de616323076af2ff9df353443a, log y auditoría110 filas positiva en 09bfed6288f61a3b75555d64e8f9e38990a96360. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/09bfed6288f61a3b75555d64e8f9e38990a96360/evidence/P3/P3RC). Cierre limitado de banco nuevo; no GA, perfil físico, remapeo, superficie lateral, acople bidireccional térmico ni trazador. Autoverificación JS, no rehash SHA256 independiente. Próxima unidad evaluar contrato prospectivo con territorio G, remapeo de capacidad U/S por cambios de relieve y energía, comparar alternativas y no inventar estado histórico. Sin merge/pago.

- 2026-12-06 — P3RD [protocolo](research/P3/P3R_D_PROTOCOLO_REMAPEO.md) 71ccdc70a6833db2783d63f55ba06cae98980533, 11/11 gates, 15 aceptados/6 rechazos,0 avances físicos. Estado20: upper extrae .12m3 sólido, baja z .05m, libera .08000000000000002m3 U y cero S; remapeo agregado proporcional habría liberado .04000000000000001m3 S. Cross extrae .60m3, libera .32 U y .08 S, dz-.25m. Through .12m3 entra/sale, dz0 pero U libera .08m3. Deposición seca sin agua creada; agotamiento inferior rechazado. Global residual sólido0, agua4.61436e-16m3, E4.76837e-7J; local1.11022e-16m3 y2.60770e-8J. Resultado db71fb2b96d4386d5c34d3a29a2e426fd0dfdf19, auditoría separada passed. [Dictamen](research/P3/P3R_D_DICTAMEN.md). No erosión viva, no clases ni GDP sobre nueva geometría; no inferir estratos G. Landlab MaterialLayers/EventLayers revisados, no adopción. Próximo evaluar contrato prospectivo de acople con flujos brutos RBD, geometría y composición por estrato; no integrar por inercia. Sin merge/pago.

- 2026-12-06 — P3RE [prerregistro](research/P3/P3R_E_PROTOCOLO_CLASES_SUPERFICIALES.md) 71e33e76acf7a526fae5091464bb90af65ef9d82. Revisión código RBD/G, selección reversible de propuesta nativa y propietario por capa/clase; 13/13 checks, 5 aceptados/3 rechazados,0 avances físicos. Factor donante .4 en constrained, clase ausente factor0; through .5 sin usar llegada, agotamiento superior rechazado. Diferencia máxima relieve raw vs aceptado .025m, residuos clase5.55112e-17m3, agua2.77556e-17m3, E1.49012e-8J. Evidencia25b8a424a877ae6bd603cf77097c256af890456a, auditoría separada passed. [Dictamen](research/P3/P3R_E_DICTAMEN.md). No probar optimalidad, proveedor nativo ni transición profunda; factor común puede inmovilizar por clase ausente. Siguiente unidad: banco vivo prospectivo mínimo con RBD/OverlandFlow existentes, U/S/H y E, capas/clases, GDP sólo dentro de geometría representable, contrastar ablations/fork/restart. No G histórico, no merge/pago.

- 2026-12-06 — [P3RF prerregistro](research/P3/P3R_F_PROTOCOLO_BANCO_VIVO.md) 22a7bc4a3466af6f3a0e02894ce1ef959c7ad402, run47667707383 rama research/p3r-live-stratified commit8816058681dbe5feb46a1256cf7a0065a0cd18b5. Banco prospectivo 25 core, DT.1s, OverlandFlow/RBD pin/GDP, clases por capa y U/S/H, E sensible y ledger, 274 avances max, ablations/fork/restart. No G histórico, sin merge/pago. Ajuste representabilidad capacidad documentado antes de lanzamiento en rama, gates intactos.

- 2026-12-06 — P3RF run47667707383 SUCCESS job146139386429, 5/5 gates, 274 avances (244 productor+30 consumidor), 60 pasos activos .1s=6s nominales, restart exacto,5 corrupciones rechazadas. Activo bruto sólido .022418695321873256m3 (~59.4095kg a2650), max dz .001825566765535358m, release U .00799842972327161m3, I .05779966080161103m3,D .015374105803955762m3,lateral .005777404673572024m3,R .00502562638015545m3,overflow H .004158284918041932m3; lluvia .012m3/export .24684009471201962m3. Fork mismo estado30, K0 sólo, H31 diff6.741649311603481e-5m3, q32 diff2.1526190616440177e-6m2/s, rama activa exacta. No_gw R/O/flujo0, no_sediment M_u exacto/release0. Residuales productor máximos casos clase2.13163e-14m3, agua2.13163e-14m3, E3.24249e-5J. Productor7.98897s RSS231980KiB. Limitador clase 0 nodos activados, inferior inalterado, no validar agotamiento/transición. Evidencia ff05558d562e293257b444da3daeba42a9bc1bce, logs y auditoría en 118d15669bc16f66bb3d22ea582103843c5a6b5e; 182 filas distintas recalculadas+92 exactas (blobs/restart/fork). Lectura global excedió máximo de llamadas, recuperada en lotes, sin rerun físico. Autoverificación no rehash SHA256 independiente ni auditor externo. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/118d15669bc16f66bb3d22ea582103843c5a6b5e/evidence/P3/P3RF). Cierre limitado banco prospectivo, no G histórico, energía sensible no mecánica, sin GA/atmósfera, no trazador ni emergencia. Próxima P3RG revisión de capacidad y ruta de candidato territorial: confrontar P3RF con G/E7/E8, valor marginal de resolver transición estratificada y escalas/forzamiento vs ensayo prospectivo más amplio; no adoptar arquitectura, ni repetir horizonte por inercia. Sin merge/pago.

- 2026-12-06 — P3RG [protocolo](research/P3/P3R_G_PROTOCOLO_PRIORIDAD_Y_PROCEDENCIA.md) 3a93a1b7cb59357d54109ce91b34b23ec4c1ff43, diagnóstico 180 filas/0 avances, gates6/6, H1-G respaldada bajo ambas mezclas: fracción lluvia en O1.0019982356304054e-7 /1.0020575803170557e-7 (O lluvia~4.1666e-10m3=.4167µL, no trayectoria real), O inicial U .0041510446413224366m3, S inicial .000007075369979634836m3, H inicial1.6449e-7m3. R lluvia1.1459e-13m3; gran diferencia entre R y O por desplazamiento de U, no afirmar que toda etiqueta lluvia O pasó por S. Inicial H4,U4.906923740150128,S23.3584m3, lluvia .012m3, export .2468400947m3. Mínimo volumen superior .994763 de inicial, clase .982631, factor1; no transición cercana en banco. Max residual stock1.9984e-15m3, global2.50416e-14m3. Evidencia e6193985f7c07026deb18bb5c8e52f75b29392f2, auditoría passed (120 filas recalculadas +60 control), misma persona; límite de llamadas durante persistencia recuperado. Pausa transición profunda por valor marginal, mantener P4R/P5R/E8 pausas y G intacto. Prioridad siguiente P3RH banco prospectivo de memoria hidrológica lluvia→recarga→retorno posterior, control no lluvia/K0, origen sólo diagnóstico y distinción de desplazamiento, no clima ni repetir F. Sin pago/merge.

- 2026-12-06 — [P3RH prerregistro](research/P3/P3R_H_PROTOCOLO_MEMORIA_HIDROLOGICA.md) c5c3470cd89de96f9b63636accab00d080f0a110, run47671833689 rama research/p3r-hydrological-memory commit3673a0fee9fe6e0b4f0783e6c17750186e95b011. Banco prospectivo equilibrio, 120s lluvia localizada+480s reposo nominal, GDP, dos reservas y etiqueta lluvia conservativa, H1-M causal y H1-P procedencia separadas, controles/fork/restart. 2500 avances max, un runner público5min, sin pago/merge. Auditoría JS de todas las filas distintas en mismo job y persistencia en rama.

- 2026-12-06 — P3RH primer run47671833689 job146152508795 FAILURE, 2 avances aceptados, step3 guard vertical: I=(Ui-U)=.00008000000000000002 vs H0=.00008, Hi y label Hi=-1.3552527156068805e-20m3, reconstrucción desde prefijo f19acd6f5e448420b07b3b7123dff6240e30b3fd. Instrumental, no resultado H1. Log completo retenido y corrección preretry 731f18d89e5c6f47f7306d98d61f8ef9aa297890, I,D directos por min preregistrado, label multiplicado por fracción de volumen, sin relajar gates ni parámetros. Único retry run47672053122, misma rama, ruta evidence/P3/P3RH_retry, 2500 avances máximo (+2 prefijo fallido), sin pago/merge.

- 2026-12-06 — P3RH retry47672053122 completó 2500 avances y restart exacto, H1M positiva/H1P negativa en productor, CI FAILURE por ReferenceError variable v sombreada en auditoría JS. Datos retenidos235e98a19b9c1676672579ea53ed25151fcdcac3; log completo y corrección nominal variable expected en 63eeda4f30995e17bdddb4bb3bd61c818b525d51. Run47672272330 sólo auditoría de archivos (0 avances), no tercer retry físico, sin cambio gates ni pago. Cierre pendiente lectura auditoría.

- 2026-12-06 — P3RH cierre limitado: retry47672053122 completó2500 avances (2440 productor+60 consumidor), restart exacto,4 corrupciones rechazadas; más2 avances de prefijo instrumental fallido original. H1-M respaldada, H1-P NO respaldada bajo gates originales; activo lluvia .00960000000000002m3, recarga D7 .002751158716009081m3, O12 total .000114001174005951m3, O12 postpulso .000111766902976429m3 (~98.04%), R12 post .00011176690297616238m3. Sin lluvia equilibrio exacto y D/q/R/O0; K0 q/R/O0; fork desde120 activo O post20 .000001270766744609908m3 vs K0 0, rama exacta. Etiqueta lluvia O12 post6.2195576484717114e-15m3 y H12 final6.219562725944492e-15m3 <1e-12 preregistrado; no afirmar retorno material demostrado, sólo descarga desplazada causal. Residuales productor máximos agua2.994306191883567e-14m3, etiqueta2.2551405187698492e-17m3; 19.90104s productor RSS260588KiB. Datos235e98a19b9c1676672579ea53ed25151fcdcac3, auditoría archive-only47672272330 job146153910732 SUCCESS, 1820 filas recalculadas+680 exactas, 8/8 auditor checks, 64 chunks y6/6 readback, logs y manifiesto e22770e9644376f4a09ba59a076aca30be2a77f9. [Evidencia](https://github.com/mxlzz/nilo-worldlab/tree/e22770e9644376f4a09ba59a076aca30be2a77f9/evidence/P3/P3RH_retry). Autoverificación, sin rehash SHA256 independiente. Fallo inicial numérico y error de auditoría JS preservados, sin tercer retry físico ni gates movidos. Próximo P3RI: evaluar transferencia prospectiva de memoria de pulso a drenaje superficial con salida y geometría territorial, distinguir descarga de acumulación cerrada y retorno material no confirmado, no prolongar H para buscar positivo ni integrar G por inercia. Sin merge/pago.

- 2026-12-06 — P3RI [protocolo](research/P3/P3R_I_PROTOCOLO_COMPATIBILIDAD_DRENAJE.md) 244e8100f7b95965668df611ff61a02a379f032c; [resultado](evidence/P3/P3RI/result.json) 0bf47da2f0962865939658141b1084cf996f6a54; [auditoría](evidence/P3/P3RI/coordinator_audit.json) a45fe8539a0ec3f25993cdd22feaeb008cad47ed, 8/8 checks, 0 avances/0 jobs. H12 final .000114001174005951m3/4m2=28.5003µm, 2850xFILM; O12 post equivale27.9417µm y caudal medio2.32848e-7m3/s; etiqueta fracción5.56476e-11; controles H/O cero. Manning ilustrativo n.03, 1%/10%: 2m 643/203s, 4m1286/407s; no tiempos predichos/cotas, no exportación demostrada. [Dictamen](research/P3/P3R_I_DICTAMEN.md) GO P3RJ preflight dry/wet, frontera, CFL, película no material, cache, conservación, limitador representable y restart con Landlab2.11 antes de acople GDP; sin RBD/E dinámica, sin integrar G ni forzar H positivo. Autoverificación, no rehash independiente, sin merge/pago.

- 2026-12-06 — P3RJ [prerregistro](research/P3/P3R_J_PROTOCOLO_DRENAJE_SECO.md) 4de273896a9df2f608a8a6f0ca3d63a56228772d, rama research/p3r-dry-drainage, código/auditoría 1402d3708fff270c07e807853bf1646eac402a72. Preparado preflight aislado 1860 avances owner máximo, 120s nominales, .1/1s, fuente puntual .000114m3, seco/cerrado/húmedo, película no material, CFL, frontera exportadora, corrección representable y restart. Un runner público5min, sin pago/merge. Pendiente lanzamiento y auditoría; no acoplar GDP.

- 2026-12-06 — P3RJ workflow lanzado run47687269949 commit6ce4c7b3aea22686a68d8f2dfd010c72246ca305, rama research/p3r-dry-drainage. Estado in_progress confirmado; no repetir. Evidencia y auditoría en rama; límite 1860 avances owner y5min, sin pago/merge.

- 2026-12-06 — P3RJ run47687269949/job146201519715 SUCCESS, [dictamen](research/P3/P3R_J_DICTAMEN.md), [readback](evidence/P3/P3RJ_coordinator_readback.json) 75ff7c3cb3beff9904964a681c53060835e91698, [archivo](https://github.com/mxlzz/nilo-worldlab/tree/d7ddee8b78421fa78893a029f0688ebb697d61f3/evidence/P3/P3RJ). 1860 avances owner (120 secos sin dinámica), 5/5 productor,6/6 auditor,11/11 readback; seco H/out0, cerrado conserva .000114m3, restart exacto y 4 corrupciones rechazadas. Residual local max6.5052e-19m3, 2.12994s/RSS205348KiB productor. Pulso export DT.1 4.46456e-5m3 (39.16%), DT1 1.01095e-4m3 (88.68%), razón2.26438; a t=1s razón46.66, primer paso razón100 coherente con q inicial proporcional a dt y flujo volumétrico a dt² (fuente _calc.pyx tag v2.11.0). No convergencia exigida en J, no ajustar gates. Cierre limitado; CFL no garantiza precisión. GO P3RK diagnóstico/refinamiento temporal prospectivo con criterios nuevos fijados antes de cálculo, sin acoplar GDP hasta decidir reloj, no G/merge/pago. Auditoría aritmética separada y autoverificación, no rehash SHA256 independiente.

- 2026-12-06 — P3RK [prerregistro](research/P3/P3R_K_PROTOCOLO_RESOLUCION_TEMPORAL.md) 8f571f344037f4560d2b1aea1952c57ed26af3c0, rama research/p3r-temporal-resolution, operador P3RJ exacto (blob303f62efd07f441f0c62b7090acf6e4a28840852), arnés/auditoría c3b23accaf574fad7b4e12dfa031334a754b5b68. Refinamiento .1/.05/.025s, G-I integridad, G-C diferencias normalizadas dO,dF<=.02 y dH<=.04 más no aumento entre niveles, comparaciones 120 tiempos comunes. 15760 avances owner máximo, 1 runner público5min, cero pago, no GDP/G/merge. Candidato .025s sólo si ambos gates pasan; si no, diagnóstico sin mover gate. Preparado pendiente lanzamiento.

- 2026-12-06 — P3RK workflow lanzado run47687987980 commit2480a9518dc5a42893070866d7f591909250eece, rama research/p3r-temporal-resolution. Estado in_progress confirmado; no repetir. Evidencia y auditoría en rama; límite15760 avances owner y5min, sin pago/merge.

- 2026-12-06 — P3RK run47687987980 SUCCESS, [dictamen](research/P3/P3R_K_DICTAMEN.md), [readback](evidence/P3/P3RK_coordinator_readback.json) 372fecdb713e822decb6c23db30b30e006fb44be, [archivo](https://github.com/mxlzz/nilo-worldlab/tree/d5e9c53ababa6554936f434f35c427d89b081271/evidence/P3/P3RK). 15760 avances, G-I9/9, G-C3/4, readback12/12; restart exacto/4 corrupciones rechazadas; residual global max4.74338e-19m3, local6.77544e-21m3, productor15.5083s/RSS204488KiB. Export .1/.05/.025s 39.1628/38.7719/38.3194%; dO/dH/dF fino .00452435/.00575736/.00452435, tres umbrales prácticos pasan pero dF sube de .00390958 a .00452435, incumple monotonía. Negativo de convergencia original, no candidato aceptado, no invalida P3RJ. P3RL revisión causal/documental acotada de series y escalas, alternativa cinemática, valor marginal de banco independiente o pausa; no repetir K ni acoplar GDP antes de decidir reloj. Autoverificación, no rehash independiente; sin pago/merge.

- 2026-12-06 — P3RL [protocolo](research/P3/P3R_L_PROTOCOLO_DIAGNOSTICO.md) 729854689e4590aca779c2ccbae840dac87f62f5, [resultado](evidence/P3/P3RL/result.json) 72fde2a33a9bf0d5d2e28b72840e4558dff239e9, [auditoría](evidence/P3/P3RL/coordinator_audit.json) 6f8706663ab822d5f91d9f9c57a5f391247964eb 8/8, [dictamen](research/P3/P3R_L_DICTAMEN.md). 0 avances/0 jobs; K negativo intacto. Diferencia fina acumula62.88% después10s, gruesa cancela24.57% tras10s; cutoff interno Landlab1µm=100xFILM, t_f .0100/.00726s inicial/final fino, Re nominal .280/.125; Manning vs laminar ideal q37.03/70.62x, no calibración ni causalidad exclusiva. GO P3RM banco prospectivo independiente de drenaje ideal con referencia analítica y alternativa cinemática nativa, evaluar leyes por separado y contrato material, no repetir K ni acoplar GDP hasta decidir reloj/régimen. No merge/pago, autoverificación sin rehash independiente.

- 2026-12-06 — P3RM [prerregistro](research/P3/P3R_M_PROTOCOLO_REFERENCIA_CONSTITUTIVA.md) 421e7bed2bb5db9bf65d09f46ffda2d75973f7b7, rama research/p3r-constitutive-reference, arnés/auditoría 0dee7096f780ccc618bca7a2146d2989ef0b13a6. KinwaveImplicit nativo weight1, banco una celda, Manning p5/3 y laminar ideal p3, h0 .5/28.5/100µm, dt1/.1, referencia analítica propia, flujo outlet medido, ledger, controles/restart. G-I/G-A/discriminación registrados antes de cálculo; 8770 avances máximo, 1 runner público5min, cero pago, sin GDP/G/merge. Preparado pendiente lanzamiento.

- 2026-12-06 — P3RM workflow lanzado run47689007462 commit6a68e3aaa9e9b96b02d7d130b8aa8de9e9a77407, rama research/p3r-constitutive-reference. Estado in_progress confirmado; no repetir. Evidencia y auditoría en rama; límite8770 avances owner y5min, sin pago/merge.

- 2026-12-06 — P3RM run47689007462/job146206957401 FAILURE, [archivo](https://github.com/mxlzz/nilo-worldlab/tree/6ad6397186b42eeb2c056e0621a99136f4e1c467/evidence/P3/P3RM), [dictamen](research/P3/P3R_M_DICTAMEN_FALLO.md) e5ee729ed41702cb09e42cebd6cd403e1306d91c, [readback](evidence/P3/P3RM_failure_readback.json) 941fcdcc35b1cb4290d80ac43d9765a1382f1bb6 7/7. 1320 avances aceptados sub .5µm ambos dt Manning, falla primer micro dt1 guard continuidad/constitución, fila rechazada no retenida (defecto instrumental). Secante SciPy default tol1.48e-8m, reconstrucción sub coincide profundidad/caudal/residual, micro predice residual3.1904e-11m3 vs gate1e-12; tol ilustrativa1e-14 predice5.717e-21m3. Hipótesis causal no confirmada para paso rechazado. Manifiesto19/20 archivos, no rehash independiente; productor1.012s RSS207576KiB; sin laminar, restart ni G-A completos. M fallo instrumental preservado; P3RN diagnóstico prospectivo de un paso con registro previo a guard y referencia acotada SciPy, sin repetir M, no relajar gates, no GDP/merge/pago. Autoverificación.

- 2026-12-06 — P3RN [prerregistro](research/P3/P3R_N_PROTOCOLO_TOLERANCIA_RAIZ.md) 2097a28170bfbce115b96d46f896c28bbda23c27, rama research/p3r-root-tolerance, arnés/auditoría d2190c97e7959401b607f32be6e828896d290c41. Ocho llamadas nativas independientes, default y tolerancia1e-14m temporal de símbolo local, cuatro fixtures sub/micro/seco/cerrado, brentq y secante directa, registrar rechazo antes de guard, G1–G4 fijados, sin cambiar proveedor ni gate M. 1 runner público5min, cero pago, no GDP/G/merge. Preparado pendiente lanzamiento.

- 2026-12-06 — P3RN workflow lanzado run47697668862 commit329a87ab8f311363ff525b1e3c2372def5becfe0, rama research/p3r-root-tolerance. Estado queued confirmado; no repetir. Evidencia y auditoría en rama; límite8 llamadas nativas y5min, sin pago/merge.

- 2026-12-06 — P3RN run47697668862/job146234273298 SUCCESS, [dictamen](research/P3/P3R_N_DICTAMEN.md), [readback](evidence/P3/P3RN_coordinator_readback.json) 9b552cc6eb65bc55ba8a2eff6efc0b4d9fe58ecf, [archivo](https://github.com/mxlzz/nilo-worldlab/tree/2b16a195dcfba8e976eefb48d9c61566cb010ff5/evidence/P3/P3RN). 8 llamadas, auditor15/15/readback10/10, micro residual default3.190405107e-11m3 vs tol1e-14 residual1.355252716e-20m3, error h vs brentq3.388e-21m, controles seco/cerrado exactos, sub reproduce fila histórica. Causa confirmada en fixture, M fallo preservado; sin trayectoria laminar/restart. Productor0.060989s RSS207316KiB; autoverificación, manifiesto11/12 sin rehash independiente. GO P3RO adaptación aislada con namespace privado de proveedor exacto y tolerancia explícita, comprobar coexistencia/identidad, único banco prospectivo con gates M intactos y rechazo retenido; pausar si aislamiento inviable. Sin GDP/G/merge/pago.

- 2026-12-06 — P3RO [prerregistro](research/P3/P3R_O_PROTOCOLO_RECUPERACION_AISLADA.md) ab60ab8098808021fdbaada22df8e5dde8be201f, rama research/p3r-isolated-kinwave, arnés/auditoría 87936843666593b6c2343bd82c3e769e264615ef. Namespace privado de fuente exacta, tol1e-14m, preflight3 llamadas canonical/private/canonical, G-I/G-A/discriminación M intactos, 8770 avances+3 preflight, captura rechazo/raíz, restart y aislamiento, 1 runner público5min, cero pago, no GDP/G/merge. Preparado pendiente lanzamiento. AGENTS.md cierre general Chat Monitor actualizado y verificado 45e4c986049dba5f1970013051ce388aff4a8762, sin ID ni cambios ajenos.

- 2026-12-06 — P3RO workflow lanzado run47704597855 commit9fa97d44ee835d5defee9b7e392cc22e9c8fc1ab, rama research/p3r-isolated-kinwave. Estado in_progress confirmado; no repetir. Evidencia y auditoría en rama; límite8770 avances owner +3 preflight y5min, sin pago/merge.
