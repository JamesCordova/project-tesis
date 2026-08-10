# Arquitectura backend — Visualización volumétrica de CT (documento de discusión)

> Estado: **en discusión**, no definitivo. La elección de frontend (Three.js vs alternativas) sigue abierta y no bloquea las decisiones de backend documentadas aquí.

## 1. Contexto del proyecto

Aplicación web interactiva para visualización volumétrica de imágenes de CT, dirigida a estudiantes de medicina (proyecto de tesis, UNSA). El frontend renderiza el volumen; este documento cubre todo lo que **no** es frontend: pipeline de datos, backend, procesamiento y almacenamiento.

## 2. Pipeline de datos

1. **Ingesta DICOM**: conversión de la serie DICOM (cientos de slices) a un volumen 3D. Librerías candidatas: `pydicom`, `SimpleITK`/`ITK`.
2. **Preprocesamiento**: normalización de Hounsfield units, resampling a espaciado isotrópico, conversión a formato consumible por el frontend (NRRD, NIfTI o binario propio + metadata JSON).
3. **Niveles de detalle (LOD)**: generar versiones de menor resolución para preview rápido, y la versión completa on-demand, para no mandar volúmenes completos (512×512×300+) de una sola vez.

## 3. Arquitectura de servicios (backend)

Flujo general:

```
Frontend web
   │  sube estudio DICOM
   ▼
API REST (FastAPI)
   │  encola tarea
   ▼
Cola de tareas (Redis + Celery/RQ)
   │  entrega tarea a worker libre
   ▼
Worker de procesamiento (DICOM → volumen 3D)
   │  guarda resultado
   ▼
Storage + metadata (MinIO/S3 + PostgreSQL)
```

### Rol de cada componente

| Componente | Analogía | Qué hace | Qué NO hace |
|---|---|---|---|
| **API REST (FastAPI)** | El mesero | Recibe el archivo DICOM, lo guarda temporalmente, crea registro en BD, encola la tarea, responde de inmediato al frontend, sirve el volumen procesado cuando se pide | Procesar DICOM, tocar píxeles, resampling |
| **Cola de tareas (Redis + Celery/RQ)** | La ventanilla de cocina | Recibe el mensaje "procesar_dicom(estudio_id)", lo mantiene en espera, lo entrega a un worker libre, gestiona reintentos si falla | No procesa nada, no sabe qué es un DICOM |
| **Worker de procesamiento** | El cocinero | Lee el DICOM crudo, corre `pydicom`/`SimpleITK`, hace resampling y normalización, genera el volumen final, guarda en storage, actualiza estado en BD | No recibe requests HTTP, no conoce rutas/endpoints |

### Por qué separar el procesamiento del API (no es opcional)

- **Bloqueo de requests**: procesar un DICOM puede tardar de segundos a más de un minuto; si corre en el mismo proceso que atiende HTTP, la API se vuelve lenta o cae con más de un usuario concurrente.
- **Escalamiento independiente**: la API necesita responder en milisegundos; el procesamiento necesita CPU/RAM dedicada. Separados, se puede escalar cada uno según su cuello de botella real.
- **Resiliencia**: reintentos y manejo de fallos (archivo corrupto, memoria insuficiente) vienen prácticamente gratis con Celery/RQ, sin tumbar la API.

### Aclaración importante: no son "servidores" distintos

"Servicio separado" = **proceso** distinto, no máquina física distinta. Todo puede vivir en **una sola VM**, como contenedores Docker independientes que se comunican por red interna:

```
Una sola VM
├── Contenedor: API (FastAPI)
├── Contenedor: Worker (Celery)
├── Contenedor: Redis
├── Contenedor: Postgres
└── Contenedor: MinIO
```

Todo se levanta junto con `docker-compose up -d`. Para producción a gran escala sí se separarían en máquinas distintas, pero para una tesis es sobre-ingeniería innecesaria — a menos que "arquitectura distribuida" sea un objetivo explícito pedido por el jurado.

## 4. Elección de framework: FastAPI vs Django

**Decisión: FastAPI.**

- Django está optimizado para apps con mucho CRUD, admin panel y ORM pesado — no es el caso central de este proyecto.
- FastAPI es async-first, ideal para servir volúmenes grandes en chunks sin bloquear el servidor, y usa Pydantic para validar metadata de estudios con tipado fuerte.
- Genera documentación OpenAPI/Swagger automática — útil para mostrar en la defensa de tesis.
- Si se necesita un panel de administración simple (para que el profesor suba estudios de ejemplo), se podría montar Django-admin como microservicio aparte, pero no como core del sistema.

## 5. Almacenamiento (resuelto el dilema de S3)

**Duda inicial**: usar S3 de AWS, pero preocupación de presupuesto.

**Decisión: MinIO** (self-hosted, API compatible con S3).

- Permite demostrar el patrón de almacenamiento de objetos sin pagar AWS.
- Alternativa si se necesita algo "real" en la nube más barato que S3: Backblaze B2 (compatible con API S3).
- Para un dataset pequeño de demo (unos cuantos estudios), incluso guardar en disco local + estructura de carpetas ordenada es válido para una tesis, documentando que en producción se recomienda un object storage tipo S3/MinIO.

## 6. Hosting / despliegue

**Comparación evaluada: Render vs Oracle Cloud.**

### Render
- Cobra por servicio; stack completo (API + worker + Redis + Postgres) ronda **~$49/mes** en tiers pagos básicos.
- Tier gratuito (cuando existe) se suspende tras 15 min de inactividad — problemático específicamente para el **worker**: si se suspende, las tareas encoladas no se procesan hasta que algo lo despierte. Riesgo alto para una demo en vivo de defensa de tesis.
- Nota: se encontró información contradictoria sobre si el tier gratuito de web services de Render sigue existiendo o fue eliminado en 2023 — verificar en la página oficial de pricing antes de decidir.

### Oracle Cloud (decisión preferida)
- **Always Free tier**: hasta 4 CPUs ARM (Ampere) y 24GB RAM, gratis de forma permanente (no expira a los 30 días).
- Es una VM completa propia — no "servicios" separados que se autosuspenden.
- Todo el stack (API + worker + Redis + Postgres + MinIO) corre en Docker Compose dentro de esa única VM, sin sorpresas de facturación ni riesgo de que el worker se duerma.
- Desventaja: administración propia del servidor (actualizaciones, seguridad básica) — mínima con Docker Compose, y es un punto documentable a favor en el capítulo de implementación de la tesis ("arquitectura desplegada en infraestructura propia con contenedores").

**Decisión: Oracle Cloud Always Free**, dado el presupuesto de $0 y la necesidad de que el worker esté siempre disponible.

### ¿Docker funciona en la VM de Oracle?

Sí. La VM Always Free (Ampere A1) da acceso root/sudo completo a un Linux normal (Ubuntu 22.04/24.04), y Docker se instala igual que en cualquier servidor (`curl -fsSL https://get.docker.com | sh`). Único matiz: el procesador es **ARM64 (aarch64)**, no x86_64.

- Imágenes oficiales de Postgres, Redis, MinIO en Docker Hub ya soportan ARM64 nativamente — sin problema.
- Las imágenes propias (API, worker con SimpleITK/pydicom) se construyen para ARM64 automáticamente **si el build ocurre directamente en la VM** (que es justo el enfoque adoptado en la sección 8: `docker-compose up -d --build` en el servidor, sin pasar por un registro). Si en cambio se construyeran en una laptop x86 y se subieran a un registro, habría que especificar `--platform linux/arm64` explícitamente — evitado al hacer build local.

## 7. Hosting del frontend (independiente del backend)

El frontend (Three.js/vtk.js/Cornerstone3D, lo que se elija) es HTML/JS/CSS compilado que solo hace fetch a la API — no necesita procesos corriendo, solo servir archivos estáticos. Puede vivir en cualquier plataforma sin afectar nada del backend:

- **Vercel**: tier gratuito generoso, deploy automático desde GitHub en cada push. Patrón común: frontend en Vercel + backend en su propia VM.
- **GitHub Pages**: gratis, directo desde el repo.
- **Netlify**: alternativa equivalente a Vercel.

Configuración pendiente al conectar ambos lados: habilitar **CORS** en FastAPI para aceptar requests desde el dominio del frontend (ej. `proyecto.vercel.app`).

## 8. Organización de repositorios

**Decisión: 3 repos separados** (no monorepo), para mantener el desarrollo de API y worker desacoplado, sin el peso de un monorepo para trabajo diario.

```
api-repo/       → desarrollo normal de la API (FastAPI)
worker-repo/    → desarrollo normal del worker (Celery + tareas de procesamiento)
infra-repo/     → solo orquestación, sin código de aplicación
```

### Por qué sin registro de contenedores (GHCR/Docker Hub/ECR)

Se evaluó GHCR (gratis para imágenes públicas y privadas, integrado con GitHub), Docker Hub (límite de *pulls* — descargas — en tier gratuito, no de subidas) y AWS ECR (solo 500MB gratis, requiere credenciales IAM de AWS). Para una tesis individual, montar un pipeline de CI/CD + registro es complejidad innecesaria. En su lugar:

**Las imágenes se construyen directamente en la VM de Oracle a partir del código fuente**, sin pasar por ningún registro externo.

### Flujo de trabajo

1. Desarrollo normal en `api-repo` y `worker-repo` — cada uno con su propio historial de Git, commits y branches, totalmente independientes.
2. En la VM de Oracle, los tres repos se clonan uno al lado del otro:
   ```
   /home/ubuntu/
   ├── api-repo/
   ├── worker-repo/
   └── infra-repo/
   ```
3. Para actualizar el deploy: `git pull` en cada repo (o un script que lo automatice), luego desde `infra-repo`:
   ```
   docker-compose up -d --build
   ```
   Esto reconstruye las imágenes localmente en la VM a partir del código recién actualizado.

### Contenido del `infra-repo`

Solo contiene el archivo de orquestación — sin código de aplicación:

```
infra-repo/
└── docker-compose.yml
```

```yaml
services:
  api:
    build:
      context: ../api-repo
    ports:
      - "8000:8000"   # única puerta pública, y solo detrás de un reverse proxy (ver sección 10)
    env_file: .env
    depends_on:
      - redis
      - postgres
      - minio
    networks:
      - interna

  worker:
    build:
      context: ../worker-repo
    # sin "ports:" — no expone nada, solo consume tareas de la cola
    env_file: .env
    depends_on:
      - redis
      - postgres
      - minio
    networks:
      - interna

  redis:
    image: redis:7
    # sin "ports:" — solo accesible dentro de la red interna de Docker
    networks:
      - interna

  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: ct_visualizacion
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    # sin "ports:" — mismo caso
    networks:
      - interna

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_USER}
      MINIO_ROOT_PASSWORD: ${MINIO_PASSWORD}
    volumes:
      - minio_data:/data
    # sin "ports:" públicos — la consola web se accede vía túnel SSH, no exponiéndola
    networks:
      - interna

networks:
  interna:
    driver: bridge

volumes:
  postgres_data:
  minio_data:
```

Nota: `build: context: ../api-repo` asume que los tres repos están clonados como hermanos en la misma carpeta (ver estructura arriba). Las credenciales van en un `.env` no versionado dentro de `infra-repo`.

**Diferencia clave frente a la versión anterior de este compose**: ningún servicio salvo `api` mapea puertos al host (`ports: "host:contenedor"`). Al quitar esos mapeos, Redis/Postgres/MinIO/worker solo son alcanzables entre sí dentro de la red `interna` de Docker — nadie desde fuera de la VM puede conectarse a ellos directamente, sin importar si conoce que existen.

### Código compartido entre API y worker (schemas Pydantic, etc.)

Punto de fricción real al separar en 3 repos. Dos opciones:
- Aceptar una pequeña duplicación manual de esos archivos (costo bajo para el alcance de una tesis).
- Usar un **git submodule** apuntando a un `shared-repo` pequeño, incluido dentro de `api-repo` y `worker-repo` — mantiene todo sincronizado sin duplicar código, a cambio de aprender el concepto de submodules.

## 9. Autenticación

**Propósito**: no es control de acceso restringido (el sitio en principio podría funcionar sin login), sino **atribución de actividad** — poder vincular cada interacción a un usuario para construir las métricas de la tesis (variable independiente: funcionalidad de la app; variable dependiente: puntaje SUS por persona).

**Decisión: JWT manejado enteramente por el servicio API (FastAPI)**. Ni el worker ni ningún otro servicio participan en autenticación.

### Qué es (y qué no es) el JWT

Un JWT no es un sistema de autenticación completo, es solo un **formato de token firmado** que contiene datos (ej. `usuario_id`, `rol`) de forma verificable sin necesidad de consultar la base de datos en cada request. La verificación de contraseña, el hasheo, y la lógica de quién puede hacer qué siguen siendo responsabilidad de la API — el JWT es solo la credencial que viaja entre frontend y API una vez que el login ya ocurrió.

### Flujo completo

```
1. Usuario hace login (email + contraseña)
2. FastAPI verifica la contraseña contra el hash en Postgres
3. Si es correcta, FastAPI genera un JWT ("usuario_id: 42, rol: estudiante")
   firmado con una clave secreta
4. El frontend guarda el JWT y lo reenvía en cada request:
   Authorization: Bearer <jwt>
5. FastAPI verifica la firma (sin consultar la BD) y extrae el usuario_id
6. La API asocia la acción (ver volumen, responder SUS, etc.) a ese usuario_id
```

### Endpoints propuestos

```
POST /auth/registro     → crea usuario (nombre, email, contraseña, rol)
POST /auth/login        → valida credenciales, devuelve JWT
GET  /auth/me           → devuelve datos del usuario autenticado (con el token)
```

- Librerías: `python-jose` (firmar/verificar JWT), `passlib` con bcrypt (hashear contraseñas — nunca texto plano).
- Endpoints que registran actividad (ej. `POST /estudios/{id}/interaccion`) leen el `usuario_id` del token verificado, nunca de un parámetro enviado por el frontend (que podría falsificarse).
- La clave secreta de firma vive como variable de entorno en el `.env` del servicio API — el worker no la necesita porque nunca verifica tokens.
- Al ser para atribución y no para proteger datos sensibles de terceros, no se requieren roles granulares (alcanza con **estudiante** y **profesor/admin**), ni verificación de email, ni políticas agresivas de bloqueo por intentos fallidos.

### Esto ya anticipa parte del modelo de datos en Postgres

```
usuarios(id, nombre, email, password_hash, rol, creado_en)
estudios(id, nombre, estado, subido_por, creado_en)
interacciones(id, usuario_id, estudio_id, tipo_accion, timestamp, metadata_json)
respuestas_sus(id, usuario_id, pregunta_num, puntaje, respondido_en)
```

## 10. Seguridad de red entre servicios

**Problema identificado**: tener JWT en la API no protege nada si Redis, Postgres, MinIO o el worker son alcanzables directamente desde fuera de la VM — alguien que conozca esos servicios podría hablarles sin pasar por la API, sin que ninguna autenticación se lo impida.

**Decisión: aislamiento de red vía Docker**, no solo autenticación en la API. La corrección ya está aplicada en el `docker-compose.yml` de la sección 8: solo `api` mapea un puerto al host; el resto vive exclusivamente en la red interna `interna` de Docker.

### Capas de defensa (en profundidad, no una sola)

1. **Aislamiento de red (principal)**: sin mapeo de puertos en Redis/Postgres/MinIO/worker, no son alcanzables desde fuera de la VM en absoluto, sin importar si el atacante conoce que existen.
2. **Credenciales reales** en Redis/Postgres/MinIO (no las de ejemplo del compose) — protección adicional si algo dentro de la red interna llegara a comprometerse.
3. **El worker no expone ningún endpoint** — no corre servidor HTTP, solo un proceso Celery escuchando la cola Redis. No hay puerta que tocar, con o sin autenticación.
4. **Firewall a nivel de VM** (iptables / Oracle Security List): además del aislamiento de Docker, dejar solo los puertos 80/443 abiertos al público (HTTP/HTTPS de la API vía reverse proxy) — todo lo demás bloqueado a nivel de sistema operativo, como respaldo si algo en Docker se configura mal.

### Principio general

La autenticación (JWT) protege **quién puede hacer qué** dentro de la API. El aislamiento de red protege **qué servicios son alcanzables desde fuera** en absoluto. Son capas complementarias — la autenticación sola no cierra la brecha de acceso directo a los otros servicios.

## 11. HTTPS, dominio y reverse proxy

### Por qué es obligatorio, no cosmético

Los navegadores bloquean *mixed content*: una página servida por HTTPS no puede hacer fetch a una API por HTTP — es una protección contra intermediarios en la red, no una configuración desactivable. GitHub Pages, Vercel, Netlify y Cloudflare Pages fuerzan HTTPS en el frontend sin excepción. Por lo tanto, si la API en Oracle queda en `http://IP:8000` sin certificado, **ningún** frontend hosteado en esas plataformas podrá conectarse a ella, sin importar cuál se elija.

### Por qué se necesita un dominio y no basta la IP

Oracle asigna una IP pública a la VM (conviene reservarla/fijarla al crear la instancia para que no cambie en reinicios). Pero Let's Encrypt (la autoridad que emite certificados HTTPS gratis) **no emite certificados para una IP**, solo para nombres de dominio — es una regla del sistema de certificados de toda la web, no algo específico de este proyecto. Por eso se necesita *algún* dominio apuntando a esa IP, aunque sea gratuito.

### Qué hace un reverse proxy

Es el único componente que queda expuesto a los puertos públicos 80/443; recibe el tráfico HTTPS, maneja el cifrado y los certificados, y reenvía la petición **internamente** (dentro de la red Docker `interna` ya definida en la sección 10) al servicio API por HTTP simple, sin que ese tramo interno sea alcanzable desde fuera. La API nunca necesita saber que existe HTTPS ni gestionar certificados — eso es responsabilidad exclusiva del proxy.

### Opción A: DuckDNS + Caddy (todo autogestionado en la VM)

1. Crear cuenta gratis en DuckDNS, elegir un subdominio (ej. `tu-tesis.duckdns.org`) y apuntarlo a la IP pública de la VM de Oracle — configuración única, no requiere mantenimiento posterior salvo que la IP cambie.
2. Agregar Caddy al `docker-compose.yml` como único servicio con puertos públicos:

```yaml
services:
  caddy:
    image: caddy:2
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - caddy_data:/data
      - caddy_config:/config
    networks:
      - interna
    depends_on:
      - api

  api:
    build:
      context: ../api-repo
    # ya sin "ports:" — solo Caddy le habla, dentro de la red interna
    env_file: .env
    depends_on:
      - redis
      - postgres
      - minio
    networks:
      - interna

  # resto de servicios (worker, redis, postgres, minio) igual que en la sección 8

volumes:
  postgres_data:
  minio_data:
  caddy_data:
  caddy_config:
```

3. `Caddyfile` (configuración completa, no hay más que esto):

```
tu-tesis.duckdns.org {
    reverse_proxy api:8000
}
```

Caddy solicita el certificado a Let's Encrypt automáticamente al arrancar y lo renueva solo antes de que expire (cada 90 días) — no requiere intervención manual continua.

### Opción B: Cloudflare (proxy externo)

Cloudflare (tier gratuito) puede manejar DNS y certificado HTTPS en una sola plataforma, apuntando a la IP de Oracle, sin necesitar DuckDNS ni Caddy como piezas separadas. Trae de paso protección DDoS básica gratuita. Trade-off: una capa externa adicional de la que depender, en vez de tener todo autocontenido en la propia VM.

### Alternativa descartada: usar Render solo como capa de proxy

Se evaluó usar Render únicamente para la capa de HTTPS, dejando el resto del stack en Oracle. Se descarta: Render y Oracle no comparten red privada, así que la API en Oracle tendría que exponerse a internet igual para que Render la alcance — no resuelve el problema de exposición, solo lo traslada.

### Ajuste pendiente en CORS

Una vez el frontend hable con `https://tu-tesis.duckdns.org` (o el dominio elegido) en vez de una IP cruda, actualizar el origen permitido en la configuración CORS de FastAPI a ese dominio (y al de la plataforma donde termine el frontend, ej. `*.vercel.app`).

**Decisión pendiente entre A y B** — ver sección 13.

## 12. Riesgo de reclamo por inactividad (Oracle Always Free)

### Cómo mide Oracle la inactividad

Oracle evalúa cada instancia Always Free en **períodos continuos de 7 días**. La marca como inactiva (y candidata a reclamo automático) si, durante ese lapso, se cumplen umbrales bajos tanto de utilización de CPU (percentil 95 por debajo de 20%) como de red — no basta con un momento puntual sin tráfico, tiene que ser una semana completa de actividad prácticamente nula.

### Por qué el uso real del sistema ya lo resuelve

Mientras el proyecto esté en uso activo (estudiantes subiendo estudios, viendo volúmenes, respondiendo el cuestionario SUS), ese tráfico real de red y CPU mantiene la instancia por debajo del umbral de "inactiva" sin necesidad de nada adicional.

### Cuándo sí es un riesgo real

En los huecos de tiempo sin actividad, típicos en el ciclo de una tesis: entre el despliegue y la sesión de pruebas con usuarios, entre la entrega del borrador y la fecha de defensa, o cualquier receso académico sin visitas al sitio. Si pasan 7 días seguidos sin CPU/red mínima en esos huecos, Oracle podría reclamar la instancia completa — con pérdida de datos si no hay backup (ver pendientes).

### Solución adoptada: cron simple + endpoint `/health`

No requiere configuración compleja. Un cron (dentro de la misma VM, o externo con un servicio gratuito tipo UptimeRobot o cron-job.org) que haga ping HTTP periódico a un endpoint de salud de la API:

```
0 * * * * curl -s https://tu-tesis.duckdns.org/health > /dev/null
```

Requiere agregar un endpoint trivial en FastAPI:

```python
@app.get("/health")
def health():
    return {"status": "ok"}
```

Con esto, la instancia registra actividad constante durante los huecos sin usuarios reales, sin intervención manual continua.

**Decisión pendiente entre A y B** — ver sección 20.

## 14. Datos abiertos y atribución (en vez de anonimización propia)

**Aclaración clave**: el proyecto usará datasets de CT de fuentes abiertas y públicas (ej. TCIA u otros repositorios médicos open-access), no datos propios de pacientes reales sin desidentificar. Esto cambia el enfoque frente a lo planteado inicialmente:

- No se requiere un pipeline de anonimización propio — los datasets públicos ya vienen desidentificados por la fuente original.
- La responsabilidad pasa a ser **verificar y declarar** en la tesis que los datos ya están desidentificados por su fuente, no desidentificarlos uno mismo.
- Mantener cautela con **créditos y atribución**: citar correctamente la fuente de cada dataset usado, y revisar si su licencia exige citar un paper específico o alguna forma particular de atribución.

## 15. Migraciones de base de datos: Alembic confirmado

Alembic sigue siendo el estándar de facto para proyectos con SQLAlchemy (la base de FastAPI + Postgres) — no hay una alternativa que lo haya desplazado. Punto importante: debe configurarse **desde el inicio del proyecto**, no añadirse cómodamente a mitad de camino sin trabajo extra de reconciliar el esquema existente.

## 16. Notificación al frontend: polling como punto de partida

**Decisión**: polling simple para la versión inicial (el frontend pregunta periódicamente si el volumen ya está listo). WebSockets queda como posible mejora futura, no descartada, si el proyecto lo amerita más adelante.

## 17. Logging

Usar el módulo `logging` de Python de forma consistente, en API y worker:
- `logging.exception()` dentro de bloques `except` — captura automáticamente el stack trace.
- Niveles apropiados: `INFO` para eventos normales del flujo, `WARNING` para casos recuperables, `ERROR`/`exception` para fallos reales.
- Prioridad especial en el worker, que es donde más probabilidad hay de fallos por archivos DICOM con formatos inesperados.

## 18. Estrategia de pruebas y CI

**Objetivo**: que cada iteración dependa de las pruebas para detectar directamente si algo se rompió, no de acordarse de correrlas manualmente.

### Niveles de prueba, de más a menos crítico

- **Unitarias (pytest)**: funciones puras del worker — ej. dado un array de píxeles CT con valores conocidos, ¿el resampling produce el shape/spacing esperado?, ¿la normalización de Hounsfield units da el rango correcto? Rápidas y las más valiosas para detectar regresiones en el pipeline de procesamiento.
- **Integración de API**: con `httpx`/`TestClient` de FastAPI — ¿el login rechaza credenciales incorrectas?, ¿subir un estudio encola la tarea correctamente? Prueban que las piezas se conectan sin necesitar la VM real.
- **Worker con Celery en modo "eager"**: permite correr tareas de forma síncrona en pruebas, sin Redis real corriendo — probar `procesar_dicom_task` de principio a fin con un DICOM de muestra pequeño.
- **E2E**: depende de la elección de frontend aún pendiente; herramientas como Playwright podrían simular "usuario sube archivo → espera → ve el volumen". Bueno tener, no crítico — las pruebas de integración de API + worker cubren la mayor parte del riesgo real.

### CI: automatizar la ejecución, no solo tener las pruebas

GitHub Actions simple en `api-repo` y `worker-repo`, corriendo `pytest` en cada push:

```yaml
# .github/workflows/tests.yml
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest
```

Esto es independiente del CI/CD de build+deploy descartado en la sección 8 (ese era para construir y publicar imágenes en un registro) — este CI es solo para correr pruebas automáticamente, mucho más liviano.

## 19. Corrupción de la VM y backup mínimo de datos únicos

### Casos típicos en que una VM se corrompe

- Corte de energía o reinicio forzado a mitad de una escritura en disco (Postgres/MinIO en estado inconsistente).
- Disco lleno (200GB del Always Free, pero CT sin comprimir puede consumirlo si no se gestiona).
- Actualizaciones del sistema operativo mal aplicadas.
- Mantenimiento de host por parte de Oracle (migración de la VM a otro hardware físico) — raro, pero posible.
- Error humano (ej. `docker-compose down -v` borrando volúmenes por accidente).

### Qué se pierde y qué no, si esto ocurre

- **`minio_data` y `postgres_data` con metadata de estudios**: recuperable — los datasets provienen de fuentes abiertas (sección 14), se pueden volver a descargar y reprocesar. Costo: tiempo de reprocesamiento, no pérdida de información única.
- **Respuestas SUS e interacciones de usuarios reales** (una vez inicien las pruebas de usabilidad): esto sí es único y no reproducible — no se puede volver a generar si se pierde.

### Opción evaluada y descartada: Supabase (tier gratuito) como reemplazo de Postgres

Se consideró migrar las tablas de usuarios/interacciones/SUS a Supabase pensando que resolvería la durabilidad. **Se descarta**: el tier gratuito de Supabase no incluye backups automáticos (el restore solo existe desde el plan Pro, $25/mes) y además pausa el proyecto tras 7 días de inactividad — el mismo riesgo que se resolvió para Oracle en la sección 12, ahora duplicado en una segunda plataforma a mantener.

### Decisión: backup mínimo autogestionado, dirigido solo a los datos únicos

No se justifica backup completo del sistema por ahora. Sí se justifica un `pg_dump` periódico y liviano, una vez existan datos reales de usuarios, guardado **fuera** de la VM:

```
0 2 * * * docker exec postgres pg_dump -U app ct_visualizacion | gzip > /respaldo/backup_$(date +\%F).sql.gz
```

El archivo resultante se sube a un destino simple fuera de la VM (repo privado de GitHub, o un bucket gratuito de Backblaze B2) — no requiere otro servicio de base de datos completo, solo un lugar barato para el archivo del dump.

## 20. Pendiente de decidir

- **Frontend de renderizado volumétrico**: aún en evaluación Three.js vs otras alternativas (ej. `vtk.js`, `Cornerstone3D`). Esta decisión no bloquea nada de lo anterior — el backend entrega el volumen procesado independientemente de qué tecnología lo renderice.
- **HTTPS**: elegir entre Opción A (DuckDNS + Caddy) u Opción B (Cloudflare) de la sección 11.
- Si se opta por submodule para código compartido entre `api-repo` y `worker-repo`, o se acepta la duplicación manual.
- WebSockets como posible mejora futura sobre el polling inicial (sección 16), si el proyecto lo amerita.
- Límites de tamaño de subida de archivos (FastAPI + reverse proxy).
- **Consentimiento informado**: confirmar con el asesor si el comité de ética de UNSA exige un registro formal de consentimiento de los estudiantes participantes en las pruebas de usabilidad (ver sección 21, tabla `consent_records` no incluida aún).
- **Granularidad del cuestionario SUS**: confirmar metodológicamente si se responde una vez por sesión de visualización o una sola vez por participante sobre el sistema completo — afecta la relación `sus_questionnaires` en el esquema (sección 21).
- **Multi-serie por estudio**: confirmar si los datasets abiertos elegidos traen más de una serie DICOM por estudio (ej. con/sin contraste) — de ser así, se necesitaría una entidad `series` intermedia entre `studies` y `volumes`, no incluida en el esquema actual.

## 21. Modelo de datos completo (Postgres)

> **No definitivo.** Este esquema tiene margen de mejora y quedan puntos abiertos (ver sección 20: consentimiento, granularidad del SUS, multi-serie). Se documenta en su estado actual para tener una base de trabajo, no como versión final.

### Por qué es el único esquema relacional del sistema

Redis solo actúa como cola de mensajes efímeros de Celery (sin datos de negocio persistentes) y MinIO solo almacena los archivos binarios pesados, referenciados por ruta desde Postgres — ninguno de los dos necesita diseño de esquema propio. Postgres es la única fuente de verdad estructurada.

### Diagrama (Mermaid ERD)

```mmd
erDiagram
  USERS ||--o{ STUDIES : uploads
  USERS ||--o{ SESSIONS : performs
  USERS ||--o{ SUS_QUESTIONNAIRES : completes
  DATASETS ||--o{ STUDIES : sourced_from
  STUDIES ||--o{ PROCESSING_TASKS : has
  STUDIES ||--o{ VOLUMES : produces
  STUDIES ||--o{ SESSIONS : viewed_in
  PROCESSING_TASKS ||--o| VOLUMES : yields
  SESSIONS ||--o{ INTERACTIONS : logs
  SESSIONS ||--o| SUS_QUESTIONNAIRES : may_yield
  SUS_QUESTIONNAIRES ||--|{ SUS_RESPONSES : contains

  USERS {
    uuid id PK
    string name
    string email
    string password_hash
    string role
    timestamp created_at
    timestamp updated_at
    uuid updated_by FK
    timestamp deleted_at
    uuid deleted_by FK
  }
  DATASETS {
    uuid id PK
    string name
    string source_url
    string citation
    string license
    timestamp created_at
  }
  STUDIES {
    uuid id PK
    string name
    uuid dataset_id FK
    string status
    uuid created_by FK
    timestamp created_at
    timestamp updated_at
    uuid updated_by FK
    timestamp deleted_at
    uuid deleted_by FK
  }
  PROCESSING_TASKS {
    uuid id PK
    uuid study_id FK
    int attempt_number
    string status
    string error_message
    timestamp started_at
    timestamp finished_at
  }
  VOLUMES {
    uuid id PK
    uuid study_id FK
    uuid processing_task_id FK
    string detail_level
    string format
    string storage_path
    int size_bytes
    timestamp created_at
  }
  SESSIONS {
    uuid id PK
    uuid user_id FK
    uuid study_id FK
    timestamp started_at
    timestamp ended_at
  }
  INTERACTIONS {
    uuid id PK
    uuid session_id FK
    string action_type
    timestamp occurred_at
    json metadata
  }
  SUS_QUESTIONNAIRES {
    uuid id PK
    uuid user_id FK
    uuid session_id FK
    timestamp completed_at
  }
  SUS_RESPONSES {
    uuid id PK
    uuid questionnaire_id FK
    int question_number
    int score
  }
```

### Esquema SQL (DDL)

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto"; -- para gen_random_uuid()

CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('student', 'professor', 'admin')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ,
    updated_by    UUID REFERENCES users(id),
    deleted_at    TIMESTAMPTZ,
    deleted_by    UUID REFERENCES users(id)
);

CREATE TABLE datasets (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    source_url  TEXT,
    citation    TEXT,
    license     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE studies (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    dataset_id  UUID REFERENCES datasets(id),
    status      TEXT NOT NULL CHECK (status IN ('pending', 'processing', 'ready', 'failed')),
    created_by  UUID NOT NULL REFERENCES users(id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ,
    updated_by  UUID REFERENCES users(id),
    deleted_at  TIMESTAMPTZ,
    deleted_by  UUID REFERENCES users(id)
);

-- Regla de diseño (no forzada aún por trigger): studies.status se actualiza
-- siempre como último paso de cada intento en processing_tasks, nunca de forma
-- independiente, para evitar que ambas tablas se desincronicen (ver sección 20).

CREATE TABLE processing_tasks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    study_id        UUID NOT NULL REFERENCES studies(id),
    attempt_number  INT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    error_message   TEXT,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ
);

CREATE TABLE volumes (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    study_id            UUID NOT NULL REFERENCES studies(id),
    processing_task_id  UUID REFERENCES processing_tasks(id),
    detail_level        TEXT NOT NULL CHECK (detail_level IN ('preview', 'full')),
    format              TEXT NOT NULL,
    storage_path        TEXT NOT NULL,
    size_bytes          BIGINT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sessions (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id),
    study_id    UUID NOT NULL REFERENCES studies(id),
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at    TIMESTAMPTZ
);

CREATE TABLE interactions (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id   UUID NOT NULL REFERENCES sessions(id),
    action_type  TEXT NOT NULL,
    occurred_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata     JSONB
);

-- Pendiente de confirmar metodológicamente (ver sección 20): si el SUS es por
-- sesión o único por participante, session_id podría no ser el vínculo correcto.
CREATE TABLE sus_questionnaires (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id),
    session_id    UUID REFERENCES sessions(id),
    completed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sus_responses (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    questionnaire_id UUID NOT NULL REFERENCES sus_questionnaires(id),
    question_number  INT NOT NULL CHECK (question_number BETWEEN 1 AND 10),
    score            INT NOT NULL CHECK (score BETWEEN 1 AND 5)
);
```

### Notas de diseño

- **Soft delete** (`deleted_at`/`deleted_by`) solo en `users` y `studies` — recursos administrables. `processing_tasks`, `volumes`, `interactions`, `sus_responses` son logs de eventos append-only, sin auditoría de edición/borrado por diseño (no deben "corregirse" una vez registrados, para no comprometer la integridad de los datos de investigación).
- **`datasets`** normaliza la atribución/créditos (sección anterior) — se registra una vez por dataset público usado, y `studies.dataset_id` lo referencia, evitando duplicar la cita en cada estudio.
- **`volumes.processing_task_id`** rastrea de qué intento específico salió cada archivo generado — cierra el punto ciego de trazabilidad ante reprocesamientos.
- **Puntaje SUS** deliberadamente no se guarda calculado — se almacenan las 10 respuestas individuales en `sus_responses` y el puntaje total se calcula con la fórmula estándar SUS al momento del análisis, para mantener trazabilidad completa hacia el dato original.
- **No incluidas aún** (ver sección 20 para el detalle de por qué): tabla de consentimiento informado, y entidad `series` para estudios multi-serie.
