import type { ClientMessage, Report, ServerMessage } from "../types";

/** What a console hears, whichever way the mission reaches it. */
export interface Listener {
  onMessage: (message: ServerMessage) => void;
  onLink: (up: boolean) => void;
  onProgress: (text: string) => void;
}

/**
 * A mission somewhere: on the local server, in a Web Worker of this page, or in a recording.
 * All three speak the same messages, so nothing above this file knows the difference.
 */
export interface Transport {
  kind: "server" | "browser" | "recording";
  id: number;
  open: (listener: Listener) => void;
  /** Returns why a request could not be sent, or null. */
  send: (message: ClientMessage) => string | null;
  report: () => Promise<Report>;
  /** The signed run log as a file, once there is one. */
  log: () => Promise<Blob>;
  close: () => void;
}

const RECONNECT_MS = 1500;

let made = 0;
export const nextId = (): number => (made += 1);

/** The Python process on this machine, over a WebSocket. */
export function serverTransport(): Transport {
  let socket: WebSocket | null = null;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let closed = false;
  const read = async (path: string): Promise<Response> => {
    const answer = await fetch(path);
    if (!answer.ok) throw new Error(`the server answered ${answer.status}`);
    return answer;
  };
  return {
    kind: "server",
    id: nextId(),
    open: (listener) => {
      const connect = () => {
        const scheme = window.location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${scheme}://${window.location.host}/ws`);
        socket.onopen = () => listener.onLink(true);
        socket.onmessage = (message: MessageEvent<string>) =>
          listener.onMessage(JSON.parse(message.data) as ServerMessage);
        socket.onclose = () => {
          if (closed) return;
          listener.onLink(false);
          retry = setTimeout(connect, RECONNECT_MS);
        };
      };
      closed = false;
      connect();
    },
    send: (message) => {
      if (socket?.readyState !== WebSocket.OPEN) return "Not sent. The server is not reachable.";
      socket.send(JSON.stringify(message));
      return null;
    },
    report: async () => (await (await read("/api/report")).json()) as Report,
    log: async () => (await read("/api/report/log")).blob(),
    close: () => {
      closed = true;
      clearTimeout(retry);
      socket?.close();
    },
  };
}
