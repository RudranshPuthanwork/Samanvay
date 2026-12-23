import { useEffect, useRef } from "react";

const KEYS: [string, string][] = [
  ["Space", "Play or pause"],
  ["1 to 5", "Speed: 1, 2, 5, 10 or 20 times"],
  ["Tab", "Go to the next control. The map is one of them."],
  ["Arrow keys on the map", "Move the cell marker. With Shift, five cells at a time."],
  ["Enter on the map", "Act on the marked cell"],
  ["Arrow keys, Enter in a question", "Mark a plan, choose it"],
  ["Esc", "Cancel, or let go of the selected agent"],
  ["?", "Show or hide this sheet"],
];

/** Every keyboard shortcut, as text. */
export function ShortcutSheet({ onClose }: { onClose: () => void }) {
  const sheet = useRef<HTMLDialogElement | null>(null);
  useEffect(() => sheet.current?.showModal(), []);
  return (
    <dialog
      ref={sheet}
      aria-labelledby="keys-title"
      onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && sheet.current?.close()}
      className="dialog w-[480px] border border-rule-strong bg-surface p-5 text-ink"
    >
      <div className="flex items-baseline justify-between">
        <h2 id="keys-title" className="text-base font-medium">
          Keys
        </h2>
        <button type="button" className="text-button" onClick={() => sheet.current?.close()}>
          Close
        </button>
      </div>
      <dl className="mt-3 grid grid-cols-[180px_1fr] text-sm">
        {KEYS.map(([key, meaning]) => (
          <div key={key} className="contents">
            <dt className="border-t border-rule py-1.5 pr-3">{key}</dt>
            <dd className="border-t border-rule py-1.5 text-ink-2">{meaning}</dd>
          </div>
        ))}
      </dl>
    </dialog>
  );
}
