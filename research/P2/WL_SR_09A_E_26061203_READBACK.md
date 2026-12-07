# SR09A-E — semilla 26061203, dictamen parcial
2026-12-07. Run47907608796/job146936200161 SUCCESS94s; archivo 7cd631bb1b332b41e580fde0b7e6bde181ca963f; fixture5/5, 0 avances sintéticos; 196/196 intentos físicos (181 productor +15 replay); 196/196 filas auditadas, H1 supported, controles K0 ambos exactos y cero qg/R/O, observado1/1 y replay15/15 exactos incl capturas, 6/6 corrupciones rechazadas por consumidor y auditor. Reportes producer30874e6049b5f9aedad1e29ac64e615ce34097ca, consumer5473e2b5566d7e10b939c26801c98cb2f89971c2, audit2835aa45591e2815f85d1b5d0e34d9c5f4f10e78. Sin errores. Tiempo productor26.3800s RSS216088KiB, consumidor2.24739s RSS213028KiB, auditor3.90987s, job94s; pago0. Conservación dentro de gates; auditor local agua max8.42693e-16m3 y energía1.85923e-7J, geometría1.84042e-15m3. No confundir residual local con global. 
## Efectos nominales postfork (3s)
| Métrica | pulse | no_rain |
|---|---:|---:|
| transferencia bruta lateral m3 |.0363805332601144|.03638053326482598|
| retorno R m3 |.015522179803532616|.015522179806950021|
| diferencia O m3 |.013278199102152666|.013297373405277035|
| diferencia H final m3 |.011923412279056793|.011926537178791063|
| max diferencia H local m3 |.00024448462744627864|.0002444881903511664|
| max diferencia q m2/s |.000029747109882526795|.000029738343245110793|
| diferencia export m3 |.000006942506708407237|.000006961162756558004|
Ejemplo causal pulse nodo36 epoch31: R=6.31771475267e-6m3, dO=dH=6.31771475268e-6m3, resto contribuciones cero, residual0, q enlace51 epoch32 delta=-1.10723825539e-7m2/s. 164 testigos pulse/no_rain totales y286 ambiguos retenidos (no generalizar causalidad a todos nodos). H1 positivo limitado primera seed; diferencia de efectos lluvia vs no_rain en H final -3.1248997e-6m3, R -3.4174e-12m3. No evidencia de memoria específicamente de lluvia, procedencia, geología emergente ni calibración; húmedo inicial prescrito. Bruto lateral no volumen único de agua.
## Retención y continuidad
46 archivos manifest + manifest mismo; 22 ZIP/633 miembros, 52020357 bytes, máximo ZIP2784071. Rehash y lectura ZIP por runner; coordinador cotejó tamaños GitHub y blobs fuentes, no rehash independiente de bytes ZIP. P27/23 archivos rehash después positivo. Autoverificación código separado. Modelo4ac349b26a0a77181b963c02a09a9fbfa6de6e22, driver8272e86614f4a549d8990efc589e3734674337aa, auditor3e462cea5371621881d4d10e066b3e5db10b8392, fixture5298a5660fa771866136a3823dab2ac37f51050f intactos.
GO segunda semilla preregistrada26061204, workflow 0e0d62692dd3ef254961bb9655cfe10f1ccec4b6, run 47908187139, copia exacta sustitución identificador seed, misma fixture sintética seed03 (0 avances), mismo modelo/driver/auditor/gates; 196 intentos máximo restantes, total392 S, 2 F previos, pago0. No repetir seed03, no adoptar/merge. Cierre global sólo tras segunda semilla y auditoría.