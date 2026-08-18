# Frontend — de `lil-gui` a una interfaz real (React + Vite)

> Complementa a [`arquitectura-backend-clean-architecture.md`](./arquitectura-backend-clean-architecture.md) y a [`estado-implementacion.md`](./estado-implementacion.md). Aquellos documentos cubren `api-repo`/`worker-repo`; este cubre `volume-renderer-ts` — cómo pasar de los paneles de `lil-gui` (una integración rápida y funcional, pero pensada para depurar, no para un usuario final) a una interfaz real, sin arriesgar el rendimiento del render volumétrico.

## 0. Contexto

`volume-renderer-ts` empezó como un port a TypeScript de una demo de Three.js (`Donitzo/three.js-volume-renderer`) y se le fue agregando integración real contra `api-repo` (login, subir/listar estudios, sesiones, SUS, consentimiento) usando `lil-gui` — la misma librería de paneles de debug que ya traía la demo. Sirvió para verificar que el backend funciona de punta a punta contra un cliente real, pero `lil-gui` no da formularios reales, layout responsive, ni una galería — no es la herramienta para la interfaz final que va a usar un estudiante de medicina.

Dos decisiones se tomaron para resolver esto (detalladas abajo): **estudios visibles para todos los usuarios autenticados** (no solo para quien los subió), y **React + Vite para la interfaz real**, sin tocar el núcleo de Three.js.

## 1. Visibilidad de estudios: de "por dueño" a "para todos"

**Antes**: `GET /estudios` filtraba por dueño — un estudiante solo veía los estudios que él mismo había subido; profesor/admin veían todos.

**Ahora**: cualquier usuario autenticado (estudiante o profesor) ve **todos** los estudios, sin excepción. `created_by` se sigue guardando (atribución/auditoría de quién lo subió), pero deja de restringir la lectura.

**Por qué**: esto en realidad ya estaba implícito en el diseño original. La sección 9/21 del documento de arquitectura describe Sesiones/Interacciones como "atribución de actividad, **no control de acceso a datos sensibles de terceros**" — Axial no maneja datos reales de pacientes (son datasets abiertos o sintéticos, de-identificados desde el origen, ver sección 20 del documento original), así que no hay ningún dato sensible que proteger entre estudiantes. Axial es una **biblioteca compartida de estudios para la clase**, no un sistema de documentos personales — filtrar por dueño nunca modeló correctamente el caso de uso real, fue un default heredado de cómo se diseñó `GetStudy`/`GetStudyVolume` (que sí necesitan ese chequeo, porque ahí "dueño o staff" tiene sentido como base de partida antes de decidir esto) aplicado sin pensarlo también a la lista.

**Alcance de la subida**: por ahora cualquier usuario autenticado sigue pudiendo subir estudios nuevos (no se restringió a profesor/admin) — si en algún momento se decide que solo profesor/admin cure la biblioteca, es un cambio acotado en `UploadStudy`/`ConfirmStudyUpload`/`ConfirmRawVolumeUpload` (agregar el mismo chequeo de rol que ya existe en otros casos de uso), no una reescritura.

## 2. Por qué React (y por qué no otra cosa)

### 2.1 No afecta el rendimiento del canvas

React solo administra el **DOM** — nunca toca WebGL ni el loop de render de Three.js. Son dos sistemas en cadencias distintas:

- **Three.js**: se redibuja ~60 veces por segundo vía `requestAnimationFrame`/`setAnimationLoop`, ajeno a que exista React.
- **React**: solo re-renderiza cuando algo cambia (un click, una lista que llega del backend) — corre por evento, no por frame.

Mientras el `<canvas>` viva en un nodo del DOM que React **nunca desmonte ni recree**, y mientras no se meta en el estado de React algo que cambia cada frame (ej. el ángulo de cámara en vivo), no hay competencia real entre los dos. El único modo de que React afecte el rendimiento es cometer ese error específico — evitable por diseño, no un riesgo inherente de la librería.

Costo de bundle: React + ReactDOM ≈ 45KB comprimidos, frente a los ~170KB comprimidos que ya pesa el bundle de Three.js — marginal.

### 2.2 Por qué no seguir con `lil-gui`

Es una librería de **paneles de debug** (sliders/checkboxes/botones en carpetas colapsables) — no da inputs de password reales, formularios con validación, una galería en grilla con miniaturas, ni layout responsive. Sirvió para probar el backend de punta a punta; no es la herramienta para una interfaz real de cara al usuario final.

### 2.3 Por qué no Next.js

Next.js aporta valor con *server-side rendering* y rutas de servidor — ninguna aplica acá: es una SPA autenticada (nada que indexar para SEO), y el backend ya es `api-repo` (FastAPI) aparte, no rutas de Next. Cambiar a Next.js sería mudar de herramienta sin ganar nada, cuando Vite (ya en uso) alcanza para una app cliente con canvas.

### 2.4 Por qué no `react-three-fiber`

R3F administra la escena de Three.js *declarativamente* desde componentes React (`<mesh>`, `<material>`, etc.) — adoptarlo implicaría reescribir `VolumeRenderer.ts` (que tiene un material de shader custom bastante particular para el raymarching) sin necesidad real: el objetivo es una interfaz alrededor del canvas, no cambiar cómo se programa el canvas en sí. Más riesgo que beneficio para lo que se está pidiendo.

### 2.5 Alternativas más livianas que React

Preact, Svelte o Solid también serían seguras por el mismo argumento de 2.1 (solo tocan DOM). Se elige React por ser la opción más estándar/documentada y con más herramientas de formularios ya hechas — para una tesis, mantenibilidad pesa más que ahorrar unos KB de bundle.

### 2.6 React no reemplaza los widgets de `lil-gui`, reemplaza su rol

Importante no confundir: React no trae sliders/checkboxes/inputs prearmados — esos son elementos HTML nativos (`<input type="number">`, `<select>`, `<input type="checkbox">`, `<input type="range">`) que el navegador ya da gratis. React aporta la organización en componentes y el manejo de estado/re-render; los controles en sí son HTML de formulario simple, con CSS propio, sin librería de componentes pesada (Mantine/Chakra/etc. serían de más para el tamaño de este proyecto).

## 3. División de responsabilidades: qué pasa a React y qué se queda en `lil-gui`

No todo lo que hoy vive en `lil-gui` merece migrar. Hay dos categorías mezcladas ahí adentro:

### 3.1 Interfaz real de usuario → pasa a React

Todo lo agregado esta sesión para integrar con `api-repo`:

- **Cuenta**: login, registro, cerrar sesión.
- **Biblioteca de estudios**: ahora visible para todos (ver sección 1) — listar, elegir nivel de detalle (LOD `preview`/`full`), cargar.
- **Subir estudio**: DICOM (slices sueltos o `.zip`, descomprimido en el navegador con `fflate`) y volumen `.raw` (dims/dtype/spacing declarados, ventana HU opcional).
- **Sesiones/interacciones**: abrir/cerrar sesión al cargar/salir de un estudio (ya es automático, sin UI propia más allá de mostrar que hay una sesión activa).
- **Consentimiento informado**: estado + aceptar.
- **Cuestionario SUS**: las 10 preguntas + envío.

### 3.2 Genuinamente útiles para un estudiante real → pasan a React, con su propio diseño (no son "debug")

Estos controles de `lil-gui` SÍ tienen valor educativo real, aunque hoy estén mezclados con las perillas de desarrollo — se rediseñan como parte de la interfaz real, no se descartan:

| Control actual (`lil-gui`) | Por qué importa de verdad |
|---|---|
| Paleta (Gray/Hot/Rainbow/Viridis/etc.) | Elegir el mapa de color equivale a elegir un LUT — se usa en visores clínicos reales |
| `Palette Min/Max`, `Min/Max Cutoff Value` | Es **ventaneo** (window/level) — la misma operación que un radiólogo usa a diario para pasar de "ventana de hueso" a "ventana de tejido blando"; herramienta educativa central |
| Planos de recorte (`Clipping planes`) | Cortar el volumen para ver secciones internas es una función estándar en visores médicos reales |
| Opacidad / `Extinction` (simplificado a un solo control) | Ver "a través" del tejido blando para notar hueso debajo — se simplifica a un slider claro ("Opacidad"), sin exponer la jerga interna (`Extinction Coefficient`) |

### 3.3 Perillas de desarrollo/demo → se quedan en `lil-gui`, o se sacan del producto final

- **Custom Function** (editor GLSL, presets `Sphere`/`Torus`/`Mandelbulb`, etc.) — demo de formas procedurales heredada del repo original; no tiene relación con visualizar un CT.
- **Time** (`Time Range`/`Time Index`/`Time Scale`) — para volúmenes 4D animados (el ejemplo de humo); un CT es estático, no aplica al producto real.
- **Shader Options** (`invert normals`, `render normals`, `random start`, luces punto/direccional) — modos técnicos internos del raymarcher.
- **Ray Steps** — calidad vs. rendimiento, perilla de sistema, no de contenido médico.
- **Other Settings** (`Normal Epsilon`) — parámetro de shader puro.
- **Directional Light position** — se fija un valor default razonable y se oculta.

## 4. Arquitectura: dos capas independientes, comunicadas por un puente chico

```
┌─────────────────────────────────────────────────────────┐
│  index.html                                              │
│  ┌───────────────────────┐   ┌─────────────────────────┐ │
│  │  <canvas>              │   │  React root (overlay/    │ │
│  │  Three.js puro          │   │  panel lateral en DOM)   │ │
│  │  (App.ts, VolumeRenderer│   │  Cuenta, biblioteca,     │ │
│  │  .ts) -- SIN CAMBIOS,   │   │  subida, SUS,            │ │
│  │  animation loop propio  │   │  consentimiento,         │ │
│  │  vía requestAnimationFrame│   │ ventaneo/paleta/recorte │ │
│  └───────────┬───────────┘   └────────────┬────────────┘ │
│              │                             │              │
│              └──────────► store compartido ◄──────────────┘
│                  (ej. una instancia chica de estado,
│                   sin libreria nueva o zustand si hace falta)
└─────────────────────────────────────────────────────────┘
```

- El canvas y su loop de render **no se tocan** — siguen siendo TypeScript imperativo puro, ajenos a React.
- React solo monta/actualiza el DOM alrededor (o superpuesto) al canvas.
- La comunicación es unidireccional y discreta, nunca por frame: React llama a métodos de `App`/`VolumeRenderer` cuando el usuario hace algo (cargar un estudio, mover un cutoff), y `App` notifica a React cuando algo relevante cambió (sesión abierta, estudio listo) actualizando el store compartido — nunca al revés en tiempo real, nunca 60 veces por segundo.

## 5. Plan de migración por etapas

No es un reemplazo de una sola vez. Orden sugerido, cada etapa entregable y verificable por separado:

1. ✅ **Andamiaje**: React 19 + Vite (sin plugin de `@vitejs/plugin-react` -- alcanza con `"jsx": "react-jsx"` en tsconfig, Vite ya transforma JSX/TSX por esbuild), root montado en `#react-root` (overlay `position:fixed` sobre el canvas, `pointer-events:none` con `auto` selectivo por control), Tailwind v4 (`@tailwindcss/vite`) con tokens de tema claro/oscuro en `src/ui/ui.css`, store con **Zustand** (`src/ui/store/theme.ts`). Verificado con `tsc --noEmit`, `vite build` y dev server real.
2. ✅ **Cuenta + Biblioteca de estudios**: `src/ui/store/axial.ts` (Zustand) reemplaza por completo la lógica de las carpetas "Cuenta Axial" y "Mis Estudios (Axial)" de `lil-gui` -- login/registro/logout, listar/seleccionar/refrescar estudios, cargar el seleccionado. `App.ts` (Three.js) ya no tiene esa lógica: solo registra `setVolumeLoader(loadNiftiFromArrayBuffer)` una vez al iniciar (la única pieza que React no puede hacer por sí solo, cargar bytes NIfTI reales en el canvas) y se suscribe al store para mantener sincronizadas las variables `authToken`/`currentSessionId` que las carpetas de subida/consentimiento/SUS todavía usan (etapas 3 y 5 las migran). Componentes: `src/ui/components/Account.tsx`, `src/ui/components/Library.tsx`. Verificado con `tsc --noEmit`, `vite build`, dev server real sirviendo los módulos nuevos, y un round-trip real contra el backend corriendo (registro -> login -> `listStudies` con una cuenta nueva, confirmando de paso que la biblioteca compartida sigue funcionando).
2.5. ✅ **Fuera de orden, adelantado**: paleta de color monocroma (60/30/10, `--color-accent` reservado sin usar todavia -- ver 3.4), restauración de sesión real al recargar (`hydrateFromStoredToken`), y un primer control "genuinamente util" adelantado de la etapa 4: **Apariencia** (`src/ui/components/Appearance.tsx` + `src/ui/store/scene.ts`) -- fondo de la escena por color solido (`scene.background` como `THREE.Color`, visualmente equivalente al clearColor de siempre) o por una imagen equirectangular real. El panel de `lil-gui` se ancló abajo a la derecha (antes arriba a la derecha, chocaba con la pila de paneles de React de esa esquina) y se retituló "Controles de desarrollo" para dejar claro que es la zona de perillas de dev (sección 3.3), no UI final.
2.6. ✅ **Correcciones de diseño y verificación real de responsividad**: el acento (indigo) se saco por completo de los componentes -- quedo solo definido en `ui.css` como reservado, sin usar (botones/seleccion/toggles pasaron a `--color-invert`, negro-sobre-blanco o al reves segun tema). Colores de fondo de escena ahora se pueden guardar como **preset** (`skyboxPresets` en `scene.ts`, persistido en `localStorage`) -- el primero es `rgb(49,66,76)` (`#31424c`), elegido a mano, y es ademas el color inicial por defecto (reemplazo el cubemap fijo que cargaba antes). El panel de `lil-gui` tenia un bug real: con `bottom` anclado y sin `top`, el `max-height:100%` de su propio CSS no se resolvia de forma confiable contra el viewport, y con las ~12 carpetas que tiene (todas abiertas por defecto) terminaba creciendo por encima del borde superior de la pantalla, inalcanzable. Se corrigio con un `max-height` explicito en `calc(100vh - 1rem)` (no depende de esa resolucion de porcentajes) y arrancando **colapsado** (`gui.close()`) -- abierto, con tanto contenido, todavia puede superponerse visualmente con la esquina superior derecha de React, pero ya no se sale de la pantalla, que era el problema real. Verificado con **Playwright real** (`chromium.launch()`, no una suposicion) en 5 tamaños de viewport (desktop, laptop chica, tablet, celular, y una ventana ancha-pero-baja) midiendo `getBoundingClientRect()` de cada panel: sin overflow horizontal en ningun caso, el panel de debug nunca se sale de pantalla ni cerrado ni abierto, y colapsado nunca se superpone con React. Este fue el primer chequeo real de responsividad de todo lo hecho hasta ahora -- antes solo se habia verificado `tsc`/`vite build`/que el dev server sirviera los archivos, que no dice nada sobre el layout renderizado.
3. ✅ **Subida** (DICOM/zip/raw) en React: `src/ui/store/upload.ts` (dos stores, `useDicomUploadStore`/`useRawUploadStore`, comparten `axialClient`, `pollUntilDone` y la logica de descompresion de zip que ya existia) + `UploadDicom.tsx`/`UploadRaw.tsx`/`UploadProgress.tsx` (barra de progreso real: determinada durante la subida de archivos -- N/total -- y durante el procesamiento con el `progress_percent` real que devuelve el backend; indeterminada -- shimmer -- en crear/confirmar, donde no hay un numero que mostrar). `Upload.tsx` las envuelve con pestañas DICOM/RAW para no alargar la pila de la izquierda con dos formularios grandes a la vez. Misma logica exacta que tenia `lil-gui` (verificada con datos reales en su momento), solo movida. Reemplaza las carpetas "Subir Estudio (DICOM)" y "Subir Volumen RAW" -- `App.ts` quedo con ~245 líneas menos. Verificado con `tsc --noEmit`, `vite build`, y un round-trip real contra el backend (crear estudio -> subir un `.raw` de 8x8x8 -> confirmar -> poll hasta `stage=done, percent=100` -> aparece en `listStudies`) siguiendo exactamente la secuencia que hace el store. **No se pudo automatizar contra la UI real en el navegador** (Playwright) para esta etapa: el backend compartido solo permite CORS desde `localhost:5173`, y ese puerto ya estaba ocupado por la sesión de desarrollo real del usuario -- se evito tocar tanto el backend compartido como esa sesión en vez de forzarlo.
4. **Ventaneo/paleta/recorte** rediseñados como controles reales en React (sección 3.2) — se sacan de `lil-gui`.
5. **SUS + Consentimiento** como pantallas/diálogos reales en React.
6. **Limpieza final de `lil-gui`**: solo quedan las perillas de desarrollo de la sección 3.3.

## 3.4 Sistema de color (regla 60/30/10)

Definido en `src/ui/ui.css`. Sin librería de componentes — solo tokens CSS + Tailwind arbitrary values (`bg-[var(--color-bg)]`, etc.), para no meter un peso de JS de runtime por color.

- **Escala neutra** (`--gray-0` a `--gray-1000`): blanco a negro puro, 11 pasos, misma escala en los dos temas — lo que cambia entre claro/oscuro es qué paso de la escala cae en cada token semántico, no la escala en sí.
- **60% dominante** — `--color-bg`: el fondo de página (gris ~97% en claro, ~6% en oscuro — nunca blanco/negro puro, para no competir con el contenido real del canvas).
- **30% secundario** — `--color-bg-elevated` (cards/paneles), `--color-border`/`--color-border-strong` (separadores): lo que diferencia una superficie de otra, sin llamar la atención.
- **10% acento** — `--color-accent`: un indigo deliberadamente poco común (`#3d55d9` en claro, `#6d80e8` en oscuro), no el azul genérico de ningún framework. Aparece *solo* en botones primarios, selección activa y foco — nunca como fondo de un área grande.
- Colores de estado (`--color-danger`, `--color-success`) fuera de la escala neutra y del acento — para que "fallido"/"listo" nunca se confundan con "seleccionado".
- `.axial-skeleton`: shimmer animado (gradiente moviéndose sobre `--color-bg-subtle`/`--color-border`) para estados de carga — reemplaza el texto de status "colgado" de lil-gui mientras se espera una respuesta de red.

## 6. Pendiente explícito

- **Miniaturas reales de estudio**: hoy la biblioteca (`Library.tsx`) muestra un ícono genérico de "capas" por estudio, coloreado según estado (listo/procesando/fallido) — decisión explícita para no bloquear esta etapa en trabajo nuevo de backend. Un preview real (ej. una proyección MIP que el worker genere al terminar de procesar y la API sirva) queda como una feature de backend aparte, no de esta etapa.
- Si en algún momento se restringe la subida a solo profesor/admin (ver sección 1) — no decidido, se deja abierto.
- i18n (`react-i18next` propuesto) todavía no se agregó — se pospuso hasta tener más texto real que traducir; se suma en una etapa posterior sin bloquear el resto.
- **Nota de entorno**: `volume-renderer-ts` usa `pnpm`, no `npm` (hay `pnpm-lock.yaml`) -- instalar con `npm install` rompe el resolver. Y el puerto real de `axial-api` en este entorno es `8090` (ver el hack de puerto en `infra-repo/docker-compose.yml`), no el `8000` por defecto de `DEFAULT_API_BASE_URL` -- ese puerto lo ocupa otro proyecto no relacionado del usuario. `volume-renderer-ts/.env.local` (gitignored) fija `VITE_AXIAL_API_URL=http://localhost:8090` para este entorno.
