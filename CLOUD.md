# Cloud rendering on GitHub Actions

**Status: tested on GitHub on 30 December 2026. The 42-second sample (2 runners) succeeded in about 4.5 minutes.**
Longer videos have not been run yet, so the estimates below are still estimates.

## How it works
Add a folder `jobs/<name>/` (lower case, digits, hyphens) and push:

    script.txt     Hindi script
    voice.flac     voiceover (mp3, wav, m4a also work; GitHub refuses files over 100 MB)
    project.json   {"id": "<name>", "title": "...", "created": "2026-01-01T00:00:00Z"}
    music.*        optional
    reply.json     optional assisted-mode analysis
    render.txt     optional; change its contents and push to render again

One project per push. Or: Actions → Render documentary → Run workflow.

`plan` analyses and splits the scenes → `render` (up to 20 runners) → `merge` joins the pictures without
re-encoding, encodes the sound once, checks every frame and uploads `<name>-video`.
The link is on the run's summary page. It needs a GitHub sign-in, downloads a zip holding the MP4,
and expires after 7 days (run the workflow again to remake it).

## Quality
Same settings as a local render: 1920×1080, 30 fps, H.264 CRF 19, JPEG frames at 92, AAC 192k 48 kHz.

## If something fails
Each scene is tried 3 times with unchanged settings. Finished scenes are cached, so "Re-run failed jobs"
renders only what is missing. A lost runner needs that manual re-run.

## Allowances (GitHub docs, December 2026)
| | Private repo, Free plan | Public repo |
|---|---|---|
| Runner | 2 CPU, 8 GB | 4 CPU, 16 GB |
| Jobs at once | 20 | 20 |
| Longest job | 6 h | 6 h |
| Compute | $12 a month included ($0.006/min) | free |
| Artifact storage | 500 MB (monthly average) | |
| Cache | 10 GB per repo | 10 GB |

Without a payment method, GitHub blocks usage past the allowance rather than charging. With one on file,
set a $0 budget in Billing to avoid charges. Larger runners are not used (they are always paid).

## Estimates (from 2.1 frames/s on a 2-core machine, not measured on GitHub)
| Video | Billed minutes (private) | Cost against allowance | Wall time, 20 runners | File size |
|---|---|---|---|---|
| 10 min | about 200 | about $1.20 | 10-15 min | about 270 MB |
| 30 min | about 500 | about $3 | 25-35 min | about 820 MB |

This repository is public (owner's choice): scripts, voiceovers and videos pushed here are visible to everyone.
The sample voiceover is a robotic test voice made with espeak-ng.
