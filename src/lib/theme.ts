import { useSyncExternalStore } from "react";

let light = document.documentElement.dataset.theme !== "dark";
const listeners = new Set<() => void>();

/** One theme for the whole page. Held in memory only, so a reload starts light again. */
export function setLight(on: boolean) {
  light = on;
  document.documentElement.dataset.theme = on ? "light" : "dark";
  listeners.forEach((tell) => tell());
}

const listen = (tell: () => void) => {
  listeners.add(tell);
  return () => {
    listeners.delete(tell);
  };
};

export const useLight = (): boolean => useSyncExternalStore(listen, () => light);
