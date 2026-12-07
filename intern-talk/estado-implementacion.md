# Estado de implementación — Axial (snapshot)

> Este documento registra **qué existe y está verificado de verdad** frente a
> lo diseñado en `arquitectura-backend-ct-volumetrico.md`,
> `arquitectura-backend-clean-architecture.md` y (para el frontend)
> `arquitectura-frontend-react.md`. Esos documentos son de diseño/discusión;
> este es un corte de estado — se desactualiza con cada sesión de trabajo, no
> se mantiene línea por línea.

> **Arquitectura final (actualizado 2026-12-05):** el backend que se usa y se mide es el
> **monolito `backend-repo`** (FastAPI + procesamiento en `ProcessPoolExecutor`, Postgres,
> almacenamiento local o MinIO; `docker compose up -d` en `backend-repo`, API en
> `http://localhost:8000`). Los repos `api-repo`, `worker-repo` e `infra-repo` (arquitectura
> de 5 servicios con Celery/Redis) son **históricos**: se fusionaron en el monolito (ver
> `backend-repo/README.md`, "De 5 servicios a 3") y ya no se mantienen. Las secciones de
> más abajo que hablan de ellos describen esa etapa anterior; sus "Pendiente explícito:
> ninguno" se refieren a ese momento, no al estado actual. El frontend es
> `volume-renderer-ts` (rama `feat/validacion-datos-reales`).

## Avance 2026-12-06 — correcciones previas a la redacción

Reemplaza lo que dice la sección siguiente sobre CP-F07 y CP-R04.

- **CP-F07:** convención decidida, **un RAW sin cabecera se interpreta en LPS** (x hacia la izquierda del paciente, y hacia posterior, z hacia superior). El backend no cambió; el test ahora verifica la convención. `tests/validation`: **20 pasan, sin xfail**.
- **CP-R04:** las capturas de NiiVue del 2026-12-05 estaban mal (vista posterior y mitad posterior quitada). Corregido en `cp_r04.py`; las válidas están en `out/cp_manual/cp_r04_2026-12-06/` y coinciden con el visor.
- **CP-R01..R03:** superados en Chrome 158, Edge 158 y Firefox 159 (build de Playwright), error máximo 0,65 % (`out/validacion/`, 2026-11-28).
- **Usabilidad (OE5):** fuera de alcance por decisión de James.
- **Pendiente:** CP-M01..M05 a mano.

## Avance 2026-12-05 — traspaso a la laptop (T0–T4 de `handoff-laptop-implementacion.md`)

- **T0 (resguardo y verificación):**
  - Copia de los resultados en `C:\Users\james\respaldos\tools_out_resultados_2026-12-05.tar.gz` (687 MB; sin `datasets*`, que se pueden volver a descargar). **Hay que copiarla fuera de la laptop.**
  - Tests de `tools`: 31 pasan.
- **T1 (PoC OE2):**
  - Medida en los perfiles A y B: 136 de 136 páginas sin fallos.
  - Resultados y salvedades en `resultados-poc-oe2.md`. Código en `volume-renderer-ts/poc/` y en `tools/src/axial_tools/{run_poc,poc_stats}.py`.
  - El arnés reproduce la medición oficial: C0 dentro de ±1,4 %.
- **T2 (CP-F01..F10 automatizados):** `backend-repo/tests/validation/` (`uv run pytest tests/validation`). Resultado: **19 pasan y 1 falla de forma esperada (xfail estricto)**.
  - El test `test_cp_f07_raw_mismo_mundo_que_el_nifti_equivalente` documenta un **hallazgo** en la orientación de los RAW:
    - Un RAW sin cabecera recibe dirección identidad LPS (x hacia la izquierda del paciente).
    - El fantasma `raw_geometrico_int16_le.raw` se generó como "idéntico a `geometrico_aniso.nii.gz`", que está en RAS (x hacia la derecha).
    - Resultado: el RAW sale espejado en x respecto de su NIfTI equivalente.
  - No es un error de lectura: en el espacio de índices los valores son iguales (el otro test de F07 pasa). Es una **convención pendiente de decidir**: documentar "RAW = LPS", o convertirlo a RAS como hacen los NIfTI sin orientación. No se cambió el backend.
  - Los fantasmas cubren F01–F10. F06 se probó además con la serie coronal real de CPTAC.
  - El 4D se lee como "primer volumen con advertencia" (decisión de James), y ya estaba cubierto por los tests existentes.
  - Suite completa del backend: 249 pasan, 1 xfail. Hay 13 errores en `tests/processing/integration`, que son de entorno: `testcontainers` no puede bajar `minio/minio:latest` ("pull access denied"). No tienen que ver con estos cambios.
- **T3 (casos manuales):** checklist en `checklist-casos-manuales.md`.
  - CP-M01..M05 quedan para James, a mano en Firefox.
  - CP-R04 tiene capturas reproducibles (`tools/src/axial_tools/cp_r04.py`, salida en `out/cp_manual/cp_r04/`) y una observación preliminar de coincidencia, a confirmar.
- **T4 (documentación):** este documento, `volume-renderer-ts/README.md` y `poc/README.md`.
  - Los cuatro archivos Docker que el traspaso pedía versionar en `volume-renderer-ts` **no existen** en esta máquina.
  - El `main` local de `volume-renderer-ts` (f8fa12f) es ancestro de la rama de trabajo.

## Avance 2026-11-25 — núcleo de la hipótesis (plan de implementación A, B, C, F)

Implementado según `plan-implementacion.md` (detalle y verificación en
`volume-renderer-ts/README.md` y `backend-repo/tools/README.md`):

- **A — shader**: Δs en vóxeles sobre grilla fija, FT RGBA con corrección de
  opacidad, terminación temprana, salto de espacio vacío (bloques 8³ + borde),
  paso adaptativo, C0–C4/REF en `src/renderer/configs.ts`, cámara ortográfica.
- **F — cargador**: Web Worker, orientación por qform/sform con convención
  única (+X izquierda del paciente, +Y superior, +Z anterior), normalización
  HU/mín–máx, tipos NIfTI completos, límite de textura 3D.
- **B — medición**: marcas de carga, `window.__axial`, modo `?bench=1`
  (carga / FPS con trayectoria determinista / captura en mosaicos),
  `backend-repo/tools` con runner Playwright, SSIM y estadística (Friedman,
  Wilcoxon-Holm, bootstrap, hipótesis).
- **C — fantasmas**: NIfTI/DICOM/RAW con geometría conocida y defectos, más
  lecturas de referencia independientes (19 tests).
- Verificado en Edge + GPU Intel: CP-R01 (error ≤ 0,65 %), CP-R02 (3
  orientaciones idénticas), CP-R03 (exacto), C2 ≡ C0 píxel a píxel, SSIM de
  C4 frente a REF ≥ 0,98 en el torso sintético.
- Hallazgo: sin vsync, Chromium encola fotogramas sin esperar a la GPU (FPS
  falsos y TDR); el arnés sincroniza cada fotograma.
- `backend-repo` (monolito, D) ya existía en el remoto; estaba sin
  inicializar localmente (`git submodule update --init backend-repo`).
- Datos reales: `axial-datasets` (15 CT abiertos: TCIA, Slicer, niivue,
  klacansky, open-terrain con decodificador PVM/DDS propio) y `axial-upload`
  (al backend por la API). Con ellos se encontraron y corrigieron dos bugs del
  monolito: cortes DICOM apilados en orden de archivo (z mal) y orientación
  perdida (E.2, ahora grilla canónica en el remuestreo).
- Perfil B: la laptop tiene RTX 3050; el runner fuerza la GPU con banderas de
  Chromium. Corrida de validación vía backend en ambos perfiles: hipótesis
  cumplida con holgura (C4 full ≥ 101 FPS en Intel, ≥ 370 en RTX 3050; SSIM ≥ 0,97).
- SUS/USEQ irán en Google Forms (decisión de James): G se reduce a lo que
  quede en la app.
- Falta: el resto de E (validación de serie/RAW/NIfTI, decisiones abiertas),
  H (PoC OE2) y la medición oficial (5 repeticiones, 10 visitas, todas las
  configuraciones, Chrome y Firefox).

## Resumen ejecutivo

Existen 3 repos de backend (`api-repo`, `worker-repo`, `infra-repo`, todos con
remoto en `github.com/JamesCordova/`) más el frontend de visualización
volumétrica, `volume-renderer-ts` (también `github.com/JamesCordova/`, un
port a TypeScript del render de Three.js de `Donitzo/three.js-volume-renderer`,
incluido como submódulo de referencia — `volume-renderer`). El flujo completo
**subir estudio → procesar → consultar estado → descargar volumen** funciona
de punta a punta, verificado levantando el stack completo con
`docker compose up -d --build` en `infra-repo` (Postgres + Redis + MinIO +
worker + api, los 5 servicios reales, no mocks) y haciendo requests HTTP
reales contra él. El **cuestionario SUS** se verificó de la misma forma sobre
ese mismo stack (submit real → score correcto → GET propio 200 → GET ajeno
403 → filas reales en Postgres con sus `CHECK constraints`). El
**consentimiento informado** también, incluida la idempotencia real (aceptar
dos veces → una sola fila en Postgres, misma `accepted_at`).

**Decisión de formato del volumen, cerrada**: NIfTI comprimido (`.nii.gz`) —
antes "pendiente" (sección 20 del documento original), se cerró al revisar
`volume-renderer-ts` y confirmar que ya lee NIfTI (`nifti-reader-js`);
`worker-repo` serializa a ese formato con SimpleITK (sin agregar
dependencias nuevas). Verificado con la librería real del frontend: el
`.nii.gz` descargado por HTTP real se parseó con `nifti-reader-js` (mismo
paquete que usa `volume-renderer-ts`), confirmando `isNIFTI() === true` y
`dims`/`pixDims` distintos entre `preview` y `full` del mismo estudio.

## `api-repo` — Clean Architecture, FastAPI

**Implementado y verificado:**
- Auth: `POST /auth/registro`, `POST /auth/login`, `GET /auth/me` (JWT +
  bcrypt + UUIDv7).
- `POST /estudios` `{name}` → crea `Study` en Postgres.
- `GET /estudios` → lista **todos** los estudios, a cualquier usuario
  autenticado, sin filtrar por quién los subió (`StudyRepository.list_all`)
  — Axial es una biblioteca compartida para la clase (datasets
  abiertos/sintéticos, no datos reales de terceros), no un sistema de
  documentos personales. Decisión posterior a la implementación inicial
  (que sí filtraba por dueño/rol) — ver "Decisiones tomadas" y
  `arquitectura-frontend-react.md` para el razonamiento completo. Se
  extendió la misma decisión a `GET /estudios/{id}`, `GET
  /estudios/{id}/volumen` y `POST /estudios/{id}/sesiones` (antes
  restringidos a dueño/staff, ahora sin restricción) — los endpoints de
  **subida** siguen restringidos al dueño (agregar/confirmar archivos de un
  estudio ajeno sigue dando 403).
- `PUT /estudios/{id}/archivos/{filename}` → sube un slice DICOM a MinIO en
  streaming (nunca carga el archivo completo en RAM).
- `POST /estudios/{id}/confirmar-subida` `{filenames}` → verifica contra
  MinIO real que cada archivo existe, encola `procesar_dicom` en Redis.
- `POST /estudios/{id}/confirmar-subida-raw` `{filename, dims, dtype, spacing, value_range?}`
  → camino alternativo para un volumen `.raw` (sin cabecera, subido con el
  mismo `PUT` de arriba): el cliente declara dims/dtype/spacing porque el
  archivo no los trae, se valida (dtype contra allowlist, positivos) y
  encola `procesar_volumen_raw` en `worker-repo`. `value_range` opcional:
  sin él, min-max automático; si el cliente sabe que sus valores son HU
  real (típico en `.raw` de 16 bits sin comprimir), declara la ventana a
  mostrar en vez de dejar que min-max estire entre aire y hueso.
- `GET /estudios/{id}` → estado actual (`pending`/`processing`/`ready`/`failed`)
  **con progreso granular** (`stage`: `downloading_dicom`→`processing`→
  `uploading_result`→`done`; `progress_percent`: 0→10→40→70-95→100),
  actualizado por `worker-repo` entre pasos del pipeline, no solo al
  empezar/terminar. Con autorización (dueño o profesor/admin; 403 para otros).
  Cuando `status=failed`, incluye `error_message` con el motivo real (antes
  quedaba solo en Postgres, sin llegar al cliente — encontrado probando el
  frontend real contra un archivo DICOM inválido).
- `GET /estudios/{id}/volumen?detail_level=preview|full` → proxy de streaming
  del resultado desde MinIO (nunca expone MinIO directo); 409 si aún no está
  listo, 422 si `detail_level` es inválido. **Soporta `Range` HTTP** (RFC
  7233: `bytes=a-b`, `bytes=a-`, `bytes=-n`) → `206 Partial Content` con
  `Content-Range`, o `416` con `Content-Range: bytes */{total}` si no es
  satisfacible; el offset/length se pasan directo al `get_object` de MinIO,
  sin recortar en la API.
- **Sesiones e interacciones**: `POST /estudios/{id}/sesiones` (abre sesión,
  no exige `ready`), `POST /sesiones/{id}/interacciones` `{action_type, metadata}`
  (`user_id` derivado de la sesión, nunca del body), `POST /sesiones/{id}/fin`
  (idempotente) — atribución de actividad para las métricas de la tesis
  (sección 9/21 del doc original), `metadata` en JSONB.
- `/health`, `/health/ready` (liveness/readiness reales, con chequeo a
  Postgres).
- **Cuestionario SUS** (System Usability Scale): `POST /cuestionarios-sus`
  `{session_id?, responses × 10}` (valida 10 respuestas cubriendo 1-10 sin
  repetidas, calcula el puntaje con la fórmula estándar de Brooke 1996) y
  `GET /cuestionarios-sus/{id}` (mismo esquema de autorización que
  estudios/sesiones). `session_id` opcional por diseño — no ata la decisión
  metodológica "por sesión vs. por participante" al esquema.
- **Consentimiento informado**: `POST /consentimiento` (registra la
  aceptación del usuario autenticado, idempotente — `UNIQUE(user_id)` en el
  esquema, no solo en el caso de uso) y `GET /consentimiento`
  (`{accepted, accepted_at}` del usuario autenticado). Una sola vez por
  participante, no bloqueante, sin versionar el texto del consentimiento
  (confirmado con el asesor: sí se requiere para las pruebas de usabilidad).
- Alembic con 8 migraciones aplicadas (`users`, `studies`, `processing_tasks`,
  `volumes`, progreso granular, `sessions`+`interactions`,
  `sus_questionnaires`+`sus_responses`, `consent_records`) — única fuente de
  verdad del esquema, en dev y producción por igual.
- `Dockerfile` multi-stage con `uv`; imagen construida y corrida contra
  Postgres/Redis/MinIO reales en contenedores separados.
- 155 tests automatizados: unit con fakes + API con `TestClient` + **24 de
  integración con `testcontainers`** (Postgres/MinIO reales, efímeros,
  automáticos en cada corrida) cubriendo los 9 adaptadores de infraestructura
  al 100% (`SqlAlchemyUserRepository`, `SqlAlchemyStudyRepository`,
  `SqlAlchemyVolumeRepository`, `SqlAlchemyProcessingTaskRepository`,
  `SqlAlchemySessionRepository`, `SqlAlchemyInteractionRepository`,
  `SqlAlchemySusRepository`, `SqlAlchemyConsentRepository`,
  `MinioObjectStorage`) — antes solo se verificaban a mano. 96% cobertura
  total en el job rápido (sin Docker), `ruff` limpio, CI con 4 jobs (`fast`,
  `integration`, `migrations`, `docker-build`).

**Pendiente explícito:** ninguno *(histórico: este repo fue reemplazado por el monolito `backend-repo`; ver la nota al inicio).*

## `worker-repo` — Celery, procesamiento DICOM

**Implementado y verificado:**
- Pipeline: cargar serie DICOM (SimpleITK) → normalizar Hounsfield units
  (función pura en `domain/`) → resamplear a espaciado isotrópico, **una vez
  por nivel de detalle (LOD)**. Por defecto genera `preview` (4mm de
  espaciado) y `full` (1mm) a partir del mismo volumen normalizado — la carga
  y normalización (el costo mayor) se hacen una sola vez.
- Descarga los archivos desde MinIO (mismas *keys* que subió `api-repo`) a un
  directorio temporal que se autolimpia.
- Sube **cada nivel de detalle** (NIfTI comprimido `.nii.gz`, vía
  `SimpleItkVolumeSerializer` — decisión de formato ya cerrada, ver
  "Decisiones tomadas") de vuelta a MinIO por separado y registra una fila en
  `volumes` por cada uno; si algo falla a mitad, no queda ninguna fila
  registrada a medias (las subidas se completan todas antes de tocar
  Postgres).
- **Segundo camino de entrada: `procesar_volumen_raw`** (tarea de Celery
  separada de `procesar_dicom`) para volúmenes `.raw` sin cabecera — el
  cliente declara dims/dtype/spacing (ver `api-repo`), el worker arma el
  `Volume` directo con `np.fromfile(...).reshape(dims)` y usa
  `domain/minmax.py` (`normalize_minmax`) en vez de `normalize_hounsfield`
  por defecto (los valores de un `.raw` no son HU calibrados) — salvo que
  el cliente declare `value_range` (típico en `.raw` de 16 bits que SÍ es
  HU real conocido), en cuyo caso se usa `normalize_range` (misma fórmula
  clip+escala, nombre genérico) con esa ventana. De ahí en más comparte el
  mismo camino que un DICOM (resample por LOD + serializar a NIfTI) —
  refactor de `celery_app.py` (`_finish_processing`) para no duplicar esa
  parte entre los dos caminos.
- Refleja el progreso en Postgres: `studies.status` + `processing_tasks`
  (`start_processing`/`mark_succeeded`/`mark_failed`, con `attempt_number` y
  `error_message` real en caso de fallo), **más `update_progress` entre cada
  paso del pipeline** (`downloading_dicom` 10% → `processing` 40% →
  `uploading_result` 70-95% → `done` 100%) — verificado con polling real
  desde `api-repo` capturando la secuencia completa en vivo, sin forzar nada.
- `Dockerfile` con `libgomp1` (dependencia de sistema de SimpleITK, sin la
  cual falla al importar — encontrado construyendo la imagen real, no algo
  documentado de antemano).
- 39 tests automatizados: unit (funciones puras + adaptador SimpleITK real
  contra una serie DICOM sintética + orquestación de la tarea con fakes,
  para los dos caminos DICOM y RAW, incluido `value_range` vs. min-max
  automático con un `CapturingVolumeSerializer` que verifica los valores
  normalizados reales) + **10 de integración con
  `testcontainers`** (Postgres/MinIO/**Redis** reales) cubriendo
  `PostgresStudyStatusRepository` (incluido `update_progress`),
  `PostgresVolumeRepository`, `MinioObjectStorage`
  (`upload_from`/`download_to`) — antes solo se verificaban a mano — y **la
  orquestación completa de Celery, para los dos caminos**:
  `procesar_dicom_task` y `procesar_volumen_raw_task` encoladas de verdad
  vía Redis real (broker + backend, `testcontainers`), consumidas por un
  worker de Celery real (`celery.contrib.testing.worker.start_worker`, sin
  modo *eager*), que a su vez hablan con Postgres/MinIO reales. `ruff`
  limpio, CI con 3 jobs (`fast`, `integration`, `docker-build`).
- **Test contra un DICOM real** (`tests/unit/test_real_dicom_series.py`): una
  serie CT real de 5 slices, des-identificada, incluida localmente por el
  propio paquete `pydicom` (`pydicom.data`, sin red) — no TCIA
  específicamente (inalcanzable desde este entorno, ver "Decisiones
  tomadas"), pero cumple lo mismo que pedía el pendiente: datos DICOM reales,
  no inventados. Verifica el rescale HU exacto contra los tags reales del
  archivo, el spacing real, y que el pipeline completo corre sobre datos
  reales.

**Pendiente explícito:** ninguno *(histórico: este repo fue reemplazado por el monolito `backend-repo`; ver la nota al inicio).*

## `volume-renderer-ts` — frontend de visualización volumétrica

**Estado**: repo propio (`github.com/JamesCordova/volume-renderer-ts`), port
a TypeScript del render de Three.js de `Donitzo/three.js-volume-renderer`
(incluido como submódulo de referencia, `volume-renderer`, sin tocar) — ahora
**con integración real contra `api-repo`**, no solo la demo standalone
original.

**Implementado y verificado:**
- `src/api/client.ts`: cliente HTTP hacia `api-repo` (sin dependencia de
  `localStorage`/DOM, token como parámetro — testeable desde Node sin
  navegador). Cubre registro/login, listar estudios propios, descargar el
  volumen real (mismo NIfTI que ya sabe leer `nifti-reader-js` — cero parser
  nuevo), sesiones/interacciones, consentimiento y SUS.
- `App.ts`: folders de `lil-gui` para cuenta (login/registro), **subir
  estudio DICOM** (crea + sube cada slice + confirma + poll hasta
  `ready`/`failed`; acepta también un `.zip` con varios DICOM adentro,
  descomprimido en el navegador con `fflate` antes de subir — la API/worker
  nunca se enteran de que hubo un zip, no rompe el diseño "un archivo = una
  llamada"), **subir volumen RAW** (sin cabecera: el usuario declara
  dims/dtype/spacing porque el archivo no los trae, sube y confirma vía
  `confirmar-subida-raw`, encola `procesar_volumen_raw` en `worker-repo`;
  toggle opcional "Declarar ventana HU" + mínimo/máximo para cuando el
  `.raw` sí trae HU real conocido, en vez de min-max automático),
  "Mis Estudios" (lista real, elegir LOD `preview`/`full`, cargar — reemplaza
  la descarga de muestras locales, y si un estudio falló muestra el motivo
  real en vez de un mensaje genérico), sesiones/interacciones (abre sesión
  al cargar un estudio, la cierra al cambiar/cerrar pestaña, registra
  `rotar_volumen` al terminar de mover la cámara), consentimiento informado,
  y cuestionario SUS.
- Verificado: `tsc --noEmit` y `npm run build` sin errores; el cliente HTTP
  se probó **real** contra el stack completo de `infra-repo` ejecutándolo
  directo con `node --experimental-strip-types` (sin build) — encontró y
  corrigió 2 bugs reales de tipado (`endSession`/`recordInteraction` no
  coincidían con lo que el endpoint real devuelve). El dev server sirve todo
  sin error.
- **Probado en un navegador real por el usuario** (no automatizado, ver
  límite abajo): esto encontró 2 bugs más que ningún script hubiera
  detectado — el dropdown de estudios colisionaba nombres duplicados (una
  clave de objeto armada con `"nombre (estado)"`, sin desambiguar — se
  agregó el id corto a la etiqueta), y `StudyResponse` en `api-repo` nunca
  exponía `error_message` de un estudio `failed` (el motivo real quedaba
  solo en Postgres) — se agregó al schema/router con test (143 tests en
  `api-repo`). También se probó con un archivo de oftalmología real (no
  CT) y con un `.zip` real de una serie CT (`pydicom.data`) de punta a
  punta, confirmando que el error para datos no-CT es claro (SimpleITK
  rechaza explícitamente la falta de geometría 3D) y que el flujo de zip
  funciona.
- **Subida de volumen `.raw` verificada de punta a punta**: la prueba de
  factibilidad inicial (reusar los adaptadores existentes sin tocar código)
  se convirtió en una vía de subida real completa (`api-repo` +
  `worker-repo` + UI en `App.ts`) — crear estudio → subir `.raw` → confirmar
  con `dims=[8,16,16]`, `dtype=uint8`, `spacing=[2.0,1.0,1.0]` → `ready` →
  NIfTI resultante con `dims:[16,16,16]`, coincide exacto con la geometría
  física esperada (16×16×16mm resampleados a 1mm isotrópico).
- **`value_range` (ventana HU opcional) verificado con valores conocidos de
  punta a punta**: volumen sintético `int16` `[-1000,0,1000]` (aire/tejido/
  hueso) — sin ventana dio `[0,0.5,1]` (min-max automático); con la misma
  ventana que el rango observado dio idéntico (equivalente matemático); con
  una ventana más ancha (`[-2000,2000]`) dio `[0.25,0.5,0.75]` —
  genuinamente distinto, leyendo los píxeles reales del `.nii.gz` resultante
  con `nifti-reader-js`, no solo el estado `ready`.
- **No verificado de forma automatizada**: no hay navegador automatizado en
  este entorno — el flujo completo *dentro* de la UI real se probó a mano
  por el usuario, no vía un script mío. Ver README de `volume-renderer-ts`.

**Pendiente explícito — migración a React**: `lil-gui` sirvió para probar el
backend de punta a punta, pero no es una interfaz real (sin formularios/
galería/layout responsive). Ver
[`arquitectura-frontend-react.md`](./arquitectura-frontend-react.md) para el
plan completo (React + Vite, canvas de Three.js intacto por fuera, sin
Next.js ni `react-three-fiber`, división explícita de qué controles pasan a
React — cuenta/biblioteca/subida/SUS/consentimiento/ventaneo-paleta-recorte
— y cuáles se quedan como perillas de desarrollo en `lil-gui`). No empezado
todavía.
- Más tipos de interacción además de `rotar_volumen`/`cargar_volumen` (ej.
  cambios de paleta/ventana HU) si el análisis de usabilidad de la tesis lo
  pide — se dejó acotado a lo mínimo significativo.
- Login real (hoy el password es un input de texto plano de `lil-gui`, sin
  `type="password"` — se resuelve como parte de la migración a React).
- Poll automático para estudios `pending`/`processing` en la lista (hoy solo
  avisa que no está listo).

## `infra-repo` — orquestación

**Implementado y verificado:**
- `docker-compose.yml`: api + worker + postgres + redis + minio, construido
  directamente desde el código fuente de los otros dos repos (sin registro de
  contenedores), con healthchecks reales (`depends_on: condition:
  service_healthy`) para no arrancar antes de que Postgres/MinIO estén listos.
- Ninguno de los servicios internos (postgres/redis/minio/worker) expone
  puertos al host — solo `api` (aislamiento de red, sección 10 del doc
  original).
- `DATABASE_URL`/`REDIS_URL`/`MINIO_*` armados por Compose a partir de
  `.env` + nombre del servicio, no hardcodeados — resuelto el problema real
  de que `api-repo` y `worker-repo` necesitan esquemas de URL distintos para
  la misma Postgres (`asyncpg` vs `psycopg`).

**Pendiente explícito:**
- **HTTPS / reverse proxy (Caddy)** — sección 11 del doc original, decisión
  abierta entre DuckDNS+Caddy y Cloudflare. No verificable en este entorno de
  desarrollo (necesita dominio real + IP pública para Let's Encrypt).
- CI/CD de deploy automático por SSH — hoy `docker compose up -d --build` se
  corre a mano.
- Backup (`pg_dump` periódico) y cron anti-inactividad de Oracle — ninguno
  configurado (dependen de tener la VM real).

## Decisiones tomadas durante la implementación (no solo diseño)

- **UUIDv7** en vez de v4 para todas las llaves primarias (mejor localidad de
  índice en Postgres) — vía puerto `IdGenerator` inyectable, nunca `uuid4()`
  directo en un caso de uso.
- **`bcrypt` directo, no `passlib`** — `passlib` está sin mantenimiento y no
  funciona con versiones actuales de `bcrypt` (encontrado corriendo los tests
  reales, no en la fase de diseño).
- **Subida por slice a través de la API** (no URLs prefirmadas directo a
  MinIO) — decisión de superficie de ataque mínima, no una regla absoluta de
  seguridad (ver sección 6 del doc de clean architecture para el
  razonamiento completo, incluida la autocrítica de una versión anterior de
  esa misma decisión).
- **Volumen Docker compartido temporal** (`dicom_shared`) fue reemplazado por
  MinIO — quedó documentado como parche interino y efectivamente se eliminó
  al implementar MinIO.
- Todo el desarrollo con **`uv`**, no `pip`/`venv` a mano — `.python-version`
  + `uv.lock` versionados en ambos repos de aplicación.
- **`server_default` en Alembic necesita `sa.text(...)`, no un string plano**:
  pasar `server_default="'{}'::jsonb"` como string produce SQL inválido
  (`'''{}''::jsonb'`, doble-quoteado) — SQLAlchemy lo trata como un valor
  literal a escapar, no como SQL crudo. La forma correcta es
  `server_default=sa.text("'{}'::jsonb")`. Encontrado corriendo la migración
  real contra Postgres, no en revisión de código.
- **Fixtures async `scope="session"` + `pytest-asyncio`**: un motor de
  SQLAlchemy de sesión completa (necesario para no recrear el contenedor de
  Postgres en cada test) quedaba atado al primer event loop que
  `pytest-asyncio` crea por test por defecto — el segundo test fallaba con
  `cannot perform operation: another operation is in progress`. Se resolvió
  fijando el *scope* del event loop a `"session"` en `pyproject.toml`
  (`api-repo`, único repo con tests async — `worker-repo` es síncrono de
  punta a punta y no tuvo este problema).
- **Errores dedicados por recurso, no reutilizados**: al implementar el
  cuestionario SUS, la primera versión reutilizó
  `SessionNotFoundError`/`SessionAccessDeniedError` para la autorización —
  autocorregido antes de terminar la rebanada a
  `SusQuestionnaireNotFoundError`/`SusQuestionnaireAccessDeniedError`
  dedicados, siguiendo el patrón ya establecido de un par de errores por tipo
  de recurso (`errors.py`).
- **Consentimiento informado, confirmado y cerrado**: se confirmó con el
  asesor/comité que sí se requiere para los participantes de las pruebas de
  usabilidad. Diseño: una sola vez por participante (no por sesión), no
  bloqueante (se registra, no impide usar la plataforma mientras no se
  defina enforcement), y sin versionar el texto del consentimiento (solo el
  hecho de haber aceptado y cuándo — el texto en sí vive fuera del backend).
  La idempotencia ("aceptar de nuevo no crea un segundo registro") se
  reforzó con `UNIQUE(user_id)` en el esquema, no solo en el caso de uso —
  verificado con dos aceptaciones reales sobre HTTP y una sola fila real en
  Postgres.
- **Celery real vía `start_worker`, no modo *eager***: para probar la
  orquestación completa sin levantar 3 procesos a mano, se usa
  `celery.contrib.testing.worker.start_worker` (utilidad de la propia
  librería Celery) apuntando `broker_url`/`result_backend` a un Redis real de
  `testcontainers` — el mensaje viaja de verdad por Redis, a diferencia de
  `task_always_eager=True` (que ejecutaría la tarea in-process, sin probar
  nada de la cola). Los `settings` globales del módulo (que
  `procesar_dicom_task` lee para construir sus adaptadores reales) se
  redirigen a los containers del test y se revierten al terminar.
- **Formato del volumen: NIfTI, no `.npz`** — se revisó `volume-renderer-ts`
  (el frontend) y se confirmó que ya lee NIfTI (`nifti-reader-js`), así que
  se cerró la decisión pendiente cambiando `worker-repo` (único que escribe
  el archivo; `api-repo` solo hace streaming de bytes, no le importa el
  formato) para serializar con `SimpleItkVolumeSerializer` (`sitk.WriteImage`
  a `.nii.gz`) en vez de `numpy.savez_compressed`. Se reusó SimpleITK — ya
  una dependencia para leer DICOM — en vez de agregar `nibabel` u otra
  librería nueva solo para escribir NIfTI. Verificado con la librería real
  del frontend, no solo con SimpleITK de vuelta: el `.nii.gz` descargado por
  HTTP real se parseó con `nifti-reader-js` (mismo paquete que usa
  `volume-renderer-ts`), confirmando `isNIFTI() === true` y `dims`/`pixDims`
  genuinamente distintos entre `preview` (`[4,4,2]`, spacing 4mm) y `full`
  (`[16,16,8]`, spacing 1mm) del mismo estudio.
- **TCIA inalcanzable desde este entorno, se usó una alternativa real
  equivalente**: al ir a agregar el test con un DICOM real de TCIA (pendiente
  desde el inicio), la API pública de TCIA dio timeout real (probado
  directamente, mientras que otros hosts externos sí respondían normal —
  no era una restricción general de red). En vez de depender de un fetch de
  red frágil en cada corrida de tests/CI, se usó una serie CT real de 5
  slices, des-identificada, ya incluida localmente por el propio paquete
  `pydicom` para sus pruebas (`pydicom.data`) — cumple el mismo requisito del
  documento original ("no datos propios de pacientes reales sin
  desidentificar"), sin la fragilidad de una dependencia de red externa.
- **Subida de `.raw`: dos gaps de informacion distintos, no uno** — un `.raw`
  no solo carece de metadata (dims/dtype/spacing, que el cliente ahora
  declara), el pipeline previo ademas solo sabia leer series DICOM
  (`sitk.ImageSeriesReader`). Se resolvio agregando un segundo camino de
  entrada completo en paralelo (`procesar_volumen_raw`, con su propio
  endpoint de confirmacion en `api-repo`) en vez de intentar generalizar el
  camino DICOM existente — mantiene cada camino simple y con su propia
  logica de validacion, compartiendo solo la parte realmente identica
  (subir resultado + registrar + marcar succeeded, extraida a
  `_finish_processing` en `celery_app.py`).
- **`value_range` opcional para `.raw`, en vez de min-max siempre**: min-max
  automatico es la eleccion correcta por defecto (no hay forma de saber si
  los valores tienen alguna escala fisica), pero tiene un problema real con
  datos que SI son HU real de rango ancho sin comprimir (ej. un `.raw` de
  16 bits, `int16`/`uint16`, con el rango completo aire-hueso de un CT):
  estirar 0-1 entre esos extremos aplasta el tejido de interes (angosto,
  -100 a 100 HU) en una franja minima de contraste -- el mismo problema
  "al reves" de aplicarle la ventana HU a datos que NO son HU (ver mas
  arriba, la decision original de NIfTI). Se agrego `domain/minmax.py:normalize_range`
  (misma formula clip+escala que `normalize_hounsfield`, nombre generico) y
  un `value_range` opcional en toda la cadena (schema de `api-repo` ->
  `ConfirmRawVolumeUpload` -> `TaskQueue.enqueue_raw_processing` -> tarea de
  Celery -> `_process_raw_volume`) -- sin el, sigue siendo min-max
  automatico (cero cambio de comportamiento para el caso ya probado).
  Verificado con valores conocidos (aire=-1000, tejido=0, hueso=1000): sin
  ventana declarada da `[0, 0.5, 1]`; con una ventana mas ancha
  (`[-2000,2000]`) da `[0.25, 0.5, 0.75]` -- genuinamente distinto, leyendo
  los pixeles reales del NIfTI resultante, no solo que el estudio llego a
  `ready`.
- **Imagen Docker vieja tras un reinicio de Docker Desktop**: la VM de WSL2
  que corre el motor de Docker se detuvo a mitad de un build (`docker
  compose up -d --build`) sin avisar (el comando igual reporto exit 0) --
  tras reiniciar Docker Desktop, `docker compose up -d` (sin `--build`) NO
  recreo los contenedores aunque el codigo fuente habia cambiado, dejandolos
  corriendo con la imagen vieja silenciosamente (sin ningun error visible,
  el endpoint nuevo simplemente devolvia 404). Se detecto comparando
  `/openapi.json` real contra las rutas esperadas, no asumiendo que "build
  exitoso" implicaba "contenedor actualizado". Se resolvio con
  `docker compose build --no-cache` + `up -d --force-recreate`.
- **Estudios visibles para todos, no solo para el dueno**: la implementacion
  inicial de `GET /estudios`/`GET /estudios/{id}`/`GET
  /estudios/{id}/volumen`/`POST /estudios/{id}/sesiones` filtraba por
  dueno/rol (estudiante ve los suyos, profesor/admin ven todos) -- un
  default heredado de como se diseño `GetStudy` originalmente, aplicado sin
  cuestionarlo tambien a la lista y al resto de endpoints de lectura. Se
  corrigio a peticion explicita: Axial es una biblioteca compartida
  (datasets abiertos/sinteticos, no datos reales de pacientes de terceros,
  seccion 9/21 del documento original), no un sistema de documentos
  personales -- filtrar por dueno nunca modelo correctamente el caso de uso
  real. Los endpoints de **subida** (`PUT`, `confirmar-subida[-raw]`) y las
  operaciones sobre una **sesion ya abierta** (terminarla, registrar
  interacciones) siguen restringidos al dueño/a quien abrio la sesion --
  son dos categorias de autorizacion distintas ("¿puedo ver/usar esto?" vs.
  "¿puedo modificar esto que es mio?"), solo la primera cambio. Verificado
  con un usuario nuevo (que nunca subio nada) consultando/descargando/
  abriendo sesion en un estudio real subido por otra cuenta, contra el
  stack reconstruido.

```bash
# clonar los 3 repos como hermanos, luego:
cd infra-repo
cp .env.example .env   # editar con contraseñas reales
docker compose up -d --build
curl http://localhost:8000/health
```

Ver los READMEs de cada repo para el detalle de qué se probó manualmente y
cómo reproducirlo.
