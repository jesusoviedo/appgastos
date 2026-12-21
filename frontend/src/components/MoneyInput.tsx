import { type ClipboardEvent, type InputHTMLAttributes, useContext, useLayoutEffect, useState } from "react";
import {
  amountFromText,
  amountSeparators,
  amountToText,
  ConfigContext,
  formatAmountText,
  normalizePastedAmount,
} from "../format";

interface Props extends Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "type"> {
  /** 0 significa "sin monto": el campo se muestra vacío. */
  value: number;
  onChange: (value: number) => void;
  /** Decimales fijos del campo (por ejemplo 2 para una moneda extranjera). */
  decimals?: number;
}

/** Campo de monto que separa los miles mientras se escribe. */
export default function MoneyInput({ value, onChange, decimals: fixedDecimals, ...props }: Props) {
  const config = useContext(ConfigContext);
  const separators = amountSeparators(config.locale);
  // Un monto ya guardado con centavos se muestra completo aunque la moneda no use decimales.
  const decimals = fixedDecimals ?? Math.max(config.currency_decimals, value % 1 ? 2 : 0);
  const [text, setText] = useState(() => amountToText(value, separators, decimals));

  // Sincroniza cuando el monto cambia desde afuera (editar otro registro, limpiar el formulario).
  useLayoutEffect(() => {
    if (amountFromText(text, separators) !== value) setText(amountToText(value, separators, decimals));
  }, [value, config.locale, config.currency_decimals, decimals]);

  /** Aplica el formato a `raw` y deja el cursor detrás de la misma cantidad de dígitos. */
  function apply(input: HTMLInputElement, raw: string, caret: number, forwardDelete = false) {
    const isSignificant = (char: string) => /\d/.test(char) || (decimals > 0 && char === separators.decimal);
    const next = formatAmountText(raw, separators, decimals);
    let pending = [...raw.slice(0, caret)].filter(isSignificant).length;
    let position = 0;
    while (position < next.length && pending > 0) {
      if (isSignificant(next[position])) pending--;
      position++;
    }
    // Con "Supr" delante de un separador, el cursor lo salta para no quedar trabado.
    if (forwardDelete && next[position] === separators.group) position++;
    input.value = next;
    input.setSelectionRange(position, position);
    setText(next);
    onChange(amountFromText(next, separators));
  }

  function paste(event: ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
    const input = event.currentTarget;
    const start = input.selectionStart ?? input.value.length;
    const end = input.selectionEnd ?? start;
    const pasted = normalizePastedAmount(event.clipboardData.getData("text"), separators, decimals);
    const raw = input.value.slice(0, start) + pasted + input.value.slice(end);
    apply(input, raw, start + pasted.length);
  }

  return (
    <input
      {...props}
      type="text"
      inputMode={decimals > 0 ? "decimal" : "numeric"}
      autoComplete="off"
      value={text}
      onPaste={paste}
      onChange={(event) => {
        const input = event.currentTarget;
        const { inputType } = event.nativeEvent as InputEvent;
        apply(input, input.value, input.selectionStart ?? input.value.length, inputType === "deleteContentForward");
      }}
    />
  );
}
