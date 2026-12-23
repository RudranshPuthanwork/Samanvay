import { useCallback, useEffect, useState } from "react";
import { Console } from "./components/Console";
import { PhoneView } from "./components/PhoneView";
import { Recordings } from "./components/Recordings";
import { browserTransport } from "./lib/browser";
import { type Link, readLink } from "./lib/link";
import { recordingTransport, recordingUrl } from "./lib/recording";
import { type Transport, serverTransport } from "./lib/transport";

const NARROW = "(max-width: 899px)";

/** Whether this page came from the local server, which then runs the mission. */
async function serverHere(): Promise<boolean> {
  if (import.meta.env.MODE === "site") return false; // Built for a website, which has no server
  try {
    const answer = await fetch("/health", { cache: "no-store" });
    return ((await answer.json()) as { status?: string }).status === "ok";
  } catch {
    return false; // A static host answers with a page or an error, never with this JSON
  }
}

export function App() {
  const [link, setLink] = useState<Link>(() => readLink(window.location.hash));
  const [transport, setTransport] = useState<Transport | null>(null);
  const [choosing, setChoosing] = useState(false);
  const [narrow, setNarrow] = useState(() => window.matchMedia(NARROW).matches);

  useEffect(() => {
    const watch = window.matchMedia(NARROW);
    const change = () => setNarrow(watch.matches);
    watch.addEventListener("change", change);
    return () => watch.removeEventListener("change", change);
  }, []);

  // A reload should not start the linked mission again, so the address is cleared once read.
  useEffect(() => {
    if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
    const follow = () => {
      if (!window.location.hash) return;
      setTransport(null);
      setLink(readLink(window.location.hash));
      window.history.replaceState(null, "", window.location.pathname);
    };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  useEffect(() => {
    if (transport || narrow) return;
    let left = false;
    if (link.source === "recording" || link.recording) {
      if (link.recording) setTransport(recordingTransport(recordingUrl(link.recording)));
      else setChoosing(true);
      return;
    }
    void (link.source === "browser" ? Promise.resolve(false) : serverHere()).then((here) => {
      if (!left) setTransport(here ? serverTransport() : browserTransport());
    });
    return () => {
      left = true;
    };
  }, [link, narrow, transport]);

  const play = useCallback((id: string) => {
    setChoosing(false);
    setTransport(recordingTransport(recordingUrl(id)));
  }, []);

  if (narrow) return <PhoneView first={link.recording} />;
  return (
    <>
      {choosing && <Recordings onPlay={play} onClose={transport ? () => setChoosing(false) : undefined} />}
      {transport ? (
        <Console key={transport.id} transport={transport} link={link} onRecordings={() => setChoosing(true)} />
      ) : (
        !choosing && <main className="p-6 text-sm text-ink-3">Looking for a mission server</main>
      )}
    </>
  );
}
