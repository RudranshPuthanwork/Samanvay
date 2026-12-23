import type { ClientMessage, Report, ServerMessage } from "../types";
import type { Listener, Transport } from "./transport";
import { nextId } from "./transport";

/** One recorded mission: what a console heard, second by second, and the debrief. */
export interface Recording {
  opening: ServerMessage[];
  seconds: ServerMessage[][];
  report: Report;
  log: string;
}

export interface RecordingEntry {
  id: string;
  title: string;
  about: string;
  bytes: number;
}

export const recordingUrl = (id: string): string => `/recordings/${id}.jsonl.gz`;

/** The recordings this site has. A copy without any just has an empty list. */
export async function listRecordings(): Promise<RecordingEntry[]> {
  const answer = await fetch("/recordings/index.json");
  if (!answer.ok) throw new Error(`the server answered ${answer.status}`);
  return (await answer.json()) as RecordingEntry[];
}

const READ_ONLY = "This is a recording, so nothing can be changed. Start a live mission to do that.";

/** Recordings are JSON lines, compressed with gzip. */
async function unpack(url: string, onProgress: (text: string) => void): Promise<Recording> {
  onProgress("Loading the recording");
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`the recording could not be read (${answer.status})`);
  const file = await answer.blob();
  const head = new Uint8Array(await file.slice(0, 2).arrayBuffer());
  // A host may already have unpacked it on the way.
  const packed = head[0] === 0x1f && head[1] === 0x8b;
  const stream = packed ? file.stream().pipeThrough(new DecompressionStream("gzip")) : file.stream();
  const lines = (await new Response(stream).text()).trim().split("\n");
  const [opening, ...rest] = lines.map((line) => JSON.parse(line) as unknown);
  const last = rest.pop() as { report: Report; log: string };
  return { opening: opening as ServerMessage[], seconds: rest as ServerMessage[][], ...last };
}

/** Plays a recorded mission with the same messages a live one sends. */
export function recordingTransport(url: string, startAt = 0): Transport {
  let recording: Recording | null = null;
  let listener: Listener | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let next = 0;
  let speed = 2;
  let playing = true;
  let closed = false;

  const phase = () => {
    const state = recording?.opening.find((m) => m.type === "SNAPSHOT");
    if (!recording || state?.type !== "SNAPSHOT") return;
    const ended = next >= recording.seconds.length;
    listener?.onMessage({
      type: "MISSION_STATE",
      payload: { ...state.payload.mission, speed, phase: ended ? "ended" : playing ? "running" : "paused" },
    });
  };
  const second = () => {
    for (const message of recording?.seconds[next] ?? []) {
      if (message.type !== "MISSION_STATE") listener?.onMessage(message);
    }
    next += 1;
    if (next >= (recording?.seconds.length ?? 0)) phase();
  };
  const run = () => {
    clearTimeout(timer);
    if (closed || !playing || !recording || next >= recording.seconds.length) return;
    timer = setTimeout(() => {
      second();
      run();
    }, 1000 / speed);
  };

  return {
    kind: "recording",
    id: nextId(),
    open: (to) => {
      closed = false;
      listener = to;
      unpack(url, to.onProgress)
        .then((loaded) => {
          if (closed) return;
          recording = loaded;
          to.onLink(true);
          loaded.opening.forEach(to.onMessage);
          while (next < Math.min(startAt, loaded.seconds.length)) second();
          phase();
          run();
        })
        .catch((error: Error) => to.onProgress(`The recording could not be played: ${error.message}.`));
    },
    send: (message: ClientMessage) => {
      if (message.type !== "SIM_CONTROL" || message.action === "reset") return READ_ONLY;
      if (message.action === "speed") speed = message.speed;
      else playing = message.action === "play";
      phase();
      run();
      return null;
    },
    report: () => (recording ? Promise.resolve(recording.report) : Promise.reject(new Error("nothing is loaded"))),
    log: () => Promise.resolve(new Blob([recording?.log ?? ""], { type: "application/x-ndjson" })),
    close: () => {
      closed = true;
      clearTimeout(timer);
    },
  };
}
