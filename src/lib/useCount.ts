import { useEffect, useRef, useState } from "react";

const COUNT_MS = 450;

/** A number that runs to its new value instead of jumping. It ends on the exact value. */
export function useCount(value: number, from = value): number {
  const [shown, setShown] = useState(from);
  const now = useRef(from);
  useEffect(() => {
    const start = now.current;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let [frameId, begun] = [0, 0];
    const step = (time: number) => {
      begun ||= time;
      const share = calm ? 1 : Math.min(1, (time - begun) / COUNT_MS);
      now.current = share === 1 ? value : start + (1 - (1 - share) ** 3) * (value - start);
      setShown(now.current);
      if (share < 1) frameId = requestAnimationFrame(step);
    };
    if (start !== value) frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, [value]);
  return shown;
}
