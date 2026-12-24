import { useLight } from "../lib/theme";

/** What this is, in one line. The same words stay while the planner loads. */
export function Headline() {
  return (
    <>
      <h2 className="text-3xl font-semibold">Rescue drones that know when to ask</h2>
      <p className="mt-3 text-base text-ink-2">
        Five drones and robots search a broken city. They settle every fact themselves, and bring you only the choices
        that are about values.
      </p>
    </>
  );
}

/** A still of the city, until the 3D map is ready. */
export function CityStill({ light }: { light: boolean }) {
  return (
    <img
      src={light ? "/city.webp" : "/city-dark.webp"}
      alt=""
      className="absolute inset-0 h-full w-full object-cover"
    />
  );
}

interface BootStageProps {
  progress: string;
  onRecordings: (() => void) | undefined;
}

/** The first screen while Python starts in the browser, which takes a few seconds. */
export function BootStage({ progress, onRecordings }: BootStageProps) {
  const light = useLight();
  return (
    <main className="flex min-h-0 flex-1">
      <section className="w-[34%] min-w-[430px] max-w-[580px] shrink-0 border-r border-rule bg-surface p-7">
        <Headline />
        <div className="mt-8 border border-rule bg-surface-raised p-4" aria-live="polite">
          <p className="text-base">{progress}</p>
          <p className="mt-1 text-sm text-ink-2">The whole planner runs on this computer, so it loads once.</p>
        </div>
        {onRecordings && (
          <button type="button" className="button mt-4" onClick={onRecordings}>
            Watch a recording instead
          </button>
        )}
      </section>
      <div className="relative min-w-0 flex-1">
        <CityStill light={light} />
      </div>
    </main>
  );
}
