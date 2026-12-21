import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import Chart, { type ChartClick, type ChartOption } from "../components/Chart";
import { Delta, Kpi, MonthPicker, PageHeader, Status } from "../components/ui";
import { currentMonth, expensesPath, shiftMonth, useFormat } from "../format";
import { useAsync } from "../hooks";

export default function Compare() {
  const fmt = useFormat();
  const [period, setPeriod] = useState(currentMonth());
  const [base, setBase] = useState(shiftMonth(currentMonth(), -12));
  const { data: r, loading, error } = useAsync(() => api.compare(period, base), [period, base]);
  const navigate = useNavigate();

  function openBar({ seriesIndex, dataIndex }: ChartClick) {
    if (!r) return;
    const month = seriesIndex === 0 ? r.period : r.comparison.period;
    navigate(expensesPath(month, r.by_category[dataIndex].category_id));
  }

  const option = useMemo<ChartOption>(() => {
    const rows = r?.by_category ?? [];
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { top: 0 },
      grid: { left: 8, right: 24, bottom: 8, top: 36, containLabel: true },
      yAxis: { type: "category", inverse: true, data: rows.map((c) => c.name) },
      xAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        { name: fmt.month(period), type: "bar", itemStyle: { color: "#2f6fde" }, data: rows.map((c) => c.current) },
        { name: fmt.month(base), type: "bar", itemStyle: { color: "#f2b25c" }, data: rows.map((c) => c.base) },
      ],
    };
  }, [r, fmt, period, base]);

  return (
    <>
      <PageHeader title="Comparar periodos" />
      <div className="card toolbar">
        <label>
          Periodo
          <MonthPicker value={period} onChange={setPeriod} />
        </label>
        <label>
          Contra
          <MonthPicker value={base} onChange={setBase} />
        </label>
        <div className="quick">
          <button type="button" className="ghost" onClick={() => setBase(shiftMonth(period, -1))}>Mes anterior</button>
          <button type="button" className="ghost" onClick={() => setBase(shiftMonth(period, -12))}>Mismo mes del año anterior</button>
        </div>
      </div>
      <Status loading={loading && !r} error={error} />
      {r && (
        <>
          <div className="grid kpis">
            <Kpi title="Ingresos" value={fmt.money(r.totals.income)}>
              <span className="muted">Base: {fmt.money(r.comparison.totals.income)}</span>
              <Delta value={r.comparison.delta_pct.income} />
            </Kpi>
            <Kpi title="Gastos" value={fmt.money(r.totals.expense)}>
              <span className="muted">Base: {fmt.money(r.comparison.totals.expense)}</span>
              <Delta inverse value={r.comparison.delta_pct.expense} />
            </Kpi>
            <Kpi title="Balance" value={fmt.money(r.totals.balance)}>
              <span className="muted">Base: {fmt.money(r.comparison.totals.balance)}</span>
              <Delta value={r.comparison.delta_pct.balance} />
            </Kpi>
          </div>
          <section className="card">
            <h2>Diferencias por categoría</h2>
            <p className="muted hint">Hacé clic en una barra para ver esos gastos.</p>
            <Chart option={option} height={Math.max(260, (r.by_category.length || 1) * 48)} onClick={openBar} />
            <table>
              <thead>
                <tr>
                  <th>Categoría</th>
                  <th className="num">{fmt.month(period)}</th>
                  <th className="num">{fmt.month(base)}</th>
                  <th className="num">Diferencia</th>
                  <th className="num">Var.</th>
                </tr>
              </thead>
              <tbody>
                {r.by_category.map((c) => (
                  <tr key={c.category_id}>
                    <td><span className="dot" style={{ background: c.color }} /> {c.name}</td>
                    <td className="num">{fmt.money(c.current)}</td>
                    <td className="num">{fmt.money(c.base)}</td>
                    <td className="num">{fmt.money(c.delta)}</td>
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
