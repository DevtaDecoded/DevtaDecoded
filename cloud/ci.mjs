// The three steps the GitHub workflow runs:  plan  ->  shard (many runners)  ->  merge
import fs from "node:fs";
import path from "node:path";
import {LIB} from "../engine/library.mjs";
import {PROJECTS, projectDir, analyse, findFile} from "../engine/project.mjs";
import {sceneFiles, renderScene, assemble, frameRange} from "../engine/render.mjs";
import {shards} from "./shards.mjs";

const [step, id, ...rest] = process.argv.slice(2);
const read = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const out = (k, v) => process.env.GITHUB_OUTPUT && fs.appendFileSync(process.env.GITHUB_OUTPUT, `${k}=${v}\n`);
const note = (md) => { console.log(md); if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, md + "\n"); };
const dir = projectDir(id);

// names added by the assisted analysis live in the library; carry them from the plan runner to the others
const carry = path.join(dir, "knowledge");
const userFiles = ["user-characters.json", "user-places.json"];
const copy = (from, to) => { for (const f of userFiles) if (fs.existsSync(path.join(from, f))) { fs.mkdirSync(to, {recursive: true}); fs.copyFileSync(path.join(from, f), path.join(to, f)); } };
if (step !== "plan") copy(carry, path.join(LIB, "knowledge"));

if (step === "plan") {
  for (const f of ["script.txt", "project.json"]) if (!fs.existsSync(path.join(dir, f))) throw new Error(`${PROJECTS}/${id}/${f} is missing`);
  const reply = path.join(dir, "reply.json");
  // reply.json is the assisted-mode analysis written beforehand; otherwise the free offline analyser runs
  const sb = await analyse(id, fs.existsSync(reply) ? {mode: "assisted", reply: fs.readFileSync(reply, "utf8")} : {mode: "offline"});
  const list = shards(sb.scenes.map(frameRange), Number(rest[0] || 20), Number(process.env.MIN_FRAMES || 600));
  copy(path.join(LIB, "knowledge"), carry);
  fs.writeFileSync(path.join(dir, "plan.json"), JSON.stringify({shards: list}));
  out("matrix", JSON.stringify({shard: list.map((s) => s.id)}));
  out("parallel", list.length);
  note(`### Plan: ${id}\n${sb.scenes.length} shots, ${sb.duration.toFixed(1)} s, ${list.length} runner(s)\n`);
  for (const w of sb.warnings) note(`- Warning: ${w}`);
  for (const m of sb.missing) note(`- Missing asset: ${m}`);
} else if (step === "shard") {
  const block = read(path.join(dir, "plan.json")).shards[Number(rest[0])];
  const jobs = await sceneFiles(dir, read(path.join(dir, "storyboard.json")));
  const failed = [];
  for (const i of block.scenes) {
    const t = Date.now();
    try {
      const made = await renderScene(jobs[i]);
      console.log(`scene ${i + 1}: ${made ? `rendered ${jobs[i].frames} frames in ${((Date.now() - t) / 1000).toFixed(0)} s` : "reused from cache"}`);
      const to = path.join(dir, "chunk");
      fs.mkdirSync(to, {recursive: true});
      fs.copyFileSync(jobs[i].file, path.join(to, path.basename(jobs[i].file)));
    } catch (e) {
      console.error(`::error::scene ${i + 1} failed after 3 attempts: ${String(e.message).slice(0, 500)}`);
      failed.push(i + 1);
    }
  }
  if (failed.length) process.exit(1); // finished scenes are still cached and uploaded
} else if (step === "merge") {
  const sb = read(path.join(dir, "storyboard.json"));
  const jobs = await sceneFiles(dir, sb);
  const output = path.resolve(rest[0] || path.join(dir, "documentary.mp4"));
  const r = await assemble(dir, jobs, {voice: findFile(dir, "voice"), music: findFile(dir, "music"), output});
  const mb = fs.statSync(output).size / 1048576;
  out("size_mb", mb.toFixed(1));
  note(`### Video ready\n| | |\n|---|---|\n| Size | ${mb.toFixed(1)} MB |\n| Duration | ${r.seconds.toFixed(2)} s |\n| Frames | ${r.frames} (all verified) |\n| Format | 1920×1080, 30 fps, H.264 + AAC 192k |`);
} else {
  console.log("usage: node cloud/ci.mjs plan|shard|merge <project> [arg]");
  process.exit(1);
}
process.exit(0);
