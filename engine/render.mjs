// Renders each scene to its own file (cached by content), then joins them and lays the voiceover on top.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import {bundle} from "@remotion/bundler";
import {renderMedia, renderStill, selectComposition} from "@remotion/renderer";
import {ROOT, LIB, loadLibrary} from "./library.mjs";
import {mapData} from "./geo.mjs";
import {ffmpeg} from "./audio.mjs";
import {FPS} from "./plan.mjs";

const hash = (x) => crypto.createHash("sha1").update(typeof x === "string" ? x : JSON.stringify(x)).digest("hex").slice(0, 16);
const walk = (d) => (fs.existsSync(d) ? fs.readdirSync(d, {withFileTypes: true}).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)])) : []);
// keyed on file contents and relative names, so a fresh checkout on another machine computes the same keys
const fileSig = (files) => files.map((f) => `${path.relative(ROOT, f).split(path.sep).join("/")}:${hash(fs.readFileSync(f, "base64"))}`).sort();

// DOC_ENGINE_BROWSER=bundled uses the browser version pinned by Remotion, so every cloud runner draws identically
export const browser =
  process.env.DOC_ENGINE_BROWSER === "bundled" ? undefined : process.env.REMOTION_BROWSER || (fs.existsSync("/usr/bin/google-chrome") ? "/usr/bin/google-chrome" : undefined);
export const ENCODE = {codec: "h264", crf: 19, pixelFormat: "yuv420p", colorSpace: "bt709", imageFormat: "jpeg", jpegQuality: 92};
const common = {logLevel: "error", timeoutInMilliseconds: 180000, ...(browser ? {browserExecutable: browser, chromeMode: "chrome-for-testing"} : {})};

let bundled;
async function getBundle() {
  const art = [...walk(path.join(LIB, "characters")), ...walk(path.join(LIB, "environments"))].filter((f) => /\.(png|jpe?g|webp)$/i.test(f));
  const remotionVersion = JSON.parse(fs.readFileSync(path.join(ROOT, "node_modules", "remotion", "package.json"), "utf8")).version;
  const sig = hash([remotionVersion, ENCODE, ...fileSig(walk(path.join(ROOT, "remotion"))), ...fileSig(art)]);
  if (bundled?.sig !== sig) {
    const url = await bundle({entryPoint: path.join(ROOT, "remotion", "index.jsx"), publicDir: LIB, outDir: path.join(ROOT, ".bundle")});
    bundled = {sig, url};
  }
  return bundled;
}

/** Everything a scene template needs, resolved from the library. */
export function sceneProps(scene, dates, lib = loadLibrary()) {
  const chars = Object.fromEntries(lib.knowledge.characters.map((c) => [c.id, c]));
  const places = Object.fromEntries(lib.knowledge.places.map((p) => [p.id, p]));
  const person = (id) => id && {name: chars[id]?.name, role: chars[id]?.role || "", period: chars[id]?.period || "", side: chars[id]?.side || "", art: lib.character(id)};
  const d = scene.data;
  const list = (d.places || []).map((p) => places[p]).filter(Boolean);
  const where = scene.places.map((p) => places[p]?.name).filter(Boolean)[0] || "";
  return {
    template: scene.template,
    camera: scene.camera,
    index: scene.index,
    title: scene.title,
    where,
    env: lib.environment(scene.env),
    envId: scene.env,
    who: person(d.character),
    left: person(d.left),
    right: person(d.right),
    versus: d.versus || false,
    variant: d.variant || "portrait",
    intro: d.intro ?? true,
    year: d.year || null,
    stamp: scene.date || null,
    bce: d.bce || false,
    dates,
    map: list.length ? {...mapData(list), points: list.map((p) => ({name: p.name, lon: p.lon, lat: p.lat})), battle: d.battle, journey: d.journey} : null,
  };
}

export const frameRange = (s) => Math.max(1, Math.round(s.end * FPS) - Math.round(s.start * FPS));

async function composition(serveUrl, inputProps) {
  return selectComposition({serveUrl, id: "Scene", inputProps, ...common});
}

export async function previews(dir, storyboard, onProgress = () => {}) {
  const {url, sig} = await getBundle();
  const lib = loadLibrary();
  fs.mkdirSync(path.join(dir, "preview"), {recursive: true});
  const out = [];
  for (const s of storyboard.scenes) {
    const inputProps = {...sceneProps(s, storyboard.dates, lib), frames: frameRange(s)};
    const file = path.join(dir, "preview", `${hash([inputProps, sig])}.jpg`);
    if (!fs.existsSync(file))
      await renderStill({composition: await composition(url, inputProps), serveUrl: url, inputProps, output: file, frame: Math.floor(inputProps.frames * 0.6), imageFormat: "jpeg", scale: 0.4, ...common});
    out.push(path.basename(file));
    onProgress(out.length, storyboard.scenes.length, "preview");
  }
  return out;
}

/** Count the video frames actually stored in a file. */
export async function countFrames(file) {
  const log = await ffmpeg(["-loglevel", "info", "-nostats", "-i", file, "-map", "0:v:0", "-c", "copy", "-f", "framemd5", "-"]);
  return String(log).split("\n").filter((l) => /^\d/.test(l)).length;
}

/** The content-addressed file each scene renders to. Cheap: bundles, but renders nothing. */
export async function sceneFiles(dir, storyboard) {
  const {url, sig} = await getBundle();
  const lib = loadLibrary();
  const cache = path.join(dir, "cache");
  fs.mkdirSync(cache, {recursive: true});
  return storyboard.scenes.map((s) => {
    const inputProps = {...sceneProps(s, storyboard.dates, lib), frames: frameRange(s)};
    return {url, inputProps, frames: inputProps.frames, index: s.index, file: path.join(cache, `${hash([inputProps, sig])}.mp4`)};
  });
}

/** Render one scene unless a finished copy already exists. A failure is retried with the same settings. */
export async function renderScene({url, inputProps, file, frames}, attempts = 3) {
  if (fs.existsSync(file)) return false;
  const tmp = file.replace(/\.mp4$/, ".tmp.mp4");
  for (let n = 1; ; n++) {
    try {
      await renderMedia({composition: await composition(url, inputProps), serveUrl: url, inputProps, outputLocation: tmp, ...ENCODE, concurrency: Number(process.env.DOC_ENGINE_CONCURRENCY || 1), muted: true, ...common});
      const got = await countFrames(tmp);
      if (got !== frames) throw new Error(`scene has ${got} frames, expected ${frames}`);
      fs.renameSync(tmp, file);
      return true;
    } catch (e) {
      if (n >= attempts) throw e;
      console.warn(`scene ${inputProps.index + 1}: attempt ${n} failed (${String(e.message).slice(0, 200)}), retrying`);
    }
  }
}

/** Join finished scenes without re-encoding the picture, then encode the soundtrack once. */
export async function assemble(dir, jobs, {voice, music, output = path.join(dir, "documentary.mp4")}) {
  const lost = jobs.filter((j) => !fs.existsSync(j.file));
  if (lost.length) throw new Error(`Cannot assemble: scenes not rendered: ${lost.map((j) => j.index + 1).join(", ")}`);
  const frames = jobs.reduce((n, j) => n + j.frames, 0);
  const listFile = path.join(dir, "cache", "concat.txt");
  fs.writeFileSync(listFile, jobs.map((j) => `file '${j.file.replace(/'/g, "'\\''")}'`).join("\n"));
  const tmp = output.replace(/\.mp4$/, ".tmp.mp4");
  // the voice is padded with silence (never the picture cut) so the video keeps every frame
  const pad = "apad[a]";
  const mix = music
    ? ["-stream_loop", "-1", "-i", music, "-filter_complex", `[1:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v][key];[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.22[m];[m][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];[v][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95,${pad}`]
    : ["-filter_complex", `[1:a]aresample=48000,${pad}`];
  await ffmpeg(["-f", "concat", "-safe", "0", "-i", listFile, "-i", voice, ...mix, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", (frames / FPS).toFixed(4), "-movflags", "+faststart", tmp]);
  const got = await countFrames(tmp);
  if (got !== frames) throw new Error(`Final video has ${got} frames, expected ${frames}`);
  fs.renameSync(tmp, output);
  return {output, frames, seconds: frames / FPS};
}

export async function render(dir, storyboard, {voice, music, output, onProgress = () => {}} = {}) {
  const jobs = await sceneFiles(dir, storyboard);
  let reused = 0;
  for (const [i, job] of jobs.entries()) {
    if (!(await renderScene(job))) reused++;
    onProgress(i + 1, jobs.length, "render");
  }
  return {...(await assemble(dir, jobs, {voice, music, output})), scenes: jobs.length, reused};
}
