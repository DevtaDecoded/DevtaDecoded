// Voiceover analysis and sentence alignment. No speech model: sentence boundaries are placed on real
// pauses in the audio, chosen by dynamic programming against each sentence's expected spoken length.
import {execFile} from "node:child_process";
import ffmpegPath from "ffmpeg-static";
import {weight} from "./text.mjs";

export const FFMPEG = process.env.FFMPEG || ffmpegPath;
export const ffmpeg = (args, opts = {}) =>
  new Promise((res, rej) =>
    execFile(FFMPEG, ["-hide_banner", "-loglevel", "error", "-y", ...args], {maxBuffer: 1 << 29, encoding: "buffer", ...opts}, (e, out, err) =>
      e ? rej(new Error(String(err).slice(-800) || e.message)) : res(out),
    ),
  );

const RATE = 16000;
const HOP = 320; // 20 ms

export async function analyseAudio(file) {
  const raw = await ffmpeg(["-i", file, "-ac", "1", "-ar", String(RATE), "-f", "s16le", "-"]);
  const pcm = new Int16Array(raw.buffer, raw.byteOffset, raw.length >> 1);
  const n = Math.floor(pcm.length / HOP);
  const db = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let e = 0;
    for (let k = i * HOP; k < (i + 1) * HOP; k++) e += pcm[k] * pcm[k];
    db[i] = 10 * Math.log10(e / HOP / 32768 ** 2 + 1e-12);
  }
  const sorted = Float32Array.from(db).sort();
  const floor = sorted[Math.floor(n * 0.05)];
  const speech = sorted[Math.floor(n * 0.9)];
  const thr = Math.max(floor + 6, Math.min(speech - 22, (floor + speech) / 2));
  const voiced = Array.from(db, (v) => v > thr);
  const pauses = [];
  for (let i = 0; i < n; ) {
    if (voiced[i]) { i++; continue; }
    let j = i;
    while (j < n && !voiced[j]) j++;
    if (j - i >= 7) pauses.push({start: (i * HOP) / RATE, end: (j * HOP) / RATE});
    i = j;
  }
  return {duration: pcm.length / RATE, pauses, thresholdDb: thr, floorDb: floor, speechDb: speech};
}

/** Returns [{start, end, speechStart, confidence}] for each sentence, covering the whole file. */
export function align(sentences, {duration, pauses}) {
  const lead = pauses[0]?.start <= 0.05 ? pauses[0].end : 0;
  const tail = pauses.at(-1)?.end >= duration - 0.06 ? pauses.at(-1).start : duration;
  const inner = pauses.filter((p) => p.start > lead && p.end < tail);
  const silentBefore = [0];
  for (const p of inner) silentBefore.push(silentBefore.at(-1) + (p.end - p.start));
  const spoken = tail - lead - silentBefore.at(-1);
  const w = sentences.map(weight);
  const total = w.reduce((a, b) => a + b, 0);
  const expect = w.map((x) => (x / total) * spoken);
  const N = sentences.length;
  // candidate points 0..M+1 (speech start, each pause, speech end), measured in spoken seconds
  const at = [0, ...inner.map((p, k) => p.start - lead - silentBefore[k]), spoken];
  const len = [0, ...inner.map((p) => p.end - p.start), 0];
  const M = at.length;
  let cuts;
  if (M - 2 >= N - 1) {
    const cost = Array.from({length: N + 1}, () => new Float64Array(M).fill(Infinity));
    const back = Array.from({length: N + 1}, () => new Int32Array(M).fill(-1));
    cost[0][0] = 0;
    for (let s = 1; s <= N; s++) {
      for (let j = s; j < M; j++) {
        if (s === N && j !== M - 1) continue;
        const bonus = s < N ? 2.2 * Math.min(len[j], 1.2) : 0; // long pauses are likelier sentence ends
        for (let i = j - 1; i >= s - 1; i--) {
          if (cost[s - 1][i] === Infinity) continue;
          const d = at[j] - at[i];
          const c = cost[s - 1][i] + (d - expect[s - 1]) ** 2 / (expect[s - 1] + 0.6) - bonus;
          if (c < cost[s][j]) { cost[s][j] = c; back[s][j] = i; }
          if (d > expect[s - 1] * 3 + 6) break;
        }
      }
    }
    cuts = [M - 1];
    for (let s = N; s > 0; s--) cuts.unshift(back[s][cuts[0]]);
  }
  let bounds, confidence;
  if (cuts && cuts.every((c) => c >= 0)) {
    // the visual changes a short beat before the next sentence starts
    bounds = cuts.slice(1, -1).map((c) => Math.max(inner[c - 1].start, inner[c - 1].end - 0.18));
    confidence = cuts.slice(1, -1).map((c) => Math.min(1, len[c] / 0.45));
  } else {
    let acc = 0;
    bounds = expect.slice(0, -1).map((e) => lead + (acc += e));
    confidence = bounds.map(() => 0);
  }
  const edges = [0, ...bounds, duration];
  return sentences.map((_, i) => ({
    start: edges[i],
    end: edges[i + 1],
    confidence: Math.min(confidence[i - 1] ?? 1, confidence[i] ?? 1),
  }));
}
