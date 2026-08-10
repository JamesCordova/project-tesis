# Backend — Clean Architecture, pruebas y CI/CD (propuesta de arranque)

> Complementa a [`arquitectura-backend-ct-volumetrico.md`](./arquitectura-backend-ct-volumetrico.md). Ese documento resuelve bien la infraestructura (dónde corren las cosas); este documento resuelve **cómo se organiza el código por dentro** de `api-repo` y `worker-repo`, y cómo dejar pruebas + CI/CD funcionando desde el commit inicial, no como añadido posterior.

## 0. Puntos débiles detectados en el documento original

No invalidan las decisiones tomadas — son huecos que conviene cerrar antes de escribir la primera línea de código de negocio.

1. **No hay una arquitectura interna definida.** El documento resuelve infraestructura (contenedores, red, hosting) pero no cómo se organiza el código de la API/worker por dentro. Sin una capa de dominio explícita, la tentación natural es meter la lógica de negocio (reglas de qué es un estudio válido, cuándo se puede reprocesar, etc.) directamente en los endpoints de FastAPI y en las tareas de Celery. Resultado: lógica de negocio acoplada al framework, difícil de testear sin levantar FastAPI/Celery/Postgres reales, y difícil de mover si un día cambia MinIO por S3 real o Celery por RQ.
2. **El dilema del "código compartido" (sección 8) es síntoma de lo anterior.** Si `api-repo` y `worker-repo` solo comparten *contratos* (entidades de dominio + interfaces), el problema de "duplicar Pydantic o usar submodule" se vuelve mucho más pequeño: lo único que cruza la frontera entre servicios es el payload de la tarea encolada (un dict serializable), no clases con lógica.
3. **`/health` es demasiado ingenuo.** Devolver `{"status": "ok"}` sin comprobar Postgres/Redis/MinIO da falsos verdes: el cron de la sección 12 mantendría la VM "viva" ante Oracle aunque la base de datos esté caída. Conviene separar *liveness* (¿el proceso responde?) de *readiness* (¿puede atender tráfico real?).
4. **Sección 8: el deploy sigue siendo manual** (`git pull` + `docker-compose up -d --build` a mano o por script ad-hoc). Es coherente con la decisión de no usar registro de contenedores, pero nada impide automatizar *ese mismo paso* desde CI — se puede tener CD sin necesitar un registro de imágenes.
5. **No se menciona gestión de configuración por entorno** (test/dev/prod). Sin esto, las pruebas de integración terminan apuntando por accidente a credenciales reales o exigiendo la VM de Oracle para correr. → Resuelto en la sección 2: `Settings` tipado con `pydantic-settings`, un `.env` real por contexto (nunca versionado salvo `.env.example`/`.env.test` con valores dummy), y las pruebas de integración construyendo `Settings` en runtime a partir de los puertos que asigna testcontainers, sin necesitar ningún `.env` fijo.
6. **Cobertura de pruebas de infraestructura**: la sección 18 cubre bien dominio, API y worker-en-modo-eager, pero no dice cómo probar los adaptadores reales (repositorio Postgres, storage MinIO) sin depender de la VM de producción. Ahí es donde entran *testcontainers*.
7. **Subida de archivos grandes sin resolver** (queda explícitamente pendiente en la sección 20 del documento original: "límites de tamaño de subida"). Un estudio DICOM sin comprimir puede pesar varios GB; subir eso en un solo request sin chunking, o mandarlo directo a MinIO exponiendo su puerto, o dejarlo a un `.env`/reverse-proxy sin ajustar, son las tres formas de resolverlo mal. → Resuelto en la sección 6, con chunking a través de la API que mantiene intacto el aislamiento de red de la sección 10.

Todo lo anterior se resuelve con **Clean Architecture / Ports & Adapters**, sin contradecir ninguna decisión de infraestructura ya tomada.

## 1. Capas (aplican igual a `api-repo` y `worker-repo`)

```
domain/           # Entidades + reglas de negocio puras. Cero imports de FastAPI, SQLAlchemy, Celery, boto3.
application/      # Casos de uso (orquestan domain + puertos). Cero imports de framework.
ports/            # Interfaces (Protocol/ABC) que application declara y necesita: repos, storage, cola, hasher, tokens.
infrastructure/   # Adaptadores concretos: SQLAlchemy, Celery, MinIO/S3, python-jose, bcrypt.
interfaces/       # Entrada: routers FastAPI (api-repo) o tareas Celery (worker-repo). Delegan al caso de uso.
```

Regla de dependencia (la única regla que importa): **las capas internas nunca importan las externas**.
`interfaces` → `application` → `domain`. `infrastructure` implementa `ports` (que vive junto a `application`) y también apunta hacia `domain`. Nada en `domain`/`application` sabe que existe FastAPI, SQLAlchemy o Celery.

### 1.1 `api-repo/`

```
api-repo/
├── src/
│   ├── domain/
│   │   ├── entities.py        # Study, Volume, User, ProcessingTask, Session, SusQuestionnaire (dataclasses)
│   │   └── value_objects.py   # StudyStatus, Role, DetailLevel (enums), reglas simples (p.ej. transición de estado válida)
│   ├── application/
│   │   ├── ports/
│   │   │   ├── study_repository.py      # Protocol: get, save, list_by_user...
│   │   │   ├── user_repository.py
│   │   │   ├── object_storage.py        # Protocol: put(path, bytes), get_presigned_url(path)
│   │   │   ├── task_queue.py            # Protocol: enqueue_processing(study_id)
│   │   │   ├── password_hasher.py
│   │   │   └── token_service.py
│   │   └── use_cases/
│   │       ├── register_user.py
│   │       ├── login_user.py
│   │       ├── upload_study.py          # guarda archivo, crea Study, llama task_queue.enqueue_processing
│   │       ├── get_volume.py
│   │       ├── record_interaction.py
│   │       └── submit_sus_response.py
│   ├── infrastructure/
│   │   ├── db/
│   │   │   ├── models.py                # tablas SQLAlchemy (mapean a domain, no lo reemplazan)
│   │   │   └── sqlalchemy_study_repository.py
│   │   ├── storage/minio_object_storage.py
│   │   ├── queue/celery_task_queue.py   # implementa TaskQueue enviando mensajes a Redis, sin conocer SimpleITK
│   │   ├── security/bcrypt_password_hasher.py
│   │   └── security/jose_token_service.py
│   └── interfaces/
│       └── api/
│           ├── main.py                  # crea app, wiring de dependencias (composition root)
│           ├── deps.py                  # Depends() que instancian casos de uso con adaptadores reales
│           ├── schemas/                 # Pydantic *solo aquí* (request/response), separado del dominio
│           └── routers/
│               ├── auth.py
│               ├── studies.py
│               ├── volumes.py
│               ├── sus.py
│               └── health.py
├── tests/
│   ├── unit/            # domain + application, con fakes en memoria
│   ├── integration/     # infrastructure real vía testcontainers
│   └── api/             # TestClient + adaptadores fake inyectados
└── pyproject.toml
```

### 1.2 `worker-repo/`

```
worker-repo/
├── src/
│   ├── domain/                 # idéntico conceptualmente a api-repo (ver "kernel compartido" abajo)
│   ├── application/
│   │   ├── ports/
│   │   │   └── dicom_processor.py   # Protocol: load(path) -> RawVolume; normalize(); resample()
│   │   └── use_cases/
│   │       └── process_dicom_study.py   # orquesta: leer DICOM -> normalizar -> resamplear -> generar LOD -> subir a storage -> actualizar estado
│   ├── infrastructure/
│   │   ├── dicom/simpleitk_processor.py  # implementa DicomProcessor con SimpleITK/pydicom
│   │   ├── storage/minio_object_storage.py   # mismo contrato que en api-repo
│   │   └── db/sqlalchemy_study_repository.py
│   └── interfaces/
│       └── tasks/
│           └── celery_app.py            # @app.task procesar_dicom(study_id) -> llama al caso de uso
├── tests/
│   ├── unit/          # normalización HU, resampling, con arrays numpy sintéticos — sin Celery, sin Redis
│   ├── integration/   # SimpleITK real contra un DICOM de muestra pequeño (fixture)
│   └── tasks/         # Celery en modo eager (CELERY_TASK_ALWAYS_EAGER=True)
└── pyproject.toml
```

### 1.3 Qué cruza la frontera entre servicios (resuelve el dilema de la sección 8)

- **API → cola**: un mensaje con forma `{"study_id": "<uuid>", "attempt": 1}` — un dict serializable, no una clase Pydantic compartida.
- **API y worker → Postgres**: cada uno puede tener su propio modelo SQLAlchemy si se prefiere evitar dependencia compartida por completo; si se opta por compartir, lo mínimo que vale la pena poner en un `shared-kernel` (submodule pequeño) son **solo `domain/entities.py` y `domain/value_objects.py`** (dataclasses puras, sin Pydantic ni SQLAlchemy) — no todo el paquete de schemas. Esto reduce drásticamente la superficie que el submodule necesita sincronizar, y ninguno de los dos servicios queda atado a detalles de framework del otro.
- **Decisión recomendada para el alcance de tesis**: duplicar manualmente `domain/` (son ~50-100 líneas de dataclasses, cambian poco) y saltarse el submodule. Es la opción de menor fricción cognitiva para defender en la sustentación, y el costo de mantenerlas sincronizadas es bajo precisamente porque el dominio es estable.

### 1.4 `/health` corregido (cierra el punto débil #3)

```python
# interfaces/api/routers/health.py
@router.get("/health")
def liveness():
    return {"status": "ok"}

@router.get("/health/ready")
async def readiness(db=Depends(get_db), redis=Depends(get_redis)):
    checks = {"db": False, "redis": False}
    try:
        await db.execute("SELECT 1"); checks["db"] = True
    except Exception:
        logging.exception("readiness: db check failed")
    try:
        redis.ping(); checks["redis"] = True
    except Exception:
        logging.exception("readiness: redis check failed")
    ok = all(checks.values())
    return JSONResponse(status_code=200 if ok else 503, content=checks)
```

El cron anti-inactividad de la sección 12 sigue pegándole a `/health` (liveness, siempre barato); un monitor externo (UptimeRobot) puede además vigilar `/health/ready` para alertar de verdad si algo interno está roto.

## 2. Gestión de configuración por entorno (cierra el punto débil #5)

**Problema que resuelve**: sin esto, correr `pytest tests/integration` en una laptop apunta por accidente a credenciales reales, o las pruebas en CI necesitan la VM de Oracle para existir — justo el acoplamiento que Clean Architecture busca evitar.

### 2.1 `Settings` tipado con `pydantic-settings`

Un único punto de entrada a la configuración, en `infrastructure/` (no en `domain`/`application`, que no deben saber que existen variables de entorno):

```python
# infrastructure/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "dev"          # dev | test | prod
    database_url: str
    redis_url: str
    minio_endpoint: str
    minio_access_key: str
    minio_secret_key: str
    jwt_secret: str
    jwt_expire_minutes: int = 60 * 24

settings = Settings()   # se instancia una sola vez, importado desde deps.py / celery_app.py
```

Con `extra="ignore"` y valores sin default para los campos sensibles, si falta una variable requerida el proceso falla al arrancar con un error claro (`ValidationError`) en vez de fallar más tarde en un `None.something()` a mitad de un request.

### 2.2 Un archivo de entorno por contexto, ninguno real versionado

```
api-repo/
├── .env.example     # versionado en git — placeholders, documenta qué variables existen
├── .env              # real, gitignored — usado en desarrollo local
└── .env.test         # real pero con valores dummy fijos (no secretos) — sí puede versionarse
```

```
# .env.example (versionado)
ENVIRONMENT=dev
DATABASE_URL=postgresql+asyncpg://app:changeme@localhost:5432/ct_visualizacion
REDIS_URL=redis://localhost:6379/0
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=changeme
MINIO_SECRET_KEY=changeme
JWT_SECRET=changeme
```

`.env.test` sí puede vivir en el repo porque no apunta a nada real ni contiene secretos de verdad — apunta a los contenedores efímeros que levanta la propia suite de pruebas.

### 2.3 Cómo lo usa cada nivel de prueba (evita el acoplamiento)

- **`tests/unit`** (dominio + casos de uso con fakes): **no cargan `Settings` en absoluto**. Los fakes no necesitan `DATABASE_URL` ni nada — es justamente la prueba de que esa capa no depende de configuración externa.
- **`tests/integration`**: no leen `.env.test` para host/puerto de Postgres/Redis/MinIO — **testcontainers los asigna en puertos aleatorios en tiempo de ejecución**, así que el fixture de pytest construye el `Settings` con esos valores dinámicos:

```python
# tests/integration/conftest.py
@pytest.fixture(scope="session")
def settings(postgres_container, redis_container, minio_container):
    return Settings(
        database_url=postgres_container.get_connection_url(),
        redis_url=f"redis://{redis_container.get_container_host_ip()}:{redis_container.get_exposed_port(6379)}/0",
        minio_endpoint=minio_container.get_config()["endpoint"],
        minio_access_key="minioadmin", minio_secret_key="minioadmin",
        jwt_secret="test-secret",
    )
```

  Esto es clave: nunca hace falta un `.env` "de integración" con host/puerto fijos, que se rompería en cuanto dos jobs de CI corrieran en paralelo.
- **`tests/api`** (TestClient + fakes inyectados): tampoco necesita `Settings` real — los adaptadores se inyectan directamente vía `app.dependency_overrides`, sin pasar por `infrastructure/config.py`.
- **CI (`fast` job)**: no necesita ningún `.env` — corre `tests/unit` y `tests/api`, ninguno de los dos toca `Settings`.
- **CI (`integration` job)**: tampoco necesita secrets de GitHub Actions — todo sale de testcontainers en el momento.
- **Producción (Oracle)**: el único `.env` real vive en `infra-repo` (ya lo define la sección 8 del documento original — `env_file: .env`, gitignored), con los valores de verdad de Postgres/Redis/MinIO/JWT de la VM.

### 2.4 Resultado

Ningún nivel de prueba necesita la VM de Oracle ni credenciales reales para correr — de laptop a CI el comportamiento es idéntico, y el único lugar con secretos reales es el `.env` de producción en `infra-repo`, fuera de git.

## 3. Pruebas — pirámide concreta por capa

| Capa | Qué se prueba | Cómo | Velocidad |
|---|---|---|---|
| `domain` | Reglas puras (transiciones de estado válidas de `Study`, cálculo de shape/spacing esperado) | `pytest` puro, sin mocks | Milisegundos |
| `application` (casos de uso) | Orquestación: ¿`upload_study` crea el estudio y encola la tarea?, ¿`login_user` rechaza password incorrecto? | Fakes en memoria (`FakeStudyRepository`, `FakeTaskQueue`) implementando los `Protocol` de `ports/` | Milisegundos, sin red |
| `infrastructure` | ¿El adaptador real cumple el contrato del puerto? (`SqlAlchemyStudyRepository`, `MinioObjectStorage`) | **testcontainers** (Postgres/MinIO/Redis efímeros en Docker, se levantan y destruyen solos en CI) | Segundos |
| `interfaces/api` | HTTP: status codes, validación Pydantic, JWT en headers | `TestClient` de FastAPI + adaptadores fake inyectados vía `app.dependency_overrides` | Milisegundos |
| Worker end-to-end | Pipeline completo con un DICOM de muestra pequeño | `CELERY_TASK_ALWAYS_EAGER=True` + fixture de datos reales pequeños | Segundos |
| E2E | Flujo completo usuario sube → ve volumen | Playwright (pendiente de frontend, sección 20 del doc original) | Minutos, no crítico |

**Por qué importa la separación application/infrastructure**: los casos de uso (la lógica de negocio real de la tesis) se prueban sin Docker, sin red, en milisegundos — eso es lo que hace que las pruebas se corran en cada guardado de archivo sin fricción. Las pruebas con testcontainers solo verifican que el adaptador "no mintió" sobre implementar el contrato — se corren menos veces pero igual en cada push via CI.

## 4. CI — dos velocidades, no un solo job monolítico

```yaml
# api-repo/.github/workflows/ci.yml
name: CI
on: [push, pull_request]

jobs:
  fast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: ruff check .
      - run: mypy src
      - run: pytest tests/unit tests/api --cov=src --cov-report=xml --cov-fail-under=80

  integration:
    runs-on: ubuntu-latest
    needs: fast
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: pytest tests/integration
        env:
          TESTCONTAINERS_RYUK_DISABLED: "true"   # runner de GH Actions ya limpia containers al final
```

- `fast` corre en cada push/PR, sin dependencias externas — feedback en segundos.
- `integration` levanta sus propios contenedores efímeros vía testcontainers (no requiere `services:` de GitHub Actions, más portable si algún día se corre localmente también).
- Umbral de cobertura (`--cov-fail-under=80`) solo sobre `domain`+`application` tiene sentido exigirlo alto; `infrastructure` puede tener menos por ser más difícil/caro de cubrir al 100%. Ajustar el `--cov` a `src/domain src/application` si se quiere ser estricto solo ahí.

Mismo patrón (`fast` + `integration`) en `worker-repo`, cambiando `tests/api` por `tests/tasks` (Celery eager).

## 5. CD — automatizar el deploy sin necesitar registro de contenedores

La sección 8 del documento original descarta correctamente un registro de imágenes para el alcance de una tesis, pero eso no obliga a que el deploy sea manual. Se puede automatizar el mismo paso (`git pull` + `docker-compose up -d --build`) por SSH desde GitHub Actions, disparado solo cuando `ci.yml` pasó en `main`:

```yaml
# infra-repo/.github/workflows/deploy.yml
name: Deploy
on:
  workflow_run:
    workflows: ["CI"]          # se dispara cuando ci.yml de api-repo/worker-repo termina ok
    types: [completed]
    branches: [main]

jobs:
  deploy:
    if: ${{ github.event.workflow_run.conclusion == 'success' }}
    runs-on: ubuntu-latest
    steps:
      - name: Deploy vía SSH
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.ORACLE_HOST }}
          username: ${{ secrets.ORACLE_USER }}
          key: ${{ secrets.ORACLE_SSH_KEY }}
          script: |
            cd ~/api-repo && git pull
            cd ~/worker-repo && git pull
            cd ~/infra-repo && docker compose up -d --build
            sleep 5
            curl -sf http://localhost:8000/health || exit 1
```

- El `curl` final es un smoke test mínimo: si `/health` no responde tras el rebuild, el job de GitHub Actions queda en rojo — visible sin tener que entrar a la VM a revisar.
- La clave SSH privada vive solo como secret de GitHub Actions, nunca en el repo.
- Nota práctica: `workflow_run` cruzando repos (`api-repo`/`worker-repo` → `infra-repo`) requiere que `infra-repo` sea el que dispare, o usar `repository_dispatch` desde cada repo hacia `infra-repo`. Para el alcance de una tesis, la alternativa más simple es directamente un workflow de deploy dentro de cada uno de `api-repo`/`worker-repo` que haga el mismo SSH+pull+rebuild al final de su propio `ci.yml` (`needs: [fast, integration]`), sin depender de disparar entre repos.

## 6. Manejo de archivos grandes (~5GB) — subida, progreso y descarga (cierra el punto débil #7)

### 6.1 Opción evaluada: URLs prefirmadas directo a MinIO

La opción "estándar de industria" es que el navegador suba directo a MinIO con URLs prefirmadas, sin que la API toque los bytes. **No es que rompa un invariante de la sección 10 de forma absoluta** — la sección 11 ya cambia el modelo a "solo Caddy recibe tráfico público"; si MinIO se pusiera detrás de un segundo `site` en ese mismo Caddy, seguiría siendo cierto que solo un componente tiene la puerta pública. La objeción real es más modesta y honesta: es un **trade-off de superficie de ataque**, no una regla rota. El parser HTTP de la API (rutas acotadas, Pydantic validando cada campo, JWT en cada request) es una superficie bastante más chica y auditable que exponer el protocolo S3 completo de MinIO a internet, aunque sea detrás de un proxy — y el argumento de "los bytes cruzan la red dos veces" pesa poco de todos modos, porque el tramo API→MinIO es red interna de Docker en el mismo hardware (todo vive en un solo VM, sección 3), prácticamente velocidad de loopback.

**Decisión (trade-off, no verdad absoluta)**: para el contexto de esta tesis — dataset abierto de tamaño moderado, VM con recursos generosos (4 CPU / 24GB RAM Always Free) donde ese tramo interno no es cuello de botella real, y valor narrativo de poder decir en la defensa "todo el tráfico externo entra por un único punto auditable" — se prefiere que la subida pase por la API. Es una preferencia de superficie mínima y consistencia con el resto del sistema, no una necesidad técnica dura.

### 6.2 Decisión: subida por slice a través de la API (sin protocolo de chunking inventado)

El dataset real (series DICOM de fuentes abiertas tipo TCIA, sección 14 del documento original) **ya viene fragmentado en cientos de archivos de slice** de cientos de KB a pocos MB cada uno. Eso es chunking gratis, dado por el formato — no hay que inventar nada:

```
1. Frontend → API:  POST /estudios  {nombre, dataset_id}  →  Study(status="pending")
2. Frontend → API:  por cada slice, en paralelo con concurrencia limitada (ej. 4-6 a la vez):
                     PUT /estudios/{id}/archivos/{filename}
                     (FastAPI recibe el UploadFile — Starlette ya lo escribe a un
                      SpooledTemporaryFile, nunca carga el archivo completo en RAM)
3. API:             lee el slice recibido en streaming y lo escribe a MinIO con
                     put_object usando el cliente S3 del lado del servidor —
                     MinIO sigue sin exponerse, la API es la única con credenciales
4. Frontend → API:  POST /estudios/{id}/confirmar-subida  (cuando todos los
                     archivos fueron confirmados)
5. API:             verifica contra MinIO (vía su credencial interna) que los objetos
                     existen con el tamaño esperado → status="uploaded" → encola tarea
6. Worker:          lee de MinIO (red interna) y procesa como ya definido
```

Si un slice falla, se reintenta solo ese — resiliencia natural, sin necesidad de un protocolo de resumable-upload por offsets.

**Autocrítica — qué NO construir todavía**: la primera versión de este documento proponía además un protocolo tipo `tus.io` (chunking por offsets) para el caso hipotético de "un archivo único de varios GB sin fragmentar". Es sobre-ingeniería para el alcance real: los datasets abiertos candidatos vienen en slices, no como un blob monolítico. Construir ese protocolo ahora es esfuerzo y superficie de bugs por un caso que probablemente no ocurra. **Queda como extensión documentada, no como trabajo del primer sprint** — si en la práctica aparece un dataset que sí venga como un solo archivo grande (ej. un NIfTI ya convertido), se evalúa entonces, no antes.

### 6.3 Por qué esto no reintroduce el bloqueo que motivó separar el worker

FastAPI/Starlette maneja la subida de forma **asíncrona no bloqueante**: mientras espera bytes de la red para un upload, el event loop queda libre para atender otras requests — el riesgo real no es "un upload lento existe", sino hacer trabajo *síncrono pesado* (leer con SimpleITK, resamplear) dentro del mismo proceso, y eso sigue estrictamente en el worker, sin cambios. Cada request de subida es, además, pequeña (un slice o un chunk de pocos MB), así que ni siquiera hay una sola conexión larga que monopolice un worker de uvicorn — hay muchas conexiones cortas.

### 6.4 Ajuste que sí aplica al reverse proxy

A diferencia de la idea descartada en 6.1, aquí Caddy **sí** necesita ajustarse, pero de forma acotada: el límite de tamaño de body debe cubrir el chunk/slice más grande esperado (no los 5GB totales), y el timeout de request debe tolerar redes lentas para ese tamaño de chunk — nada exótico:

```
tu-tesis.duckdns.org {
    reverse_proxy api:8000 {
        transport http {
            read_timeout 120s
        }
    }
    request_body {
        max_size 32MB   # cubre el chunk/slice más grande, no el estudio completo
    }
}
```

Esto cierra formalmente el pendiente de la sección 20 ("límites de tamaño de subida FastAPI + reverse proxy") sin necesitar exponer MinIO.

### 6.5 Progreso: dos fases distintas, dos mecanismos distintos

- **Progreso de subida**: el navegador ya lo sabe sin preguntarle a nadie (evento nativo `onprogress` del `XMLHttpRequest`, o `fetch` con `ReadableStream` del body) — no requiere polling ni backend. El frontend agrega el progreso de N subidas paralelas hacia la API (uno por slice/chunk) para una sola barra: `archivos_confirmados / archivos_totales`.
- **Progreso de procesamiento** (worker: leer DICOM → normalizar → resamplear → generar LOD → subir resultado): esto sí ocurre en otro proceso y sí necesita polling (ya decidido en la sección 16 del documento original), pero conviene que sea más granular que el binario `pending`/`ready` actual. Extender `processing_tasks`:

```sql
ALTER TABLE processing_tasks ADD COLUMN stage TEXT
    CHECK (stage IN ('queued', 'reading_dicom', 'normalizing', 'resampling', 'generating_lod', 'uploading_result'));
ALTER TABLE processing_tasks ADD COLUMN progress_percent INT DEFAULT 0;
```

El worker actualiza `stage`/`progress_percent` entre cada paso (no requiere precisión al byte, basta una estimación por etapa: ej. 10/30/60/90/100). El endpoint de polling ya existente se enriquece:

```
GET /estudios/{id}  →  {status, stage, progress_percent}
```

El frontend pasa de un spinner binario a una barra de progreso real con etapas ("Leyendo DICOM… 30%").

### 6.6 Descarga del volumen procesado: no asumir que el resultado también es pequeño

El resampling/LOD (sección 2 del documento original) reduce el tamaño para la vista previa, pero la versión `full` on-demand puede seguir siendo grande. Por la misma razón que en la subida, **la descarga también pasa por la API, no directo a MinIO** — pero la API simplemente hace de proxy transparente de streaming, sin cargar el volumen completo en memoria:

```python
@router.get("/volumenes/{id}/contenido")
async def descargar_volumen(id: UUID, range: str | None = Header(default=None)):
    # reenvía el header Range del cliente al GET interno a MinIO, y transmite
    # la respuesta de MinIO de vuelta en streaming (StreamingResponse), sin
    # materializar el archivo completo en RAM del proceso de la API
    ...
```

Si el formato elegido lo permite (NRRD/binario propio con encabezado de tamaño fijo), esto habilita **HTTP Range requests** de punta a punta (frontend → API → MinIO, ambos tramos soportan Range) para renderizado progresivo por partes en vez de esperar la descarga completa. Esto es independiente de la decisión de frontend aún pendiente (sección 20), pero condiciona el formato: vale la pena descartar formatos que no soporten lectura parcial eficiente.

### 6.7 Ajustes de infraestructura que esto implica

- **Celery**: subir `task_time_limit`/`task_soft_time_limit` y el `visibility_timeout` del broker Redis por encima de lo que tarda el procesamiento real (si el mensaje se re-entrega antes de que la tarea larga termine, se reprocesa por duplicado).
- **Disco temporal del worker**: al descargar de MinIO para procesar, limpiar el archivo temporal explícitamente en un `finally` — con estudios de varios GB y 200GB de disco total en el Always Free, unos pocos estudios simultáneos sin limpieza agotan el disco.
- **Realismo de ancho de banda**: nada de esto acelera una conexión residencial lenta — 5GB seguirán tardando lo que tarden según el ancho de banda del usuario. Lo que sí se gana: progreso visible y preciso (en vez de una barra falsa o un spinner indefinido), reanudación por archivo individual en vez de reiniciar todo el estudio, y que la API/Caddy no se degraden para *otros* usuarios mientras alguien sube un estudio pesado — que es el riesgo real en una demo en vivo de defensa de tesis con varios estudiantes probando a la vez.

## 7. Orden de arranque sugerido

1. `domain/` + `application/ports/` + `application/use_cases/` con fakes — esto es 100% testeable sin Docker, sin decidir siquiera FastAPI vs otra cosa. Es la base más barata de dejar bien hecha.
2. `infrastructure/db` (SQLAlchemy + Alembic desde el primer commit, como ya decidido en la sección 15) + `infrastructure/storage` (empezar con disco local implementando el mismo puerto `ObjectStorage`, migrar a MinIO después sin tocar `application/`).
3. `interfaces/api` mínimo: `/auth/registro`, `/auth/login`, `/health`, `/health/ready` — ya con CI (`fast`) corriendo en el primer push.
4. `worker-repo`: `dicom_processor` con un DICOM de muestra público (TCIA), probado en `unit`/`integration` antes de conectar Celery.
5. Cablear Celery + Redis real, añadir `integration` con testcontainers.
6. `infra-repo` + `docker-compose.yml` (ya definido en el documento original) + workflow de deploy.

Cada paso queda protegido por pruebas antes de pasar al siguiente — evita el escenario de llegar a la integración completa y descubrir que la lógica de resampling tenía un bug que hubiera costado un test de 5 líneas detectar en el paso 1.
