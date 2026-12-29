// The permanent, growing library: who exists, where places are, and which artwork we hold for them.
import fs from "node:fs";
import path from "node:path";

export const ROOT = path.resolve(import.meta.dirname, "..");
export const LIB = process.env.DOC_ENGINE_LIBRARY || path.join(ROOT, "library");
const readJson = (f, d) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : d);

export function loadLibrary() {
  const knowledge = {};
  for (const kind of ["characters", "places"]) {
    const base = readJson(path.join(LIB, "knowledge", `${kind}.json`), []);
    const extra = readJson(path.join(LIB, "knowledge", `user-${kind}.json`), []);
    const byId = new Map(base.map((e) => [e.id, e]));
    for (const e of extra) byId.set(e.id, {...byId.get(e.id), ...e});
    knowledge[kind] = [...byId.values()];
  }
  const has = (...p) => fs.existsSync(path.join(LIB, ...p));
  return {
    knowledge,
    character(id) {
      const dir = `characters/${id}`;
      if (!has(dir)) return null;
      const files = fs.readdirSync(path.join(LIB, dir)).sort();
      const pick = (n) => (files.includes(n) ? `${dir}/${n}` : null);
      const gallop = files.filter((f) => /^gallop_\d+\.png$/.test(f)).map((f) => `${dir}/${f}`);
      const profile = readJson(path.join(LIB, dir, "profile.json"), {});
      const user = files.find((f) => /^user\.(png|jpe?g|webp)$/i.test(f));
      return {
        portrait: user ? `${dir}/${user}` : pick("portrait.png"),
        full: user ? null : pick("full.png"),
        mounted: user ? null : pick("elephant.png"),
        gallop: !user && gallop.length >= 8 ? gallop : null,
        framed: Boolean(user && profile.framed !== false),
        profile,
      };
    },
    environment(id) {
      const ext = id && ["jpg", "png"].find((e) => has("environments", id, `plate.${e}`));
      if (!ext) return null;
      return {plate: `environments/${id}/plate.${ext}`, foreground: has("environments", id, "foreground.png") ? `environments/${id}/foreground.png` : null};
    },
  };
}

/** Save a new or updated entry so every later documentary recognises it. */
export function remember(kind, entry) {
  const file = path.join(LIB, "knowledge", `user-${kind}.json`);
  const list = readJson(file, []).filter((e) => e.id !== entry.id);
  list.push(entry);
  fs.mkdirSync(path.dirname(file), {recursive: true});
  fs.writeFileSync(file, JSON.stringify(list, null, 1));
}
