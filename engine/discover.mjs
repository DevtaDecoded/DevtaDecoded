// Reference / asset search on Wikimedia Commons. Only items whose licence permits commercial reuse are
// offered, and nothing enters a documentary until you pick it. Needs internet access.
import fs from "node:fs";
import path from "node:path";
import {LIB, remember} from "./library.mjs";

const API = process.env.COMMONS_API || "https://commons.wikimedia.org/w/api.php";
const OK = /^(cc0|public domain|pd([ -]|$)|cc[ -]by(-sa)?([ -]|$))/i;
const UA = {"user-agent": "DocumentaryEngine/0.1 (local tool)"};
const strip = (s) => String(s || "").replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();

export async function search(query, limit = 12) {
  const q = new URLSearchParams({action: "query", format: "json", generator: "search", gsrsearch: query, gsrnamespace: "6", gsrlimit: String(limit * 2), prop: "imageinfo", iiprop: "url|extmetadata|mime", iiurlwidth: "1600"});
  const res = await fetch(`${API}?${q}`, {headers: UA});
  if (!res.ok) throw new Error(`Search failed (${res.status})`);
  const pages = Object.values((await res.json()).query?.pages || {});
  return pages
    .map((p) => {
      const i = p.imageinfo?.[0];
      const m = i?.extmetadata || {};
      return i && {title: p.title, url: i.thumburl || i.url, page: i.descriptionurl, mime: i.mime, licence: strip(m.LicenseShortName?.value), author: strip(m.Artist?.value) || "unknown"};
    })
    .filter((x) => x && /image\/(jpeg|png|webp)/.test(x.mime) && OK.test(x.licence) && !/\b(nc|nd)\b/i.test(x.licence))
    .slice(0, limit);
}

export const saveArt = (entry, buffer, ext, source) => {
  if (!/^[a-z0-9-]{2,60}$/.test(entry.id)) throw new Error("Bad character id");
  if (!["png", "jpg", "jpeg", "webp"].includes(ext)) throw new Error("Use a PNG, JPG or WebP image");
  const dir = path.join(LIB, "characters", entry.id);
  fs.mkdirSync(dir, {recursive: true});
  for (const f of fs.readdirSync(dir)) if (f.startsWith("user.")) fs.unlinkSync(path.join(dir, f));
  fs.writeFileSync(path.join(dir, `user.${ext}`), buffer);
  // PNG with an alpha channel is treated as a cut-out figure; anything else is shown as a framed reference
  const cutout = ext === "png" && [4, 6].includes(buffer[25]);
  const old = fs.existsSync(path.join(dir, "profile.json")) ? JSON.parse(fs.readFileSync(path.join(dir, "profile.json"))) : {};
  fs.writeFileSync(path.join(dir, "profile.json"), JSON.stringify({...old, ...entry, framed: !cutout, userArt: source}, null, 1));
  remember("characters", entry);
};

export async function importFromSearch(entry, item) {
  const u = new URL(item.url);
  if (u.protocol !== "https:" || !u.hostname.endsWith(".wikimedia.org")) throw new Error("Only Wikimedia downloads are allowed");
  const res = await fetch(u, {headers: UA});
  if (!res.ok) throw new Error(`Download failed (${res.status})`);
  const ext = {"image/png": "png", "image/webp": "webp"}[item.mime] || "jpg";
  saveArt(entry, Buffer.from(await res.arrayBuffer()), ext, {source: item.page, author: item.author, licence: item.licence});
}
