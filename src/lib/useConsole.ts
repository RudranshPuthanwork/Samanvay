import { useCallback, useEffect, useReducer } from "react";
import type {
  ClientMessage,
  Comms,
  DecisionRecord,
  Escalation,
  Forecast,
  Frame,
  MissionState,
  Rival,
  Scenario,
  ServerMessage,
  SimEvent,
} from "../types";
import type { Transport } from "./transport";

const HISTORY_S = 300;

/** Both planners at one moment, kept for the whole mission. */
export interface RacePoint {
  t: number;
  ours: { aid: number; aided: number; out: number };
  theirs: { aid: number; aided: number; out: number };
}

export interface ConsoleState {
  connected: boolean;
  scenario: Scenario | null;
  mission: MissionState | null;
  frame: Frame | null;
  history: Frame[];
  events: SimEvent[];
  decisions: DecisionRecord[];
  forecast: Forecast | null;
  escalation: Escalation | null;
  comms: Comms | null;
  notice: string | null;
  rival: Rival | null;
  race: RacePoint[];
  progress: string | null;
}

type Action =
  | ServerMessage
  | { type: "LINK"; up: boolean }
  | { type: "NOTICE"; text: string | null }
  | { type: "PROGRESS"; text: string };

export const EMPTY: ConsoleState = {
  connected: false,
  scenario: null,
  mission: null,
  frame: null,
  history: [],
  events: [],
  decisions: [],
  forecast: null,
  escalation: null,
  comms: null,
  notice: null,
  rival: null,
  race: [],
  progress: null,
};

const score = ({ kpis }: Frame) => ({
  aid: kpis.aid_achieved,
  aided: kpis.survivors_aided,
  out: kpis.agents_lost,
});

function addNew<T extends { id: number }>(known: T[], incoming: T[]): T[] {
  const newest = known.at(-1)?.id ?? -1;
  const fresh = incoming.filter((item) => item.id > newest);
  return fresh.length > 0 ? [...known, ...fresh] : known;
}

/** Grids arrive only when they change, so a missing one keeps its last value. */
function merge(frame: Frame, update: Partial<Frame>): Frame {
  const given = Object.entries(update).filter(([, value]) => value !== null && value !== undefined);
  return { ...frame, ...(Object.fromEntries(given) as Partial<Frame>) };
}

export function reduce(state: ConsoleState, action: Action): ConsoleState {
  switch (action.type) {
    case "LINK":
      return { ...state, connected: action.up };
    case "NOTICE":
      return { ...state, notice: action.text };
    case "PROGRESS":
      return { ...state, progress: action.text };
    case "SNAPSHOT": {
      const {
        mission,
        scenario_id,
        family,
        family_name,
        seed,
        setup,
        centre,
        fire,
        planner,
        planner_name,
        rival,
        zone,
        zone_name,
        zone_mapped,
        zone_centre,
        grid_size,
        base,
        roster,
        ...frame
      } = action.payload;
      const scenario = {
        scenario_id,
        family,
        family_name,
        seed,
        setup,
        centre,
        fire,
        planner,
        planner_name,
        rival,
        zone,
        zone_name,
        zone_mapped,
        zone_centre,
        grid_size,
        base,
        roster,
      };
      return { ...EMPTY, connected: true, scenario, mission, frame, history: [frame] };
    }
    case "TICK": {
      if (!state.frame) return state;
      const { events_this_tick, ...update } = action.payload;
      const frame = merge(state.frame, update);
      const history = [...state.history.filter((f) => f.t >= frame.t - HISTORY_S && f.t < frame.t), frame];
      return { ...state, frame, history, events: addNew(state.events, events_this_tick) };
    }
    case "RIVAL": {
      if (!state.frame) return state;
      const { planner, planner_name, ended, ...update } = action.payload;
      // The first message carries every grid. Until it arrives, ours stand in.
      const rival = { ...merge(state.rival ?? state.frame, update), planner, planner_name, ended };
      const point = { t: rival.t, ours: score(state.frame), theirs: score(rival) };
      const race = [...state.race.filter((p) => p.t < point.t), point];
      return { ...state, rival, race };
    }
    case "EVENTS":
      return { ...state, events: addNew(state.events, action.payload) };
    case "DECISION":
      return { ...state, decisions: addNew(state.decisions, [action.payload]) };
    case "MISSION_STATE":
      return { ...state, mission: action.payload };
    case "FORECAST":
      return { ...state, forecast: action.payload };
    case "ESCALATION":
      return { ...state, escalation: action.payload };
    case "COMMS":
      return { ...state, comms: action.payload };
    case "ERROR":
      return { ...state, notice: action.payload.message };
  }
}

export interface ConsoleLink {
  state: ConsoleState;
  send: (message: ClientMessage) => void;
  clearNotice: () => void;
}

/** Keeps everything a mission has said since the last snapshot. */
export function useConsole(transport: Transport): ConsoleLink {
  const [state, dispatch] = useReducer(reduce, EMPTY);

  useEffect(() => {
    transport.open({
      onMessage: dispatch,
      onLink: (up) => dispatch({ type: "LINK", up }),
      onProgress: (text) => dispatch({ type: "PROGRESS", text }),
    });
    return () => transport.close();
  }, [transport]);

  const send = useCallback(
    (message: ClientMessage) => dispatch({ type: "NOTICE", text: transport.send(message) }),
    [transport],
  );
  const clearNotice = useCallback(() => dispatch({ type: "NOTICE", text: null }), []);
  return { state, send, clearNotice };
}
