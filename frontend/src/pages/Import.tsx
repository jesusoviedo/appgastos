import { useContext, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useToast } from "../components/toast";
import { EmptyState, PageHeader } from "../components/ui";
import { ConfigContext, useFormat } from "../format";
import { notifyDataChanged, useAsync } from "../hooks";
import {
  type AmountMode,
  applyMapping,
  type DateOrder,
  decodeBytes,
  detectDelimiter,
  guessMapping,
  looksLikeHeader,
  type Mapping,
  parseCsv,
} from "../importCsv";

const MAX_ROWS = 5000;

interface Candidate {
  key: number;
  include: boolean;
  kind: "expense" | "income";
  date: string;
  description: string;
  amount: number;
  category_id: number | null;
  duplicate: "exact" | "similar" | null;
}

/** Elegir una columna del archivo (o ninguna). */
function ColumnSelect({
  label,
  value,
  columns,
  onChange,
  optional = false,
}: {
  label: string;
  value: number;
  columns: string[];
  onChange: (value: number) => void;
  optional?: boolean;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => onChange(Number(e.target.value))}>
        <option value={-1}>{optional ? "— ninguna —" : "Elegí una columna"}</option>
        {columns.map((name, index) => (
          <option key={index} value={index}>{name}</option>
        ))}
      </select>
    </label>
  );
}

export default function ImportPage() {
  const fmt = useFormat();
  const { currency_code: currency } = useContext(ConfigContext);
  const notify = useToast();
  const categories = useAsync(() => api.categories(), []);
  const incomeCategories = useAsync(() => api.incomeCategories(), []);
  const accounts = useAsync(() => api.accounts(), []);

  const [fileName, setFileName] = useState("");
  const [matrix, setMatrix] = useState<string[][]>([]);
  const [hasHeader, setHasHeader] = useState(true);
  const [mapping, setMapping] = useState<Mapping | null>(null);
  const [candidates, setCandidates] = useState<Candidate[] | null>(null);
  const [accountId, setAccountId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  const header = hasHeader && matrix.length ? matrix[0] : null;
  const body = hasHeader ? matrix.slice(1) : matrix;
  const width = Math.max(0, ...matrix.slice(0, 50).map((r) => r.length));
  const columnNames = Array.from({ length: width }, (_, i) =>
    header?.[i]?.trim() ? `${i + 1}. ${header[i].trim()}` : `Columna ${i + 1}`,
  );
  const result = useMemo(
    () => (mapping ? applyMapping(body, mapping, hasHeader ? 2 : 1) : { rows: [], skipped: [] }),
    [mapping, body, hasHeader],
  );

  async function loadFile(file: File) {
    try {
      const text = decodeBytes(await file.arrayBuffer());
      const rows = parseCsv(text, detectDelimiter(text));
      if (rows.length === 0) throw new Error("El archivo está vacío.");
      const headerRow = looksLikeHeader(rows[0]);
      setFileName(file.name);
      setMatrix(rows);
      setHasHeader(headerRow);
      setMapping(guessMapping(headerRow ? rows[0] : null, (headerRow ? rows.slice(1) : rows).slice(0, 200)));
      setCandidates(null);
    } catch (err) {
      notify({ type: "error", text: `No se pudo leer el archivo: ${(err as Error).message}` });
    }
  }

  function toggleHeader(value: boolean) {
    setHasHeader(value);
    setMapping(guessMapping(value ? matrix[0] : null, (value ? matrix.slice(1) : matrix).slice(0, 200)));
  }

  async function review() {
    if (!mapping) return;
    if (result.rows.length > MAX_ROWS) {
      notify({ type: "error", text: `El archivo tiene más de ${MAX_ROWS} movimientos: dividilo en partes.` });
      return;
    }
    setBusy(true);
    try {
      const preview = await api.previewImport(
        result.rows.map(({ kind, date, description, amount }) => ({ kind, date, description, amount })),
      );
      setCandidates(
        result.rows.map((row, i) => ({
          key: row.line,
          // Lo que ya está cargado se deja afuera; lo parecido queda adentro pero marcado.
          include: preview[i].duplicate !== "exact",
          kind: row.kind,
          date: row.date,
          description: row.description,
          amount: row.amount,
          category_id: preview[i].category_id,
          duplicate: preview[i].duplicate,
        })),
      );
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  const update = (key: number, patch: Partial<Candidate>) =>
    setCandidates((current) => current?.map((c) => (c.key === key ? { ...c, ...patch } : c)) ?? null);

  const chosen = (candidates ?? []).filter((c) => c.include);
  const missingCategory = chosen.filter((c) => c.kind === "expense" && !c.category_id).length;
  const expenseTotal = chosen.filter((c) => c.kind === "expense").reduce((s, c) => s + c.amount, 0);
  const incomeTotal = chosen.filter((c) => c.kind === "income").reduce((s, c) => s + c.amount, 0);

  async function commit() {
    setBusy(true);
    try {
      const done = await api.commitImport(
        chosen.map(({ kind, date, description, amount, category_id }) => ({
          kind,
          date,
          description,
          amount,
          category_id,
        })),
        accountId,
      );
      notify({ text: `Se importaron ${done.expenses} gasto(s) y ${done.incomes} ingreso(s).` });
      notifyDataChanged();
      setCandidates(null);
      setMatrix([]);
      setMapping(null);
      setFileName("");
    } catch (err) {
      notify({ type: "error", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  const set = (patch: Partial<Mapping>) => mapping && setMapping({ ...mapping, ...patch });
  const ready =
    mapping &&
    mapping.date >= 0 &&
    (mapping.mode === "split" ? mapping.debit >= 0 || mapping.credit >= 0 : mapping.amount >= 0);

  return (
    <>
      <PageHeader title="Importar extracto" />
      <p className="muted hint">
        Subí el CSV de tu banco o tarjeta. El archivo se lee en tu navegador: recién al confirmar se guardan los
        movimientos, y los que ya cargaste se detectan para no duplicarlos. Se importan en {currency} (la moneda principal).
      </p>

      <section className="card">
        <h2>1. Archivo</h2>
        <label className="file-field">
          Archivo CSV
          <input
            type="file"
            accept=".csv,.txt,text/csv"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) loadFile(file);
              e.target.value = "";
            }}
          />
        </label>
        {fileName && (
          <p className="muted">
            {fileName}: {body.length} fila(s) de datos.
          </p>
        )}
      </section>

      {mapping && matrix.length > 0 && !candidates && (
        <section className="card">
          <h2>2. Columnas</h2>
          <label className="checkbox">
            <input type="checkbox" checked={hasHeader} onChange={(e) => toggleHeader(e.target.checked)} />
            La primera fila son los encabezados
          </label>
          <div className="form-grid mapping-grid">
            <ColumnSelect label="Fecha" value={mapping.date} columns={columnNames} onChange={(date) => set({ date })} />
            <ColumnSelect
              label="Descripción"
              value={mapping.description}
              columns={columnNames}
              optional
              onChange={(description) => set({ description })}
            />
            <label>
              Los montos vienen…
              <select value={mapping.mode} onChange={(e) => set({ mode: e.target.value as AmountMode })}>
                <option value="signed">En una columna, con signo</option>
                <option value="split">En dos columnas (débito y crédito)</option>
                <option value="expenses">En una columna, todo son gastos</option>
              </select>
            </label>
            {mapping.mode === "split" ? (
              <>
                <ColumnSelect label="Débito (gastos)" value={mapping.debit} columns={columnNames} optional onChange={(debit) => set({ debit })} />
                <ColumnSelect label="Crédito (ingresos)" value={mapping.credit} columns={columnNames} optional onChange={(credit) => set({ credit })} />
              </>
            ) : (
              <ColumnSelect label="Monto" value={mapping.amount} columns={columnNames} onChange={(amount) => set({ amount })} />
            )}
            {mapping.mode === "signed" && (
              <label className="checkbox">
                <input type="checkbox" checked={mapping.invert} onChange={(e) => set({ invert: e.target.checked })} />
                Invertir el signo (los positivos son gastos)
              </label>
            )}
            <label>
              Orden de la fecha
              <select value={mapping.dateOrder} onChange={(e) => set({ dateOrder: e.target.value as DateOrder })}>
                <option value="dmy">Día / mes / año</option>
                <option value="mdy">Mes / día / año</option>
                <option value="ymd">Año / mes / día</option>
              </select>
            </label>
            <label>
              Decimales con
              <select value={mapping.decimal} onChange={(e) => set({ decimal: e.target.value as Mapping["decimal"] })}>
                <option value="auto">Detectar</option>
                <option value=",">Coma (1.234,56)</option>
                <option value=".">Punto (1,234.56)</option>
              </select>
            </label>
          </div>

          <h3>Así se leería</h3>
          <div className="dialog-scroll">
            <table>
              <thead>
                <tr>
                  <th>Línea</th>
                  <th>Fecha</th>
                  <th>Descripción</th>
                  <th>Tipo</th>
                  <th className="num">Monto</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.slice(0, 8).map((r) => (
                  <tr key={r.line}>
                    <td>{r.line}</td>
                    <td>{fmt.date(r.date)}</td>
                    <td>{r.description}</td>
                    <td>{r.kind === "expense" ? "Gasto" : "Ingreso"}</td>
                    <td className="num">{fmt.money(r.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {ready && result.rows.length === 0 && (
            <div className="alert error">No se pudo leer ninguna fila con esta correspondencia. Revisá las columnas.</div>
          )}
          {result.skipped.length > 0 && (
            <details className="skipped">
              <summary>{result.skipped.length} fila(s) se van a omitir</summary>
              <ul>
                {result.skipped.slice(0, 50).map((s) => (
                  <li key={s.line}>Línea {s.line}: {s.reason}</li>
                ))}
              </ul>
            </details>
          )}
          <div className="form-actions">
            <button type="button" disabled={!ready || result.rows.length === 0 || busy} onClick={review}>
              Revisar {result.rows.length} movimiento(s)
            </button>
          </div>
        </section>
      )}

      {candidates && (
        <section className="card">
          <h2>3. Revisión</h2>
          {candidates.length === 0 ? (
            <EmptyState message="No hay movimientos para importar." />
          ) : (
            <>
              <div className="toolbar">
                <label className="inline">
                  Cuenta
                  <select
                    value={accountId ?? ""}
                    onChange={(e) => setAccountId(e.target.value ? Number(e.target.value) : null)}
                  >
                    <option value="">Sin cuenta</option>
                    {(accounts.data ?? []).map((a) => (
                      <option key={a.id} value={a.id}>{a.name}</option>
                    ))}
                  </select>
                </label>
                <div className="quick">
                  <button type="button" className="ghost" onClick={() => setCandidates(candidates.map((c) => ({ ...c, include: true })))}>
                    Marcar todo
                  </button>
                  <button type="button" className="ghost" onClick={() => setCandidates(candidates.map((c) => ({ ...c, include: false })))}>
                    Desmarcar todo
                  </button>
                </div>
                <span className="spacer" />
                <span>
                  {chosen.length} de {candidates.length} · gastos <strong>{fmt.money(expenseTotal)}</strong> · ingresos{" "}
                  <strong>{fmt.money(incomeTotal)}</strong>
                </span>
              </div>
              <p className="muted hint">
                «Ya cargado» (misma fecha, monto y descripción) viene desmarcado. «Parecido» (misma fecha y monto) viene
                marcado: revisalo.
              </p>
              <div className="import-scroll">
                <table className="import-table">
                  <thead>
                    <tr>
                      <th />
                      <th>Fecha</th>
                      <th>Descripción</th>
                      <th>Tipo</th>
                      <th>Categoría</th>
                      <th className="num">Monto</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {candidates.map((c) => {
                      const options = c.kind === "expense" ? categories.data : incomeCategories.data;
                      const needsCategory = c.include && c.kind === "expense" && !c.category_id;
                      return (
                        <tr key={c.key} className={c.include ? "" : "off"}>
                          <td className="col-check">
                            <input
                              type="checkbox"
                              aria-label={`Importar ${c.description}`}
                              checked={c.include}
                              onChange={(e) => update(c.key, { include: e.target.checked })}
                            />
                          </td>
                          <td>{fmt.date(c.date)}</td>
                          <td>{c.description}</td>
                          <td>
                            <select
                              aria-label={`Tipo de ${c.description}`}
                              value={c.kind}
                              onChange={(e) => update(c.key, { kind: e.target.value as Candidate["kind"], category_id: null })}
                            >
                              <option value="expense">Gasto</option>
                              <option value="income">Ingreso</option>
                            </select>
                          </td>
                          <td>
                            <select
                              aria-label={`Categoría de ${c.description}`}
                              className={needsCategory ? "invalid" : undefined}
                              value={c.category_id ?? ""}
                              onChange={(e) => update(c.key, { category_id: e.target.value ? Number(e.target.value) : null })}
                            >
                              <option value="">{c.kind === "expense" ? "Elegí una categoría" : "Sin categoría"}</option>
                              {(options ?? []).map((cat) => (
                                <option key={cat.id} value={cat.id}>{cat.name}</option>
                              ))}
                            </select>
                          </td>
                          <td className="num">{fmt.money(c.amount)}</td>
                          <td>
                            {c.duplicate === "exact" && <span className="badge dup">Ya cargado</span>}
                            {c.duplicate === "similar" && <span className="badge similar">Parecido</span>}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {missingCategory > 0 && (
            <div className="alert error">Falta la categoría de {missingCategory} gasto(s) marcado(s).</div>
          )}
          <div className="dialog-actions">
            <button type="button" className="ghost" onClick={() => setCandidates(null)}>Volver a las columnas</button>
            <button type="button" disabled={busy || chosen.length === 0 || missingCategory > 0} onClick={commit}>
              Importar {chosen.length} movimiento(s)
            </button>
          </div>
        </section>
      )}

      {!fileName && (
        <p className="muted">
          ¿Sin categorías todavía? <Link to="/categorias">Revisá tus categorías</Link> antes de importar.
        </p>
      )}
    </>
  );
}
