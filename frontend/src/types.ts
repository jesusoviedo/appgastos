export interface AppConfig {
  currency_code: string;
  currency_decimals: number;
  locale: string;
  /** Monedas extra habilitadas (además de la principal). */
  extra_currencies: string[];
}

export interface SessionInfo {
  auth_required: boolean;
  authenticated: boolean;
  username: string | null;
}

export type AlertKind = "budget" | "unusual_category" | "unusual_expense" | "projection" | "debt" | "goal";

export interface AlertItem {
  id: string;
  kind: AlertKind;
  severity: "danger" | "warning" | "info";
  category_id: number | null;
  category: string;
  /** Números de la alerta; qué campos hay depende de `kind`. */
  data: Record<string, number | string>;
}

export interface Category {
  id: number;
  name: string;
  color: string;
  description: string | null;
  /** Cantidad de movimientos que usan la categoría (solo en los listados). */
  usage_count?: number;
}

export interface TagRef {
  id: number;
  name: string;
}

/** `currency` y `exchange_rate` en null significan la moneda principal. */
export interface Expense {
  id: number;
  amount: number;
  date: string;
  description: string;
  category_id: number;
  is_recurring: boolean;
  account_id: number | null;
  currency: string | null;
  exchange_rate: number | null;
  installment_plan_id: number | null;
  installment_number: number | null;
  tags: TagRef[];
}

/** Lo que se envía al crear o editar: las etiquetas viajan por nombre. */
export interface ExpenseInput {
  amount: number;
  date: string;
  description: string;
  category_id: number;
  is_recurring: boolean;
  account_id: number | null;
  currency: string | null;
  exchange_rate: number | null;
  tags: string[];
}

export interface Income {
  id: number;
  amount: number;
  date: string;
  description: string;
  is_recurring: boolean;
  category_id: number | null;
  account_id: number | null;
  currency: string | null;
  exchange_rate: number | null;
}

export type IncomeInput = Omit<Income, "id">;

export interface CurrencyInfo {
  code: string;
  last_rate: number | null;
}

export type BudgetLevel = "ok" | "warning" | "over";

export interface BudgetItem {
  category_id: number;
  name: string;
  color: string;
  limit: number;
  spent: number;
  remaining: number;
  pct: number;
  level: BudgetLevel;
}

export interface BudgetStatus {
  period: string;
  items: BudgetItem[];
  total_limit: number;
  total_spent: number;
  unbudgeted_spent: number;
}

export type AccountKind = "cash" | "bank" | "card" | "other";

export interface Account {
  id: number;
  name: string;
  kind: AccountKind;
  color: string;
  initial_balance: number;
  balance: number;
  usage_count: number;
}

export type AccountInput = Pick<Account, "name" | "kind" | "color" | "initial_balance">;

export interface Transfer {
  id: number;
  date: string;
  amount: number;
  from_account_id: number;
  to_account_id: number;
  description: string;
}

export type TransferInput = Omit<Transfer, "id">;

export interface TagSummary extends TagRef {
  expense_count: number;
  total: number;
  first_date: string | null;
  last_date: string | null;
}

export interface TagDetail extends TagSummary {
  by_category: { category_id: number; name: string; color: string; count: number; total: number }[];
  by_month: Record<string, number>;
}

export interface InstallmentPlan {
  id: number;
  description: string;
  total_amount: number;
  count: number;
  start_date: string;
  category_id: number;
  account_id: number | null;
  currency: string | null;
  exchange_rate: number | null;
  paid: number;
  next_date: string | null;
  remaining_amount: number;
  installments: Expense[];
}

export interface InstallmentInput {
  description: string;
  total_amount: number;
  count: number;
  start_date: string;
  category_id: number;
  account_id: number | null;
  currency: string | null;
  exchange_rate: number | null;
  tags: string[];
}

export interface ImportRow {
  kind: "expense" | "income";
  date: string;
  description: string;
  amount: number;
}

export interface ImportPreviewRow {
  duplicate: "exact" | "similar" | null;
  category_id: number | null;
}

export interface ImportCommitRow extends ImportRow {
  category_id: number | null;
}

export interface Totals {
  income: number;
  expense: number;
  balance: number;
  recurring_expense: number;
  variable_expense: number;
  savings_rate: number | null;
}

type Trio<T> = { income: T; expense: T; balance: T };

export interface Comparison {
  period: string;
  totals: Totals;
  delta: Trio<number>;
  delta_pct: Trio<number | null>;
}

export interface MonthlyCategory {
  category_id: number;
  name: string;
  color: string;
  current: number;
  previous: number;
  same_month_last_year: number;
  share: number;
  delta_pct_previous: number | null;
  delta_pct_last_year: number | null;
}

export interface MonthlyReport {
  period: string;
  totals: Totals;
  comparisons: { previous: Comparison; same_month_last_year: Comparison };
  by_category: MonthlyCategory[];
}

export interface TrendPoint extends Totals {
  period: string;
}

export interface YearlyMonth extends TrendPoint {
  previous_year_expense: number;
  previous_year_income: number;
}

export interface YearlyCategory {
  category_id: number;
  name: string;
  color: string;
  monthly: number[];
  total: number;
  previous_year: number;
  delta_pct: number | null;
}

export interface YearlyReport {
  year: number;
  totals: Totals;
  comparison: Comparison;
  months: YearlyMonth[];
  by_category: YearlyCategory[];
}

export interface CompareCategory {
  category_id: number;
  name: string;
  color: string;
  current: number;
  base: number;
  delta: number;
  delta_pct: number | null;
}

export interface CompareReport {
  period: string;
  totals: Totals;
  comparison: Comparison;
  by_category: CompareCategory[];
}

export interface ForecastPoint {
  period: string;
  expense: number;
  lower: number;
  upper: number;
  recurring: number;
  variable: number;
  /** Parte de `variable` que corresponde a cuotas ya registradas. */
  installments: number;
  income: number;
  balance: number;
  cumulative_balance: number;
}

export interface Projection {
  model: string;
  start: string;
  months: number;
  history_months_used: number;
  history: {
    period: string;
    expense: number;
    income: number;
    recurring: number;
    variable: number;
    installments: number;
  }[];
  forecast: ForecastPoint[];
  by_category: {
    category_id: number;
    name: string;
    color: string;
    monthly_average: number;
    projected_total: number;
  }[];
  summary: {
    total_expense: number;
    total_income: number;
    total_balance: number;
    average_monthly_expense: number;
    recurring_monthly: number;
  };
}

/** Movimiento frecuente del mes anterior que se copiaría al mes elegido. */
export interface RecurringCandidate {
  source_id: number;
  description: string;
  category_id: number | null;
  amount: number;
  date: string;
  currency: string | null;
}

export interface Suggestion {
  description: string;
  category_id: number | null;
  amount: number;
  is_recurring: boolean;
  uses: number;
}

export interface Goal {
  id: number;
  name: string;
  target_amount: number;
  target_date: string | null;
  color: string;
  saved: number;
  remaining: number;
  percent: number;
  status: "open" | "done" | "late";
  months_left: number | null;
  monthly_needed: number | null;
}

export type GoalInput = Pick<Goal, "name" | "target_amount" | "target_date" | "color">;

/** Aporte a una meta; un monto negativo es un retiro. */
export interface GoalContribution {
  id: number;
  date: string;
  amount: number;
  note: string;
}

export type LedgerEntryInput = Omit<GoalContribution, "id">;

export type DebtKind = "owe" | "owed";

export interface Debt {
  id: number;
  kind: DebtKind;
  person: string;
  description: string;
  amount: number;
  date: string;
  due_date: string | null;
  paid: number;
  pending: number;
  status: "open" | "paid" | "overdue";
  days_to_due: number | null;
}

export type DebtInput = Pick<Debt, "kind" | "person" | "description" | "amount" | "date" | "due_date">;

export type DebtPayment = GoalContribution;

/** Lo que se leyó de la foto de un ticket; siempre se confirma antes de guardar. */
export interface ReceiptScan {
  amount: number | null;
  date: string;
  description: string;
  category_id: number | null;
  found: { amount: boolean; date: boolean; merchant: boolean };
  text: string;
}

export interface NetWorthPoint {
  period: string;
  net_worth: number;
  /** Variación contra el mes anterior (el primer mes, contra los saldos iniciales). */
  change: number;
}

export interface NetWorth {
  as_of: string;
  first_period: string | null;
  has_accounts: boolean;
  current: {
    net_worth: number;
    initial_balances: number;
    accumulated_savings: number;
    pending_installments: number;
    /** Informativos: no se suman al patrimonio. */
    goals_saved: number;
    debts_owe: number;
    debts_owed: number;
  };
  history: NetWorthPoint[];
  projection: { period: string; net_worth: number }[];
}
