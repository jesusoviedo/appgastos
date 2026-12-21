export interface AppConfig {
  currency_code: string;
  currency_decimals: number;
  locale: string;
}

export interface Category {
  id: number;
  name: string;
  color: string;
  description: string | null;
  /** Cantidad de movimientos que usan la categoría (solo en los listados). */
  usage_count?: number;
}

export interface Expense {
  id: number;
  amount: number;
  date: string;
  description: string;
  category_id: number;
  is_recurring: boolean;
}

export type ExpenseInput = Omit<Expense, "id">;

export interface Income {
  id: number;
  amount: number;
  date: string;
  description: string;
  is_recurring: boolean;
  category_id: number | null;
}

export type IncomeInput = Omit<Income, "id">;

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
  income: number;
  balance: number;
  cumulative_balance: number;
}

export interface Projection {
  model: string;
  start: string;
  months: number;
  history_months_used: number;
  history: { period: string; expense: number; income: number; recurring: number; variable: number }[];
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
}

export interface Suggestion {
  description: string;
  category_id: number | null;
  amount: number;
  is_recurring: boolean;
  uses: number;
}
