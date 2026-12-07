# Ajustes pendientes al documento de tesis

> Lista de cambios para el documento de tesis, a hacer **despues** de terminar
> la implementacion y la medicion oficial. No editar el plan de tesis antes:
> aca se acumula lo que la implementacion decidio o descubrio y que el texto
> todavia no dice (o dice distinto). Cada punto indica donde va en el plan.

## Revisión del protocolo de medición (2026-11-28)

Ver **`revision-protocolo-medicion.md`**: la hipótesis pasa a evaluarse en full con la
GPU integrada (C0 de contraste), el SSIM se exige en reposo y durante la interacción,
la estadística usa un bloque por condición (no por repetición), el SSIM se calcula en
la región del volumen, hay criterio de carga para preview por Fast 4G y el abdomen pasa
a ser el stent. Esos cambios de texto son los más importantes de esta lista.

## Decisiones tomadas (2026-11-28)

- **Formato de salida del backend (4.1 / RF10).** CT (DICOM, o RAW declarado
  en HU) -> NIfTI **int16 en HU reales**, sin recortar. RAW sin unidades
  conocidas -> float32 normalizado. Los metadatos del volumen dicen cual es
  (`value_kind`), el frontend no adivina.
- **DICOM con espaciado no uniforme o corte faltante (CP-F05).** Se
  remuestrea a espaciado uniforme **y** se registra una advertencia
  consultable (no se rechaza). Cortes duplicados y mezcla de series si se
  rechazan.
- **Orientación de los RAW (CP-F07, decidido el 2026-12-06).** Un RAW no trae
  orientación: se interpreta en LPS (x hacia la izquierda del paciente, y hacia
  posterior, z hacia superior). Decirlo en 3.3.2 (Tabla 9) y en RF02.
- **Usabilidad fuera de alcance (2026-12-06).** Quitar OE5, RF09, RNF04, SUS y
  USEQ, 4.1.3, y sus filas en el cronograma y la matriz de trazabilidad.
- **NIfTI 4D.** El visor ya los muestra (atlas temporal) pero **sin las
  tecnicas de aceleracion** (solo aplican a volumenes estaticos). En el
  backend: se procesa el primer volumen con advertencia (decision por
  confirmar si hace falta 4D completo).
- **SUS y USEQ en Google Forms** (no en la app). La app conserva
  consentimiento, registro de tareas y exportacion.

## Metodologia de medicion (Tablas 12 y 13)

- **Resolucion fija en lugar de "ventana maximizada".** Una ventana
  maximizada depende de la pantalla, del escalado de Windows, de la barra del
  navegador y de la barra de tareas: no es comparable entre equipos ni entre
  navegadores. Se mide con un lienzo de tamano fijo (propuesto 1920 x 1080,
  `pixelRatio` 1), equivalente a una ventana maximizada en una pantalla Full
  HD. Indicar el tamano usado.
- **Sincronizacion por fotograma.** Cada fotograma de la trayectoria espera a
  que la GPU termine (lectura de 1 pixel). Sin eso, con el vsync desactivado
  el navegador encola fotogramas sin esperar a la GPU, reporta FPS falsos y
  termina en un reinicio del controlador (TDR). Es una medicion conservadora
  (sin solapamiento CPU/GPU).
- **Vsync desactivado** para medir por encima de la frecuencia del monitor
  (144 Hz en el equipo de prueba): banderas de Chromium y `layout.frame_rate`
  en Firefox.
- **Perfil A / B.** En Chrome/Edge la GPU se fuerza por bandera
  (`--force_low_power_gpu` / `--force_high_performance_gpu`) y se verifica en
  cada medicion con `UNMASKED_RENDERER_WEBGL`; en Firefox se fija en la
  configuracion de graficos de Windows. Equipo: GPU Intel integrada (perfil
  A) y NVIDIA GeForce RTX 3050 6 GB Laptop (perfil B).
- **Navegadores**: Google Chrome estable (158.0.8127.89) y Edge (158) son los
  instalados; Firefox es el build de Playwright (159.0), porque Playwright no
  puede manejar el Firefox estable: decirlo explicitamente. Firefox informa la
  GPU con un nombre generico por privacidad ("NVIDIA GeForce GTX 980 ... or
  similar" para la RTX 3050): registrar el modelo real desde Windows.
  Los casos manuales (CP-M01..M05, CP-R04) se hacen en el Firefox estable.
- **Calentamiento**: 2 s de fotogramas descartados tras compilar el shader.
- **SSIM**: RGB, ventana uniforme 7 x 7, `data_range` 255, capturas de
  1024 x 1024 en reposo (C4 se captura con Δs = 0,5, no con el de
  interaccion), render en mosaicos para no disparar el TDR con la referencia.
- **Friedman**: bloques = (volumen, nivel de detalle, navegador, perfil,
  repeticion); valor = mediana de FPS de la repeticion.
- **Carga en caliente**: es la segunda carga en la misma pagina; en volumenes
  full salio mas lenta que en frio porque incluye liberar el volumen
  anterior. Describirlo asi o redefinir "caliente".
- Red limitada Fast 4G: preset de Chrome DevTools aplicado por CDP (descarga
  9 Mbps x 0,9, subida 1,5 Mbps x 0,9, latencia 165 ms); solo Chromium/Edge.
  Prueba de validacion: torax full (LIDC, int16) ~46 s en Fast 4G frente a
  ~2,7 s en red local; el criterio de <= 30 s esta definido solo para red
  local: decidir si se mantiene asi o se agrega un criterio para Fast 4G.
- Formato int16 en HU: el tiempo de carga en frio del torax full bajo de
  ~5,8 s (float32) a ~2,7 s (mitad de bytes). Medir con el formato final.

## Casos de prueba (Tabla 11)

- **CP-R01**: el tamano aparente se mide con umbral a media altura (mitad
  entre el valor del objeto y el aire) y una FT plana opaca (preset
  `umbral`); con una FT de hueso el borde visible se corre y el error crece
  por el tamano del voxel, no por el render.
- **CP-F06**: serie coronal real de TCIA (CPTAC-AML, CC BY 4.0).
- **Convencion de orientacion**: +X izquierda del paciente (el derecho del
  paciente a la izquierda del observador), +Y superior, +Z anterior.

## Conjunto de datos (4.1)

- Torax: LIDC-IDRI-0001 (TCIA, CC BY 3.0). Abdomen: Pancreas-CT
  PANCREAS_0051 (TCIA, CC BY 3.0). Cabeza: CT_Philips (niivue-images)
  reescrito como serie DICOM (no hay una serie de cabeza completa publica por
  la API de TCIA). RAW con parametros conocidos: stent (klacansky). Lista
  completa, fuentes y licencias en `backend-repo/tools/README.md`.
- Clases de tamano obtenidas (full 1 mm): cabeza ~1,0 x 10^7, abdomen
  ~2,4 x 10^7, torax ~4,3 x 10^7 voxeles; preview 4 mm: 1,5–6,7 x 10^5.
  Ajustar las clases de la Tabla 12 (o elegir volumenes que las cubran).
- Licencias a citar: TCIA (CC BY 3.0 / 4.0), niivue-images (segun cada
  archivo), datos de ejemplo de 3D Slicer.

## Hallazgos de la validacion (para resultados/discusion)

- Dos errores del backend encontrados con datos reales y corregidos: cortes
  DICOM apilados en orden de archivo (TCIA no exporta en orden espacial) y
  orientacion perdida (ahora grilla canonica en el remuestreo).
- Metadatos erroneos en fuentes abiertas: algunos NHDR de klacansky declaran
  mal los ejes; PVM no guarda orientacion.
