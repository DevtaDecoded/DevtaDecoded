#!/usr/bin/env node
// node cli.mjs --title "My film" --script script.txt --voice voice.mp3 [--music m.mp3] [--mode offline|api] [--reply reply.json] [--preview-only]
import fs from "node:fs";
import path from "node:path";
import {createProject, analyse, projectDir, findFile} from "./engine/project.mjs";
import {render, previews} from "./engine/render.mjs";

const a = {};
for (let i = 2; i < process.argv.length; i++) if (process.argv[i].startsWith("--")) a[process.argv[i].slice(2)] = process.argv[i + 1]?.startsWith("--") || !process.argv[i + 1] ? true : process.argv[++i];
if (!a.project && (!a.script || !a.voice)) {
  console.log('usage: node cli.mjs --title "Name" --script script.txt --voice voice.mp3   (or --project <id> to resume)');
  process.exit(1);
}
const id = a.project || createProject(a.title || path.parse(a.script).name);
const dir = projectDir(id);
if (a.script) fs.copyFileSync(a.script, path.join(dir, "script.txt"));
if (a.voice) fs.copyFileSync(a.voice, path.join(dir, `voice${path.extname(a.voice).toLowerCase()}`));
if (a.music) fs.copyFileSync(a.music, path.join(dir, `music${path.extname(a.music).toLowerCase()}`));
const sb = await analyse(id, {mode: a.reply ? "assisted" : a.mode || "offline", reply: a.reply ? fs.readFileSync(a.reply, "utf8") : undefined});
console.log(`project ${id}: ${sb.sentences} sentences, ${sb.scenes.length} shots, ${sb.duration.toFixed(1)}s`);
sb.warnings.forEach((w) => console.log("warning:", w));
sb.missing.forEach((m) => console.log("missing:", m));
const progress = (n, total, what) => console.log(`${what} ${n}/${total}`);
if (a["preview-only"]) await previews(dir, sb, progress);
else console.log(await render(dir, sb, {voice: findFile(dir, "voice"), music: findFile(dir, "music"), onProgress: progress}));
process.exit(0);
