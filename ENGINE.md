# Documentary Engine (MVP)

Hindi script + voiceover in, 1080p documentary out. Any topic; each upload is its own project.

## Run it
1. Install Node.js 22 LTS (https://nodejs.org). Nothing else is required.
2. Windows: double-click `start.bat`. Mac/Linux: `./start.sh`. The first run downloads packages and a browser (internet needed once).
3. Open http://localhost:4321

Command line instead: `node cli.mjs --title "Name" --script script.txt --voice voice.mp3`
Resume an interrupted render: press Render again, or `node cli.mjs --project <id>`.

Tested on Linux. **Not yet tested on Windows or Mac.**

## Script tips
- Write sentences ending in । ? or ! and keep it the same text as the voiceover.
- Leave a short natural pause between sentences; timing is found from pauses.
- Write years as digits (1576).

## Three ways to analyse
| Mode | Cost | Understanding |
|---|---|---|
| Offline | free | names and places already in the library, plus cue words |
| Assisted | free | you paste one request into a chat assistant and paste the reply back |
| API | your own Anthropic API key, paid | automatic; set `ANTHROPIC_API_KEY` before starting |

Model-supplied facts and coordinates are unverified. Check the preview.

## Growing the library
Dashboard → Character library: add your own picture, or search Wikimedia Commons (only licences allowing commercial
use are listed; still check each source page). Saved entries are reused by every later project.

## Folders
`engine/` analysis, alignment, planning, rendering · `remotion/` scene templates · `ui/` dashboard ·
`library/` characters, environments, maps, knowledge · `projects/` one folder per documentary

## Cloud rendering
See CLOUD.md.
