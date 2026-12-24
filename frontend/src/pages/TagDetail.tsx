import { useMemo } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import Chart, { type ChartOption } from "../components/Chart";
import { Kpi, PageHeader, Status } from "../components/ui";
import { baseAmount, expensesPath, useFormat } from "../format";
import { useAsync } from "../hooks";

/** Todo lo gastado con una etiqueta, en todos los meses. */
export default function TagDetailPage() {
  const fmt = useFormat();
  const id = Number(useParams().id);
  const detail = useAsync(() => api.tag(id), [id]);
  const expenses = useAsync(() => api.expenses({ tag_id: id }), [id]);
  const categories = useAsync(() => api.categories(), []);
  const d = detail.data;
  const categoryById = new Map((categories.data ?? []).map((c) => [c.id, c]));

  const pieOption = useMemo<ChartOption>(
    () => ({
      tooltip: { trigger: "item", valueFormatter: (v: number) => fmt.money(v) },
      legend: { type: "scroll", bottom: 0 },
      series: [
        {
          type: "pie",
          radius: ["45%", "72%"],
          label: { formatter: "{b}\n{d}%", lineHeight: 16 },
          data: (d?.by_category ?? []).map((c) => ({ name: c.name, value: c.total, itemStyle: { color: c.color } })),
        },
      ],
    }),
    [d, fmt],
  );

  const months = Object.entries(d?.by_month ?? {}).sort(([a], [b]) => a.localeCompare(b));
  const monthOption = useMemo<ChartOption>(
    () => ({
      tooltip: { trigger: "axis", valueFormatter: (v: number) => fmt.money(v) },
      grid: { left: 8, right: 16, bottom: 8, top: 16, containLabel: true },
      xAxis: { type: "category", data: months.map(([p]) => fmt.monthShort(p)) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [{ type: "bar", itemStyle: { color: "#2f6fde" }, data: months.map(([, v]) => v) }],
    }),
    [d, fmt],
  );

  return (
    <>
      <PageHeader title={d ? `Etiqueta: ${d.name}` : "Etiqueta"}>
        <Link className="button ghost-link" to="/etiquetas">← Todas las etiquetas</Link>
      </PageHeader>
      <Status loading={detail.loading && !d} error={detail.error} />
      {d && (
        <>
          <div className="grid kpis">
            <Kpi title="Total gastado" value={fmt.money(d.total)} />
            <Kpi title="Gastos" value={String(d.expense_count)} />
            <Kpi title="Periodo" value={d.first_date ? `${fmt.date(d.first_date)} – ${fmt.date(d.last_date!)}` : "—"} />
          </div>
          <div className="grid two">
            <section className="card">
              <h2>Por categoría</h2>
              <Chart option={pieOption} />
            </section>
            <section className="card">
              <h2>Por mes</h2>
              <Chart option={monthOption} />
            </section>
          </div>
        </>
      )}
      <section className="card">
        <h2>Gastos con esta etiqueta</h2>
        <Status loading={expenses.loading && !expenses.data} error={expenses.error} />
        <table className="cards">
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Descripción</th>
              <th>Categoría</th>
              <th className="num">Monto</th>
            </tr>
          </thead>
          <tbody>
            {[...(expenses.data ?? [])]
              .sort((a, b) => b.date.localeCompare(a.date))
              .map((e) => {
                const category = categoryById.get(e.category_id);
                return (
                  <tr key={e.id}>
                    <td className="col-date">{fmt.date(e.date)}</td>
                    <td className="col-title">
                      <Link to={expensesPath(e.date.slice(0, 7))}>{e.description}</Link>
                    </td>
                    <td className="col-cat">
                      <span className="dot" style={{ background: category?.color ?? "#ccc" }} /> {category?.name}
                    </td>
                    <td className="col-amount num">
                      {fmt.moneyIn(e.amount, e.currency)}
                      {e.currency && <div className="muted small">{fmt.money(baseAmount(e))}</div>}
                    </td>
                  </tr>
                );
              })}
          </tbody>
        </table>
      </section>
    </>
  );
}
