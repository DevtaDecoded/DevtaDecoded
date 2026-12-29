// Split scenes into contiguous, similarly sized blocks: one block per cloud runner.
export function shards(frameCounts, maxRunners = 20, minFrames = 600) {
  const total = frameCounts.reduce((a, b) => a + b, 0);
  const n = Math.max(1, Math.min(maxRunners, frameCounts.length, Math.floor(total / minFrames) || 1));
  const out = [];
  let at = 0;
  let done = 0;
  for (let k = 0; k < n && at < frameCounts.length; k++) {
    const target = ((total - done) / (n - k)) || 0;
    const block = [];
    let size = 0;
    while (at < frameCounts.length && (k === n - 1 || !block.length || size + frameCounts[at] / 2 <= target) && (k === n - 1 || frameCounts.length - at > n - k - 1 || !block.length)) {
      size += frameCounts[at];
      block.push(at++);
    }
    done += size;
    out.push({id: k, scenes: block, frames: size});
  }
  return out;
}
