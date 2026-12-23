import { type ReactNode, useLayoutEffect, useRef, useState } from "react";

interface FigureProps {
  number: number;
  title: string;
  /** Where the numbers in the figure come from. */
  note?: string;
  children: ReactNode;
  caption: ReactNode;
}

export function Figure({ number, title, note, children, caption }: FigureProps) {
  return (
    <figure className="article-figure" aria-labelledby={`figure-${number}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-rule px-3 py-2">
        <h3 id={`figure-${number}`} className="text-sm font-medium">
          Figure <span className="figure">{number}</span>. {title}
        </h3>
        {note && (
          <p role="status" className="text-xs text-ink-3">
            {note}
          </p>
        )}
      </div>
      <div className="p-3">{children}</div>
      <figcaption className="border-t border-rule px-3 py-2 text-xs text-ink-2">{caption}</figcaption>
    </figure>
  );
}

/** The width the chart has, so that its text keeps its size on a phone. */
export function Wide({ children }: { children: (width: number) => ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    if (!box.current) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(Math.floor(entry?.contentRect.width ?? 0)));
    watcher.observe(box.current);
    return () => watcher.disconnect();
  }, []);
  return <div ref={box}>{width > 0 && children(width)}</div>;
}

interface SliderProps {
  label: string;
  value: number;
  shown: string;
  min: number;
  max: number;
  step?: number;
  onChange: (value: number) => void;
}

export function Slider({ label, value, shown, min, max, step = 1, onChange }: SliderProps) {
  return (
    <label className="flex min-w-[180px] flex-1 flex-col gap-1 text-xs text-ink-2">
      <span className="flex justify-between gap-2">
        {label} <span className="figure text-ink">{shown}</span>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        aria-valuetext={shown}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

interface ChoiceProps<T extends string> {
  label: string;
  value: T;
  options: [T, string][];
  onChange: (value: T) => void;
}

export function Choice<T extends string>({ label, value, options, onChange }: ChoiceProps<T>) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap">
      {options.map(([id, name]) => (
        <button
          key={id}
          type="button"
          aria-pressed={id === value}
          className={`text-button ${id === value ? "is-on" : ""}`}
          onClick={() => onChange(id)}
        >
          {name}
        </button>
      ))}
    </div>
  );
}
