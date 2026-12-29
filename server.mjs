// Local dashboard: http://localhost:4321  (listens on this computer only)
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import {ROOT, LIB, loadLibrary} from "./engine/library.mjs";
import {PROJECTS, projectDir, createProject, analyse, assistedRequest, findFile} from "./engine/project.mjs";
import {render, previews} from "./engine/render.mjs";
import {search, importFromSearch, saveArt} from "./engine/discover.mjs";

const PORT = Number(process.env.PORT || 4321);
const jobs = new Map();
let queue = Promise.resolve();

const json = (res, code, v) => { res.writeHead(code, {"content-type": "application/json; charset=utf-8"}); res.end(JSON.stringify(v)); };
const body = (req, limit = 600 * 1024 * 1024) =>
  new Promise((ok, no) => {
    const parts = [];
    let n = 0;
    req.on("data", (d) => { n += d.length; if (n > limit) { no(new Error("File too large")); req.destroy(); } else parts.push(d); });
    req.on("end", () => ok(Buffer.concat(parts)));
    req.on("error", no);
  });
const readIf = (f) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null);

function start(id, what) {
  if (jobs.get(id)?.state === "running" || jobs.get(id)?.state === "queued") return jobs.get(id);
  const job = {what, state: "queued", done: 0, total: 0};
  jobs.set(id, job);
  queue = queue.then(async () => {
    job.state = "running";
    try {
      const dir = projectDir(id);
      const sb = readIf(path.join(dir, "storyboard.json"));
      if (!sb) throw new Error("Analyse the documentary first");
      const onProgress = (done, total) => Object.assign(job, {done, total});
      if (what === "preview") job.files = await previews(dir, sb, onProgress);
      else job.result = await render(dir, sb, {voice: findFile(dir, "voice"), music: findFile(dir, "music"), onProgress});
      job.state = "done";
    } catch (e) {
      job.state = "error";
      job.error = String(e.message || e).slice(0, 600);
    }
  });
  return job;
}

const serveFile = (req, res, file, type) => {
  if (!fs.existsSync(file)) return json(res, 404, {error: "Not found"});
  const size = fs.statSync(file).size;
  const range = /bytes=(\d+)-(\d*)/.exec(req.headers.range || "");
  const from = range ? Number(range[1]) : 0;
  const to = range && range[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
  if (from > to) { res.writeHead(416); return res.end(); }
  res.writeHead(range ? 206 : 200, {"content-type": type, "content-length": to - from + 1, "accept-ranges": "bytes", ...(range ? {"content-range": `bytes ${from}-${to}/${size}`} : {})});
  fs.createReadStream(file, {start: from, end: to}).pipe(res);
};

const server = http.createServer(async (req, res) => {
  try {
    // refuse requests that did not come from this page on this computer
    const host = String(req.headers.host || "").split(":")[0];
    if (!["localhost", "127.0.0.1"].includes(host)) return json(res, 403, {error: "Forbidden"});
    if (req.method !== "GET" && req.headers.origin && new URL(req.headers.origin).host !== req.headers.host) return json(res, 403, {error: "Forbidden"});
    const url = new URL(req.url, "http://localhost");
    const p = url.pathname.split("/").filter(Boolean);
    const qs = url.searchParams;
    if (req.method === "GET" && !p.length) return serveFile(req, res, path.join(ROOT, "ui", "index.html"), "text/html; charset=utf-8");
    if (p[0] !== "api") return json(res, 404, {error: "Not found"});

    if (p[1] === "library" && req.method === "GET") {
      const lib = loadLibrary();
      return json(res, 200, {characters: lib.knowledge.characters.map((c) => ({id: c.id, name: c.name, en: c.en, art: Boolean(lib.character(c.id)?.portrait)})), places: lib.knowledge.places.length});
    }
    if (p[1] === "search") return json(res, 200, await search(qs.get("q") || ""));
    if (p[1] === "art" && req.method === "POST") {
      const entry = {id: qs.get("id"), name: qs.get("name"), en: qs.get("en") || qs.get("name"), aliases: [qs.get("name"), qs.get("en")].filter(Boolean)};
      const known = loadLibrary().knowledge.characters.find((c) => c.id === entry.id);
      const full = known ? {...known} : {...entry, role: ""};
      const buf = await body(req, 40 * 1024 * 1024);
      if (qs.get("from") === "search") await importFromSearch(full, JSON.parse(buf));
      else saveArt(full, buf, String(qs.get("ext")).toLowerCase(), {source: "uploaded by you", licence: "your responsibility"});
      return json(res, 200, {ok: true});
    }

    if (p[1] !== "projects") return json(res, 404, {error: "Not found"});
    if (p.length === 2 && req.method === "GET") {
      const ids = fs.existsSync(PROJECTS) ? fs.readdirSync(PROJECTS) : [];
      return json(res, 200, ids.map((i) => readIf(path.join(PROJECTS, i, "project.json"))).filter(Boolean).sort((a, b) => b.created.localeCompare(a.created)));
    }
    if (p.length === 2 && req.method === "POST") {
      const {title} = JSON.parse(await body(req, 1e5));
      return json(res, 200, {id: createProject(String(title || "Documentary").slice(0, 120))});
    }
    const id = p[2];
    const dir = projectDir(id);
    if (!fs.existsSync(dir)) return json(res, 404, {error: "No such project"});
    const action = p[3];
    if (!action) {
      const voice = findFile(dir, "voice");
      return json(res, 200, {...readIf(path.join(dir, "project.json")), script: fs.existsSync(path.join(dir, "script.txt")) ? fs.readFileSync(path.join(dir, "script.txt"), "utf8") : "", hasVoice: Boolean(voice), hasVideo: fs.existsSync(path.join(dir, "documentary.mp4")), storyboard: readIf(path.join(dir, "storyboard.json")), job: jobs.get(id) || null});
    }
    if (action === "script" && req.method === "PUT") { fs.writeFileSync(path.join(dir, "script.txt"), await body(req, 2e6)); return json(res, 200, {ok: true}); }
    if ((action === "voice" || action === "music") && req.method === "PUT") {
      const ext = String(qs.get("ext") || "").toLowerCase();
      if (!["mp3", "wav", "m4a", "aac", "ogg", "flac"].includes(ext)) throw new Error("Use an MP3, WAV, M4A, AAC, OGG or FLAC file");
      const data = await body(req);
      const old = findFile(dir, action);
      if (old) fs.unlinkSync(old);
      fs.writeFileSync(path.join(dir, `${action}.${ext}`), data);
      return json(res, 200, {ok: true});
    }
    if (action === "analyse" && req.method === "POST") {
      const {mode, reply} = JSON.parse((await body(req, 5e6)).toString() || "{}");
      return json(res, 200, await analyse(id, {mode: mode || "offline", reply}));
    }
    if (action === "request") return json(res, 200, {text: assistedRequest(id)});
    if ((action === "preview" || action === "render") && req.method === "POST") return json(res, 200, start(id, action));
    if (action === "job") return json(res, 200, jobs.get(id) || {state: "idle"});
    if (action === "thumb") return serveFile(req, res, path.join(dir, "preview", path.basename(p[4] || "")), "image/jpeg");
    if (action === "video") return serveFile(req, res, path.join(dir, "documentary.mp4"), "video/mp4");
    return json(res, 404, {error: "Not found"});
  } catch (e) {
    json(res, 400, {error: String(e.message || e)});
  }
});
server.listen(PORT, "127.0.0.1", () => console.log(`Documentary Engine: open http://localhost:${PORT}`));
