# AppGastos

Aplicación web para gestionar gastos e ingresos personales, pensada para correr en tu propia
máquina. Todo es open source: FastAPI, PostgreSQL, React y ECharts.

![Resumen mensual](docs/resumen.png)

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
sin `sudo`. La carpeta `backups/` está ignorada por git; guardá copias también fuera de tu máquina
si los datos te importan.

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
| GET/POST | `/api/expenses` | Listar (filtros `month=YYYY-MM`, `category_id`, `is_recurring`, `tag_id`, `account_id`) y crear; admite `currency`, `exchange_rate`, `account_id` y `tags` (nombres) |
| PATCH/DELETE | `/api/expenses/{id}` | Editar y borrar |
| GET | `/api/expenses/copy-recurring?month=YYYY-MM` | Qué gastos frecuentes se copiarían al mes (para revisar) |
| POST | `/api/expenses/copy-recurring?month=YYYY-MM` | Los copia; con cuerpo `{"items": [{"source_id", "amount"}]}` copia solo esos, con ese monto |
| GET | `/api/expenses/suggestions?q=texto` | Descripciones ya usadas, con su categoría y monto más recientes |
| GET | `/api/expenses/export?start=YYYY-MM-DD&end=YYYY-MM-DD` | CSV de gastos (ambas fechas son opcionales) |
| GET/POST | `/api/incomes` | Listar y crear ingresos |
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
| GET | `/api/currencies` | Monedas extra con la última cotización usada |
| POST | `/api/import/preview` | Marca duplicados (`exact` / `similar`) y sugiere categoría para cada fila |
| POST | `/api/import/commit` | Crea los movimientos importados en una sola transacción |
| GET | `/api/reports/monthly?month=YYYY-MM` | Resumen del mes con comparaciones |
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
│       └── api.ts             # cliente de la API
├── docker/backup.sh           # script del servicio de copias de seguridad
├── backups/                   # copias de la base (ignoradas por git)
├── docker-compose.yml
└── .env.example
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
