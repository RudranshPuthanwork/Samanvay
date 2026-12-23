import { useState } from "react";
import { clock } from "../lib/format";
import { Figure } from "./Figure";
import type { Tamper } from "./openings";
import { useFigure } from "./python";

const short = (hash: string) => hash.slice(0, 10);

/** Rewrite one entry of the log and check it again. */
export function TamperFigure({ opening }: { opening: Tamper }) {
  const { value, run, note } = useFigure("tamper", opening);
  const [picked, setPicked] = useState(4);
  const [text, setText] = useState<string | null>(null);
  const [rehash, setRehash] = useState(false);
  const change = (id: number, next: string | null, again: boolean) => {
    setPicked(id);
    setText(next);
    setRehash(again);
    run(next === null ? null : id, next, again);
  };
  const [holds, detail] = value.chain;
  const original = opening.records.find((r) => r.id === picked)?.text ?? "";
  return (
    <Figure
      number={7}
      title="Rewrite the record"
      note={note}
      caption={
        <>
          Six decisions of the mission in Figure 1, copied into a short log and signed with an Ed25519 key made for this
          page. Each hash covers the entry and the hash before it.
        </>
      }
    >
      <ol className="text-sm">
        {value.records.map((r) => {
          const own = r.recomputed === r.hash;
          return (
            <li key={r.id} className="border-b border-rule py-2">
              <label className="flex items-start gap-3">
                <input
                  type="radio"
                  name="record"
                  className="mt-1"
                  checked={r.id === picked}
                  onChange={() => change(r.id, null, false)}
                />
                <span className="min-w-0">
                  <span className="block break-words">{r.text}</span>
                  <span className={`figure block break-words text-xs ${own ? "text-ink-3" : "text-safety"}`}>
                    {clock(r.t)}, follows {short(r.prev)}, hash {short(r.hash)}
                    {!own && `, but the entry now gives ${short(r.recomputed)}`}
                  </span>
                </span>
              </label>
            </li>
          );
        })}
      </ol>
      <label className="mt-3 block text-xs text-ink-2">
        Words of entry <span className="figure">{picked}</span>
        <textarea
          className="field mt-1 w-full p-2 text-sm"
          rows={3}
          maxLength={400}
          value={text ?? original}
          onChange={(e) => change(picked, e.target.value || null, rehash)}
        />
      </label>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <button
          type="button"
          className="button"
          onClick={() =>
            change(
              picked,
              original.replace(/\d+/, (n) => String(Number(n) + 1)),
              rehash,
            )
          }
        >
          Change one number
        </button>
        <label className="flex items-center gap-2 text-xs text-ink-2">
          <input type="checkbox" checked={rehash} onChange={(e) => change(picked, text, e.target.checked)} />
          Also recompute every hash, as a careful forger would
        </label>
        <button type="button" className="button" disabled={text === null} onClick={() => change(picked, null, false)}>
          Put it back
        </button>
      </div>
      <dl className="mt-3 text-sm" aria-live="polite">
        <div className="flex gap-2">
          <dt className="w-24 flex-none text-ink-2">Hash chain</dt>
          <dd className={holds ? "text-fact" : "text-safety"}>{detail}</dd>
        </div>
        <div className="flex gap-2">
          <dt className="w-24 flex-none text-ink-2">Signature</dt>
          <dd className={value.signature ? "text-fact" : "text-safety"}>
            {value.signature ? "Fits the last hash" : "Does not fit the last hash. Someone without the key wrote this."}
          </dd>
        </div>
      </dl>
    </Figure>
  );
}
