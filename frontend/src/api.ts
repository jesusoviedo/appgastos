import type {
  AppConfig,
  Category,
  CompareReport,
  Expense,
  ExpenseInput,
  Income,
  IncomeInput,
  MonthlyReport,
  Projection,
  RecurringCandidate,
  Suggestion,
  TrendPoint,
  YearlyReport,
} from "./types";

export class ApiError extends Error {}

type Params = Record<string, string | number | boolean | undefined | null>;

function buildUrl(path: string, params?: Params): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const qs = query.toString();
  return `/api${path}${qs ? `?${qs}` : ""}`;
}

async function request<T>(method: string, path: string, body?: unknown, params?: Params): Promise<T> {
  const response = await fetch(buildUrl(path, params), {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let message = `Error ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join(". ");
    } catch {
      // respuesta sin JSON
    }
    throw new ApiError(message);
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

export const api = {
  config: () => request<AppConfig>("GET", "/config"),

  categories: () => request<Category[]>("GET", "/categories"),
  createCategory: (data: Omit<Category, "id">) => request<Category>("POST", "/categories", data),
  updateCategory: (id: number, data: Partial<Omit<Category, "id">>) =>
    request<Category>("PATCH", `/categories/${id}`, data),
  deleteCategory: (id: number, reassignTo?: number) =>
    request<void>("DELETE", `/categories/${id}`, undefined, { reassign_to: reassignTo }),

  incomeCategories: () => request<Category[]>("GET", "/income-categories"),
  createIncomeCategory: (data: Omit<Category, "id">) => request<Category>("POST", "/income-categories", data),
  updateIncomeCategory: (id: number, data: Partial<Omit<Category, "id">>) =>
    request<Category>("PATCH", `/income-categories/${id}`, data),
  /** Con ingresos en uso: `reassignTo` los mueve a otra categoría; `clear` los deja sin categoría. */
  deleteIncomeCategory: (id: number, options: { reassignTo?: number; clear?: boolean } = {}) =>
    request<void>("DELETE", `/income-categories/${id}`, undefined, {
      reassign_to: options.reassignTo,
      clear: options.clear,
    }),

  expenses: (params: { month?: string; category_id?: number; is_recurring?: boolean }) =>
    request<Expense[]>("GET", "/expenses", undefined, params),
  createExpense: (data: ExpenseInput) => request<Expense>("POST", "/expenses", data),
  updateExpense: (id: number, data: Partial<ExpenseInput>) =>
    request<Expense>("PATCH", `/expenses/${id}`, data),
  deleteExpense: (id: number) => request<void>("DELETE", `/expenses/${id}`),
  recurringExpenses: (month: string) =>
    request<RecurringCandidate[]>("GET", "/expenses/copy-recurring", undefined, { month }),
  copyRecurringExpenses: (month: string, items?: { source_id: number; amount: number }[]) =>
    request<Expense[]>("POST", "/expenses/copy-recurring", items && { items }, { month }),
  suggestExpenses: (q: string) => request<Suggestion[]>("GET", "/expenses/suggestions", undefined, { q }),

  incomes: (params: { month?: string }) => request<Income[]>("GET", "/incomes", undefined, params),
  createIncome: (data: IncomeInput) => request<Income>("POST", "/incomes", data),
  updateIncome: (id: number, data: Partial<IncomeInput>) =>
    request<Income>("PATCH", `/incomes/${id}`, data),
  deleteIncome: (id: number) => request<void>("DELETE", `/incomes/${id}`),
  recurringIncomes: (month: string) =>
    request<RecurringCandidate[]>("GET", "/incomes/copy-recurring", undefined, { month }),
  copyRecurringIncomes: (month: string, items?: { source_id: number; amount: number }[]) =>
    request<Income[]>("POST", "/incomes/copy-recurring", items && { items }, { month }),
  suggestIncomes: (q: string) => request<Suggestion[]>("GET", "/incomes/suggestions", undefined, { q }),

  monthly: (month: string) => request<MonthlyReport>("GET", "/reports/monthly", undefined, { month }),
  yearly: (year: number) => request<YearlyReport>("GET", "/reports/yearly", undefined, { year }),
  trend: (month: string, months: number) =>
    request<TrendPoint[]>("GET", "/reports/trend", undefined, { month, months }),
  compare: (period: string, base: string) =>
    request<CompareReport>("GET", "/reports/compare", undefined, { period, base }),
  projection: (months: number, history_months: number) =>
    request<Projection>("GET", "/reports/projection", undefined, { months, history_months }),
};

/** Enlace de descarga del CSV de gastos o ingresos entre dos fechas (ambas incluidas, opcionales). */
export function exportUrl(kind: "expenses" | "incomes", start?: string, end?: string): string {
  return buildUrl(`/${kind}/export`, { start, end });
}
