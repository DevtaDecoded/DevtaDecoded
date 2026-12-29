import fs from "node:fs";
import path from "node:path";
import {LIB} from "./library.mjs";

let cache;
const load = () => (cache ||= Object.fromEntries(["land", "rivers", "lakes"].map((n) => [n, JSON.parse(fs.readFileSync(path.join(LIB, "maps", `${n}.json`), "utf8"))])));

/** Coastline/river/lake lines that fall inside the framed window. Physical features only: no political borders. */
export function mapData(places) {
  const lons = places.map((p) => p.lon);
  const lats = places.map((p) => p.lat);
  const wide = places.some((p) => p.wide);
  const cLon = (Math.min(...lons) + Math.max(...lons)) / 2;
  const cLat = (Math.min(...lats) + Math.max(...lats)) / 2;
  const span = wide ? 30 : Math.max(5.5, (Math.max(...lons) - Math.min(...lons)) * 1.8, (Math.max(...lats) - Math.min(...lats)) * 2.8);
  const from = Math.max(span * 2.4, 30);
  const box = [cLon - from, cLat - from * 0.65, cLon + from, cLat + from * 0.65];
  const d = load();
  const clip = (lines) =>
    lines.filter((l) => {
      let a = Infinity, b = Infinity, c = -Infinity, e = -Infinity;
      for (const [x, y] of l) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); e = Math.max(e, y); }
      return !(c < box[0] || a > box[2] || e < box[1] || b > box[3]);
    });
  return {center: [cLon, cLat], span, from, land: clip(d.land), rivers: clip(d.rivers), lakes: clip(d.lakes)};
}
