// node test/still.mjs <projectDir> <sceneIndex> <fraction> <out.jpg>
import fs from "node:fs";
import path from "node:path";
import {bundle} from "@remotion/bundler";
import {renderStill, selectComposition} from "@remotion/renderer";
import {sceneProps, frameRange, browser} from "../engine/render.mjs";
import {LIB, ROOT} from "../engine/library.mjs";
const [dir, spec] = process.argv.slice(2);
const sb = JSON.parse(fs.readFileSync(path.join(dir, "storyboard.json")));
const serveUrl = await bundle({entryPoint: path.join(ROOT, "remotion", "index.jsx"), publicDir: LIB});
const common = {logLevel: "error", browserExecutable: browser, chromeMode: "chrome-for-testing"};
for (const item of spec.split(",")) {
  const [i, frac] = item.split(":").map(Number);
  const s = sb.scenes[i];
  const inputProps = {...sceneProps(s, sb.dates), frames: frameRange(s)};
  const composition = await selectComposition({serveUrl, id: "Scene", inputProps, ...common});
  await renderStill({composition, serveUrl, inputProps, frame: Math.floor((inputProps.frames - 1) * frac), output: path.join(dir, `still_${i}_${Math.round(frac * 100)}.jpg`), imageFormat: "jpeg", scale: 0.5, ...common});
}
process.exit(0);
