import fs from "node:fs";
import {splitSentences} from "../engine/text.mjs";
import {analyseAudio, align} from "../engine/audio.mjs";
for (const n of ["haldighati", "ashoka"]) {
  const s = splitSentences(fs.readFileSync(`test/${n}.txt`, "utf8"));
  const a = await analyseAudio(`test/${n}.wav`);
  const t = align(s, a);
  const truth = JSON.parse(fs.readFileSync(`test/${n}.wav.truth.json`));
  const err = t.slice(1).map((x, i) => truth[i + 1] - x.start); // cut should be 0..0.4 s before speech
  console.log(n, "sentences", s.length, "pauses", a.pauses.length, "lead of cut before speech (s):", err.map((e) => e.toFixed(2)).join(" "));
}
