import { useEffect, useState } from "react";

/** Written by `python -m samanvay evaluate summary`. No number in it is typed by hand. */
export interface Comparison {
  planner: string;
  name: string;
  n: number;
  mean: number;
  low: number;
  high: number;
  p: number;
  ahead: number;
  behind: number;
}

export interface Profile {
  planner: string;
  name: string;
  missions: number;
  esa: number;
  aided_share: number;
  agents_lost: number;
  duplicates: number;
  rescues_failed: number;
  churn: number;
  questions: number;
}

export interface Asking {
  planner: string;
  name: string;
  missions: number;
  per_hour: number;
  asked: number;
  worth: number;
  precision: number | null;
  alone: number;
  alone_wrongly: number;
  alone_wrongly_share: number | null;
  esa: number;
  agents_lost: number;
}

export interface Evidence {
  missions: number;
  errors: number;
  commit: string;
  tag: string;
  checksum: string;
  families: { id: string; name: string; against: Comparison[]; profiles: Profile[] }[];
  targets: { n: number; measure: string; target: string; result: string; met: boolean | null }[];
  asking: Asking[];
  stress: { id: string; name: string; esa: number; agents_lost: number; against: Comparison[] }[];
  crawler: { missions: number; esa: number; agents_lost: number; against: Comparison[] } | null;
  behind: (Comparison & { where: string })[];
  /** Agents lost, minus the rival's, over all disasters. Looked at afterwards, not preregistered. */
  losses: (Comparison & { theirs: number })[];
}

export type LoadedEvidence = { evidence: Evidence } | { failure: string } | null;

export function useEvidence(): LoadedEvidence {
  const [loaded, setLoaded] = useState<LoadedEvidence>(null);
  useEffect(() => {
    const stop = new AbortController();
    fetch("/evidence.json", { signal: stop.signal })
      .then((r) => (r.ok ? (r.json() as Promise<Evidence>) : Promise.reject(new Error(`answer ${r.status}`))))
      .then((evidence) => setLoaded({ evidence }))
      .catch((error: Error) => {
        if (!stop.signal.aborted) setLoaded({ failure: error.message });
      });
    return () => stop.abort();
  }, []);
  return loaded;
}
