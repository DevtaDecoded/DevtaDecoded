// node style-demo/render.mjs out.mp4      |  node style-demo/render.mjs stills 100,260
import path from "node:path";
import {bundle} from "@remotion/bundler";
import {renderMedia, renderStill, selectComposition} from "@remotion/renderer";
import {ROOT, LIB, loadLibrary} from "../engine/library.mjs";
import {mapData} from "../engine/geo.mjs";
import {browser, ENCODE} from "../engine/render.mjs";
const places = loadLibrary().knowledge.places;
const pts = ["haldighati", "gogunda", "udaipur"].map((id) => places.find((x) => x.id === id));
const inputProps = {map: {...mapData(pts), points: pts.map((x) => ({name: x.name, lat: x.lat, lon: x.lon}))}};
const serveUrl = await bundle({entryPoint: path.join(ROOT, "style-demo", "index.jsx"), publicDir: LIB});
const common = {logLevel: "error", inputProps, timeoutInMilliseconds: 180000, ...(browser ? {browserExecutable: browser, chromeMode: "chrome-for-testing"} : {})};
const composition = await selectComposition({serveUrl, id: "Demo", ...common});
if (process.argv[2] === "stills")
  for (const f of process.argv[3].split(",")) await renderStill({composition, serveUrl, frame: Number(f), output: path.join(process.argv[4], `s${f}.jpg`), imageFormat: "jpeg", scale: 0.4, ...common});
else await renderMedia({composition, serveUrl, outputLocation: process.argv[2], concurrency: 1, ...ENCODE, ...common});
process.exit(0);
