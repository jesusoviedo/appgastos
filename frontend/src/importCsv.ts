/** Lectura de extractos bancarios en CSV: funciones puras, sin dependencias de React. */

export type DateOrder = "dmy" | "mdy" | "ymd";
export type DecimalMark = "," | ".";

/** Decodifica el archivo: UTF-8 si es válido y, si no, Windows-1252 (lo habitual en bancos). */
export function decodeBytes(bytes: ArrayBuffer): string {
  let text: string;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    text = new TextDecoder("windows-1252").decode(bytes);
  }
  return text.replace(/^\uFEFF/, "");
}

/** Elige el separador que más aparece, fuera de comillas, en las primeras líneas. */
export function detectDelimiter(text: string): string {
  const candidates = [";", ",", "\t", "|"];
  const counts = new Map(candidates.map((c) => [c, 0]));
  let quoted = false;
  let lines = 0;
  for (const char of text) {
    if (char === '"') quoted = !quoted;
    else if (!quoted && char === "\n") {
      if (++lines >= 10) break;
    } else if (!quoted && counts.has(char)) counts.set(char, (counts.get(char) ?? 0) + 1);
  }
  return candidates.reduce((best, c) => ((counts.get(c) ?? 0) > (counts.get(best) ?? 0) ? c : best), ";");
}

/** Parser de CSV con comillas, comillas escapadas ("") y saltos de línea dentro de un campo. */
export function parseCsv(text: string, delimiter: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  const endRow = () => {
    row.push(field);
    field = "";
    if (row.some((cell) => cell.trim() !== "")) rows.push(row);
    row = [];
  };
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (quoted) {
      if (char === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i++;
        } else quoted = false;
      } else field += char;
    } else if (char === '"') quoted = true;
    else if (char === delimiter) {
      row.push(field);
      field = "";
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && text[i + 1] === "\n") i++;
      endRow();
    } else field += char;
  }
  if (field !== "" || row.length > 0) endRow();
  return rows;
}

const DATE_PATTERN = /^\s*(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4})/;

/** Deduce el orden de día, mes y año mirando todas las fechas de la columna. */
export function detectDateOrder(values: string[]): DateOrder {
  let dayFirst = false;
  let monthFirst = false;
  for (const value of values) {
    const m = DATE_PATTERN.exec(value);
    if (!m) continue;
    if (m[1].length === 4) return "ymd";
    if (Number(m[1]) > 12) dayFirst = true;
    if (Number(m[2]) > 12) monthFirst = true;
  }
  return monthFirst && !dayFirst ? "mdy" : "dmy";
}

/** Fecha en formato ISO (YYYY-MM-DD) o null si no es válida. Acepta años de 2 dígitos. */
export function parseDate(value: string, order: DateOrder): string | null {
  const m = DATE_PATTERN.exec(value);
  if (!m) return null;
  const [a, b, c] = [m[1], m[2], m[3]];
  const [day, month, rawYear] =
    order === "ymd" ? [c, b, a] : order === "mdy" ? [b, a, c] : [a, b, c];
  let year = Number(rawYear);
  if (rawYear.length <= 2) year += 2000;
  const d = Number(day);
  const mo = Number(month);
  const date = new Date(Date.UTC(year, mo - 1, d));
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== mo - 1 || date.getUTCDate() !== d) return null;
  return `${String(year).padStart(4, "0")}-${String(mo).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

/** Marca decimal más probable: un separador final con 1 o 2 dígitos es decimal. */
export function detectDecimalMark(values: string[]): DecimalMark {
  let comma = 0;
  let dot = 0;
  for (const value of values) {
    if (/,\d{1,2}\s*[)\-]?\s*$/.test(value) && !/\.\d{1,2}\s*[)\-]?\s*$/.test(value)) comma++;
    else if (/\.\d{1,2}\s*[)\-]?\s*$/.test(value) && !/,\d{1,2}\s*[)\-]?\s*$/.test(value)) dot++;
  }
  return dot > comma ? "." : ",";
}

/**
 * Número con signo, o null si la celda no es un monto. Entiende "1.234,56", "1,234.56", "-500",
 * "(500)", "500-" y símbolos de moneda.
 */
export function parseAmount(value: string, mark: DecimalMark): number | null {
  let text = value.trim();
  if (!text) return null;
  let negative = false;
  if (/^\(.*\)$/.test(text)) {
    negative = true;
    text = text.slice(1, -1);
  }
  if (/-\s*$/.test(text)) {
    negative = true;
    text = text.replace(/-\s*$/, "");
  }
  if (/^\s*[-−]/.test(text)) {
    negative = !negative;
    text = text.replace(/^\s*[-−]/, "");
  }
  text = text.replace(/[^\d.,]/g, "");
  if (!/\d/.test(text)) return null;
  const group = mark === "," ? "." : ",";
  const normalized = text.split(group).join("").replace(mark, ".");
  if ((normalized.match(/\./g) ?? []).length > 1) return null;
  const number = Number(normalized);
  if (!Number.isFinite(number)) return null;
  return negative ? -number : number;
}

export type AmountMode = "signed" | "split" | "expenses";

export interface Mapping {
  date: number;
  description: number;
  amount: number;
  debit: number;
  credit: number;
  mode: AmountMode;
  /** En "signed": los positivos son gastos (extractos de tarjeta) y los negativos ingresos. */
  invert: boolean;
  dateOrder: DateOrder;
  /** "auto" mira los montos de las columnas elegidas. */
  decimal: DecimalMark | "auto";
}

export interface ParsedRow {
  line: number;
  kind: "expense" | "income";
  date: string;
  description: string;
  amount: number;
}

export interface Skipped {
  line: number;
  reason: string;
}

const HEADER_HINTS: Record<"date" | "description" | "amount" | "debit" | "credit", RegExp> = {
  date: /fecha|date|f\.?\s*valor/i,
  description: /descrip|concepto|detalle|referencia|movimiento|comercio|glosa|memo|payee/i,
  amount: /monto|importe|amount|valor|total/i,
  debit: /d[eé]bito|debit|cargo|egreso|retiro|salida/i,
  credit: /cr[eé]dito|credit|abono|ingreso|dep[oó]sito|entrada/i,
};

const NUMERIC_CELL = /^\s*[-(]?[^\d\s]{0,4}\s*\d[\d.,]*\)?-?\s*$/;

/** Marca decimal efectiva: la elegida o, en "auto", la que sugieren las columnas de monto. */
export function resolveDecimal(rows: string[][], mapping: Mapping): DecimalMark {
  if (mapping.decimal !== "auto") return mapping.decimal;
  const columns = mapping.mode === "split" ? [mapping.debit, mapping.credit] : [mapping.amount];
  return detectDecimalMark(columns.filter((i) => i >= 0).flatMap((i) => rows.map((r) => r[i] ?? "")));
}

/** Propone qué columna es cada dato a partir de los encabezados o, sin ellos, del contenido. */
export function guessMapping(header: string[] | null, sample: string[][]): Mapping {
  const find = (hint: RegExp, taken: number[] = []) =>
    header ? header.findIndex((h, i) => hint.test(h) && !taken.includes(i)) : -1;
  const date = find(HEADER_HINTS.date);
  const debit = find(HEADER_HINTS.debit);
  const credit = find(HEADER_HINTS.credit);
  const description = find(HEADER_HINTS.description, [date]);
  const amount = find(HEADER_HINTS.amount, [date, description, debit, credit]);
  const column = (i: number) => sample.map((r) => r[i] ?? "");
  const width = Math.max(0, ...sample.map((r) => r.length));
  const columns = Array.from({ length: width }, (_, i) => i);
  const mostly = (i: number, test: (value: string) => boolean) =>
    column(i).filter((v) => v.trim() !== "" && test(v)).length > sample.length / 2;
  const guessedDate = date >= 0 ? date : columns.find((i) => mostly(i, (v) => DATE_PATTERN.test(v))) ?? -1;
  // Sin encabezados, se deduce por el contenido: el monto es la última columna numérica.
  const numeric = columns.filter((i) => i !== guessedDate && mostly(i, (v) => NUMERIC_CELL.test(v)));
  const guessedAmount = amount >= 0 ? amount : numeric.length ? numeric[numeric.length - 1] : -1;
  const guessedDescription =
    description >= 0
      ? description
      : columns.find((i) => i !== guessedDate && i !== guessedAmount && !numeric.includes(i)) ?? -1;
  const dateOrder = guessedDate >= 0 ? detectDateOrder(column(guessedDate)) : "dmy";
  const split = debit >= 0 && credit >= 0;
  return {
    date: guessedDate,
    description: guessedDescription,
    amount: split ? -1 : guessedAmount,
    debit: split ? debit : -1,
    credit: split ? credit : -1,
    mode: split ? "split" : "signed",
    invert: false,
    dateOrder,
    decimal: "auto",
  };
}

/** Aplica la correspondencia de columnas: filas válidas y las que se descartan con su motivo. */
export function applyMapping(
  rows: string[][],
  mapping: Mapping,
  firstLine: number,
): { rows: ParsedRow[]; skipped: Skipped[] } {
  const parsed: ParsedRow[] = [];
  const skipped: Skipped[] = [];
  const decimal = resolveDecimal(rows, mapping);
  rows.forEach((cells, index) => {
    const line = firstLine + index;
    const cell = (i: number) => (i >= 0 ? (cells[i] ?? "").trim() : "");
    const date = parseDate(cell(mapping.date), mapping.dateOrder);
    if (!date) return void skipped.push({ line, reason: "Fecha no válida" });

    let signed: number | null;
    if (mapping.mode === "split") {
      const out = parseAmount(cell(mapping.debit), decimal);
      const into = parseAmount(cell(mapping.credit), decimal);
      signed = out && out !== 0 ? -Math.abs(out) : into && into !== 0 ? Math.abs(into) : null;
    } else {
      const value = parseAmount(cell(mapping.amount), decimal);
      signed = value === null ? null : mapping.mode === "expenses" ? -Math.abs(value) : mapping.invert ? -value : value;
    }
    if (signed === null || signed === 0) return void skipped.push({ line, reason: "Monto vacío o no válido" });
    const amount = Math.round(Math.abs(signed) * 100) / 100;
    if (amount >= 1e12) return void skipped.push({ line, reason: "Monto demasiado grande" });
    parsed.push({
      line,
      kind: signed < 0 ? "expense" : "income",
      date,
      description: cell(mapping.description).replace(/\s+/g, " ").slice(0, 255) || "Sin descripción",
      amount,
    });
  });
  return { rows: parsed, skipped };
}

/** ¿La primera fila parece un encabezado? Si no tiene fechas ni montos, sí. */
export function looksLikeHeader(first: string[]): boolean {
  return !first.some((cell) => DATE_PATTERN.test(cell) || /^\s*[-(]?\d[\d.,]*\)?\s*$/.test(cell));
}
