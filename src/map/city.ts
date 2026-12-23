import { lazy } from "react";

/** The 3D libraries are large, so they load after the rest of the console. */
export const MumbaiMap = lazy(() =>
  import("../components/MumbaiMap").then((module) => ({ default: module.MumbaiMap })),
);

export const hasWebGl = (): boolean => document.createElement("canvas").getContext("webgl2") !== null;
