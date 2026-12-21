import { useMemo, useState } from "react";
import { api } from "../api";
import Chart, { type ChartOption } from "../components/Chart";
import { Kpi, PageHeader, Status } from "../components/ui";
import { useFormat } from "../format";
import { useAsync } from "../hooks";

export default function ProjectionPage() {
  const fmt = useFormat();
  const [months, setMonths] = useState(6);
  const [history, setHistory] = useState(36);
  const { data: p, loading, error } = useAsync(() => api.projection(months, history), [months, history]);

  const option = useMemo<ChartOption>(() => {
    if (!p) return {};
    const hist = p.history;
    const fc = p.forecast;
    const labels = [...hist.map((h) => h.period), ...fc.map((f) => f.period)];
    const pad = (n: number) => Array<number | null>(n).fill(null);
    const last = hist.at(-1);
    // La línea proyectada arranca en el último mes real para que se vea continua.
    const forecastLine = [...pad(Math.max(hist.length - 1, 0)), ...(last ? [last.expense] : []), ...fc.map((f) => f.expense)];
    return {
      tooltip: {
        trigger: "axis",
        formatter: (items: { seriesName: string; value: number | null; marker: string; axisValue: string }[]) => {
          const rows = items
            .filter((i) => i.value !== null && i.value !== undefined && !i.seriesName.startsWith("_"))
            .map((i) => `${i.marker} ${i.seriesName}: <b>${fmt.money(i.value as number)}</b>`);
          const period = items[0]?.axisValue;
          const point = fc.find((f) => f.period === period);
          if (point) rows.push(`Rango estimado: ${fmt.money(point.lower)} – ${fmt.money(point.upper)}`);
          return [period ? fmt.month(period) : "", ...rows].join("<br/>");
        },
      },
      legend: { top: 0, data: ["Gasto real", "Gasto proyectado", "Ingresos", "Ingreso proyectado"] },
      grid: { left: 8, right: 16, bottom: 40, top: 36, containLabel: true },
      dataZoom: [{ type: "inside" }, { type: "slider", height: 18, bottom: 8 }],
      xAxis: { type: "category", boundaryGap: false, data: labels, axisLabel: { formatter: (v: string) => fmt.monthShort(v) } },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        {
          name: "_inferior",
          type: "line",
          stack: "banda",
          symbol: "none",
          lineStyle: { opacity: 0 },
          data: [...pad(hist.length), ...fc.map((f) => f.lower)],
        },
        {
          name: "_banda",
          type: "line",
          stack: "banda",
          symbol: "none",
          lineStyle: { opacity: 0 },
          areaStyle: { color: "rgba(217, 83, 79, 0.15)" },
          data: [...pad(hist.length), ...fc.map((f) => f.upper - f.lower)],
        },
        { name: "Gasto real", type: "line", itemStyle: { color: "#d9534f" }, data: [...hist.map((h) => h.expense), ...pad(fc.length)] },
        {
          name: "Gasto proyectado",
          type: "line",
          itemStyle: { color: "#d9534f" },
          lineStyle: { type: "dashed" },
          data: forecastLine,
          markLine: {
            symbol: "none",
            label: { formatter: "Proyección" },
            lineStyle: { color: "#888" },
            data: [{ xAxis: p.start }],
          },
        },
        { name: "Ingresos", type: "line", itemStyle: { color: "#2e9e5b" }, data: [...hist.map((h) => h.income), ...pad(fc.length)] },
        {
          name: "Ingreso proyectado",
          type: "line",
          itemStyle: { color: "#2e9e5b" },
          lineStyle: { type: "dashed" },
          data: [...pad(Math.max(hist.length - 1, 0)), ...(last ? [last.income] : []), ...fc.map((f) => f.income)],
        },
      ],
    };
  }, [p, fmt]);

  const balanceOption = useMemo<ChartOption>(() => {
    const fc = p?.forecast ?? [];
    return {
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      legend: { top: 0 },
      grid: { left: 8, right: 16, bottom: 8, top: 36, containLabel: true },
      xAxis: { type: "category", data: fc.map((f) => fmt.monthShort(f.period)) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        { name: "Gasto frecuente", type: "bar", stack: "gasto", itemStyle: { color: "#5470c6" }, data: fc.map((f) => f.recurring) },
        { name: "Gasto variable", type: "bar", stack: "gasto", itemStyle: { color: "#fac858" }, data: fc.map((f) => f.variable - f.installments) },
        { name: "Cuotas", type: "bar", stack: "gasto", itemStyle: { color: "#9b6bd6" }, data: fc.map((f) => f.installments) },
        { name: "Balance acumulado", type: "line", itemStyle: { color: "#2e9e5b" }, data: fc.map((f) => f.cumulative_balance) },
      ],
    };
  }, [p, fmt]);

  return (
    <>
      <PageHeader title="Proyección">
        <label className="inline">
          Meses a proyectar
          <input
            type="number"
            min={1}
            max={60}
            value={months}
            onChange={(e) => setMonths(Math.min(60, Math.max(1, Number(e.target.value) || 1)))}
          />
        </label>
        <label className="inline">
          Historia usada
          <select value={history} onChange={(e) => setHistory(Number(e.target.value))}>
            {[12, 24, 36, 60].map((n) => (
              <option key={n} value={n}>{n} meses</option>
            ))}
          </select>
        </label>
      </PageHeader>
      <Status loading={loading && !p} error={error} />
      {p && (
        <>
          <p className="muted">
            Modelo: <strong>{p.model}</strong>, con {p.history_months_used} meses de historia. Los gastos
            frecuentes se proyectan con el promedio de los últimos 3 meses y los variables con el modelo.
          </p>
          <div className="grid kpis">
            <Kpi title={`Gasto estimado (${p.months} meses)`} value={fmt.money(p.summary.total_expense)}>
              <span className="muted">Promedio mensual: {fmt.money(p.summary.average_monthly_expense)}</span>
            </Kpi>
            <Kpi title="Ingreso estimado" value={fmt.money(p.summary.total_income)} />
            <Kpi title="Balance estimado" value={fmt.money(p.summary.total_balance)} />
            <Kpi title="Gastos frecuentes por mes" value={fmt.money(p.summary.recurring_monthly)} />
          </div>
          <section className="card">
            <h2>Historia y proyección</h2>
            <Chart option={option} height={380} />
          </section>
          <section className="card">
            <h2>Composición y balance acumulado</h2>
            <Chart option={balanceOption} />
          </section>
          <div className="grid two">
            <section className="card">
              <h2>Detalle mensual</h2>
              <table>
                <thead>
                  <tr>
                    <th>Mes</th>
                    <th className="num">Gasto</th>
                    <th className="num">Rango</th>
                    <th className="num">Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {p.forecast.map((f) => (
                    <tr key={f.period}>
                      <td>{fmt.month(f.period)}</td>
                      <td className="num">{fmt.money(f.expense)}</td>
                      <td className="num muted">{fmt.compact(f.lower)} – {fmt.compact(f.upper)}</td>
                      <td className={`num ${f.balance < 0 ? "negative" : ""}`}>{fmt.money(f.balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="card">
              <h2>Por categoría (promedio de 6 meses)</h2>
              <table>
                <thead>
                  <tr>
                    <th>Categoría</th>
                    <th className="num">Por mes</th>
                    <th className="num">En {p.months} meses</th>
                  </tr>
                </thead>
                <tbody>
                  {p.by_category.map((c) => (
                    <tr key={c.category_id}>
                      <td><span className="dot" style={{ background: c.color }} /> {c.name}</td>
                      <td className="num">{fmt.money(c.monthly_average)}</td>
                      <td className="num">{fmt.money(c.projected_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        </>
      )}
    </>
  );
}
