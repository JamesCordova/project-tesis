# Estado de implementación — Axial (snapshot)

> Este documento registra **qué existe y está verificado de verdad** frente a
> lo diseñado en `arquitectura-backend-ct-volumetrico.md` y
> `arquitectura-backend-clean-architecture.md`. Esos dos documentos son de
> diseño/discusión; este es un corte de estado — se desactualiza con cada
> sesión de trabajo, no se mantiene línea por línea.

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
- `PUT /estudios/{id}/archivos/{filename}` → sube un slice DICOM a MinIO en
  streaming (nunca carga el archivo completo en RAM).
- `POST /estudios/{id}/confirmar-subida` `{filenames}` → verifica contra
  MinIO real que cada archivo existe, encola `procesar_dicom` en Redis.
- `GET /estudios/{id}` → estado actual (`pending`/`processing`/`ready`/`failed`)
  **con progreso granular** (`stage`: `downloading_dicom`→`processing`→
  `uploading_result`→`done`; `progress_percent`: 0→10→40→70-95→100),
  actualizado por `worker-repo` entre pasos del pipeline, no solo al
  empezar/terminar. Con autorización (dueño o profesor/admin; 403 para otros).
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
- 133 tests automatizados: unit con fakes + API con `TestClient` + **22 de
  integración con `testcontainers`** (Postgres/MinIO reales, efímeros,
  automáticos en cada corrida) cubriendo los 9 adaptadores de infraestructura
  al 100% (`SqlAlchemyUserRepository`, `SqlAlchemyStudyRepository`,
  `SqlAlchemyVolumeRepository`, `SqlAlchemyProcessingTaskRepository`,
  `SqlAlchemySessionRepository`, `SqlAlchemyInteractionRepository`,
  `SqlAlchemySusRepository`, `SqlAlchemyConsentRepository`,
  `MinioObjectStorage`) — antes solo se verificaban a mano. 96% cobertura
  total en el job rápido (sin Docker), `ruff` limpio, CI con 4 jobs (`fast`,
  `integration`, `migrations`, `docker-build`).

**Pendiente explícito:** ninguno.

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
- Refleja el progreso en Postgres: `studies.status` + `processing_tasks`
  (`start_processing`/`mark_succeeded`/`mark_failed`, con `attempt_number` y
  `error_message` real en caso de fallo), **más `update_progress` entre cada
  paso del pipeline** (`downloading_dicom` 10% → `processing` 40% →
  `uploading_result` 70-95% → `done` 100%) — verificado con polling real
  desde `api-repo` capturando la secuencia completa en vivo, sin forzar nada.
- `Dockerfile` con `libgomp1` (dependencia de sistema de SimpleITK, sin la
  cual falla al importar — encontrado construyendo la imagen real, no algo
  documentado de antemano).
- 26 tests automatizados: unit (funciones puras + adaptador SimpleITK real
  contra una serie DICOM sintética + orquestación de la tarea con fakes) +
  **9 de integración con `testcontainers`** (Postgres/MinIO/**Redis** reales)
  cubriendo `PostgresStudyStatusRepository` (incluido `update_progress`),
  `PostgresVolumeRepository`, `MinioObjectStorage`
  (`upload_from`/`download_to`) — antes solo se verificaban a mano — y **la
  orquestación completa de Celery**: `procesar_dicom_task` encolada de
  verdad vía Redis real (broker + backend, `testcontainers`), consumida por
  un worker de Celery real (`celery.contrib.testing.worker.start_worker`,
  sin modo *eager*), que a su vez habla con Postgres/MinIO reales — cierra el
  último gap que quedaba "solo verificado a mano". `celery_app.py` pasó a
  100% de cobertura. `ruff` limpio, CI con 3 jobs (`fast`, `integration`,
  `docker-build`).
- **Test contra un DICOM real** (`tests/unit/test_real_dicom_series.py`): una
  serie CT real de 5 slices, des-identificada, incluida localmente por el
  propio paquete `pydicom` (`pydicom.data`, sin red) — no TCIA
  específicamente (inalcanzable desde este entorno, ver "Decisiones
  tomadas"), pero cumple lo mismo que pedía el pendiente: datos DICOM reales,
  no inventados. Verifica el rescale HU exacto contra los tags reales del
  archivo, el spacing real, y que el pipeline completo corre sobre datos
  reales.

**Pendiente explícito:** ninguno.

## `volume-renderer-ts` — frontend de visualización volumétrica

**Estado**: repo propio (`github.com/JamesCordova/volume-renderer-ts`), en su
commit inicial — un port a TypeScript del render de Three.js de
`Donitzo/three.js-volume-renderer` (incluido como submódulo de referencia,
`volume-renderer`, sin tocar). Hoy es una demo standalone que carga muestras
NIfTI locales (`public/nifti_samples/*.nii.gz`) — **sin ninguna integración
con el backend todavía**: sin `fetch` al API, sin auth, sin consumir
sesiones/interacciones/SUS/consentimiento.

**Implementado y verificado:** nada del lado de integración backend↔frontend
— el trabajo hecho esta sesión fue del lado del backend (cerrar la decisión
de formato de volumen a NIfTI, ver `worker-repo`), no tocar este repo.

**Pendiente explícito:**
- Toda la integración con `api-repo`: login/registro, descargar el volumen
  real vía `GET /estudios/{id}/volumen` (en vez de las muestras locales),
  LOD (elegir `preview`/`full`), sesiones/interacciones (instrumentar la UI
  para emitir eventos reales), cuestionario SUS y consentimiento informado
  como pantallas reales.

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

```bash
# clonar los 3 repos como hermanos, luego:
cd infra-repo
cp .env.example .env   # editar con contraseñas reales
docker compose up -d --build
curl http://localhost:8000/health
```

Ver los READMEs de cada repo para el detalle de qué se probó manualmente y
cómo reproducirlo.
