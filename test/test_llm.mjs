// Exercises the API route against a local stand-in (no real key, no real model call).
import http from "node:http";
import assert from "node:assert";
import {merge, callApi} from "../engine/llm.mjs";
import {analyzeOffline} from "../engine/analyze.mjs";
import {loadLibrary} from "../engine/library.mjs";

const sentences = ["राणा हम्मीर ने दुर्ग पर अधिकार किया।", "इसके बाद उनका प्रभाव बढ़ा।"];
const reply = {newCharacters: [{id: "rana-hammir", name: "राणा हम्मीर", en: "Rana Hammir"}, {id: "Bad Id!", name: "x", en: "x"}], newPlaces: [],
  sentences: [{i: 0, characters: ["rana-hammir", "nobody"], places: ["chittorgarh"], cues: ["battle"]}, {i: 1, characters: ["rana-hammir"], places: [], cues: ["rule"]}]};
const srv = http.createServer((q, r) => { assert.equal(q.headers["x-api-key"], "test-key"); r.end(JSON.stringify({content: [{type: "text", text: "Here:\n" + JSON.stringify(reply)}]})); });
await new Promise((ok) => srv.listen(0, ok));
const k = loadLibrary().knowledge;
const text = await callApi(sentences, k, {key: "test-key", base: `http://127.0.0.1:${srv.address().port}`});
const m = merge(analyzeOffline(sentences, k), text, k);
assert.deepEqual(m.analysis[0].characters, ["rana-hammir"]);
assert.equal(m.analysis[1].contextPlace, "chittorgarh");
assert.equal(m.added.characters.length, 1);
assert.throws(() => merge([], '{"nope":1}', k));
srv.close();
console.log("llm route ok; offline alone flags:", analyzeOffline(sentences, k)[0].unknown);
