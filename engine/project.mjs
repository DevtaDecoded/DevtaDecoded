// One folder per documentary. Re-running analysis or render never touches other projects.
import fs from "node:fs";
import path from "node:path";
import {ROOT, loadLibrary, remember} from "./library.mjs";
import {splitSentences} from "./text.mjs";
import {analyzeOffline} from "./analyze.mjs";
import {merge, callApi, request} from "./llm.mjs";
import {analyseAudio, align} from "./audio.mjs";
import {plan} from "./plan.mjs";

export const PROJECTS = process.env.DOC_ENGINE_PROJECTS || path.join(ROOT, "projects");
export const projectDir = (id) => {
  if (!/^[a-z0-9][a-z0-9-]{0,63}$/.test(id)) throw new Error("Bad project id");
  return path.join(PROJECTS, id);
};
const read = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const write = (f, v) => fs.writeFileSync(f, JSON.stringify(v, null, 1));

export function createProject(title) {
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "documentary";
  fs.mkdirSync(PROJECTS, {recursive: true});
  let id = slug;
  for (let n = 2; fs.existsSync(path.join(PROJECTS, id)); n++) id = `${slug}-${n}`;
  fs.mkdirSync(path.join(PROJECTS, id));
  write(path.join(PROJECTS, id, "project.json"), {id, title, created: new Date().toISOString()});
  return id;
}

export const findFile = (dir, stem) => {
  const f = fs.readdirSync(dir).find((n) => n.startsWith(`${stem}.`));
  return f && path.join(dir, f);
};

export async function analyse(id, {mode = "offline", reply} = {}) {
  const dir = projectDir(id);
  const script = fs.readFileSync(path.join(dir, "script.txt"), "utf8");
  const voice = findFile(dir, "voice");
  if (!voice) throw new Error("Upload the voiceover first");
  const sentences = splitSentences(script);
  if (!sentences.length) throw new Error("The script has no sentences");
  let lib = loadLibrary();
  let analysis = analyzeOffline(sentences, lib.knowledge);
  if (mode === "api") reply = await callApi(sentences, lib.knowledge);
  if (mode !== "offline") {
    const m = merge(analysis, reply, lib.knowledge);
    for (const k of ["characters", "places"]) for (const e of m.added[k]) remember(k, e);
    analysis = m.analysis;
    lib = loadLibrary();
    write(path.join(dir, "model-reply.json"), {reply});
  }
  const audio = await analyseAudio(voice);
  const timing = align(sentences, audio);
  const storyboard = plan(analysis, timing, lib, read(path.join(dir, "project.json")));
  const warnings = [];
  const rate = sentences.join("").length / audio.duration;
  if (rate < 5 || rate > 28) warnings.push("Script length and audio length do not match well. Is this the right voiceover?");
  const weak = timing.filter((t) => t.confidence < 0.5).length;
  if (weak) warnings.push(`${weak} of ${timing.length} sentences have uncertain timing (no clear pause). Check them in the preview.`);
  const out = {...storyboard, duration: audio.duration, mode, warnings, sentences: sentences.length, missing: [...new Set(storyboard.scenes.flatMap((s) => s.missing))]};
  write(path.join(dir, "analysis.json"), analysis);
  write(path.join(dir, "storyboard.json"), out);
  return out;
}

export const assistedRequest = (id) => request(splitSentences(fs.readFileSync(path.join(projectDir(id), "script.txt"), "utf8")), loadLibrary().knowledge);
