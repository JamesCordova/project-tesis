# Estado de implementación — Axial (snapshot)

> Este documento registra **qué existe y está verificado de verdad** frente a
> lo diseñado en `arquitectura-backend-ct-volumetrico.md` y
> `arquitectura-backend-clean-architecture.md`. Esos dos documentos son de
> diseño/discusión; este es un corte de estado — se desactualiza con cada
> sesión de trabajo, no se mantiene línea por línea.

## Resumen ejecutivo

Existen 3 repos (`api-repo`, `worker-repo`, `infra-repo`, todos con remoto en
`github.com/JamesCordova/`). El flujo completo **subir estudio → procesar →
consultar estado → descargar volumen** funciona de punta a punta, verificado
levantando el stack completo con `docker compose up -d --build` en
`infra-repo` (Postgres + Redis + MinIO + worker + api, los 5 servicios reales,
no mocks) y haciendo requests HTTP reales contra él.

## `api-repo` — Clean Architecture, FastAPI

**Implementado y verificado:**
- Auth: `POST /auth/registro`, `POST /auth/login`, `GET /auth/me` (JWT +
  bcrypt + UUIDv7).
- `POST /estudios` `{name}` → crea `Study` en Postgres.
- `PUT /estudios/{id}/archivos/{filename}` → sube un slice DICOM a MinIO en
  streaming (nunca carga el archivo completo en RAM).
- `POST /estudios/{id}/confirmar-subida` `{filenames}` → verifica contra
  MinIO real que cada archivo existe, encola `procesar_dicom` en Redis.
- `GET /estudios/{id}` → estado actual (`pending`/`processing`/`ready`/`failed`),
  con autorización (dueño o profesor/admin; 403 para otros).
- `GET /estudios/{id}/volumen?detail_level=preview|full` → proxy de streaming
  del resultado desde MinIO (nunca expone MinIO directo); 409 si aún no está
  listo, 422 si `detail_level` es inválido.
- `/health`, `/health/ready` (liveness/readiness reales, con chequeo a
  Postgres).
- Alembic con 4 migraciones aplicadas (`users`, `studies`, `processing_tasks`,
  `volumes`) — única fuente de verdad del esquema, en dev y producción por
  igual.
- `Dockerfile` multi-stage con `uv`; imagen construida y corrida contra
  Postgres/Redis/MinIO reales en contenedores separados.
- 43 tests automatizados (unit con fakes + API con `TestClient`), 88%+
  cobertura, `ruff` limpio, CI en GitHub Actions (tests + migraciones +
  build de imagen Docker).

**Pendiente explícito:**
- `tests/integration/` con testcontainers contra Postgres/MinIO reales — hoy
  esas rutas solo se verificaron manualmente, no están automatizadas.
- Soporte de `Range` HTTP en la descarga del volumen (renderizado progresivo).
- Endpoint `record_interaction` / interacciones de usuario (sección 9/21 del
  doc original) — no existe.
- Cuestionario SUS (`sus_questionnaires`/`sus_responses`) — no existe.
- Consentimiento informado — no existe (pendiente de confirmar con el comité
  de ética, sección 20 del doc original).

## `worker-repo` — Celery, procesamiento DICOM

**Implementado y verificado:**
- Pipeline: cargar serie DICOM (SimpleITK) → normalizar Hounsfield units
  (función pura en `domain/`) → resamplear a espaciado isotrópico, **una vez
  por nivel de detalle (LOD)**. Por defecto genera `preview` (4mm de
  espaciado) y `full` (1mm) a partir del mismo volumen normalizado — la carga
  y normalización (el costo mayor) se hacen una sola vez.
- Descarga los archivos desde MinIO (mismas *keys* que subió `api-repo`) a un
  directorio temporal que se autolimpia.
- Sube **cada nivel de detalle** (`.npz` de numpy — **no** es la decisión
  final de formato, ver pendientes) de vuelta a MinIO por separado y registra
  una fila en `volumes` por cada uno; si algo falla a mitad, no queda ninguna
  fila registrada a medias (las subidas se completan todas antes de tocar
  Postgres).
- Refleja el progreso en Postgres: `studies.status` + `processing_tasks`
  (`start_processing`/`mark_succeeded`/`mark_failed`, con `attempt_number` y
  `error_message` real en caso de fallo).
- `Dockerfile` con `libgomp1` (dependencia de sistema de SimpleITK, sin la
  cual falla al importar — encontrado construyendo la imagen real, no algo
  documentado de antemano).
- 11 tests automatizados (funciones puras + adaptador real contra una serie
  DICOM sintética generada con `pydicom` + orquestación de la tarea con
  fakes), `ruff` limpio, CI con build de imagen Docker.

**Pendiente explícito:**
- El formato de serialización del volumen (`.npz`) es una decisión de
  conveniencia para probar el mecanismo completo, no la decisión final
  (NRRD/NIfTI/binario propio siguen abiertos, dependen de la elección de
  frontend — sección 20 del doc original).
- Progreso granular (`stage`/`progress_percent`) durante el procesamiento —
  hoy solo hay estados binarios por tabla, no un porcentaje.
- Test de integración con un DICOM real de un dataset abierto (TCIA) — hoy
  solo se prueba contra una serie sintética con valores conocidos.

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

## Cómo verificar el estado actual

```bash
# clonar los 3 repos como hermanos, luego:
cd infra-repo
cp .env.example .env   # editar con contraseñas reales
docker compose up -d --build
curl http://localhost:8000/health
```

Ver los READMEs de cada repo para el detalle de qué se probó manualmente y
cómo reproducirlo.
