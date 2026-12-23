import type {
  Account,
  AccountInput,
  AlertItem,
  AppConfig,
  BudgetStatus,
  Category,
  CompareReport,
  CurrencyInfo,
  Debt,
  DebtInput,
  DebtPayment,
  Expense,
  ExpenseInput,
  Goal,
  GoalContribution,
  GoalInput,
  ImportCommitRow,
  ImportPreviewRow,
  ImportRow,
  Income,
  IncomeInput,
  InstallmentInput,
  InstallmentPlan,
  LedgerEntryInput,
  MonthlyReport,
  NetWorth,
  Projection,
  ReceiptScan,
  RecurringCandidate,
  SessionInfo,
  Suggestion,
  TagDetail,
  TagRef,
  TagSummary,
  Transfer,
  TransferInput,
  TrendPoint,
  YearlyReport,
} from "./types";

export class ApiError extends Error {
  status = 0;
}

/** No se pudo llegar al servidor (sin red, caído o muy lento). */
export class NetworkError extends Error {
  constructor() {
    super("Sin conexión con el servidor");
  }
}

export const UNAUTHORIZED_EVENT = "appgastos:unauthorized";
const TIMEOUT_MS = 20000;

type Params = Record<string, string | number | boolean | undefined | null>;

function buildUrl(path: string, params?: Params): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const qs = query.toString();
  return `/api${path}${qs ? `?${qs}` : ""}`;
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  params?: Params,
  headers?: Record<string, string>,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params), {
      method,
      headers: body === undefined ? headers : { "Content-Type": "application/json", ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new NetworkError();
  }
  if (!response.ok) {
    let message = `Error ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join(". ");
    } catch {
      // respuesta sin JSON
    }
    const error = new ApiError(message);
    error.status = response.status;
    // Una sesión vencida lleva al inicio de sesión; un login fallido solo muestra su mensaje.
    if (response.status === 401 && path !== "/auth/login") window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    throw error;
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

/** Envío de un archivo (multipart): el navegador pone solo el Content-Type con su límite. */
async function upload<T>(path: string, body: FormData): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path), { method: "POST", body, signal: AbortSignal.timeout(60_000) });
  } catch {
    throw new NetworkError();
  }
  if (!response.ok) {
    let message = `Error ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // respuesta sin JSON
    }
    const error = new ApiError(message);
    error.status = response.status;
    if (response.status === 401) window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    throw error;
  }
  return (await response.json()) as T;
}

export const api = {
  config: () => request<AppConfig>("GET", "/config"),

  me: () => request<SessionInfo>("GET", "/auth/me"),
  login: (username: string, password: string) =>
    request<SessionInfo>("POST", "/auth/login", { username, password }),
  logout: () => request<void>("POST", "/auth/logout"),

  alerts: (month?: string) => request<{ period: string; items: AlertItem[] }>("GET", "/alerts", undefined, { month }),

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

  expenses: (params: {
    month?: string;
    category_id?: number;
    is_recurring?: boolean;
    tag_id?: number;
    account_id?: number;
  }) =>
    request<Expense[]>("GET", "/expenses", undefined, params),
  /** `key` identifica el envío: si se repite (reintento tras un corte), el servidor no duplica el gasto. */
  createExpense: (data: ExpenseInput, key?: string) =>
    request<Expense>("POST", "/expenses", data, undefined, key ? { "Idempotency-Key": key } : undefined),
  updateExpense: (id: number, data: Partial<ExpenseInput>) =>
    request<Expense>("PATCH", `/expenses/${id}`, data),
  deleteExpense: (id: number) => request<void>("DELETE", `/expenses/${id}`),
  recurringExpenses: (month: string) =>
    request<RecurringCandidate[]>("GET", "/expenses/copy-recurring", undefined, { month }),
  copyRecurringExpenses: (month: string, items?: { source_id: number; amount: number }[]) =>
    request<Expense[]>("POST", "/expenses/copy-recurring", items && { items }, { month }),
  suggestExpenses: (q: string) => request<Suggestion[]>("GET", "/expenses/suggestions", undefined, { q }),

  incomes: (params: { month?: string }) => request<Income[]>("GET", "/incomes", undefined, params),
  createIncome: (data: IncomeInput, key?: string) =>
    request<Income>("POST", "/incomes", data, undefined, key ? { "Idempotency-Key": key } : undefined),
  updateIncome: (id: number, data: Partial<IncomeInput>) =>
    request<Income>("PATCH", `/incomes/${id}`, data),
  deleteIncome: (id: number) => request<void>("DELETE", `/incomes/${id}`),
  recurringIncomes: (month: string) =>
    request<RecurringCandidate[]>("GET", "/incomes/copy-recurring", undefined, { month }),
  copyRecurringIncomes: (month: string, items?: { source_id: number; amount: number }[]) =>
    request<Income[]>("POST", "/incomes/copy-recurring", items && { items }, { month }),
  suggestIncomes: (q: string) => request<Suggestion[]>("GET", "/incomes/suggestions", undefined, { q }),

  budgets: (month: string) => request<BudgetStatus>("GET", "/budgets/status", undefined, { month }),
  setBudget: (categoryId: number, amount: number) =>
    request<{ category_id: number; amount: number }>("PUT", `/budgets/${categoryId}`, { amount }),
  deleteBudget: (categoryId: number) => request<void>("DELETE", `/budgets/${categoryId}`),

  accounts: () => request<Account[]>("GET", "/accounts"),
  createAccount: (data: AccountInput) => request<Account>("POST", "/accounts", data),
  updateAccount: (id: number, data: Partial<AccountInput>) => request<Account>("PATCH", `/accounts/${id}`, data),
  /** Con movimientos: `reassignTo` los pasa a otra cuenta; `clear` los deja sin cuenta. */
  deleteAccount: (id: number, options: { reassignTo?: number; clear?: boolean } = {}) =>
    request<void>("DELETE", `/accounts/${id}`, undefined, { reassign_to: options.reassignTo, clear: options.clear }),
  transfers: (month?: string) => request<Transfer[]>("GET", "/transfers", undefined, { month }),
  createTransfer: (data: TransferInput) => request<Transfer>("POST", "/transfers", data),
  deleteTransfer: (id: number) => request<void>("DELETE", `/transfers/${id}`),

  tags: () => request<TagSummary[]>("GET", "/tags"),
  tag: (id: number) => request<TagDetail>("GET", `/tags/${id}`),
  renameTag: (id: number, name: string) => request<TagRef>("PATCH", `/tags/${id}`, { name }),
  deleteTag: (id: number) => request<void>("DELETE", `/tags/${id}`),

  installments: () => request<InstallmentPlan[]>("GET", "/installments"),
  installment: (id: number) => request<InstallmentPlan>("GET", `/installments/${id}`),
  createInstallment: (data: InstallmentInput) => request<InstallmentPlan>("POST", "/installments", data),
  deleteInstallment: (id: number, scope: "all" | "pending") =>
    request<void>("DELETE", `/installments/${id}`, undefined, { scope }),

  currencies: () => request<CurrencyInfo[]>("GET", "/currencies"),

  goals: () => request<Goal[]>("GET", "/goals"),
  createGoal: (data: GoalInput) => request<Goal>("POST", "/goals", data),
  updateGoal: (id: number, data: Partial<GoalInput>) => request<Goal>("PATCH", `/goals/${id}`, data),
  deleteGoal: (id: number) => request<void>("DELETE", `/goals/${id}`),
  goalContributions: (id: number) => request<GoalContribution[]>("GET", `/goals/${id}/contributions`),
  addGoalContribution: (id: number, data: LedgerEntryInput) =>
    request<GoalContribution>("POST", `/goals/${id}/contributions`, data),
  deleteGoalContribution: (id: number, contributionId: number) =>
    request<void>("DELETE", `/goals/${id}/contributions/${contributionId}`),

  debts: () => request<Debt[]>("GET", "/debts"),
  createDebt: (data: DebtInput) => request<Debt>("POST", "/debts", data),
  updateDebt: (id: number, data: Partial<DebtInput>) => request<Debt>("PATCH", `/debts/${id}`, data),
  deleteDebt: (id: number) => request<void>("DELETE", `/debts/${id}`),
  debtPayments: (id: number) => request<DebtPayment[]>("GET", `/debts/${id}/payments`),
  addDebtPayment: (id: number, data: LedgerEntryInput) =>
    request<DebtPayment>("POST", `/debts/${id}/payments`, data),
  deleteDebtPayment: (id: number, paymentId: number) =>
    request<void>("DELETE", `/debts/${id}/payments/${paymentId}`),

  /** Lee un ticket con OCR en el servidor y propone el gasto; no guarda nada. */
  scanReceipt: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return upload<ReceiptScan>("/receipts/scan", body);
  },

  previewImport: (rows: ImportRow[]) => request<ImportPreviewRow[]>("POST", "/import/preview", { rows }),
  commitImport: (rows: ImportCommitRow[], accountId: number | null) =>
    request<{ expenses: number; incomes: number }>("POST", "/import/commit", { rows, account_id: accountId }),

  monthly: (month: string) => request<MonthlyReport>("GET", "/reports/monthly", undefined, { month }),
  yearly: (year: number) => request<YearlyReport>("GET", "/reports/yearly", undefined, { year }),
  trend: (month: string, months: number) =>
    request<TrendPoint[]>("GET", "/reports/trend", undefined, { month, months }),
  compare: (period: string, base: string) =>
    request<CompareReport>("GET", "/reports/compare", undefined, { period, base }),
  projection: (months: number, history_months: number) =>
    request<Projection>("GET", "/reports/projection", undefined, { months, history_months }),
  netWorth: (months: number) => request<NetWorth>("GET", "/net-worth", undefined, { months }),
};

/** Enlace de descarga del CSV de gastos o ingresos entre dos fechas (ambas incluidas, opcionales). */
export function exportUrl(kind: "expenses" | "incomes", start?: string, end?: string): string {
  return buildUrl(`/${kind}/export`, { start, end });
}

/** Enlace de descarga del informe mensual en PDF. */
export function monthlyPdfUrl(month: string): string {
  return buildUrl("/reports/monthly.pdf", { month });
}
