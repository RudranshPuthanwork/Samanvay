/** What `samanvay.run.article` answers, one type per figure. */
export interface Decisions {
  seconds: number;
  seed: number;
  rows: { id: number; t: number; kind: string; by: "machine" | "question" | "default" | "commander"; text: string }[];
}

export interface Search {
  grid: number[][];
  looks: { x: number; y: number; low: boolean; seen: boolean; before: number; after: number }[];
  survivors: [number, number][];
  threshold: number;
  high: [number, number];
  low: [number, number];
}

export interface Allotment {
  rounds: {
    rows: { task: string; bids: Record<string, number>; best: string; regret: number | null }[];
    task: string;
    agent: string;
    queues: Record<string, string[]>;
  }[];
  value: number;
  done: Record<string, number>;
  routes: Record<string, [number, number][]>;
}

export interface Auction {
  seed: number;
  tasks: { id: string; at: [number, number]; urgency: string }[];
  agents: { id: string; at: [number, number] }[];
  regret: Allotment;
  greedy: Allotment;
}

export interface Auctions {
  count: number;
  better: number;
  worse: number;
  mean: number;
}

export interface Futures {
  t: number;
  n: number;
  seed: number;
  plans: { id: string; name: string }[];
  aid: [number[], number[]];
  loss: [number, number];
  difference: number;
  shared: [number, number];
  separate_difference: number;
  separate: [number, number];
}

export type Verdict = "ask" | "fact_switch" | "fact_keep" | "policy_switch" | "policy_keep";

export interface Verdicts {
  rate: number | null;
  current: [number, number];
  aids: number[];
  risks: number[];
  map: Verdict[][];
}

export interface LeaseStory {
  work_s: number;
  silent_at: number;
  silent_s: number;
  expiry: number;
  margin: number;
  limit: number;
  released: number | null;
  rows: { t: number; kind: string }[];
}

export interface Tamper {
  records: { id: number; t: number; text: string; prev: string; hash: string; recomputed: string }[];
  chain: [boolean, string];
  signature: boolean;
  public_key: string;
}

export interface Openings {
  decisions: Decisions;
  search: Search;
  auction: Auction;
  auctions: Auctions;
  futures: Futures;
  verdicts: Verdicts;
  lease: LeaseStory;
  tamper: Tamper;
}
