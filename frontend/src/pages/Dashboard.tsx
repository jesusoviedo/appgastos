import { useMemo } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, monthlyPdfUrl } from "../api";
import AlertsPanel from "../components/AlertsPanel";
import BudgetBar from "../components/BudgetBar";
import Chart, { type ChartClick, type ChartOption } from "../components/Chart";
import { Delta, EmptyState, Kpi, MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, expensesPath, useFormat } from "../format";
import { useAsync, useDarkMode } from "../hooks";

export default function Dashboard() {
  const fmt = useFormat();
  const [params, setParams] = useSearchParams();
  const month = params.get("mes") ?? currentMonth();
  const setMonth = (value: string) => setParams({ mes: value });

  const report = useAsync(() => api.monthly(month), [month]);
  const trend = useAsync(() => api.trend(month, 12), [month]);
  const budgets = useAsync(() => api.budgets(month), [month]);
  const alerts = useAsync(() => api.alerts(month), [month]);
  const r = report.data;
  const navigate = useNavigate();
  const dark = useDarkMode();

  function openSlice({ data }: ChartClick) {
    if (r) navigate(expensesPath(r.period, (data as { categoryId: number }).categoryId));
  }

  function openBar({ seriesIndex, dataIndex }: ChartClick) {
    if (!r) return;
    const periods = [r.period, r.comparisons.previous.period, r.comparisons.same_month_last_year.period];
    navigate(expensesPath(periods[seriesIndex], r.by_category[dataIndex].category_id));
  }

  const pieOption = useMemo<ChartOption>(
    () => ({
      tooltip: { trigger: "item", valueFormatter: (v: number) => fmt.money(v) },
      legend: { type: "scroll", bottom: 0 },
      series: [
        {
          type: "pie",
          radius: ["45%", "72%"],
          center: ["50%", "46%"],
          itemStyle: { borderColor: dark ? "#1b2233" : "#fff", borderWidth: 2 },
          label: { formatter: "{b}\n{d}%", lineHeight: 16 },
          data: (r?.by_category ?? [])
            .filter((c) => c.current > 0)
            .map((c) => ({ name: c.name, value: c.current, categoryId: c.category_id, itemStyle: { color: c.color } })),
        },
      ],
    }),
    [r, fmt, dark],
  );

  const compareOption = useMemo<ChartOption>(() => {
    const cats = r?.by_category ?? [];
    const prev = r?.comparisons.previous.period ?? "";
    const yoy = r?.comparisons.same_month_last_year.period ?? "";
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { top: 0 },
      grid: { left: 8, right: 16, bottom: 8, top: 36, containLabel: true },
      xAxis: { type: "category", data: cats.map((c) => c.name), axisLabel: { interval: 0, rotate: 30 } },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        { name: r ? fmt.month(r.period) : "Actual", type: "bar", data: cats.map((c) => c.current), itemStyle: { color: "#2f6fde" } },
        { name: prev ? fmt.month(prev) : "Mes anterior", type: "bar", data: cats.map((c) => c.previous), itemStyle: { color: "#9db8ee" } },
        { name: yoy ? fmt.month(yoy) : "Año anterior", type: "bar", data: cats.map((c) => c.same_month_last_year), itemStyle: { color: "#f2b25c" } },
      ],
    };
  }, [r, fmt]);

  const trendOption = useMemo<ChartOption>(() => {
    const points = trend.data ?? [];
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { top: 0 },
      grid: { left: 8, right: 16, bottom: 8, top: 36, containLabel: true },
      xAxis: { type: "category", data: points.map((p) => fmt.monthShort(p.period)) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        { name: "Ingresos", type: "line", smooth: true, data: points.map((p) => p.income), itemStyle: { color: "#2e9e5b" } },
        { name: "Gastos", type: "line", smooth: true, data: points.map((p) => p.expense), itemStyle: { color: "#d9534f" } },
        { name: "Balance", type: "bar", data: points.map((p) => p.balance), itemStyle: { color: "#9db8ee" } },
      ],
    };
  }, [trend.data, fmt]);

  return (
    <>
      <PageHeader title="Resumen mensual">
        <MonthPicker value={month} onChange={setMonth} />
        <a className="button ghost" href={monthlyPdfUrl(month)} download={`informe-${month}.pdf`}>
          Descargar informe PDF
        </a>
      </PageHeader>
      <Status loading={report.loading && !r} error={report.error} />
      {r && (
        <>
          <AlertsPanel period={r.period} items={alerts.data?.items ?? []} />
          <div className="grid kpis">
            <Kpi title="Ingresos" value={fmt.money(r.totals.income)}>
              <Delta value={r.comparisons.previous.delta_pct.income} label="vs. mes anterior" />
              <Delta value={r.comparisons.same_month_last_year.delta_pct.income} label="vs. año anterior" />
            </Kpi>
            <Kpi title="Gastos" value={fmt.money(r.totals.expense)}>
              <Delta inverse value={r.comparisons.previous.delta_pct.expense} label="vs. mes anterior" />
              <Delta inverse value={r.comparisons.same_month_last_year.delta_pct.expense} label="vs. año anterior" />
            </Kpi>
            <Kpi title="Balance" value={fmt.money(r.totals.balance)}>
              <span className="muted">
                Mes anterior: {fmt.money(r.comparisons.previous.totals.balance)}
              </span>
              <span className="muted">
                Año anterior: {fmt.money(r.comparisons.same_month_last_year.totals.balance)}
              </span>
            </Kpi>
            <Kpi
              title="Tasa de ahorro"
              value={r.totals.savings_rate === null ? "—" : `${r.totals.savings_rate.toFixed(1)} %`}
            >
              <span className="muted">Frecuentes: {fmt.money(r.totals.recurring_expense)}</span>
              <span className="muted">Variables: {fmt.money(r.totals.variable_expense)}</span>
            </Kpi>
          </div>

          <div className="grid two">
            <section className="card">
              <h2>Gastos por categoría</h2>
              {r.by_category.some((c) => c.current > 0) ? (
                <>
                  <p className="muted hint">Hacé clic en una categoría para ver sus gastos.</p>
                  <Chart option={pieOption} onClick={openSlice} />
                </>
              ) : (
                <EmptyState message="No hay gastos cargados en este mes.">
                  <Link className="button" to={expensesPath(r.period)}>Cargar gastos de {fmt.month(r.period)}</Link>
                </EmptyState>
              )}
            </section>
            <section className="card">
              <h2>Comparación por categoría</h2>
              <Chart option={compareOption} onClick={openBar} />
            </section>
          </div>

          <section className="card">
            <h2>Presupuestos</h2>
            {budgets.data && budgets.data.items.length > 0 ? (
              <>
                <div className="budget-list">
                  {[...budgets.data.items]
                    .sort((a, b) => b.pct - a.pct)
                    .map((item) => (
                      <div key={item.category_id}>
                        <div className="budget-name">
                          <span className="dot" style={{ background: item.color }} />
                          <Link to={expensesPath(r.period, item.category_id)}>{item.name}</Link>
                        </div>
                        <BudgetBar item={item} />
                      </div>
                    ))}
                </div>
                <p className="budget-link">
                  <Link to={`/presupuestos?mes=${r.period}`}>Ajustar presupuestos</Link>
                </p>
              </>
            ) : (
              <EmptyState message="Todavía no definiste límites mensuales por categoría.">
                <Link className="button" to={`/presupuestos?mes=${r.period}`}>Definir presupuestos</Link>
              </EmptyState>
            )}
          </section>

          <section className="card">
            <h2>Últimos 12 meses</h2>
            <Chart option={trendOption} />
          </section>

          <section className="card">
            <h2>Detalle por categoría</h2>
            <table>
              <thead>
                <tr>
                  <th>Categoría</th>
                  <th className="num">{fmt.month(r.period)}</th>
                  <th className="num">% del mes</th>
                  <th className="num">{fmt.month(r.comparisons.previous.period)}</th>
                  <th className="num">Var.</th>
                  <th className="num">{fmt.month(r.comparisons.same_month_last_year.period)}</th>
                  <th className="num">Var.</th>
                </tr>
              </thead>
              <tbody>
                {r.by_category.map((c) => (
                  <tr key={c.category_id}>
                    <td>
                      <span className="dot" style={{ background: c.color }} />{" "}
                      <Link to={expensesPath(r.period, c.category_id)}>{c.name}</Link>
                    </td>
                    <td className="num">{fmt.money(c.current)}</td>
                    <td className="num">{c.share.toFixed(1)} %</td>
                    <td className="num">{fmt.money(c.previous)}</td>
                    <td className="num"><Delta inverse value={c.delta_pct_previous} /></td>
                    <td className="num">{fmt.money(c.same_month_last_year)}</td>
                    <td className="num"><Delta inverse value={c.delta_pct_last_year} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </>
  );
}
