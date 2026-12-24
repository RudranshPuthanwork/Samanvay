import { clock } from "../lib/format";

/** A time in a list, shown where it changes, as in a timetable. A screen reader hears it on every line. */
export function TimeOnce({ t, before }: { t: number; before: number | undefined }) {
  const again = before !== undefined && clock(before) === clock(t);
  return <span className={`figure ${again ? "opacity-0" : "text-ink-3"}`}>{clock(t)}</span>;
}
