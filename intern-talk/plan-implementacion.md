# Plan de implementación — Axial (para el agente que implementa)

> Documento de trabajo para un agente de código. Dice **qué falta, en qué
> orden, dónde tocar, qué trampas hay y cómo verificar**. No es documentación
> de la tesis (el plan de tesis se actualiza después, por separado — no lo
> edites). Snapshot del 2026-11-25; el estado de lo ya hecho está en
> [`estado-implementacion.md`](./estado-implementacion.md) y no se repite aquí.

---

## 0. Reglas de trabajo (leer primero)

- **No hagas commits.** El usuario (James) commitea él mismo. Si te pide un
  mensaje de commit, da título + descripción, sin mencionar a Claude ni
  agregar `Co-Authored-By`.
- Respeta las convenciones existentes: Clean Architecture
  (`domain/ application/ infrastructure/ interfaces/`), `uv` (nunca pip/venv a
  mano), `ruff`, tests con fakes (unit) + `testcontainers` (integración),
  comentarios y nombres de endpoints en **español** (`/estudios`, `/sesiones`…).
- "Verificar, no asumir": cada pieza se prueba de verdad (stack levantado,
  navegador real, archivo real leído de vuelta), no solo "compiló". El
  historial del proyecto tiene varios bugs encontrados así; mantén el estándar.
- El **contrato HTTP actual no se rompe**: `volume-renderer-ts/src/api/client.ts`
  debe seguir funcionando sin cambios contra el monolito. Lo nuevo se agrega.
- Lo que no puedas verificar (p. ej. GPU dedicada vs integrada, Firefox real),
  déjalo escrito como "no verificado" en el README del repo correspondiente.

### Mapa de repos

| Repo | Qué es | Estado |
| --- | --- | --- |
| `volume-renderer-ts/` | Frontend: Vite + TS + Three.js r185 + React 19 + zustand + Tailwind 4. Canvas Three.js en `src/App.ts`, UI React en `src/ui/`. | Funciona contra el backend; **el shader no tiene nada de lo que la tesis mide** |
| `api-repo/` | FastAPI async (asyncpg), Alembic (8 migraciones), 155 tests | Completo, se va a absorber en el monolito |
| `worker-repo/` | Celery + SimpleITK, sync (psycopg), 39 tests | Completo, se va a absorber en el monolito |
| `infra-repo/` | docker-compose de 5 servicios | Se reemplaza por el compose del monolito |
| `backend-repo/` | **Vacío.** Destino del monolito. | Ojo: en `.gitmodules` su `url` es `https://github.com` (placeholder roto). No lo arregles tú: avisa a James para que cree el remoto. |
| `volume-renderer/` | Submódulo de referencia (Donitzo, JS original). | No tocar |

---

## 1. Qué decide la tesis (lo que el código tiene que poder producir)

La hipótesis se acepta si, **con la configuración C4**:
- mediana de FPS ≥ 30 (preview con GPU integrada "perfil A"; full con GPU
  dedicada "perfil B"), y
- SSIM ≥ 0,85 en todas las vistas frente a la "visualización de referencia"
  (= el propio renderer **sin aceleración y con Δs = 0,25 vóxeles**).

Configuraciones a medir (acumulativas):

| Config | Terminación temprana | Salto de espacio vacío | Paso adaptativo | Δs |
| --- | :-: | :-: | :-: | --- |
| C0 | – | – | – | 0,5 vóx |
| C1 | ✓ | – | – | 0,5 |
| C2 | – | ✓ | – | 0,5 |
| C3 | ✓ | ✓ | – | 0,5 (además barrido de Δs 0,5 / 1 / 2 con C3) |
| C4 | ✓ | ✓ | ✓ | 2 al interactuar, 0,5 en reposo |
| REF | – | – | – | 0,25 |

Además: tiempo de carga (≤ 10 s preview / ≤ 30 s full, en frío, red local),
compatibilidad Chrome/Firefox/Edge, validación de datos (CP-F01…F10),
corrección del render (CP-R01…R04), módulos (CP-M01…M05), y sesión de
usabilidad con 20 estudiantes (tareas T1–T5, SUS, USEQ).

---

## 2. Brechas encontradas en el código (diagnóstico concreto)

### Frontend (`volume-renderer-ts`)
1. **Shader sin Δs en vóxeles.** `src/renderer/VolumeRenderer.ts` usa
   `RAY_STEPS` fijo (define, default 64) y `stepLength = intersectionLength / RAY_STEPS`
   → el paso cambia por píxel y por volumen. No existe "Δs = 0,5 vóxeles".
2. **No hay terminación temprana, ni salto de espacio vacío, ni paso
   adaptativo**, ni interruptores C0–C4.
3. **Opacidad:** `alpha = 1 - exp(-k·mult·stepLength)` (Beer-Lambert) ya
   depende del paso, pero luego se multiplica por `alphaMultiplier` y por el
   `smoothstep` del cutoff, lo que rompe la equivalencia entre Δs distintos.
   La FT es "paleta PNG (color) + cutoffs + extinción (opacidad)", no una FT
   RGBA por estructura.
4. **Jitter por fotograma:** `USE_RANDOM_START` está activo por defecto y
   `uniforms.random = Math.random()` cada frame (`App.ts#update`) → ruido que
   cambia en cada fotograma. Para SSIM eso es veneno.
5. **Carga de NIfTI lenta / frágil** (`App.ts`, `loadNiftiFromArrayBuffer`):
   - `Array.from(volume).reduce(...)` sobre el volumen entero → con un full de
     ~10⁸ vóxeles crea un array JS gigante (RAM/tiempo, posible crash).
   - normaliza dividiendo solo por el **máximo** (valores negativos, p. ej.
     HU int16 de un NIfTI local, quedan mal).
   - relleno vóxel a vóxel con un callback + `THREE.DataUtils.toHalfFloat` →
     muy lento para volúmenes grandes (impacta directo el "tiempo de carga").
   - faltan datatypes NIfTI: 256 (int8), 512 (uint16), 768 (uint32).
   - **ignora la matriz afín** (sform/qform); solo hace un swap fijo y↔z.
     No hay convención de orientación → CP-R02 / CP-F10 no se pueden pasar.
6. **Sin instrumentación (RF12):** no hay marcas de tiempo de carga, ni
   registro de tiempos de fotograma, ni trayectoria de cámara automatizada,
   ni captura de imágenes.
7. **Sin cámara ortográfica** (necesaria para CP-R01, medir tamaño aparente).
8. **UI de sesión de usabilidad incompleta:** SUS y consentimiento siguen en
   `lil-gui` (sliders con valor por defecto 3 → sesgo/no-respuesta
   invisible), no hay USEQ, ni ficha del participante, ni preguntas abiertas,
   ni presets de FT por estructura, ni descripciones, ni registro de tareas.
   Solo se registran las interacciones `rotar_volumen` y `cargar_volumen`.

### Backend (`api-repo` + `worker-repo`)
9. **Se pierde la orientación.** `worker-repo/src/domain/entities.py:Volume`
   solo guarda `pixel_array` + `spacing`; `volume_to_image()` crea la imagen
   SimpleITK con origen 0 y dirección identidad. La dirección/origen de la
   serie DICOM original se descartan → no hay reorientación a una convención
   única.
10. **Intensidades:** el DICOM se recorta a HU [-1000, 1000] y se guarda como
    **float32 normalizado [0,1]** (4 bytes/vóxel). Consecuencias: (a) el hueso
    cortical (> 1000 HU) queda saturado — afecta la tarea T4 "resaltar hueso";
    (b) el NIfTI ya no está en HU → CP-F03/CP-R03 ("intensidades en UH iguales
    a la referencia") no se pueden verificar sobre la salida; (c) el doble de
    bytes que int16 → peor tiempo de carga.
11. **Validación de DICOM inexistente:** no se verifica una sola serie
    (`SeriesInstanceUID`), modalidad CT, cortes faltantes ni espaciado
    uniforme calculado con `ImagePositionPatient` (SimpleITK lo infiere en
    silencio).
12. **RAW:** sin orden de bytes declarado; la comprobación de tamaño se hace
    en número de elementos tras `np.fromfile` (un archivo con bytes sobrantes
    que no completan un elemento pasa). Sin control de "rango sospechoso"
    (CP-F09). Sin chequeo de NaN/inf.
13. **No existe subida de NIfTI** (RF01 / CP-F01…F03): solo DICOM y RAW.
14. **No se guardan metadatos del volumen** (dims, spacing, orientación,
    rango de intensidades, advertencias) en ningún lado consultable.
15. **Faltan entidades de la sesión de usabilidad:** descripción del estudio,
    USEQ, ficha del participante, preguntas abiertas, registro de tareas,
    exportación anonimizada (RNF04).

---

## 3. Orden de trabajo y dependencias

```
A. Shader (C0–C4, Δs, FT)  ──┐
C. Fantasmas sintéticos ─────┼──> B. Arnés de medición + SSIM + estadística ──> (corridas OE4)
F. Loader rápido + orientación┘
D. Monolito (backend-repo) ──> E. Validación de datos + NIfTI + int16 HU ──> G. Sesión de usabilidad
H. PoC OE2 (vtk.js / Cornerstone3D / NiiVue) — reutiliza B, al final
```

Prioridad: **A → F → C → B** (núcleo de la hipótesis, independiente del
backend) en paralelo o seguido de **D → E → G**. H es lo último y lo más barato.

Recomendación práctica: A, F y B trabajan contra los `.nii.gz` que ya produce
el backend actual (o contra fantasmas generados por C), así que **no esperan
al monolito**.

---

## A. Shader de Raycasting con aceleración (`volume-renderer-ts/src/renderer/VolumeRenderer.ts`)

### A.1 Paso en vóxeles
- Nuevo uniform `stepVoxels` (Δs en vóxeles) y `refStepVoxels` (Δs₀ = 0,5).
- Longitud del paso en mundo: `stepWorld = stepVoxels * min(voxelSize.x, voxelSize.y, voxelSize.z)`
  (tras el remuestreo isotrópico el vóxel es cúbico; para NIfTI local
  anisotrópico usar el mínimo).
- Bucle: `for (int i = 0; i < MAX_STEPS; i++) { if (t >= tFar) break; ... t += stepWorld; }`.
  GLSL ES 3.00 permite `break` dinámico. `MAX_STEPS` es un `#define` calculado
  en `updateMaterial()` = `ceil(sqrt(3) * maxDimVoxels / minStepVoxels) + 1`
  (p. ej. 512 vóx y Δs 0,25 → ~3550). Recalcular al cambiar de volumen.
- Eliminar `RAY_STEPS` (o dejarlo solo para los demos de funciones custom).
- **Mantener el muestreo alineado a una grilla fija a lo largo del rayo**
  (t = tEntrada + k·Δs). Importa para el salto de espacio vacío (A.4) y para
  que el SSIM no caiga por un corrimiento de fase.

### A.2 Función de transferencia RGBA y corrección de opacidad
- Reemplazar "paleta PNG + extinción" por una **FT 1D RGBA** (textura
  256×1, `RGBAFormat`, `LinearFilter`) construida en CPU desde puntos de
  control `{valor, r, g, b, a}`. La opacidad `a` de la FT está definida **para
  el paso de referencia Δs₀**.
- En el shader: `α_i' = 1 - pow(1 - α_i, stepVoxels / refStepVoxels)` (Tabla
  10, paso 12). Luego composición de adelante hacia atrás (ya existe).
- Contraste (RF06): mantener uniforms de ventana (`minPaletteValue/maxPaletteValue`,
  `minCutoffValue/maxCutoffValue`, multiplicadores) **antes** de consultar la
  FT; cualquier multiplicador de opacidad se aplica **antes** de la corrección,
  nunca después.
- Conservar el modo paleta+extinción viejo solo detrás de un flag si hace
  falta para los demos; el camino "médico" usa la FT RGBA.
- Para la referencia y las comparaciones: **luces apagadas** (el gradiente
  multiplica ×4 los muestreos y no es parte del protocolo), `RENDER_MEAN_VALUE`
  y `RENDER_NORMALS` en 0.

### A.3 Terminación temprana
- `#if EARLY_TERMINATION` → `if (acc.a >= alphaMax) break;` con `alphaMax`
  uniform (0,95).

### A.4 Salto de espacio vacío (grilla de bloques 8³ con mín/máx)
- Al cargar el volumen (CPU, idealmente en un Web Worker): para cada bloque
  de 8×8×8 calcular mín y máx **incluyendo 1 vóxel de borde** en cada
  dirección (la interpolación trilineal mezcla con el vecino; sin el borde
  aparecen huecos/artefactos en las fronteras de bloque).
- Textura 3D `blockMinMax` de tamaño `ceil(dim/8)`, formato `RGFormat`
  float/half, `NearestFilter`.
- **Reclasificación al cambiar la FT o el contraste** (así lo describe la
  tesis): en CPU, para cada bloque decidir si la opacidad es nula en todo
  `[mín, máx]` (después de aplicar ventana/multiplicadores/cutoffs). Para que
  sea O(bloques) y no O(bloques × 256), precalcular sobre la FT una tabla de
  "opacidad máxima en el rango [a, b]" (sparse table / prefix max). Escribir
  el resultado en una textura `R8` `blockEmpty` (mismo tamaño). Debounce
  (~50 ms) mientras se arrastra un slider. Con 512³ son 64³ = 262 144
  bloques: barato.
- En el shader, `#if EMPTY_SPACE_SKIPPING`: en la posición p leer el flag del
  bloque; si está vacío, calcular la salida del rayo del AABB del bloque
  (método de slabs), avanzar `t` hasta **el siguiente punto de la grilla de
  muestreo** después de esa salida (`t = tEntrada + ceil((tSalida - tEntrada)/Δs) * Δs`)
  y `continue`. Contar esos saltos contra `MAX_STEPS`.
- El atlas de series temporales (`timeCount > 1`, demos de humo) complica la
  grilla: **limitar la aceleración a `timeCount === 1`** (CT siempre lo es) y
  documentarlo.

### A.5 Paso adaptativo durante la interacción
- Estado `interacting` en `App.ts`: verdadero desde `OrbitControls 'start'`
  y mientras lleguen eventos `'change'`; vuelve a falso tras ~150 ms sin
  `'change'` (con `enableDamping` la cámara sigue moviéndose después de
  `'end'`, así que **no** basta con `'end'`).
- `#if ADAPTIVE_STEP` → el uniform `stepVoxels` vale 2,0 mientras
  `interacting`, y 0,5 en reposo. Opcional: también mientras se arrastran
  los sliders de recorte/contraste.
- Durante la trayectoria automática de medición (B.2) forzar
  `interacting = true`.

### A.6 Interruptores y presets de configuración
- `VolumeRendererOptions` gana `earlyTermination`, `emptySpaceSkipping`,
  `adaptiveStep`, `stepVoxels`, `alphaMax`. Usar `defines` (C0 queda
  realmente sin el código de aceleración). Recompilar es aceptable; **los
  primeros fotogramas tras compilar se descartan** en la medición.
- Exportar `RENDER_CONFIGS = { C0, C1, C2, C3, C4, REF }` desde un módulo
  propio (`src/renderer/configs.ts`) y usarlo en la UI de desarrollo y en el
  arnés.
- Jitter (`USE_RANDOM_START`): decidir **un** valor para todas las
  configuraciones. Recomendación: jitter activado pero con `random` **fijo**
  (semilla constante) durante mediciones y capturas; nunca `Math.random()` por
  fotograma durante una captura SSIM.

### A.7 Cámara ortográfica (CP-R01)
- Alternar `PerspectiveCamera` / `OrthographicCamera`. El vertex shader ya
  reconstruye el rayo con `invProjView`, pero para ortográfica el origen del
  rayo **no** es `cameraPosition`: debe ser el punto del plano cercano
  (`invProjView * vec4(ndc, -1, 1)`) y la dirección constante. Agregar
  `#define ORTHOGRAPHIC`.
- Exponer la escala `mmPorUnidadMundo` (el loader hoy escala el volumen al
  cubo [-1, 1] con `2 / maxPhysicalSize`) para poder convertir píxeles medidos
  a mm.

### A.8 Verificación de A
- `tsc --noEmit` y `npm run build` limpios.
- Visual: REF (Δs 0,25) y C0 (Δs 0,5) deben verse prácticamente iguales
  (la corrección de opacidad funciona); sin la corrección, C0 se ve más
  transparente: úsalo como prueba de que la corrección está bien hecha.
- C1/C2/C3 deben dar **la misma imagen** que C0 (o casi): la aceleración no
  debe cambiar el resultado salvo por la terminación temprana a α ≥ 0,95.
  Si C2 muestra cortes en bloques → falta el borde de 1 vóxel o la
  reclasificación usa un rango sin la ventana aplicada.
- FPS C3 > C0 en un volumen con mucho aire (cabeza/tórax).

---

## B. Arnés de medición (RF12) + SSIM + estadística

### B.1 Tiempo de carga
- `performance.mark()` en: solicitud del volumen → bytes descargados →
  NIfTI parseado → textura subida → **primer fotograma completo**. Para el
  último, después de `renderer.render()` forzar la sincronización de la GPU
  (p. ej. `gl.readPixels` de 1 píxel o `fenceSync` + `clientWaitSync`); sin
  eso se mide cuándo se *encoló* el trabajo, no cuándo terminó.
- MB transferidos: `PerformanceResourceTiming.transferSize` y
  `encodedBodySize` de la petición a `/estudios/{id}/volumen`. Memoria de
  textura = dims × bytes/vóxel.
- Frío vs caliente: frío = `fetch(..., { cache: 'no-store' })` + recarga de
  página; caliente = segunda carga en la misma página. 10 repeticiones, se
  descarta la primera.

### B.2 FPS
- Trayectoria **determinista** en función del tiempo de la corrida (no del
  ratón): rotación de 360° en 20 s y acercamiento + alejamiento en 10 s.
  Desactivar `OrbitControls` durante la corrida y mover la cámara por código.
- Registrar el `dt` de **cada** fotograma (`setAnimationLoop`). Reportar FPS
  medio, mediana, percentil 1 de FPS (≙ percentil 99 del tiempo de fotograma;
  deja ambos en el JSON y aclara cuál es cuál) y mínimo.
- **Trampa del vsync:** `requestAnimationFrame` limita a la frecuencia del
  monitor (60 Hz) → C0…C4 aparecerían todos en 60 y no se ve el efecto de la
  aceleración. Para medir:
  - Chrome/Edge: lanzar con `--disable-gpu-vsync --disable-frame-rate-limit`.
  - Firefox: `about:config` → `layout.frame_rate = 0` (modo ASAP). Verificar
    que efectivamente pase de 60.
  - Si está disponible, registrar además el tiempo de GPU con
    `EXT_disjoint_timer_query_webgl2` (suele no estar en Firefox; es extra, no
    la métrica principal).
- Fijar tamaño del canvas y `renderer.setPixelRatio(1)` durante la medición
  (hoy no se fija; en una laptop con escalado 150 % cambia el número de
  píxeles). Registrar el tamaño real.
- Fondo con color sólido fijo (no skybox con imagen).

### B.3 Captura para SSIM
- Tres vistas fijas por volumen (posición de cámara, objetivo, FT, recorte y
  contraste definidos en un archivo de configuración versionado, p. ej.
  `bench/views.json`).
- Render a un `WebGLRenderTarget` de tamaño fijo (p. ej. 1024×1024) y
  `readPixels` → PNG (o `preserveDrawingBuffer` + `canvas.toBlob`). Siempre
  **en reposo** (C4 captura con Δs = 0,5 tras terminar la interacción; dejar
  esto explícito en los resultados).
- La referencia (REF, Δs = 0,25, sin aceleración) en un full de 1 mm puede
  tardar segundos por fotograma: en Windows, un draw > ~2 s dispara el **TDR**
  (reinicio del driver, contexto WebGL perdido). Renderizar la referencia **en
  mosaicos** (scissor por regiones o varias pasadas con viewport parcial)
  para que cada draw sea corto.
- SSIM se calcula fuera del navegador (B.5).

### B.4 Ejecución automatizada
- Modo benchmark por query string, p. ej.
  `?bench=1&study=<id>&lod=preview&config=C3&step=0.5&reps=5&mode=fps|load|capture`.
  Al terminar descarga un JSON (y PNG en modo captura) y opcionalmente lo
  envía con `POST` al backend (D puede tener `/benchmarks`; no es obligatorio).
- JSON con metadatos: user agent, versión del navegador, GPU
  (`WEBGL_debug_renderer_info` → `UNMASKED_RENDERER_WEBGL`; es **la** evidencia
  de perfil A vs B), tamaño del canvas, DPR, config, Δs, dims, vóxeles, bytes,
  marcas de tiempo y el array de fotogramas.
- Script Playwright (`bench/run.ts` o Python) que recorre la matriz
  volumen × LOD × config × navegador × repeticiones. **Con ventana visible
  (`headless: false`) y GPU real**: en headless Chromium puede caer a
  SwiftShader (render por CPU) y los números no sirven. Verificar en el JSON
  que el renderer reportado sea la GPU esperada. Edge = `channel: 'msedge'`.
- El cambio de GPU integrada/dedicada se hace a mano en "Configuración de
  gráficos" de Windows por ejecutable; el script solo registra cuál quedó.

### B.5 Análisis (Python, `uv`)
- Proyecto `analysis/` (en `backend-repo/tools/analysis` o carpeta propia):
  - `ssim.py`: `skimage.metrics.structural_similarity(ref, img, channel_axis=2, data_range=255)`
    por vista; documentar si se usa RGB o luminancia (elegir uno y fijarlo).
  - `stats.py`: mediana, RIC, IC 95 % (bootstrap), cambio % de la mediana de
    FPS respecto a C0; Friedman (`scipy.stats.friedmanchisquare`) y Wilcoxon
    por pares con Holm (`statsmodels.stats.multitest.multipletests`, α = 0,05).
  - Salida: CSV con el formato de las Tablas 13/14 (una fila por condición).
- Tests unitarios de las funciones de estadística con datos conocidos.

---

## C. Volúmenes sintéticos ("fantasmas") y datos de prueba

Script Python (`backend-repo/tools/phantoms/`, con `nibabel`, `pydicom`,
`numpy`) que genera, con geometría conocida en mm:

| Archivo | Para |
| --- | --- |
| Esfera (r = 40 mm) y cubo (lado 50 mm), espaciado **anisotrópico** (p. ej. 0,7 × 0,7 × 2,5 mm), en NIfTI, RAW y serie DICOM | CP-F01, F04, F07, CP-R01 |
| Volumen con **marcadores asimétricos** (p. ej. esfera grande a la derecha, cubo anterior, cilindro superior; distinta intensidad cada uno) | CP-F10, CP-R02 |
| NIfTI con `scl_slope ≠ 1` y `scl_inter ≠ 0` | CP-F03 |
| NIfTI con cabecera dañada / tamaño inconsistente | CP-F02 |
| Serie DICOM con un corte faltante; otra con separación no uniforme | CP-F05 |
| Serie DICOM adquirida en plano sagital o coronal (`ImageOrientationPatient` no axial) | CP-F06 |
| RAW con tamaño que no coincide; RAW int16 guardado big-endian declarado little | CP-F08, CP-F09 |
| Mezcla de dos series (dos `SeriesInstanceUID`) y un DICOM no-CT | validación de serie |

- Los archivos generados van a una carpeta en `.gitignore`; el script sí se
  versiona (reproducibilidad).
- Las "lecturas de referencia" para comparar deben ser **independientes de
  la canalización**: nibabel para NIfTI, pydicom (apilando los cortes
  ordenados por `ImagePositionPatient` proyectada sobre la normal) para
  DICOM, numpy para RAW. No uses SimpleITK como referencia de sí mismo.
- Los CP-F se convierten en tests de pytest del monolito
  (`tests/validation/test_cp_f*.py`) que corren el pipeline real sobre los
  fantasmas y comparan contra la referencia con las tolerancias de la Tabla 9
  (espaciado ±0,01 mm, intensidades exactas en 100 coordenadas aleatorias
  antes del remuestreo, campo de visión ±1 vóxel, error medio ≤ 5 UH frente a
  un remuestreo de referencia).
- Datos reales: al menos 3 CT abiertos (cabeza, tórax, abdomen). Los `.raw`
  de `/.examples/` (foot, stent, vertebra, vis_male) sirven como RAW con
  parámetros conocidos (están en el nombre del archivo); ojo, **no son HU**.

---

## D. Backend monolítico (`backend-repo/`)

Objetivo: **un** servicio FastAPI + Postgres. Sin Celery, sin Redis, sin
MinIO. Migrar, no reescribir: `domain/` y `application/` de ambos repos se
copian casi tal cual; cambian adaptadores e `interfaces/`.

### D.1 Estructura sugerida
```
backend-repo/
  pyproject.toml            # uv; une dependencias de api + worker (sin celery/redis/minio)
  alembic.ini
  src/axial/
    domain/                 # entidades de api + worker fusionadas
    application/ports/      # puertos fusionados
    application/use_cases/  # casos de uso de ambos repos
    infrastructure/
      db/                   # modelos + repos async (asyncpg) y sync (psycopg) para jobs
      db/migrations/        # las 8 migraciones existentes + nuevas
      storage/local_file_storage.py
      imaging/              # SimpleITK: lectura, validación, reorientación, remuestreo, NIfTI
      jobs/                 # cola en Postgres + runner
      security/, ids/
    interfaces/http/        # routers y schemas (mismas rutas en español)
  tests/{unit,api,integration,validation}/
  tools/{phantoms,analysis}/
  Dockerfile
  docker-compose.yml        # app + postgres
```

### D.2 Colisiones de nombres al fusionar
- `Volume`: en api-repo es la **fila** de la tabla `volumes`; en worker-repo
  es el **array** de vóxeles. Renombrar el del worker a `VoxelVolume` (o
  similar) en todo el código portado.
- `ObjectStorage`: async en api-repo (put/exists/get_stream), sync en
  worker-repo (upload_from/download_to). Un solo puerto con ambos lados, o
  dos puertos (`ObjectStorage` async para HTTP, `LocalFiles` sync para jobs).
  Con disco local el job puede trabajar directo sobre rutas, sin "descargar".
- Repos de estado: `ProcessingTaskRepository` (async, api) vs
  `StudyStatusRepository` (sync, worker). El job corre en **otro proceso**
  (D.3) y ahí se usa la versión sync con psycopg; el HTTP sigue async con
  asyncpg. Un solo `DATABASE_URL` en settings; la URL de cada driver se deriva
  cambiando el esquema (`postgresql+asyncpg://` / `postgresql+psycopg://`).

### D.3 Cola de trabajos en Postgres + runner en proceso
- Migración: `processing_tasks` gana `kind` (`dicom` | `raw` | `nifti`),
  `payload JSONB` (keys, dims, dtype, spacing, value_range, byte_order…) y el
  estado `queued`. Revisar si hay `CHECK` sobre `status` en las migraciones
  existentes y actualizarlo.
- Los casos de uso `confirm_*` dejan de llamar a Celery: crean la fila
  `queued` (puerto `TaskQueue` con adaptador `PostgresTaskQueue`). El
  contrato de `TaskQueue` se conserva, así los tests unitarios con fakes no
  cambian.
- `JobRunner` arrancado en el `lifespan` de FastAPI: tarea asyncio que toma
  trabajos con `SELECT … FOR UPDATE SKIP LOCKED` (o `LISTEN/NOTIFY` +
  sondeo de respaldo cada pocos segundos) y los ejecuta con
  `loop.run_in_executor(ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")), …)`.
  - **`spawn`, no `fork`**: hacer fork de un proceso con event loop y pool
    asyncpg vivos da bloqueos raros. La función del job debe ser de nivel de
    módulo y sus argumentos *picklables* (pasar ids/strings, no objetos).
  - **Proceso, no hilo**: SimpleITK/numpy sobre un full de 1 mm usa varios
    GB y mucha CPU; en un hilo compite con el event loop.
  - `max_workers=1`: un estudio a la vez (memoria). Uvicorn con `--workers 1`.
- Recuperación al arrancar: trabajos en `running` (el proceso murió a la
  mitad) → volver a `queued` con `attempt_number + 1`, o `failed` con
  `error_message = "interrumpido por reinicio"` si superó N intentos.
- El progreso granular (`stage`, `progress_percent`) se mantiene igual: el
  frontend ya lo consulta.
- Reutilizar `_finish_processing` / `_process_study` / `_process_raw_volume`
  de `worker-repo/src/interfaces/tasks/celery_app.py` como funciones del job
  (sacar la parte Celery).

### D.4 Almacenamiento en disco
- `LocalFileStorage(root=DATA_DIR)`, mismas *keys* que hoy
  (`uploads/{study_id}/{filename}`, `results/{study_id}/{level}.nii.gz`), en
  un volumen de Docker.
- Subida en streaming por bloques (como ahora; nunca leer el archivo entero
  en memoria) con escritura atómica: escribir a `*.part` y renombrar.
- **Path traversal:** sanear `filename` (solo nombre base, sin `..`, sin
  separadores) — revisar qué valida hoy `upload_study_file.py` y conservarlo.
- Descarga con soporte `Range`: mantener `parse_byte_range` y sus tests; el
  `get_stream(offset, length)` lee el archivo con `seek`.
- RNF03 se sigue cumpliendo: los archivos solo salen por la API autenticada.

### D.5 Despliegue
- `docker-compose.yml`: `app` + `postgres` (healthcheck). El entrypoint de
  `app` corre `alembic upgrade head` y luego uvicorn.
- Opcional recomendado: servir el build de `volume-renderer-ts` con
  `StaticFiles` desde el mismo FastAPI → un solo origen (sin CORS), una sola
  URL para las laptops de la sesión. Las sesiones de usabilidad pueden correr
  **en local** en la misma máquina; HTTPS/Caddy/VM quedan fuera del alcance
  salvo que James diga lo contrario.

### D.6 Paridad y tests
- Portar los 155 + 39 tests (unit, API, integración). En integración ya no
  hay contenedores de MinIO/Redis: solo Postgres (testcontainers) y un
  directorio temporal.
- Reemplazar el test de Celery con cola real por uno del runner: encolar →
  el runner lo toma → proceso hijo real → filas en Postgres + archivo en disco.
- Prueba de paridad: comparar `/openapi.json` del monolito con el de
  `api-repo` (mismas rutas, métodos y esquemas) y correr el flujo real del
  frontend (subir DICOM, subir RAW, listar, descargar preview/full con
  Range, sesión, SUS, consentimiento).
- **No borres** `api-repo` ni `worker-repo`; quedan de referencia hasta que
  James decida.
- CI (GitHub Actions) como en api-repo: `fast`, `integration`, `migrations`,
  `docker-build`.

---

## E. Validación de datos (RF10) y formatos (en el monolito)

### E.1 Formato de salida: guardar HU en int16 (decisión recomendada; confirmar con James)
- DICOM/CT → NIfTI **int16 en HU reales** (sin recortar a [-1000, 1000]), con
  `cal_min/cal_max` en la cabecera. Ventaneo/contraste en el shader (RF06 ya
  lo dice así).
- Efectos: la mitad de bytes que float32, hueso cortical sin saturar (T4),
  CP-F03/CP-R03 verificables en UH.
- RAW sin HU (o con `value_range` desconocido): float32 normalizado como hoy,
  o uint16 con `scl_slope`. Marcar en los metadatos `value_kind = "hu" | "normalized"`
  para que el frontend sepa cómo mapear y qué presets de FT ofrecer.
- Frontend (F): mapear HU → [0, 1] con un rango global fijo (p. ej.
  [-1024, 3071]) al subir la textura, y convertir los presets de FT desde HU
  con una única función `huToTexValue()`.
- Si James prefiere conservar float32 normalizado, igualmente hay que quitar
  el recorte a 1000 HU (ampliar la ventana a ~[-1024, 3071]).

### E.2 Orientación (la trampa más probable del proyecto)
- La entidad del volumen debe cargar **origen + matriz de dirección**
  (además de spacing). Hoy se pierden en `_image_to_volume` / `volume_to_image`.
- Convención: el backend entrega **siempre** un volumen alineado a ejes en una
  orientación canónica única (p. ej. RAS+: i → Right, j → Anterior,
  k → Superior), con dirección identidad. Así el frontend no necesita
  interpretar la afín de los volúmenes del backend.
- Hacerlo en el **mismo** `sitk.Resample` del remuestreo isotrópico: grilla de
  salida con dirección canónica y origen/tamaño tomados de la caja física del
  volumen de entrada. Así se cubren también adquisiciones oblicuas (gantry
  tilt), que `DICOMOrient` (solo permuta/invierte ejes) no resuelve.
- **Ojo con las letras:** ITK/DICOM nombran la orientación al revés que NIfTI
  (el "LPS" de ITK equivale al "RAS" de NIfTI en el espacio mundo, y
  SimpleITK convierte LPS → RAS al escribir el qform/sform). No te fíes de
  los códigos de letras: **verifícalo con el fantasma de marcadores
  asimétricos** (C), leyendo el NIfTI resultante con nibabel
  (`nib.aff2axcodes`) y en pantalla.
- Frontend: documentar y centralizar el mapeo vóxel → ejes de Three.js
  (hoy un swap y↔z suelto en `loadNiftiFromArrayBuffer`). Recomendación:
  Superior = +Y de Three, Anterior = +Z (hacia la cámara inicial), y el
  derecho del paciente a la izquierda del observador (posición anatómica, como
  mirar al paciente de frente). Debe coincidir con lo que muestran NiiVue o
  3D Slicer en CP-R04.
- NIfTI cargado **localmente** en el navegador (RF01): leer `sform`/`qform`
  (nifti-reader-js expone `header.affine`), deducir la permutación/inversión
  de ejes dominante y aplicarla; documentar que la oblicuidad se ignora en ese
  camino.

### E.3 DICOM
- Antes de leer: agrupar por `SeriesInstanceUID`
  (`sitk.ImageSeriesReader.GetGDCMSeriesIDs` o pydicom con
  `stop_before_pixels=True`). Más de una serie → rechazar con un mensaje que
  liste las series y su número de cortes.
- `Modality == "CT"`, si no → rechazo claro.
- Separación entre cortes calculada con `ImagePositionPatient` proyectada
  sobre la normal (producto cruz de `ImageOrientationPatient`), **no** con
  `SliceThickness`. No uniforme (> 1 %) o corte faltante (salto ≈ 2×) →
  rechazar, o remuestrear y **registrar una advertencia** (requiere el campo
  de advertencias de E.6).
- Cortes duplicados (misma posición) → rechazo.
- `RescaleSlope/Intercept`: SimpleITK los aplica; el test de CP-F04 lo
  compara contra pydicom.

### E.4 RAW
- Nuevo campo opcional `byte_order: "little" | "big"` (default little) en
  `confirmar-subida-raw`; `np.dtype(dtype).newbyteorder(...)`.
- Validar **en bytes** antes de leer: `file_size == prod(dims) * itemsize`.
  Hoy se compara el número de elementos tras `np.fromfile`, que trunca en
  silencio los bytes sobrantes.
- Control de "rango sospechoso" (CP-F09): si el volumen se declara en HU y
  una fracción grande de vóxeles cae fuera de [-2000, 5000], o el histograma
  es casi uniforme/ruidoso, marcar una advertencia "posible orden de bytes o
  tipo de dato incorrecto". No rechazar.
- NaN/inf → rechazo.

### E.5 NIfTI (nuevo camino de entrada)
- `POST /estudios/{id}/confirmar-subida-nifti` `{filename, value_kind?, value_range?}`
  + job `kind = "nifti"` (subida con el mismo `PUT /estudios/{id}/archivos/{filename}`).
- Validar: magia (`n+1`/`ni1`, también NIfTI-2), `sizeof_hdr` 348 o 540,
  `vox_offset + prod(dims) * bytes ≤ tamaño` (descomprimido), `xyzt_units`
  en mm (convertir si viene en m o µm), aplicar `scl_slope/scl_inter`
  (`scl_slope == 0` significa "sin escala"), NaN/inf, volúmenes 4D → tomar el
  primer volumen o rechazar (decidir y documentar).
- Agregar `nibabel` como dependencia está bien (lectura + validación). Para
  la reorientación y el remuestreo seguir usando SimpleITK.

### E.6 Metadatos y advertencias consultables
- Migración: `volumes.metadata JSONB` (dims, spacing, orientación, rango de
  intensidades, `value_kind`, dtype, vóxeles) y `processing_tasks.warnings JSONB`
  (lista de strings), y también las dims/spacing **originales** del estudio.
- Exponer en `GET /estudios/{id}` (campos nuevos, opcionales: no rompe el
  cliente). La UI los muestra (dims, MB, advertencias) y el arnés (B) los usa.

---

## F. Loader del frontend (rendimiento y corrección)

- Mover parseo + conversión a un **Web Worker** (`src/renderer/volumeLoader.worker.ts`;
  Vite soporta `new Worker(new URL(...), { type: 'module' })`). Transferir
  los `ArrayBuffer` (transferables), sin copiarlos.
- Sin `Array.from` ni callbacks por vóxel: bucles sobre arrays tipados.
  Calcular mín/máx, convertir a la textura final y armar la grilla de bloques
  (A.4) **en la misma pasada**.
- Formato de textura:
  - `uint8` → `RedFormat` + `UnsignedByteType` (normalizado, filtrado lineal
    nativo, 1 byte).
  - `int16`/`uint16`/`float32` → `R16F` (`HalfFloatType`) con un `Uint16Array`
    de medio-flotantes convertido en el worker. `R32F` solo si existe
    `OES_texture_float_linear` (no garantizado).
- Camino rápido para `timeCount === 1`: textura directa, sin atlas.
- Comprobar `gl.getParameter(gl.MAX_3D_TEXTURE_SIZE)` (el mínimo de WebGL2
  es 256; los escritorios suelen dar 2048) y fallar con un mensaje claro.
- Agregar datatypes NIfTI 256 (int8), 512 (uint16), 768 (uint32).
- Normalización correcta con mín **y** máx (o el rango HU global si
  `value_kind = "hu"`).
- `window.__axial` (solo en modo desarrollo/benchmark): `sampleAt(i,j,k)`
  (valor del array en CPU) y `evalTransferFunction(v)` (misma fórmula que el
  shader) para CP-R03, más `getCamera()/setCamera()` para el arnés.
- Las marcas de B.1 viven aquí.

---

## G. Sesión de usabilidad (OE5)

> **Decisión abierta para James:** el plan dice que SUS y USEQ se aplican en
> **Google Forms**. Si se mantiene así, en la app basta con: consentimiento,
> ficha, tareas y exportación, y el SUS en la app queda opcional. Si se hacen
> en la app, implementar todo este bloque. Pregunta antes de construir USEQ.

### G.1 Backend (monolito)
- `studies.description TEXT` y `studies.region` (`cabeza`/`torax`/`abdomen`/…),
  editables por profesor/admin (`PATCH /estudios/{id}`). T5 depende de las
  descripciones.
- **USEQ:** 6 ítems, escala 1–5 (1 = Nada, 5 = Mucho): disfrute, éxito,
  control, claridad de la información, incomodidad, utilidad (ítem 6 adaptado:
  "¿Considera que este sistema le sería útil para explorar estructuras
  anatómicas en imágenes de tomografía computarizada?"). Puntaje total 6–30;
  **el ítem 5 (incomodidad) es de puntuación inversa**: verificar la fórmula
  exacta contra Gil-Gómez et al. (2017) antes de implementarla. Misma forma
  que el SUS: `POST/GET /cuestionarios-useq`, tablas `useq_questionnaires` +
  `useq_responses` con `CHECK` constraints.
- **Ficha del participante:** `participant_profiles` (`user_id UNIQUE`,
  `year_of_study`, `prior_3d_experience`), `POST/GET /perfil-participante`.
- **Preguntas abiertas:** `open_feedback` (`most_useful TEXT`, `most_difficult TEXT`,
  `session_id?`).
- **Registro de tareas T1–T5:** como interacciones (`action_type` =
  `tarea_inicio` / `tarea_fin`, `metadata = {task, success, errors, duration_ms}`)
  o tabla dedicada `task_attempts`. Con JSONB alcanza; lo importante es que el
  script de análisis lo pueda derivar.
- **Exportación anonimizada (RNF04):** `GET /admin/exportacion` (rol
  profesor/admin) o comando `python -m axial.tools.export` → CSV/ZIP con un
  seudónimo por participante (P01…P20, mapeo guardado aparte), SUS (ítems y
  puntaje), USEQ, ficha, tareas (éxito, tiempo, errores), respuestas abiertas.
  **Sin nombres ni emails.**
- Análisis de usabilidad en `tools/analysis/usability.py`: media, DE, mediana,
  RIC e IC 95 % de SUS y USEQ, categoría de Bangor, comparación con 68, alfa
  de Cronbach, éxito y mediana de tiempo por tarea.

### G.2 Frontend
- **Modo participante** (p. ej. `?modo=sesion`): asistente paso a paso
  (consentimiento → ficha → visor con tareas → SUS → USEQ → preguntas
  abiertas). Ocultar `lil-gui` y todo lo de desarrollo en este modo.
- SUS/USEQ como formularios de **radio sin valor por defecto**, todos
  obligatorios (los sliders de lil-gui arrancan en 3: sesgo).
- **Modo facilitador** (`?facilitador=1`, otra pestaña o panel colapsable):
  botones "Iniciar T1…T5", "Éxito", "Fallo", "+1 error"; registra las
  interacciones de tarea. Guion de 5 min de demostración fuera de la app.
- **Presets de FT por estructura** con descripción corta (hueso, tejido
  blando, pulmón/vía aérea, piel/contorno), definidos en HU; necesarios para T4.
- Controles en React (pasan de lil-gui): recorte por eje con nombres
  anatómicos (axial/coronal/sagital), contraste (ventana/nivel), preset de FT,
  LOD. Ver `arquitectura-frontend-react.md` para la división React/lil-gui
  acordada.
- Registrar interacciones adicionales: `zoom`, `recorte`, `contraste`,
  `preset_ft`, `cambiar_lod`, y `tiempo_carga` (con las marcas de B.1). Con
  debounce (al soltar el control), no por cada evento de arrastre.
- Polling automático de estudios `pending/processing` en la biblioteca
  (pendiente heredado).

---

## H. Prueba de concepto OE2 (al final)

- `volume-renderer-ts/poc/` con tres páginas mínimas: **vtk.js**,
  **Cornerstone3D** (`@cornerstonejs/nifti-volume-loader`) y **NiiVue**.
  Las tres cargan **el mismo** `.nii.gz` (preview y full), con el mismo
  tamaño de canvas y la misma trayectoria de cámara y marcas de tiempo de B
  (extraer el arnés a un módulo reutilizable sin dependencias de `App.ts`).
- Solo se mide tiempo de carga y FPS (perfil A, Chrome, 5 repeticiones). No
  hace falta una FT idéntica; anotar qué preset se usó en cada biblioteca.
- Versiones exactas fijadas en `package.json` (la tesis pide fecharlas).

---

## 4. Fuera de alcance (no hacer sin que James lo pida)

- Editar el documento de tesis (`*.md` de la raíz).
- HTTPS, Caddy, VM de Oracle, CI/CD de despliegue, backups.
- WebGPU, react-three-fiber, Next.js, segmentación o etiquetas 3D,
  anotaciones colaborativas.
- Borrar `api-repo`, `worker-repo`, `infra-repo`.
- Commits, push, cambios en `.gitmodules`.

---

## 5. Checklist de "terminado" por casos de prueba

| Caso | Cómo queda verificable |
| --- | --- |
| CP-F01…F10 | `pytest tests/validation` del monolito sobre los fantasmas (C) contra lecturas de referencia independientes |
| CP-R01 | Cámara ortográfica + fantasma geométrico; medir píxeles → mm con `mmPorUnidadMundo`; error ≤ 2 % |
| CP-R02 | Fantasma de marcadores: posición correcta en pantalla en las 3 direcciones |
| CP-R03 | `__axial.sampleAt` frente a nibabel en 20 puntos; `evalTransferFunction` frente a la FT esperada (±1/255) |
| CP-R04 | Capturas lado a lado con NiiVue/3D Slicer, misma vista, mismo recorte y mismo contraste (manual) |
| CP-M01…M05 | Manual en Chrome, Firefox y Edge con la UI de React |
| Hipótesis | JSON de B para C0–C4 + REF → `stats.py` + `ssim.py` → CSV de las Tablas 13/14 |
| Carga | ≤ 10 s preview / ≤ 30 s full en frío y red local, con las marcas de B.1 |
| Usabilidad | Flujo completo de modo participante + facilitador en una sesión piloto de 2 personas; exportación anonimizada sin datos personales |

---

## 6. Decisiones abiertas (preguntar a James, no asumir)

1. **Formato de salida**: int16 en HU (recomendado, E.1) o float32
   normalizado con ventana ampliada.
2. **SUS/USEQ en la app o en Google Forms** (G).
3. **DICOM con espaciado no uniforme o corte faltante**: rechazar o remuestrear
   con advertencia (la tesis permite ambas; hay que elegir una).
4. **NIfTI 4D**: rechazar o tomar el primer volumen.
5. **Remoto de `backend-repo`** (la URL en `.gitmodules` es un placeholder).
6. **¿Servir el frontend desde el monolito?** (D.5, recomendado para las
   sesiones).
