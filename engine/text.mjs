// Hindi/Hinglish text utilities: sentence splitting, numbers, dates, pronunciation weight.
const DEV = "०१२३४५६७८९";
export const asciiDigits = (s) => s.replace(/[०-९]/g, (d) => DEV.indexOf(d));
export const norm = (s) => s.normalize("NFC").replace(/\u093C/g, "").replace(/[\u200c\u200d]/g, "");

export function splitSentences(script) {
  const out = [];
  for (const para of script.replace(/\r/g, "").split(/\n+/)) {
    const parts = para.match(/[^।॥?!.]+(?:\.(?=\d)[^।॥?!.]*)*[।॥?!.]*/g) || [];
    for (let p of parts) {
      p = p.trim();
      if (p.replace(/[।॥?!.\s"'“”]/g, "")) out.push(p);
    }
  }
  return out;
}

/** Rough spoken length: aksharas (not code points), digits expanded to roughly how they are read. */
export function weight(s) {
  const t = asciiDigits(s).replace(/\d+/g, (n) => " क".repeat(Math.max(2, n.length * 2)));
  const marks = t.match(/[\u0900-\u097F]/g) || [];
  const silent = t.match(/[\u093E-\u094D\u0900-\u0903\u093C]/g) || [];
  const latin = t.match(/[A-Za-z]/g) || [];
  return Math.max(1, marks.length - silent.length + latin.length * 0.45);
}

const NUM = "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरेपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे".split(" ").map(norm);
const num = (w) => NUM.indexOf(norm(w));

/** Find a year: digits, or words such as "पंद्रह सौ छिहत्तर". */
export function findYear(sentence) {
  const s = asciiDigits(sentence);
  const bce = /ईसा\s*(से\s*)?पूर्व|ई\.?\s*पू|BCE|BC\b/.test(s);
  const m = s.match(/(?<![\d,])(\d{3,4})(?![\d,])(?=\s*(ईस्वी|ई\b|ई\.|ईसा|में|के|की|को|तक|से|सन|BCE|CE|AD|[।.,]|$))/) || s.match(/(?:सन्?|वर्ष|साल)\s*(\d{3,4})/) || (bce ? s.match(/(\d{2,4})\s*(?=ईसा|ई\.?\s*पू|BCE|BC)/) : null);
  if (m) {
    const y = Number(m[1]);
    if (y >= (bce ? 30 : 300) && y <= 2100) return {year: y, bce};
  }
  const w = norm(s).split(/[\s,।.]+/);
  for (let i = 0; i < w.length; i++) {
    if (w[i] === "सौ" && num(w[i - 1]) >= 3) {
      const rest = num(w[i + 1]);
      return {year: num(w[i - 1]) * 100 + (rest > 0 ? rest : 0), bce};
    }
  }
  return null;
}
