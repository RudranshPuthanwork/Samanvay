import { useEffect, useState } from "react";
import { type RecordingEntry, listRecordings } from "../lib/recording";

type Loaded = { list: RecordingEntry[] } | { failure: string } | null;

export function useRecordings(): Loaded {
  const [loaded, setLoaded] = useState<Loaded>(null);
  useEffect(() => {
    listRecordings()
      .then((list) => setLoaded({ list }))
      .catch((error: Error) => setLoaded({ failure: error.message }));
  }, []);
  return loaded;
}

interface RecordingsProps {
  onPlay: (id: string) => void;
  onClose: (() => void) | undefined;
}

/** Recorded missions, for when the planner cannot run here or nobody wants to wait for it. */
export function Recordings({ onPlay, onClose }: RecordingsProps) {
  const loaded = useRecordings();
  return (
    <main className="fixed inset-0 z-40 overflow-y-auto bg-ground p-6">
      <div className="flex items-baseline justify-between">
        <h1 className="text-xl font-semibold">Recorded missions</h1>
        {onClose && (
          <button type="button" className="button" onClick={onClose}>
            Close
          </button>
        )}
      </div>
      <p className="mt-1 max-w-[80ch] text-sm text-ink-2">
        Each one is a real run of the planner, kept message by message. Nobody answered its questions, so each ended in
        the safe default.
      </p>
      {loaded === null && <p className="mt-4 text-sm text-ink-3">Reading the list</p>}
      {loaded && "failure" in loaded && (
        <p className="mt-4 text-sm text-safety">The list could not be read: {loaded.failure}.</p>
      )}
      {loaded && "list" in loaded && (
        <ul className="mt-4 max-w-[80ch] border-t border-rule">
          {loaded.list.map((entry) => (
            <li key={entry.id} className="flex items-baseline gap-4 border-b border-rule py-3">
              <span className="flex-1">
                <span className="text-base">{entry.title}</span>
                <span className="block text-sm text-ink-2">{entry.about}</span>
              </span>
              <span className="figure text-xs text-ink-3">{(entry.bytes / 1e6).toFixed(1)} MB</span>
              <button type="button" className="button" onClick={() => onPlay(entry.id)}>
                Play
              </button>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
