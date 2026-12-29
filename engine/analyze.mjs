// Offline script understanding: entities come from the library knowledge files (which grow over time),
// events and intent from cue words. It only recognises what it has been told about, and reports the rest.
import {norm, findYear} from "./text.mjs";

const CUES = {
  battle: ["युद्ध", "लड़ाई", "संग्राम", "आक्रमण", "हमला", "सामना", "सेना", "पराजित", "विजय", "जीत", "रणभूमि", "मैदान", "घेरा", "वीरगति"],
  court: ["दरबार", "संधि", "प्रस्ताव", "अधीनता", "दूत", "राजसभा", "सिंहासन"],
  journey: ["यात्रा", "कूच", "पहुँच", "पहुंच", "लौट", "प्रस्थान", "की ओर", "बढ़"],
  ride: ["घोड़े", "घोड़ा", "सवार", "अश्व"],
  architecture: ["किला", "किले", "दुर्ग", "महल", "मंदिर", "नगर", "स्तूप", "दीवार", "निर्माण", "बनवाया"],
  birth: ["जन्म"],
  rule: ["राज्याभिषेक", "गद्दी", "शासन", "शासक", "साम्राज्य", "स्थापना"],
  legacy: ["इतिहास", "अमर", "याद", "प्रतीक", "गाथा", "स्वाभिमान", "वीरता", "शौर्य", "धरोहर", "आज भी"],
};
const HONORIFIC = ["महाराणा", "महाराजा", "महारानी", "राणा", "राजा", "रानी", "सम्राट", "सुल्तान", "बादशाह", "भगवान", "महर्षि", "ऋषि", "आचार्य", "राव", "रावल", "महात्मा"];
const PRONOUN = /(^|\s)(वे|वह|उन्होंने|उन्हें|उनका|उनकी|उनके|उसने|उसका|उसकी|उसके|उन)(\s|$|,)/;
const STOP = new Set(["ने", "का", "की", "के", "को", "से", "में", "पर", "और", "था", "थे", "थी", "है", "हैं", "बन", "बने", "एक", "नहीं", "भी", "ही"].map(norm));
const boundary = "(?=$|[^\\u0900-\\u097FA-Za-z0-9])";
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function matcher(entries) {
  const list = [];
  for (const e of entries) for (const a of e.aliases) list.push([norm(a), e]);
  list.sort((a, b) => b[0].length - a[0].length);
  return (sentence) => {
    let s = norm(sentence);
    const found = [];
    for (const [alias, e] of list) {
      const re = new RegExp(`(^|[^\\u0900-\\u097FA-Za-z0-9])(${esc(alias)})${boundary}`, "i");
      const m = re.exec(s);
      if (!m) continue;
      const at = m.index + m[1].length;
      if (!found.some((f) => f.e.id === e.id)) found.push({e, at});
      s = s.slice(0, at) + "\u0001".repeat(alias.length) + s.slice(at + alias.length);
    }
    return {found: found.sort((a, b) => a.at - b.at).map((f) => f.e), rest: s};
  };
}

export function analyzeOffline(sentences, knowledge) {
  const chars = matcher(knowledge.characters);
  const places = matcher(knowledge.places);
  let lastSubject = null;
  let lastPlace = null;
  return sentences.map((text, i) => {
    const c = chars(text);
    const p = places(c.rest);
    const n = norm(text);
    const cues = Object.keys(CUES).filter((k) => CUES[k].some((w) => n.includes(norm(w))));
    const unknown = [];
    const words = p.rest.split(/[\s,।.?!]+/);
    words.forEach((w, j) => {
      if (HONORIFIC.map(norm).includes(w)) {
        const next = words[j + 1];
        if (next && !next.includes("\u0001") && !STOP.has(next) && !HONORIFIC.map(norm).includes(next)) unknown.push(`${w} ${next}`);
      }
    });
    let characters = c.found.map((e) => e.id);
    let carried = false;
    if (!characters.length && PRONOUN.test(text) && lastSubject) {
      characters = [lastSubject];
      carried = true;
    }
    const lead = c.found.find((e) => !e.rider);
    if (lead) lastSubject = lead.id;
    const placeIds = p.found.map((e) => e.id);
    if (placeIds.length) lastPlace = placeIds[placeIds.length - 1];
    return {i, text, characters, carried, places: placeIds, contextPlace: lastPlace, date: findYear(text), cues, unknown};
  });
}
