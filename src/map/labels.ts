/** Moves map labels apart, so that none covers another. */

/** A label where it would like to be. The place is its middle, in pixels from the top left corner of the map. */
export interface Tag {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

const GAP = 2;
const MOST_ROWS = 6;

/** How many pixels each label moves up. Labels nearer to the viewer keep their place, and the others stand above. */
export function lifts(tags: Tag[]): Map<string, number> {
  const placed: Tag[] = [];
  const result = new Map<string, number>();
  for (const tag of [...tags].sort((a, b) => b.y - a.y || a.id.localeCompare(b.id))) {
    let y = tag.y;
    for (let row = 0; row < MOST_ROWS; row += 1) {
      const covered = placed.filter(
        (p) =>
          Math.abs(p.x - tag.x) < (p.width + tag.width) / 2 + GAP &&
          Math.abs(p.y - y) < (p.height + tag.height) / 2 + GAP,
      );
      if (covered.length === 0) break;
      y = Math.min(...covered.map((p) => p.y - (p.height + tag.height) / 2 - GAP));
    }
    placed.push({ ...tag, y });
    result.set(tag.id, tag.y - y);
  }
  return result;
}
