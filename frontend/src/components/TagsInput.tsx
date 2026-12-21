import { useId, useState } from "react";

interface Props {
  value: string[];
  onChange: (tags: string[]) => void;
  /** Etiquetas existentes, para sugerir mientras se escribe. */
  suggestions: string[];
}

/** Etiquetas como "chips": se agregan con Enter o coma y se quitan con la ×. */
export default function TagsInput({ value, onChange, suggestions }: Props) {
  const listId = useId();
  const [text, setText] = useState("");

  function add(raw: string) {
    const name = raw.trim().replace(/\s+/g, " ");
    setText("");
    if (!name || value.some((t) => t.toLowerCase() === name.toLowerCase())) return;
    onChange([...value, name]);
  }

  return (
    <div className="tags-input">
      {value.map((tag) => (
        <span key={tag} className="chip">
          {tag}
          <button
            type="button"
            className="chip-remove"
            aria-label={`Quitar la etiqueta ${tag}`}
            onClick={() => onChange(value.filter((t) => t !== tag))}
          >
            ×
          </button>
        </span>
      ))}
      <input
        list={listId}
        aria-label="Agregar etiqueta"
        placeholder={value.length ? "" : "Viaje, regalo, mudanza…"}
        maxLength={40}
        autoComplete="off"
        value={text}
        onChange={(e) => {
          const next = e.target.value;
          if (next.endsWith(",")) add(next.slice(0, -1));
          else setText(next);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" && text.trim()) {
            e.preventDefault();
            add(text);
          } else if (e.key === "Backspace" && !text && value.length) {
            onChange(value.slice(0, -1));
          }
        }}
        onBlur={() => add(text)}
      />
      <datalist id={listId}>
        {suggestions
          .filter((s) => !value.some((t) => t.toLowerCase() === s.toLowerCase()))
          .map((s) => (
            <option key={s} value={s} />
          ))}
      </datalist>
    </div>
  );
}
