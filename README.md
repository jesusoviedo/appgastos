# AppGastos

Aplicación web para gestionar gastos e ingresos personales, pensada para correr en tu propia
máquina. Todo es open source: FastAPI, PostgreSQL, React y ECharts.

![Resumen mensual](docs/resumen.png)

## Qué hace

- **Gastos**: cargá monto, fecha, descripción y categoría, y marcá si es un **gasto frecuente**
  (alquiler, servicios, cuotas). Un botón copia los gastos frecuentes del mes anterior al mes actual.
- **Categorías**: creá, editá y borrá categorías con su color. Arranca con 10 categorías por defecto.
- **Ingresos**: cargá tus ingresos mensuales (fijos o extras) y copiá los fijos del mes anterior.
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
docker compose down -v           # apagar y borrar la base
```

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

## Cómo se calcula la proyección

El gasto se divide en dos partes:

1. **Gastos frecuentes**: se asumen estables y se proyectan con el promedio de los últimos 3 meses.
2. **Gastos variables**: se proyectan con suavizado exponencial de `statsmodels`, según la historia
   disponible:
   - 24 meses o más: Holt-Winters con tendencia y estacionalidad anual (captura diciembre, vacaciones, etc.).
   - 6 a 23 meses: Holt con tendencia amortiguada.
   - Menos de 6 meses: promedio de los últimos meses.

Los ingresos se proyectan con el promedio de los últimos 3 meses. El rango estimado es aproximado
(±1,96 desvíos de los residuos del modelo, creciendo con el horizonte). La proyección arranca en el
mes actual y usa como historia los meses anteriores. El modelo está en
`backend/app/services/projection.py`, así que es fácil cambiarlo por otro (Prophet, ARIMA, etc.).

![Proyección](docs/proyeccion.png)

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET/POST | `/api/categories` | Listar y crear categorías |
| PATCH/DELETE | `/api/categories/{id}` | Editar y borrar (no deja borrar si tiene gastos) |
| GET/POST | `/api/expenses` | Listar (filtros `month=YYYY-MM`, `category_id`, `is_recurring`) y crear |
| PATCH/DELETE | `/api/expenses/{id}` | Editar y borrar |
| POST | `/api/expenses/copy-recurring?month=YYYY-MM` | Copia los gastos frecuentes del mes anterior |
| GET/POST | `/api/incomes` | Listar y crear ingresos |
| PATCH/DELETE | `/api/incomes/{id}` | Editar y borrar |
| POST | `/api/incomes/copy-recurring?month=YYYY-MM` | Copia los ingresos fijos del mes anterior |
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
├── docker-compose.yml
└── .env.example
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
