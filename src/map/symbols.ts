/** Agent and survivor symbols of DESIGN.md 6.2, drawn by code. */

export type Symbol = "scout" | "cargo" | "rover" | "relay" | "base" | "unconfirmed" | "confirmed";

export const SYMBOLS: Symbol[] = ["scout", "cargo", "rover", "relay", "base", "unconfirmed", "confirmed"];

export function symbolFor(type: string): Symbol {
  if (type.startsWith("scout")) return "scout";
  if (type.startsWith("cargo")) return "cargo";
  if (type.startsWith("ground")) return "rover";
  return "relay";
}

function polygon(ctx: CanvasRenderingContext2D, points: [number, number][]) {
  ctx.beginPath();
  points.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
  ctx.closePath();
}

/** Draw a symbol of the given half-size centred on (x, y). */
export function drawSymbol(
  ctx: CanvasRenderingContext2D,
  symbol: Symbol,
  x: number,
  y: number,
  r: number,
  colour: string,
  cut: string,
) {
  ctx.fillStyle = colour;
  ctx.strokeStyle = colour;
  ctx.lineWidth = r / 4;
  if (symbol === "scout") {
    polygon(ctx, [
      [x, y - r],
      [x + r, y + 0.8 * r],
      [x - r, y + 0.8 * r],
    ]);
    ctx.fill();
  } else if (symbol === "rover") {
    polygon(ctx, [
      [x, y - r],
      [x + r, y],
      [x, y + r],
      [x - r, y],
    ]);
    ctx.fill();
  } else if (symbol === "relay") {
    polygon(
      ctx,
      Array.from({ length: 6 }, (_, i) => [
        x + 0.9 * r * Math.cos((i * Math.PI) / 3),
        y + 0.9 * r * Math.sin((i * Math.PI) / 3),
      ]),
    );
    ctx.stroke();
  } else if (symbol === "cargo") {
    ctx.fillRect(x - 0.85 * r, y - 0.85 * r, 1.7 * r, 1.7 * r);
    // The cross is cut out, so the symbol also works as a one-colour mask.
    if (cut === "transparent") ctx.globalCompositeOperation = "destination-out";
    ctx.fillStyle = cut === "transparent" ? colour : cut;
    ctx.fillRect(x - 0.6 * r, y - 0.12 * r, 1.2 * r, 0.24 * r);
    ctx.fillRect(x - 0.12 * r, y - 0.6 * r, 0.24 * r, 1.2 * r);
    ctx.globalCompositeOperation = "source-over";
  } else if (symbol === "base") {
    ctx.strokeRect(x - 0.85 * r, y - 0.85 * r, 1.7 * r, 1.7 * r);
    ctx.fillRect(x - 0.4 * r, y - 0.4 * r, 0.8 * r, 0.8 * r);
  } else if (symbol === "confirmed") {
    ctx.fillRect(x - 0.7 * r, y - 0.7 * r, 1.4 * r, 1.4 * r);
  } else {
    ctx.strokeRect(x - 0.7 * r, y - 0.7 * r, 1.4 * r, 1.4 * r);
  }
}
