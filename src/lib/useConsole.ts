import { useCallback, useEffect, useReducer, useRef } from "react";
import type {
  ClientMessage,
  Comms,
  DecisionRecord,
  Escalation,
  Forecast,
  Frame,
  MissionState,
  Scenario,
  ServerMessage,
  SimEvent,
} from "../types";

const HISTORY_S = 300;
const RECONNECT_MS = 1500;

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
}

type Action = ServerMessage | { type: "LINK"; up: boolean } | { type: "NOTICE"; text: string | null };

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
};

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
    case "SNAPSHOT": {
      const {
        mission,
        scenario_id,
        family,
        seed,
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
        seed,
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

/** Keeps one connection to the server and everything it has said since the last snapshot. */
export function useConsole(): ConsoleLink {
  const [state, dispatch] = useReducer(reduce, EMPTY);
  const socket = useRef<WebSocket | null>(null);

  useEffect(() => {
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${scheme}://${window.location.host}/ws`);
      socket.current = ws;
      ws.onopen = () => dispatch({ type: "LINK", up: true });
      ws.onmessage = (message: MessageEvent<string>) => dispatch(JSON.parse(message.data) as ServerMessage);
      ws.onclose = () => {
        if (closed) return;
        dispatch({ type: "LINK", up: false });
        retry = setTimeout(connect, RECONNECT_MS);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      socket.current?.close();
    };
  }, []);

  const send = useCallback((message: ClientMessage) => {
    if (socket.current?.readyState === WebSocket.OPEN) {
      dispatch({ type: "NOTICE", text: null });
      socket.current.send(JSON.stringify(message));
    } else {
      dispatch({ type: "NOTICE", text: "Not sent. The server is not reachable." });
    }
  }, []);
  const clearNotice = useCallback(() => dispatch({ type: "NOTICE", text: null }), []);
  return { state, send, clearNotice };
}
