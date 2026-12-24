import { useEffect, useMemo, useState } from "react";
import type { MapLayers } from "../types";
import { clock } from "../lib/format";
import { recordingTransport, recordingUrl } from "../lib/recording";
import type { Transport } from "../lib/transport";
import { useConsole } from "../lib/useConsole";
import { MissionLog } from "./MissionLog";
import { CityMap } from "./CityMap";
import { useRecordings } from "./Recordings";

const LAYERS: MapLayers = { belief: true, smoke: true, forecast: false, radio: false, routes: true };
const NONE = {};
const SPEED = 5;
const GLIDE_MS = 900 / SPEED;
const nothing = () => undefined;

/** Narrow screens get a recorded mission to read along with. Running a swarm needs more room. */
export function PhoneView({ first }: { first: string | null }) {
  const recordings = useRecordings();
  const [picked, setPicked] = useState<string | null>(first);
  const list = recordings && "list" in recordings ? recordings.list : [];
  const id = picked ?? list[0]?.id ?? null;
  const transport = useMemo(() => (id === null ? null : recordingTransport(recordingUrl(id))), [id]);
  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <header className="border-b border-rule bg-surface px-3 py-2">
        <h1 className="text-base font-semibold">
          SAMANVAY{" "}
          <span lang="hi" className="font-devanagari text-sm font-normal text-ink-3">
            समन्वय
          </span>
        </h1>
        <p className="mt-1 text-xl font-semibold">Rescue drones that know when to ask</p>
        <p className="mt-1 text-xs text-ink-2">
          A simulated rescue swarm, recorded. Running a mission yourself needs a window at least 900 pixels wide.{" "}
          <a href="/case-study/" className="underline underline-offset-2">
            Read how it works
          </a>
        </p>
        {list.length > 0 && (
          <select
            aria-label="Recorded mission"
            value={id ?? ""}
            onChange={(e) => setPicked(e.target.value)}
            className="field mt-2 min-h-[36px] w-full px-2 text-sm"
          >
            {list.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.title}
              </option>
            ))}
          </select>
        )}
      </header>
      {transport ? (
        <Player key={transport.id} transport={transport} />
      ) : (
        <p className="p-3 text-sm text-ink-2">
          {recordings && "failure" in recordings
            ? `The recordings could not be read: ${recordings.failure}.`
            : "Reading the list of recordings"}
        </p>
      )}
    </div>
  );
}

function Player({ transport }: { transport: Transport }) {
  const { state, send } = useConsole(transport);
  const { scenario, mission, frame, decisions, events } = state;
  const [record, setRecord] = useState<number | null>(null);
  const playing = mission?.phase === "running";
  useEffect(() => {
    if (mission) send({ type: "SIM_CONTROL", action: "speed", speed: SPEED });
    // Once, when the recording has loaded
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mission === null]);
  if (!scenario || !mission || !frame) return <p className="p-3 text-sm text-ink-2">{state.progress}</p>;
  return (
    <main className="flex min-h-0 flex-1 flex-col">
      <div className="aspect-[4/3] w-full shrink-0">
        <CityMap
          frame={frame}
          scenario={scenario}
          layers={LAYERS}
          selected={null}
          trails={NONE}
          preview={null}
          draft={[]}
          focus={null}
          picking={false}
          glideMs={playing ? GLIDE_MS : 0}
          events={events}
          onCell={nothing}
          onHover={nothing}
          onAgent={nothing}
        />
      </div>
      <div className="flex items-center gap-2 whitespace-nowrap border-y border-rule bg-surface px-3 py-1.5 text-xs text-ink-2">
        {mission.phase === "ended" ? (
          <span>Ended</span>
        ) : (
          <button
            type="button"
            className="button min-h-[36px] w-20"
            onClick={() => send({ type: "SIM_CONTROL", action: playing ? "pause" : "play" })}
          >
            {playing ? "Pause" : "Play"}
          </button>
        )}
        <span className="figure text-base text-ink">{clock(frame.t)}</span>
        <span>
          <span className="figure text-base text-ink">{frame.kpis.survivors_aided}</span> aided
        </span>
        <span>
          <span className="figure text-base text-ink">{frame.kpis.agents_lost}</span> agents out
        </span>
        <span className="figure ml-auto text-ink-3">{scenario.zone_mapped ? "© OpenStreetMap" : ""}</span>
      </div>
      <MissionLog
        decisions={decisions}
        events={events}
        selected={record}
        onSelect={(d) => setRecord(d.id)}
        onEvent={nothing}
      />
    </main>
  );
}
