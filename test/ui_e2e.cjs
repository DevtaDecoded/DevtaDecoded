// Drives the dashboard in a real browser, exactly as a user would.
const {chromium} = require("playwright");
const [,, title, script, voice, shot] = process.argv;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 1100, height: 900}});
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto("http://localhost:4321");
  await p.fill("#title", title);
  await p.click("#create");
  await p.waitForFunction(() => document.querySelector("#list").value);
  await p.setInputFiles("#scriptFile", script);
  await p.setInputFiles("#voice", voice);
  await p.waitForFunction(() => document.querySelector("#voiceState").textContent.startsWith("Uploaded"));
  await p.click("#go");
  await p.waitForSelector(".shot");
  console.log("analysed:", await p.textContent("#summary p"));
  await p.click("#prev");
  await p.waitForFunction(() => [...document.querySelectorAll(".shot img")].every((i) => i.complete && i.naturalWidth > 0), null, {timeout: 600000});
  console.log("previews shown");
  if (shot) await p.screenshot({path: shot});
  await p.click("#render");
  await p.waitForSelector("#out video, #msg:not(:empty)", {timeout: 3000000});
  console.log("result:", (await p.textContent("#msg")) || "video ready", "| page errors:", errors.length);
  await b.close();
})();
