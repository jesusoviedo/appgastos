<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/banner-oscuro.svg">
    <img alt="Pirapire: tu plata, clara y a tiempo" src="docs/banner.svg" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black">
  <img alt="PostgreSQL 17" src="https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-2e9e5b">
</p>

**Pirapire** es una aplicación web para gestionar gastos e ingresos personales, pensada para correr
en tu propia máquina. Todo es open source: FastAPI, PostgreSQL, React y ECharts.

> *Pirapire* es «dinero» en guaraní: viene de *pira* (pez) y *pire* (piel), por las escamas que
> brillan como monedas. De ahí el logo, un pez moneda que nada para arriba.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/resumen-oscuro.png">
  <img alt="Resumen mensual de Pirapire" src="docs/resumen.png">
</picture>

El nombre técnico sigue siendo `appgastos`: así se llaman el repositorio, los contenedores, la base
de datos y las copias de seguridad.

## Qué hace

- **Gastos**: cargá monto, fecha, descripción y categoría, y marcá si es un **gasto frecuente**
  (alquiler, servicios, cuotas). Al escribir una descripción ya usada se completan la categoría y el
  monto. Un botón te muestra los gastos frecuentes del mes anterior para ajustar montos o quitar
  alguno antes de copiarlos al mes actual.
- **Categorías**: creá, editá y borrá categorías con su color, tanto de gastos (10 por defecto) como
  de ingresos (4 por defecto, opcionales). Al borrar una categoría con movimientos, elegís a cuál
  se mueven.
- **Ingresos**: cargá tus ingresos mensuales (fijos o extras), con categoría opcional, y copiá los
  fijos del mes anterior revisándolos antes.
- **Exportar a CSV** los gastos o ingresos de un mes, un año o todo el historial (se abre directo en
  Excel y LibreOffice).
- **Celular**: barra de navegación inferior, botón «+ Gasto» siempre a mano y listas en tarjetas.
- **Copias de seguridad** automáticas de la base de datos (ver más abajo).
- **Resumen mensual**: ingresos, gastos, balance y tasa de ahorro, comparados con el **mes anterior**
  y con el **mismo mes del año anterior**, en total y por categoría.
- **Vista anual**: gasto mes a mes apilado por categoría y comparación con el año anterior.
- **Comparar periodos**: elegí dos meses cualesquiera y mirá las diferencias por categoría.
- **Proyección**: estimación de gastos, ingresos y balance para los próximos **N meses**, con un
  rango estimado.
- Gráficos interactivos (tooltips, leyendas que filtran series, zoom en la proyección). Un clic en
  una categoría o barra abre los gastos correspondientes.
- **Listas**: buscá por descripción y ordená por columna. El mes, los filtros y el orden quedan en
  la URL, así que se conservan al recargar o compartir el enlace.
- Al eliminar podés **deshacer** desde el aviso, y los montos separan los miles mientras escribís.
- **Modo oscuro** automático según la preferencia del sistema.
- Moneda configurable: guaraníes (PYG) sin decimales por defecto.
- **Presupuestos**: un límite mensual por categoría, con barra de avance (verde, ámbar desde el 80 %,
  roja al superar el 100 %), avisos al cruzar esos umbrales al cargar un gasto y un panel en el
  Resumen mensual.
- **Compras en cuotas**: al cargar un gasto, «Pagar en cuotas» genera una cuota por mes. Se ven en
  cada mes, entran en la proyección como un monto conocido y se pueden cancelar (solo las pendientes
  o toda la compra).
- **Cuentas**: efectivo, bancos y tarjetas, cada una con su saldo (saldo inicial + ingresos − gastos ±
  transferencias). Los gastos e ingresos pueden asignarse a una cuenta y hay transferencias entre ellas.
- **Etiquetas**: marcá gastos de distintas categorías con una etiqueta (un viaje, una mudanza) y mirá
  el total, el desglose y todos los gastos del evento en una pantalla.
- **Varias monedas**: cada gasto o ingreso puede estar en una moneda extra (por defecto USD) con su
  cotización, que se guarda en el movimiento; los informes lo convierten a la moneda principal.
- **Acceso con contraseña** (opcional): con `AUTH_PASSWORD` toda la app y la API piden iniciar
  sesión; la base de datos solo escucha en `127.0.0.1`.
- **App instalable (PWA) y sin conexión**: se instala en el celular o la PC, abre sin red con lo
  último que viste y los gastos o ingresos cargados sin conexión se guardan en el dispositivo y se
  envían solos al volver la red.
- **Bot de Telegram**: mandale «25000 almuerzo» y registra el gasto (ver más abajo).
- **Alertas inteligentes** en el Resumen y un contador en el menú: presupuestos al 80 % / 100 %,
  categorías que gastan bastante más de lo habitual, gastos sueltos fuera de lo común y aviso de que
  a este ritmo el mes cierra en negativo.
- **Metas de ahorro**: cuánto querés juntar y para cuándo; registrás aportes (o retiros) y ves el avance
  y cuánto apartar por mes para llegar a tiempo.
- **Deudas y préstamos**: lo que debés y lo que te deben, con pagos parciales, saldo pendiente y
  vencimientos (los próximos o vencidos aparecen como alertas).
- **Patrimonio**: cuánto tenés en total (saldos iniciales + ingresos − gastos − cuotas que faltan
  pagar), cómo cambió mes a mes y hacia dónde va, con metas y deudas como referencia.
- **Informe mensual en PDF**: resumen, gastos por categoría con gráfico, presupuestos y mayores gastos,
  desde el botón «Descargar informe PDF» del Resumen.
- **Leer tickets con una foto**: «Escanear ticket» en el formulario de gastos (o mandando la foto al bot)
  propone monto, fecha, comercio y categoría para que los revises (OCR local con Tesseract).
- **Frecuentes automáticos** (opcional): con `AUTO_COPY_RECURRING=true` los gastos e ingresos frecuentes
  del mes anterior se copian solos al empezar cada mes.
- **Importar extractos** en CSV: el archivo se lee en el navegador, se eligen las columnas (monto con
  signo o en débito/crédito), se revisa lo que se va a cargar y se detectan los movimientos que ya
  estaban para no duplicarlos.

## Stack

| Capa | Tecnología |
| --- | --- |
| Backend | Python 3.13, FastAPI, SQLModel, Alembic |
| Análisis y proyección | pandas, statsmodels (suavizado exponencial Holt-Winters) |
| Base de datos | PostgreSQL 17 |
| Frontend | React 19, TypeScript, Vite, ECharts |
| Infraestructura | Docker Compose (nginx sirve el frontend y redirige `/api` al backend) |

## Arquitectura

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/arquitectura-oscuro.svg">
  <img alt="Arquitectura: el navegador entra por nginx, que deriva /api al backend FastAPI; el backend guarda en PostgreSQL, habla con la API de Telegram y un servicio aparte hace copias de la base" src="docs/arquitectura.svg">
</picture>

- **Un solo origen**: nginx sirve el build de React y deriva `/api`, `/docs` y `/openapi.json` al
  backend por la red de Compose. El navegador nunca habla directo con la API.
- **Backend**: los routers de `/api` validan y guardan con SQLModel. Los cálculos (reportes,
  proyección, patrimonio, alertas, informe PDF y lectura de tickets) viven en `services/` y trabajan
  siempre en la moneda principal.
- **Tareas de fondo** en el mismo proceso: el bot de Telegram (sondeo), los avisos (cada 15 minutos)
  y la copia de frecuentes (cada hora).
- **Datos**: PostgreSQL con migraciones Alembic que corren solas al arrancar. El servicio `backup`
  hace copias periódicas con `pg_dump` en `./backups`.
- **Sin conexión**: el service worker guarda la app y lo último que viste. Lo que cargás sin red
  queda en una cola y se manda al volver.

## Levantarlo con Docker (recomendado)

Necesitás Docker y Docker Compose.

```bash
cp .env.example .env          # ajustá contraseña, puertos o moneda si querés
docker compose up -d --build  # antes, revisá que los puertos estén libres (ver abajo)
```

### Revisar que los puertos estén libres

Por defecto se usan el 8080 (app), el 8000 (API) y el 5432 (PostgreSQL). Antes del primer
arranque, comprobá que nadie más los esté usando (si cambiaste los puertos en `.env`, ajustá
los números):

```bash
ss -ltn | grep -E ':(8080|8000|5432)\b'    # Linux y WSL
lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(8080|8000|5432)\b'    # macOS
```

Si no muestran nada, están libres. Para saber qué contenedor ocupa un puerto:

```bash
docker ps --filter publish=8000
```

En WSL, un programa de Windows también puede estar usando el puerto. Revisalo desde PowerShell:

```powershell
netstat -ano | findstr "LISTENING" | findstr ":8000 :8080 :5432"
```

Si alguno está ocupado, cambiá `WEB_PORT`, `API_PORT` o `DB_PORT` en `.env` (por ejemplo,
`API_PORT=8001`) y recreá los contenedores:

```bash
docker compose up -d --force-recreate
```

Un puerto ocupado puede dejar al backend y al frontend reiniciándose en bucle (`docker compose ps`
los muestra como `Restarting`).

Después abrí:

- App: <http://localhost:8080>
- Documentación interactiva de la API: <http://localhost:8000/docs> (o el puerto que hayas puesto
  en `API_PORT`)

Las migraciones de la base se aplican solas al arrancar el backend.

### Datos de ejemplo

Para probar con unos 2 años de movimientos inventados, poné `SEED_DEMO_DATA=true` en `.env`
antes del primer arranque, o cargalos cuando quieras:

```bash
docker compose exec backend python -m app.seed          # solo si no hay movimientos
docker compose exec backend python -m app.seed --reset  # borra gastos e ingresos y vuelve a cargar
```

### Comandos útiles

```bash
docker compose logs -f backend   # ver logs de la API
docker compose down              # apagar (los datos quedan en el volumen pgdata)
docker compose down -v           # apagar y borrar la base (¡también borra los datos!)
```

### Copias de seguridad

El servicio `backup` guarda en `./backups` una copia comprimida de la base (`appgastos-AAAAMMDD-HHMMSS.sql.gz`)
al arrancar y luego cada 24 horas, y conserva las últimas 14. Se ajusta en `.env`:

| Variable | Qué hace | Por defecto |
| --- | --- | --- |
| `BACKUP_KEEP` | Cuántas copias se conservan | `14` |
| `BACKUP_INTERVAL_HOURS` | Cada cuántas horas se hace una copia | `24` |
| `BACKUP_DIR` | Carpeta donde se guardan | `./backups` |
| `BACKUP_UID` / `BACKUP_GID` | Usuario y grupo dueños de los archivos (el resultado de `id -u` / `id -g`) | `1000` |

Si tu usuario no es el 1000, definí `BACKUP_UID` y `BACKUP_GID` para poder leer y borrar las copias
sin `sudo`. La carpeta `backups/` está ignorada por git.

**Copias fuera de tu máquina.** Si el disco falla o te roban la computadora, las copias de `./backups`
se pierden con todo lo demás. Sincronizá esa carpeta con otro lugar; con [rclone](https://rclone.org)
(Google Drive, S3, Dropbox, otro servidor por SSH...) es una línea. Después de configurar un destino con
`rclone config`:

```bash
rclone copy ./backups mi-nube:appgastos-backups          # sube las copias que falten
```

Para que se repita sola, agregala a `crontab -e` (por ejemplo, todos los días a las 4:00):

```
0 4 * * * rclone copy /ruta/a/appgastos/backups mi-nube:appgastos-backups
```

`rclone copy` nunca borra en el destino, así que la rotación de `BACKUP_KEEP` no elimina lo ya subido.
Conviene cifrar el destino (`rclone crypt`) si guardás datos financieros en un servicio de terceros.
Probá de vez en cuando que una copia se pueda restaurar.

**Restaurar** una copia (reemplaza los datos actuales):

```bash
gunzip -c backups/appgastos-20261220-030000.sql.gz | docker compose exec -T db psql -U appgastos -d appgastos
```

(Si cambiaste `POSTGRES_USER` o `POSTGRES_DB` en `.env`, usá esos valores.)

## Desarrollo sin Docker

Podés levantar solo la base con Docker (`docker compose up -d db`) y correr el resto en tu máquina.

**Backend** (en `backend/`):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql+psycopg://appgastos:cambiame@localhost:5432/appgastos
alembic upgrade head
uvicorn app.main:app --reload     # http://localhost:8000/docs
```

**Frontend** (en `frontend/`):

```bash
npm install
npm run dev                        # http://localhost:5173 (redirige /api a localhost:8000)
```

Si el 8000 está ocupado, levantá la API en otro puerto y avisale al frontend:

```bash
uvicorn app.main:app --reload --port 8001                # en backend/
VITE_API_PROXY=http://localhost:8001 npm run dev         # en frontend/
```

## Tests y calidad de código

```bash
cd backend
pytest                    # usa SQLite en memoria, no necesita servicios
TEST_DATABASE_URL=postgresql+psycopg://usuario:clave@localhost:5432/appgastos_test pytest
ruff check . && ruff format --check .

cd ../frontend
npm run build             # chequeo de tipos de TypeScript + build
```

El workflow `.github/workflows/ci.yml` corre lo mismo en GitHub Actions en cada push y pull request.

## Acceso con contraseña

Por defecto la app no pide contraseña (pensada para usarla solo en tu máquina). Para protegerla,
definí en `.env`:

```env
AUTH_USERNAME=admin
AUTH_PASSWORD=una-contraseña-larga-y-unica
```

y reiniciá el backend (`docker compose up -d backend`). Entonces la API entera (menos `/api/health`,
`/api/config` y `/api/auth/*`) devuelve 401 sin sesión, y la app muestra el inicio de sesión. La
documentación (`/docs` y `/openapi.json`) pide la misma sesión: abrí primero la app, iniciá sesión y
después entrá a `/docs`. La
sesión es una cookie firmada (`HttpOnly`, `SameSite=Lax`, y `Secure` detrás de HTTPS) que dura
`AUTH_SESSION_DAYS` días (30 por defecto). Cambiar la contraseña cierra todas las sesiones. Tras 5
intentos fallidos desde un mismo origen se bloquea el acceso por 5 minutos.

Si la vas a exponer fuera de tu red, **ponela detrás de HTTPS** (por ejemplo con Caddy o Cloudflare
Tunnel): sin HTTPS la contraseña viaja en claro. El puerto de PostgreSQL (`DB_PORT`) solo escucha en
`127.0.0.1`; el de la API (`API_PORT`) sigue publicado, pero queda protegido por la contraseña.

## Instalar como app y usarla sin conexión

El navegador ofrece «Instalar» (Chrome, Edge) o «Agregar a la pantalla de inicio» (Safari, Chrome en
Android). **Requiere `localhost` o HTTPS**: desde `http://192.168.x.x` el navegador no registra el
service worker y no habilita la instalación.

- Sin conexión se abre la última pantalla vista y se ven los datos de la última visita.
- Los gastos e ingresos **nuevos** se guardan en el dispositivo y se envían solos al volver la red
  (un cartel muestra cuántos quedan pendientes). Editar, borrar y las cuotas necesitan conexión.
  Cada envío lleva una clave (`Idempotency-Key`), así que si la red se corta justo después de que el
  servidor lo guardó, el reintento no lo duplica.
- Si el servidor rechaza uno (por ejemplo, borraste la categoría mientras tanto) queda en
  «Pendientes» con el motivo, para reintentarlo o descartarlo.
- Al cerrar sesión se borran las copias de datos guardadas en el dispositivo.

## Bot de Telegram

1. En Telegram, hablá con [@BotFather](https://t.me/BotFather), creá un bot con `/newbot` y copiá el token.
2. Ponelo en `.env` como `TELEGRAM_BOT_TOKEN=...` y reiniciá el backend.
3. Mandale cualquier mensaje al bot: contesta con tu **ID de chat**. Agregalo a
   `TELEGRAM_ALLOWED_CHAT_IDS=` (varios, separados por coma) y reiniciá de nuevo. Mientras no esté
   en la lista, el bot no registra nada.

El bot sondea a Telegram desde el backend (no hace falta un puerto público). Ejemplos:

| Mensaje | Resultado |
| --- | --- |
| `25000 almuerzo` | Gasto de hoy; la categoría se sugiere por el último gasto con esa descripción |
| `almuerzo 25.000 ayer #restaurantes` | Con fecha (`hoy`, `ayer`, `10/06`, `10/06/2026`) y categoría elegida con `#` |
| `45k super` · `25 mil taxi` | `k` y `mil` multiplican por mil |
| `ingreso 3.000.000 sueldo` | Ingreso |
| `usd 10 netflix` · `usd 10 netflix @7500` | Moneda extra, con la última cotización o la indicada |

Si le mandás la **foto de un ticket**, lo lee, te muestra el monto, la fecha, el comercio y la categoría
que entendió, y lo guarda cuando contestás «sí» (con «no» lo descarta; cualquier otro mensaje lo
reemplaza, por ejemplo el gasto corregido a mano).

Comandos: `/resumen` (cómo va el mes), `/deshacer` (borra lo último cargado por ese chat),
`/categorias`, `/avisos` y `/ayuda`. Si un gasto hace que una categoría cruce el 80 % o el 100 % de su
presupuesto, el bot lo avisa en la respuesta. Se usa la zona horaria `TIMEZONE`
(`America/Asuncion` por defecto) para decidir qué es «hoy».

### Avisos

Además de contestar, el bot te escribe solo a los chats autorizados:

- **Alertas nuevas**: las mismas del panel (presupuestos, gastos inusuales, mes en negativo, deudas por
  vencer, metas atrasadas), cada una una sola vez. La primera vez llegan las que ya estén activas.
- **Resumen semanal**: los lunes, lo gastado la semana anterior contra la previa, las categorías que más
  pesaron y cómo va el mes.
- **Recordatorio**: si pasan `TELEGRAM_REMINDER_DAYS` días (3) sin cargar ningún gasto ni ingreso, una
  vez por cada racha.

Solo escribe entre `TELEGRAM_NOTIFY_HOUR` (9) y `TELEGRAM_QUIET_HOUR` (22), en `TIMEZONE`; lo que
quede fuera de ese horario sale a la mañana. Cada chat elige qué recibe con `/avisos` (`/avisos on`,
`/avisos off`, `/avisos alertas`, `/avisos semanal`, `/avisos recordatorio`); por defecto recibe todo.

## Patrimonio

La pantalla **Patrimonio** muestra cuánto tenés en total, en la moneda principal:

> saldos iniciales de las cuentas + todos los ingresos − todos los gastos (hasta hoy) − cuotas que faltan pagar

- Sin cuentas cargadas arranca en 0 en el mes de tu primer movimiento: es lo que ahorraste desde
  entonces. Si tenías plata antes, creá una cuenta con ese saldo inicial.
- Los gastos con fecha futura (cuotas, frecuentes ya copiados) cuentan recién en su fecha, pero una
  compra en cuotas baja el patrimonio por el total al comprarla: lo que falta pagar ya es una deuda.
- Las **metas** y las **deudas** se muestran como referencia y no se suman: sus aportes, préstamos y
  pagos no se cargan como ingresos ni gastos, así que contarlos de nuevo duplicaría la plata.
- El gráfico trae la variación de cada mes y una proyección de 6 meses con el modelo de Proyección.

![Patrimonio](docs/patrimonio.png)

## Alertas

`GET /api/alerts?month=YYYY-MM` reúne, para el mes elegido:

- **Presupuestos** al 80 % o al 100 %.
- **Categoría inusual**: lo gastado supera en más de 2 desvíos (y al menos un 50 %) el promedio de
  los 6 meses anteriores. Hace falta que la categoría tenga gastos en 3 de esos 6 meses, y las
  cuotas no cuentan (ya estaban previstas).
- **Gasto suelto fuera de lo común**: más de 3 veces la mediana de su categoría y mayor que cualquier
  gasto de los últimos 6 meses.
- **Proyección**: solo para el mes actual y el siguiente. Si los gastos estimados (la proyección, o
  lo ya gastado si es más) superan a los ingresos esperados, avisa que el mes cerraría en negativo;
  si pasan del 90 % del ingreso, que queda poco margen.

- **Deudas**: vencidas o con vencimiento en los próximos 7 días (solo en el mes actual).
- **Metas**: las que pasaron su fecha objetivo sin llegar al monto (solo en el mes actual).

Las alertas se pueden descartar con la × (se recuerda en ese navegador).

## Frecuentes automáticos

Con `AUTO_COPY_RECURRING=true` en `.env` (y reiniciando el backend), el primer día que el backend esté
corriendo a partir del día `AUTO_COPY_DAY` (1 por defecto, hasta 28) copia al mes en curso los gastos
e ingresos marcados como frecuentes del mes anterior, igual que el botón «Copiar frecuentes» pero sin
revisar. Con el monto del mes anterior, así que ajustá los que varíen (luz, agua).

- Es **una vez por mes**: queda registrado, así que si borrás algo de lo copiado no se vuelve a crear.
- No duplica lo que ya hayas cargado o copiado a mano (misma descripción y categoría).
- Revisa cada hora; si el backend está apagado el día 1, lo hace al volver a arrancar.

## Leer tickets (OCR)

La imagen se procesa con [Tesseract](https://github.com/tesseract-ocr/tesseract) dentro de tu propio
contenedor (`backend`): no sale a ningún servicio externo. Busca el total en las líneas «TOTAL», la
fecha (`dd/mm/aaaa`) y el nombre del comercio en las primeras líneas, y sugiere la categoría del último
gasto con ese mismo comercio. Es una estimación: **siempre se muestra para confirmar** y avisa qué no
encontró. Funciona mejor con fotos de frente, bien iluminadas y sin arrugas. Las fotos se limitan a
8 MB y no se guardan.

Con `docker compose` ya viene instalado. Si corrés el backend sin Docker, instalá `tesseract-ocr` y el
idioma español (`tesseract-ocr-spa`) en tu sistema; sin eso, el botón avisa que no está disponible.

## Monedas extra

La moneda principal (`CURRENCY_CODE`) es la de todos los informes. Para cargar movimientos en otras
monedas, listalas en `EXTRA_CURRENCIES` (separadas por coma, por defecto `USD`) y reiniciá el backend:

```env
EXTRA_CURRENCIES=USD,BRL,EUR
```

Al elegir una moneda extra, el formulario pide la **cotización** (cuántas unidades de la moneda
principal vale una de la extra) y propone la última usada. La cotización queda guardada en cada
movimiento: los informes, saldos y presupuestos lo cuentan a ese valor y no cambian después. Las
importaciones de extractos se hacen siempre en la moneda principal.

## Cómo se calcula la proyección

El gasto se divide en dos partes:

1. **Gastos frecuentes**: se asumen estables y se proyectan con el promedio de los últimos 3 meses.
2. **Gastos variables**: se proyectan con suavizado exponencial de `statsmodels`, según la historia
   disponible:
   - 24 meses o más: Holt-Winters con tendencia y estacionalidad anual (captura diciembre, vacaciones, etc.).
   - 6 a 23 meses: Holt con tendencia amortiguada.
   - Menos de 6 meses: promedio de los últimos meses.

Las **cuotas** ya registradas no pasan por el modelo: se suman tal cual a los meses en que vencen, y
se excluyen de la historia con la que se entrena para no repetirlas. Los ingresos se proyectan con
el promedio de los últimos 3 meses. El rango estimado es aproximado
(±1,96 desvíos de los residuos del modelo, creciendo con el horizonte). La proyección arranca en el
mes actual y usa como historia los meses anteriores. El modelo está en
`backend/app/services/projection.py`, así que es fácil cambiarlo por otro (Prophet, ARIMA, etc.).

![Proyección](docs/proyeccion.png)

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET/POST | `/api/categories` | Listar (con la cantidad de gastos de cada una) y crear categorías |
| PATCH/DELETE | `/api/categories/{id}` | Editar y borrar; con gastos exige `?reassign_to=<id>` para moverlos |
| GET/POST | `/api/income-categories` | Categorías de ingresos (misma forma que las de gastos) |
| PATCH/DELETE | `/api/income-categories/{id}` | Editar y borrar; con ingresos usá `?reassign_to=<id>` o `?clear=true` |
| GET/POST | `/api/expenses` | Listar (filtros `month=YYYY-MM`, `category_id`, `is_recurring`, `tag_id`, `account_id`) y crear; admite `currency`, `exchange_rate`, `account_id` y `tags` (nombres). `POST` acepta la cabecera `Idempotency-Key`: repetida, devuelve el gasto ya creado |
| PATCH/DELETE | `/api/expenses/{id}` | Editar y borrar |
| GET | `/api/expenses/copy-recurring?month=YYYY-MM` | Qué gastos frecuentes se copiarían al mes (para revisar) |
| POST | `/api/expenses/copy-recurring?month=YYYY-MM` | Los copia; con cuerpo `{"items": [{"source_id", "amount"}]}` copia solo esos, con ese monto |
| GET | `/api/expenses/suggestions?q=texto` | Descripciones ya usadas, con su categoría y monto más recientes |
| GET | `/api/expenses/export?start=YYYY-MM-DD&end=YYYY-MM-DD` | CSV de gastos (ambas fechas son opcionales) |
| GET/POST | `/api/incomes` | Listar y crear ingresos (`POST` también acepta `Idempotency-Key`) |
| PATCH/DELETE | `/api/incomes/{id}` | Editar y borrar |
| GET/POST | `/api/incomes/copy-recurring?month=YYYY-MM` | Ver y copiar los ingresos fijos del mes anterior (igual que en gastos) |
| GET | `/api/incomes/suggestions?q=texto` | Sugerencias de descripción para ingresos |
| GET | `/api/incomes/export?start=…&end=…` | CSV de ingresos |
| GET | `/api/budgets` · `/api/budgets/status?month=YYYY-MM` | Límites por categoría y su avance en el mes |
| PUT/DELETE | `/api/budgets/{category_id}` | Fijar (`{"amount"}`) o quitar el límite de una categoría |
| GET/POST | `/api/accounts` | Cuentas con saldo; crear |
| PATCH/DELETE | `/api/accounts/{id}` | Editar y borrar; con movimientos usá `?reassign_to=<id>` o `?clear=true` |
| GET/POST | `/api/transfers` | Transferencias entre cuentas (filtro `month`) |
| PATCH/DELETE | `/api/transfers/{id}` | Editar y borrar |
| GET | `/api/tags` · `/api/tags/{id}` | Etiquetas con totales; detalle por categoría y por mes |
| PATCH/DELETE | `/api/tags/{id}` | Renombrar y borrar (los gastos se conservan) |
| GET/POST | `/api/installments` | Compras en cuotas; al crear genera un gasto por cuota |
| GET/DELETE | `/api/installments/{id}` | Detalle; `DELETE ?scope=pending` conserva lo ya vencido |
| GET/POST | `/api/goals` | Metas de ahorro con avance y aporte mensual sugerido; crear |
| PATCH/DELETE | `/api/goals/{id}` | Editar y borrar (borra también sus aportes) |
| GET/POST | `/api/goals/{id}/contributions` | Aportes de la meta; con monto negativo es un retiro |
| DELETE | `/api/goals/{id}/contributions/{contribution_id}` | Borrar un aporte |
| GET/POST | `/api/debts` | Deudas y préstamos (`kind`: `owe` yo debo, `owed` me deben) con lo pagado y lo pendiente |
| PATCH/DELETE | `/api/debts/{id}` | Editar y borrar (borra también sus pagos) |
| GET/POST | `/api/debts/{id}/payments` | Pagos de la deuda (no pueden superar lo pendiente) |
| DELETE | `/api/debts/{id}/payments/{payment_id}` | Borrar un pago |
| POST | `/api/receipts/scan` | Sube la foto de un ticket (multipart, campo `file`) y devuelve el gasto propuesto; no guarda nada |
| GET | `/api/net-worth?months=24` | Patrimonio de hoy, su composición, la evolución mensual y una proyección a 6 meses |
| GET | `/api/alerts?month=YYYY-MM` | Alertas del mes (presupuestos, gastos inusuales, proyección) |
| POST | `/api/auth/login` · `/api/auth/logout` · GET `/api/auth/me` | Sesión (con `AUTH_PASSWORD` configurada) |
| GET | `/api/currencies` | Monedas extra con la última cotización usada |
| POST | `/api/import/preview` | Marca duplicados (`exact` / `similar`) y sugiere categoría para cada fila |
| POST | `/api/import/commit` | Crea los movimientos importados en una sola transacción |
| GET | `/api/reports/monthly?month=YYYY-MM` | Resumen del mes con comparaciones |
| GET | `/api/reports/monthly.pdf?month=YYYY-MM` | El informe del mes en PDF |
| GET | `/api/reports/yearly?year=YYYY` | Resumen anual |
| GET | `/api/reports/trend?month=YYYY-MM&months=12` | Serie de los últimos N meses |
| GET | `/api/reports/compare?period=YYYY-MM&base=YYYY-MM` | Compara dos meses |
| GET | `/api/reports/projection?months=6` | Proyección de N meses |

## Estructura

```
.
├── backend/
│   ├── app/
│   │   ├── main.py            # app FastAPI, CORS y rutas
│   │   ├── config.py          # configuración por variables de entorno
│   │   ├── models.py          # tablas y esquemas (SQLModel)
│   │   ├── periods.py         # utilidades de meses
│   │   ├── seed.py            # categorías por defecto y datos de ejemplo
│   │   ├── routers/           # endpoints
│   │   └── services/          # reportes y proyección (pandas, statsmodels)
│   ├── alembic/               # migraciones
│   └── tests/
├── frontend/
│   └── src/
│       ├── pages/             # pantallas
│       ├── components/        # gráfico ECharts y componentes comunes
│       ├── offlineQueue.ts    # cola de movimientos cargados sin conexión
│       ├── alerts.ts          # mensajes de alertas y descartes
│       └── importCsv.ts       # lectura de extractos CSV
│       └── api.ts             # cliente de la API (más public/sw.js y manifest.webmanifest)
├── docker/backup.sh           # script del servicio de copias de seguridad
├── backups/                   # copias de la base (ignoradas por git)
├── docker-compose.yml
└── .env.example
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
