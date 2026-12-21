import { useContext } from "react";
import { baseAmount, ConfigContext, useFormat } from "../format";
import { useAsync } from "../hooks";
import { api } from "../api";
import MoneyInput from "./MoneyInput";

interface Value {
  amount: number;
  currency: string | null;
  exchange_rate: number | null;
}

interface Props {
  value: Value;
  onChange: (patch: Pick<Value, "amount" | "currency" | "exchange_rate">) => void;
  /** Texto de la etiqueta del campo de monto (por defecto "Monto"). */
  amountLabel?: string;
}

/** Monto con selector de moneda; en moneda extra pide la cotización y propone la última usada. */
export default function CurrencyFields({ value, onChange, amountLabel = "Monto" }: Props) {
  const config = useContext(ConfigContext);
  const fmt = useFormat();
  const currencies = useAsync(() => api.currencies(), []);
  const extra = config.extra_currencies;
  const foreign = value.currency !== null;

  function pick(code: string) {
    if (!code) {
      onChange({ amount: value.amount, currency: null, exchange_rate: null });
      return;
    }
    const last = currencies.data?.find((c) => c.code === code)?.last_rate ?? null;
    onChange({ amount: value.amount, currency: code, exchange_rate: value.exchange_rate ?? last });
  }

  return (
    <>
      <label>
        {amountLabel}
        <MoneyInput
          required
          value={value.amount}
          decimals={foreign ? 2 : undefined}
          onChange={(amount) => onChange({ amount, currency: value.currency, exchange_rate: value.exchange_rate })}
        />
      </label>
      {extra.length > 0 && (
        <label>
          Moneda
          <select value={value.currency ?? ""} onChange={(e) => pick(e.target.value)}>
            <option value="">{config.currency_code}</option>
            {extra.map((code) => (
              <option key={code} value={code}>{code}</option>
            ))}
          </select>
        </label>
      )}
      {foreign && (
        <label>
          Cotización (1 {value.currency} = {config.currency_code})
          <input
            required
            type="number"
            min="0"
            step="any"
            inputMode="decimal"
            value={value.exchange_rate ?? ""}
            onChange={(e) =>
              onChange({
                amount: value.amount,
                currency: value.currency,
                exchange_rate: e.target.value === "" ? null : Number(e.target.value),
              })
            }
          />
          {value.exchange_rate && value.amount > 0 ? (
            <span className="hint">≈ {fmt.money(baseAmount({ amount: value.amount, exchange_rate: value.exchange_rate }))}</span>
          ) : null}
        </label>
      )}
    </>
  );
}
