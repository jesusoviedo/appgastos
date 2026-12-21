import { type RefObject, useEffect, useId, useRef, useState } from "react";
import { api } from "../api";
import type { Suggestion } from "../types";

interface Props {
  kind: "expense" | "income";
  value: string;
  onChange: (value: string) => void;
  /** Se llama cuando lo escrito coincide con una descripción ya usada. */
  onMatch?: (suggestion: Suggestion) => void;
  inputRef?: RefObject<HTMLInputElement | null>;
  placeholder?: string;
}

/** Campo de descripción que sugiere las ya usadas y avisa cuando se elige una. */
export default function DescriptionInput({ kind, value, onChange, onMatch, inputRef, placeholder }: Props) {
  const listId = useId();
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const matchHandler = useRef(onMatch);
  matchHandler.current = onMatch;
  const exact = (text: string, list: Suggestion[]) =>
    list.find((s) => s.description.toLowerCase() === text.trim().toLowerCase());

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      const load = kind === "expense" ? api.suggestExpenses : api.suggestIncomes;
      load(value.trim())
        .then((found) => {
          if (!active) return;
          setSuggestions(found);
          // Si se escribió o pegó rápido, la coincidencia recién se conoce al llegar la lista.
          const match = exact(value, found);
          if (match) matchHandler.current?.(match);
        })
        .catch(() => active && setSuggestions([]));
    }, 150);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [kind, value]);

  function change(text: string) {
    onChange(text);
    const match = exact(text, suggestions);
    if (match) onMatch?.(match);
  }

  return (
    <>
      <input
        ref={inputRef}
        required
        autoComplete="off"
        list={listId}
        maxLength={255}
        placeholder={placeholder}
        value={value}
        onChange={(event) => change(event.target.value)}
      />
      <datalist id={listId}>
        {suggestions.map((s) => (
          <option key={s.description} value={s.description} />
        ))}
      </datalist>
    </>
  );
}
