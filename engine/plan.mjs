// Visual decision engine: turns analysed, timed sentences into a shot list.
export const FPS = 30;
const CAMERAS = ["push", "pan-right", "pull", "pan-left", "rise", "orbit"];
const AMBIENT = ["aravalli-valley", "desert-plain", "aerial-hills"];

export function plan(analysis, timing, lib, meta = {}) {
  const chars = Object.fromEntries(lib.knowledge.characters.map((c) => [c.id, c]));
  const places = Object.fromEntries(lib.knowledge.places.map((p) => [p.id, p]));
  const dates = [...new Map(analysis.filter((a) => a.date).map((a) => [`${a.date.year}${a.date.bce}`, a.date])).values()].sort(
    (a, b) => (a.bce ? -a.year : a.year) - (b.bce ? -b.year : b.year),
  );

  // long sentences get two shots so nothing sits on screen too long
  const slots = [];
  analysis.forEach((a, i) => {
    const t = timing[i];
    const dur = t.end - t.start;
    const parts = dur > 7.5 ? Math.min(3, Math.ceil(dur / 6)) : 1;
    for (let k = 0; k < parts; k++) slots.push({a, t, part: k, parts, start: t.start + (dur * k) / parts, end: t.start + (dur * (k + 1)) / parts});
  });

  const seen = new Set();
  const mapped = new Set();
  const history = [];
  const scenes = [];
  let cam = 0;
  let amb = 0;

  for (const slot of slots) {
    const {a, part} = slot;
    const missing = [];
    const people = a.characters.map((id) => chars[id]).filter(Boolean);
    const riders = people.filter((c) => c.rider);
    const persons = people.filter((c) => !c.rider);
    for (const r of riders) if (!persons.some((p) => p.id === r.rider)) persons.unshift(chars[r.rider]);
    const here = a.places.map((id) => places[id]);
    const ctx = here[0] || places[a.contextPlace];
    const portraits = persons.filter((c) => lib.character(c.id)?.portrait);
    persons.filter((c) => !lib.character(c.id)?.portrait).forEach((c) => missing.push(`character art: ${c.en}`));
    a.unknown.forEach((u) => missing.push(`unrecognised name "${u}" (add it to the character library)`));
    if (/सेना|सैनिक|फ़ौज|फौज/.test(a.text)) missing.push("army / soldier animation (not built yet)");
    for (const p of here) if (p.structure) missing.push(`3D model of ${p.en} ${p.structure === "किला" ? "fort" : p.structure}`);

    const envFor = (list) => list.map((p) => p?.env).find((e) => e && lib.environment(e));
    const battle = a.cues.includes("battle");
    const court = a.cues.includes("court") || here.some((p) => p.env === "mughal-court");
    const ambient = () => AMBIENT.filter((e) => lib.environment(e))[amb++ % AMBIENT.length];
    // an interior is only used when the narration puts us there: never drop a rival ruler into another's court
    const outsider = persons.length > 0 && !persons.some((c) => c.side === "mughal");
    const courtShot = !outsider && (here.some((p) => p.env === "mughal-court") || (court && persons.some((c) => c.side === "mughal")));
    const outdoor = (p) => (p?.interior ? undefined : p);
    let env = courtShot && lib.environment("mughal-court") ? "mughal-court" : envFor(here.map(outdoor)) || envFor([outdoor(ctx)]);
    const mappable = [...new Set([...here, ...(here.length ? [] : [])])].filter((p) => p.lon != null);
    const rider = persons.find((c) => lib.character(c.id)?.gallop);
    const wantsRide = riders.length || a.cues.includes("ride");

    const options = [];
    const add = (template, data, score) => options.push({template, data, score});
    if (wantsRide && rider) add("gallop", {character: rider.id}, 10);
    if (portraits.length >= 2) add("duo", {left: portraits[0].id, right: portraits[1].id, versus: battle}, battle ? 9 : 7);
    const onElephant = persons.find((c) => lib.character(c.id)?.mounted);
    if (onElephant && (battle || a.cues.includes("journey") || /हाथी/.test(a.text))) add("character", {character: onElephant.id, variant: "mounted", intro: !seen.has(onElephant.id)}, 9.5);
    if (portraits.length >= 1) {
      const c = portraits[part % portraits.length];
      add("character", {character: c.id, variant: seen.has(c.id) && history.at(-1)?.key !== `character:${c.id}:full` ? "full" : "portrait", intro: !seen.has(c.id)}, seen.has(c.id) ? (a.carried ? 6 : 7.2) : 8.5);
    }
    const unportrayed = persons.filter((c) => !lib.character(c.id)?.portrait);
    if (!portraits.length && unportrayed.length) add("name", {character: unportrayed[0].id}, 5.5);
    if (mappable.length) {
      const fresh = mappable.filter((p) => !mapped.has(p.id));
      add("map", {places: mappable.map((p) => p.id), battle: battle && !persons.length, journey: a.cues.includes("journey") && mappable.length > 1}, fresh.length ? (persons.length ? 7.5 : 9) : 4);
    }
    if (battle && ctx?.lon != null && !mappable.length) add("map", {places: [ctx.id], battle: true}, 3.5);
    if (a.date) add("date", {year: a.date.year, bce: a.date.bce}, persons.length || mappable.length ? 3 + part * 6 : 8);
    if (env) add("landscape", {}, here.length ? 6.5 : 3);
    add("landscape", {}, 2);
    const best = () => options.sort((x, y) => y.score - x.score)[0];
    // variety: penalise repeating the same kind of shot
    for (const o of options) {
      const key = `${o.template}:${o.data.character || o.data.places || ""}:${o.data.variant || ""}`;
      o.key = key;
      if (history.at(-1)?.key === key) o.score -= 5;
      if (history.at(-1)?.template === o.template && o.data.variant !== "mounted") o.score -= 2;
      if (history.at(-2)?.template === o.template) o.score -= 0.8;
    }
    const pick = best();
    const near = envFor([outdoor(ctx)]);
    if (!env || (pick.template === "landscape" && !courtShot && history.at(-1)?.env === env)) env = near && history.at(-1)?.env !== near ? near : ambient();
    if (pick.template === "gallop" && env === "mughal-court") env = "aravalli-valley";
    persons.forEach((c) => seen.add(c.id));
    if (pick.template === "map") pick.data.places.forEach((p) => mapped.add(p));
    const camera = pick.template === "map" ? "map-zoom" : CAMERAS[cam++ % CAMERAS.length];
    history.push({key: pick.key, template: pick.template, env});

    const why = {gallop: "riding / horse mentioned", duo: "two characters in one sentence", character: "named character", name: "character has no artwork yet", map: "place(s) named", date: "year mentioned", landscape: ctx ? "setting of the narration" : "no specific subject: atmosphere"}[pick.template];
    scenes.push({
      index: scenes.length,
      sentence: a.i,
      narration: a.text,
      start: slot.start,
      end: slot.end,
      template: pick.template,
      camera,
      env,
      data: pick.data,
      date: slot.part === 0 && pick.template !== "date" ? a.date : null,
      title: scenes.length === 0 ? meta.title || "" : "",
      characters: people.map((c) => c.id),
      places: a.places,
      cues: a.cues,
      confidence: slot.t.confidence,
      why,
      missing,
    });
  }
  return {scenes, dates};
}
