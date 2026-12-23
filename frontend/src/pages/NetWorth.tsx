import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import Chart, { type ChartOption } from "../components/Chart";
import { Delta, EmptyState, Kpi, PageHeader, Status } from "../components/ui";
import { useFormat } from "../format";
import { useAsync } from "../hooks";
import type { NetWorthPoint } from "../types";

const RANGES = [12, 24, 60];

/** Variación porcentual contra un valor base; null si la base es 0 (no hay contra qué comparar). */
function pctChange(current: number, base: number | undefined): number | null {
  if (base === undefined || base === 0) return null;
  return ((current - base) / Math.abs(base)) * 100;
}

export default function NetWorthPage() {
  const fmt = useFormat();
  const [months, setMonths] = useState(24);
  // Siempre al menos 13 meses, para comparar con hace un año.
  const { data: nw, loading, error } = useAsync(() => api.netWorth(Math.max(months, 13)), [months]);

  const history: NetWorthPoint[] = useMemo(() => (nw?.history ?? []).slice(-months), [nw, months]);
  const all = nw?.history ?? [];
  const current = nw?.current;
  const lastMonth = all.at(-2)?.net_worth;
  const yearAgo = all.length >= 13 ? all.at(-13)?.net_worth : undefined;

  const option = useMemo<ChartOption>(() => {
    if (!nw) return {};
    const fc = nw.projection;
    const labels = [...history.map((h) => h.period), ...fc.map((f) => f.period)];
    const pad = (n: number) => Array<number | null>(n).fill(null);
    const last = history.at(-1);
    return {
      tooltip: {
        trigger: "axis",
        formatter: (items: { seriesName: string; value: number | null; marker: string; axisValue: string }[]) => {
          const rows = items
            .filter((i) => i.value !== null && i.value !== undefined)
            .map((i) => `${i.marker} ${i.seriesName}: <b>${fmt.money(i.value as number)}</b>`);
          return [fmt.month(items[0]?.axisValue ?? ""), ...rows].join("<br/>");
        },
      },
      legend: { top: 0, data: ["Patrimonio", "Variación del mes", "Proyección"] },
      grid: { left: 8, right: 16, bottom: 8, top: 36, containLabel: true },
      xAxis: { type: "category", data: labels, axisLabel: { formatter: (v: string) => fmt.monthShort(v) } },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => fmt.compact(v) } },
      series: [
        {
          name: "Variación del mes",
          type: "bar",
          barMaxWidth: 18,
          data: [
            ...history.map((h) => ({ value: h.change, itemStyle: { color: h.change < 0 ? "#d9534f" : "#9fd3b2" } })),
            ...pad(fc.length),
          ],
        },
        {
          name: "Patrimonio",
          type: "line",
          itemStyle: { color: "#2f6fde" },
          lineStyle: { width: 3 },
          areaStyle: { opacity: 0.08 },
          data: [...history.map((h) => h.net_worth), ...pad(fc.length)],
        },
        {
          name: "Proyección",
          type: "line",
          itemStyle: { color: "#2f6fde" },
          lineStyle: { type: "dashed" },
          // Arranca en el último mes real para que se vea continua.
          data: [...pad(Math.max(history.length - 1, 0)), ...(last ? [last.net_worth] : []), ...fc.map((f) => f.net_worth)],
        },
      ],
    };
  }, [nw, history, fmt]);

  return (
    <>
      <PageHeader title="Patrimonio">
        <label className="inline">
          Mostrar
          <select value={months} onChange={(e) => setMonths(Number(e.target.value))}>
            {RANGES.map((n) => (
              <option key={n} value={n}>{n} meses</option>
            ))}
          </select>
        </label>
      </PageHeader>
      <Status loading={loading && !nw} error={error} />
      {nw && current && (
        <>
          {!nw.has_accounts && nw.first_period && (
            <p className="alert info">
              Como no tenés cuentas cargadas, el patrimonio arranca en 0 en {fmt.month(nw.first_period)} y muestra lo que
              ahorraste desde entonces. Si ya tenías plata antes, <Link to="/cuentas">creá una cuenta</Link> con ese saldo
              inicial y se suma desde el principio.
            </p>
          )}
          <div className="grid kpis">
            <Kpi title="Patrimonio hoy" value={fmt.money(current.net_worth)}>
              <span className="muted">Al {fmt.date(nw.as_of)}</span>
            </Kpi>
            <Kpi
              title="Contra el mes anterior"
              value={lastMonth === undefined ? "—" : `${current.net_worth - lastMonth >= 0 ? "+" : ""}${fmt.money(current.net_worth - lastMonth)}`}
            >
              <Delta value={pctChange(current.net_worth, lastMonth)} label="" />
            </Kpi>
            <Kpi
              title="Contra hace 12 meses"
              value={yearAgo === undefined ? "—" : `${current.net_worth - yearAgo >= 0 ? "+" : ""}${fmt.money(current.net_worth - yearAgo)}`}
            >
              {yearAgo === undefined ? (
                <span className="muted">Todavía no hay un año de datos</span>
              ) : (
                <Delta value={pctChange(current.net_worth, yearAgo)} label="" />
              )}
            </Kpi>
          </div>

          <section className="card">
            <h2>Evolución</h2>
            {history.length === 0 ? (
              <EmptyState message="Todavía no hay movimientos para calcular la evolución." />
            ) : (
              <>
                <Chart option={option} height={340} />
                <p className="muted hint">
                  La línea punteada proyecta 6 meses con el mismo modelo de la pantalla Proyección; es una estimación.
                </p>
              </>
            )}
          </section>

          <section className="card">
            <h2>Composición</h2>
            <table className="composition">
              <tbody>
                <tr>
                  <td>Saldos iniciales de cuentas</td>
                  <td className="num">{fmt.money(current.initial_balances)}</td>
                </tr>
                <tr>
                  <td>Ingresos menos gastos (hasta hoy)</td>
                  <td className={`num ${current.accumulated_savings < 0 ? "negative" : ""}`}>
                    {fmt.money(current.accumulated_savings)}
                  </td>
                </tr>
                <tr>
                  <td>Cuotas que faltan pagar</td>
                  <td className="num negative">{current.pending_installments ? `−${fmt.money(current.pending_installments)}` : fmt.money(0)}</td>
                </tr>
                <tr className="total">
                  <td>Patrimonio</td>
                  <td className="num">{fmt.money(current.net_worth)}</td>
                </tr>
                <tr className="sep">
                  <td colSpan={2}>Informativo (no se suma al patrimonio)</td>
                </tr>
                <tr className="info">
                  <td>Apartado para <Link to="/metas">metas de ahorro</Link></td>
                  <td className="num">{fmt.money(current.goals_saved)}</td>
                </tr>
                <tr className="info">
                  <td>Te deben (<Link to="/deudas">deudas</Link>)</td>
                  <td className="num">{fmt.money(current.debts_owed)}</td>
                </tr>
                <tr className="info">
                  <td>Debés</td>
                  <td className="num">{fmt.money(current.debts_owe)}</td>
                </tr>
              </tbody>
            </table>
            <p className="muted hint">
              Los aportes a metas y los préstamos o pagos de deudas no se cargan como ingresos ni gastos, así que no
              cambian el patrimonio: sumarlos contaría la misma plata dos veces. Las compras en cuotas sí lo bajan por el
              total al comprar, porque lo que falta pagar ya es una deuda.
            </p>
          </section>
        </>
      )}
    </>
  );
}
