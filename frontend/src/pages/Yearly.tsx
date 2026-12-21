import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import Chart, { type ChartClick, type ChartOption } from "../components/Chart";
import { Delta, Kpi, PageHeader, Status } from "../components/ui";
import { expensesPath, useFormat } from "../format";
import { useAsync } from "../hooks";

export default function Yearly() {
  const fmt = useFormat();
  const [year, setYear] = useState(new Date().getFullYear());
  const { data: r, loading, error } = useAsync(() => api.yearly(year), [year]);
  const navigate = useNavigate();

  function openBar({ seriesIndex, dataIndex }: ChartClick) {
    // Las primeras series son las categorías; la última (ingresos) no lleva a ningún lado.
    const category = r?.by_category[seriesIndex];
    if (r && category) navigate(expensesPath(r.months[dataIndex].period, category.category_id));
  }

  const stackedOption = useMemo<ChartOption>(() => {
    const months = r?.months ?? [];
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { type: "scroll", top: 0 },
      grid: { left: 8, right: 16, bottom: 8, top: 40, containLabel: true },
      xAxis: { type: "category", data: months.map((m) => fmt.monthShort(m.period)) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        ...(r?.by_category ?? []).map((c) => ({
          name: c.name,
          type: "bar",
          stack: "gastos",
          emphasis: { focus: "series" },
          itemStyle: { color: c.color },
          data: c.monthly,
        })),
        {
          name: "Ingresos",
          type: "line",
          smooth: true,
          itemStyle: { color: "#2e9e5b" },
          data: months.map((m) => m.income),
        },
      ],
    };
  }, [r, fmt]);

  const yoyOption = useMemo<ChartOption>(() => {
    const months = r?.months ?? [];
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { top: 0 },
      grid: { left: 8, right: 16, bottom: 8, top: 36, containLabel: true },
      xAxis: { type: "category", data: months.map((m) => fmt.monthShort(m.period).split(" ")[0]) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        { name: `Gastos ${year}`, type: "bar", itemStyle: { color: "#2f6fde" }, data: months.map((m) => m.expense) },
        { name: `Gastos ${year - 1}`, type: "bar", itemStyle: { color: "#f2b25c" }, data: months.map((m) => m.previous_year_expense) },
      ],
    };
  }, [r, fmt, year]);

  return (
    <>
      <PageHeader title="Vista anual">
        <div className="month-picker">
          <button type="button" className="ghost" onClick={() => setYear(year - 1)}>‹</button>
          <strong>{year}</strong>
          <button type="button" className="ghost" onClick={() => setYear(year + 1)}>›</button>
        </div>
      </PageHeader>
      <Status loading={loading && !r} error={error} />
      {r && (
        <>
          <div className="grid kpis">
            <Kpi title={`Ingresos ${year}`} value={fmt.money(r.totals.income)}>
              <Delta value={r.comparison.delta_pct.income} label={`vs. ${year - 1}`} />
            </Kpi>
            <Kpi title={`Gastos ${year}`} value={fmt.money(r.totals.expense)}>
              <Delta inverse value={r.comparison.delta_pct.expense} label={`vs. ${year - 1}`} />
            </Kpi>
            <Kpi title="Balance del año" value={fmt.money(r.totals.balance)}>
              <span className="muted">{year - 1}: {fmt.money(r.comparison.totals.balance)}</span>
            </Kpi>
            <Kpi
              title="Tasa de ahorro"
              value={r.totals.savings_rate === null ? "—" : `${r.totals.savings_rate.toFixed(1)} %`}
            >
              <span className="muted">Gasto mensual promedio: {fmt.money(r.totals.expense / 12)}</span>
            </Kpi>
          </div>
          <section className="card">
            <h2>Gastos por mes y categoría</h2>
            <p className="muted hint">Hacé clic en un tramo de una barra para ver esos gastos.</p>
            <Chart option={stackedOption} height={380} onClick={openBar} />
          </section>
          <section className="card">
            <h2>Mismo mes, año anterior</h2>
            <Chart option={yoyOption} />
          </section>
          <section className="card">
            <h2>Categorías en el año</h2>
            <table>
              <thead>
                <tr>
                  <th>Categoría</th>
                  <th className="num">{year}</th>
                  <th className="num">{year - 1}</th>
                  <th className="num">Var.</th>
                </tr>
              </thead>
              <tbody>
                {r.by_category.map((c) => (
                  <tr key={c.category_id}>
                    <td><span className="dot" style={{ background: c.color }} /> {c.name}</td>
                    <td className="num">{fmt.money(c.total)}</td>
                    <td className="num">{fmt.money(c.previous_year)}</td>
                    <td className="num"><Delta inverse value={c.delta_pct} /></td>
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
