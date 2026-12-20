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
  deleteCategory: (id: number) => request<void>("DELETE", `/categories/${id}`),

  expenses: (params: { month?: string; category_id?: number; is_recurring?: boolean }) =>
    request<Expense[]>("GET", "/expenses", undefined, params),
  createExpense: (data: ExpenseInput) => request<Expense>("POST", "/expenses", data),
  updateExpense: (id: number, data: Partial<ExpenseInput>) =>
    request<Expense>("PATCH", `/expenses/${id}`, data),
  deleteExpense: (id: number) => request<void>("DELETE", `/expenses/${id}`),
  copyRecurringExpenses: (month: string) =>
    request<Expense[]>("POST", "/expenses/copy-recurring", undefined, { month }),

  incomes: (params: { month?: string }) => request<Income[]>("GET", "/incomes", undefined, params),
  createIncome: (data: IncomeInput) => request<Income>("POST", "/incomes", data),
  updateIncome: (id: number, data: Partial<IncomeInput>) =>
    request<Income>("PATCH", `/incomes/${id}`, data),
  deleteIncome: (id: number) => request<void>("DELETE", `/incomes/${id}`),
  copyRecurringIncomes: (month: string) =>
    request<Income[]>("POST", "/incomes/copy-recurring", undefined, { month }),

  monthly: (month: string) => request<MonthlyReport>("GET", "/reports/monthly", undefined, { month }),
  yearly: (year: number) => request<YearlyReport>("GET", "/reports/yearly", undefined, { year }),
  trend: (month: string, months: number) =>
    request<TrendPoint[]>("GET", "/reports/trend", undefined, { month, months }),
  compare: (period: string, base: string) =>
    request<CompareReport>("GET", "/reports/compare", undefined, { period, base }),
  projection: (months: number, history_months: number) =>
    request<Projection>("GET", "/reports/projection", undefined, { months, history_months }),
};
