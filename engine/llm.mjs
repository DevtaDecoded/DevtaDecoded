// Optional deeper understanding with a language model. Two routes:
//  - API: uses YOUR Anthropic API key (ANTHROPIC_API_KEY, paid). Nothing is sent unless it is set.
//  - Assisted: export the request, paste it into any chat assistant, paste the JSON reply back.
import {norm} from "./text.mjs";

export function request(sentences, knowledge) {
  return `You analyse narration for a documentary video engine. Return ONLY a JSON object, no prose.
Known character ids: ${knowledge.characters.map((c) => `${c.id}=${c.en}`).join(", ")}
Known place ids: ${knowledge.places.map((p) => `${p.id}=${p.en}`).join(", ")}
Schema:
{"newCharacters":[{"id":"kebab-id","name":"Hindi name","en":"English name","aliases":["..."],"role":"short Hindi","period":""}],
 "newPlaces":[{"id":"kebab-id","name":"Hindi","en":"English","aliases":["..."],"lat":0,"lon":0}],
 "sentences":[{"i":0,"characters":["id"],"places":["id"],"cues":["battle|court|journey|ride|architecture|birth|rule|legacy"]}]}
Rules: one entry per sentence, same i. Resolve pronouns and titles to the right person. Do not add a person or place the
sentence does not mention or clearly refer to. Omit coordinates you are not sure of.
Sentences:
${sentences.map((s, i) => `${i}: ${s}`).join("\n")}`;
}

/** Merge a model reply over the offline analysis. Unknown ids and malformed fields are dropped. */
export function merge(offline, reply, knowledge) {
  const json = typeof reply === "string" ? JSON.parse(reply.slice(reply.indexOf("{"), reply.lastIndexOf("}") + 1)) : reply;
  if (!Array.isArray(json.sentences)) throw new Error('Reply has no "sentences" list');
  const clean = (e, extra = {}) =>
    e && /^[a-z0-9-]{2,60}$/.test(e.id) && typeof e.name === "string"
      ? {id: e.id, name: e.name, en: String(e.en || e.id), aliases: [e.name, ...(Array.isArray(e.aliases) ? e.aliases : [])].map(String).filter((a) => norm(a).length > 1), ...extra}
      : null;
  const added = {characters: [], places: []};
  for (const c of json.newCharacters || []) {
    const x = clean(c, {role: String(c.role || ""), period: String(c.period || ""), source: "language model, unverified"});
    if (x && !knowledge.characters.some((k) => k.id === x.id)) added.characters.push(x);
  }
  for (const p of json.newPlaces || []) {
    const ok = Number.isFinite(p?.lat) && Number.isFinite(p?.lon) && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180;
    const x = clean(p, {...(ok ? {lat: p.lat, lon: p.lon} : {}), source: "language model, unverified"});
    if (x && !knowledge.places.some((k) => k.id === x.id)) added.places.push(x);
  }
  const cid = new Set([...knowledge.characters, ...added.characters].map((c) => c.id));
  const pid = new Set([...knowledge.places, ...added.places].map((p) => p.id));
  let lastPlace = null;
  const analysis = offline.map((a) => {
    const s = json.sentences.find((x) => x.i === a.i);
    const out = s
      ? {...a, unknown: [], characters: (s.characters || []).filter((c) => cid.has(c)), places: (s.places || []).filter((p) => pid.has(p)), cues: (s.cues || []).filter((c) => typeof c === "string")}
      : {...a};
    if (out.places.length) lastPlace = out.places.at(-1);
    out.contextPlace = lastPlace;
    return out;
  });
  return {analysis, added};
}

export async function callApi(sentences, knowledge, {key = process.env.ANTHROPIC_API_KEY, base = process.env.ANTHROPIC_BASE_URL || "https://api.anthropic.com", model = process.env.DOC_ENGINE_MODEL || "claude-sonnet-5-6"} = {}) {
  if (!key) throw new Error("ANTHROPIC_API_KEY is not set");
  const res = await fetch(`${base}/v1/messages`, {
    method: "POST",
    headers: {"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"},
    body: JSON.stringify({model, max_tokens: 32000, messages: [{role: "user", content: request(sentences, knowledge)}]}),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${(await res.text()).slice(0, 300)}`);
  const body = await res.json();
  if (body.stop_reason === "max_tokens") throw new Error("Script too long for one request; use the offline analyser or split the script");
  return body.content.map((c) => c.text || "").join("");
}
