/** One choice from a few, as a grey track with the chosen option a white chip. */
export function Segmented({ name, label, value, options, onChange }: {
  name: string;
  label: string;
  value: string;
  options: { value: string; text: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg bg-muted p-0.5">
      {options.map((o) => (
        <label
          key={o.value}
          className="grid h-7 min-w-20 cursor-pointer place-items-center rounded-md px-3 text-sm font-medium text-muted-foreground hover:text-foreground has-checked:bg-card has-checked:text-foreground has-checked:shadow-xs has-checked:ring-1 has-checked:ring-border has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
        >
          <input
            type="radio"
            name={name}
            value={o.value}
            checked={value === o.value}
            onChange={() => onChange(o.value)}
            className="sr-only"
          />
          {o.text}
        </label>
      ))}
    </div>
  );
}
