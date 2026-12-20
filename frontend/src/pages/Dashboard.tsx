import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import Chart, { type ChartOption } from "../components/Chart";
import { Delta, Kpi, MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, useFormat } from "../format";
import { useAsync } from "../hooks";

export default function Dashboard() {
  const fmt = useFormat();
  const [params, setParams] = useSearchParams();
  const month = params.get("mes") ?? currentMonth();
  const setMonth = (value: string) => setParams({ mes: value });

  const report = useAsync(() => api.monthly(month), [month]);
  const trend = useAsync(() => api.trend(month, 12), [month]);
  const r = report.data;

  const pieOption = useMemo<ChartOption>(
    () => ({
      tooltip: { trigger: "item", valueFormatter: (v: number) => fmt.money(v) },
      legend: { type: "scroll", bottom: 0 },
      series: [
        {
          type: "pie",
          radius: ["45%", "72%"],
          itemStyle: { borderColor: "#fff", borderWidth: 2 },
          label: { formatter: "{b}\n{d}%" },
          data: (r?.by_category ?? [])
            .filter((c) => c.current > 0)
            .map((c) => ({ name: c.name, value: c.current, itemStyle: { color: c.color } })),
        },
      ],
    }),
    [r, fmt],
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
      </PageHeader>
      <Status loading={report.loading && !r} error={report.error} />
      {r && (
        <>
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
                <Chart option={pieOption} />
              ) : (
                <p className="muted">No hay gastos cargados en este mes.</p>
              )}
            </section>
            <section className="card">
              <h2>Comparación por categoría</h2>
              <Chart option={compareOption} />
            </section>
          </div>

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
                      <span className="dot" style={{ background: c.color }} /> {c.name}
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
