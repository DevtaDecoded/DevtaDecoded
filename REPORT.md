# Project report

## 1. What already worked before this
- Remotion 1080p30 rendering, typography, particles, maps and timeline for the 20 s intro test.
- A 20 s procedural Haldighati video (rejected for toy-like characters).
- Blender character builds: Maharana Pratap, Akbar, Raja Man Singh I, horse, elephant.

## 2. Built now, and still to build
Built: script splitting, Hindi years, name/place recognition, pause-based audio alignment, shot planner, 6 shot types,
character and environment library, per-project folders, render cache and resume, dashboard, optional model analyser,
Wikimedia search, music ducking.

Still to build: animated people (walking, speaking, fighting), armies, forts and cities in 3D, 3D flyovers,
automatic 3D-model discovery, sound effects, per-scene manual override in the dashboard, forced alignment with speech
recognition, parallel rendering on stronger machines.

## 3. External tools and APIs
Needed: Node.js, Remotion, FFmpeg (installed by npm). Optional: Anthropic API (analysis), Wikimedia Commons (images),
Blender (making new 3D art). Possible later: image/video generation APIs.

## 4. Works offline (after first install)
Analysis (offline mode), alignment, planning, maps, previews, rendering, the whole library.

## 5. Needs internet
First install, API analysis, assisted mode (the chat), Wikimedia search, downloading new assets.

## 6. Paid
The Anthropic API (optional). Remotion for companies of more than 3 people. External video generators if added.
Commercial 3D models, if you buy any.

## 7. Limits of this approach
- Procedural 3D does not produce film-like people. Faces and cloth look like good game art at best.
- Each new realistic 3D character needs hand work. It cannot be generated automatically from a name.
- Character shots are one rendered still per character with a moving camera and layers (2.5D). Only the horse gallops.
- Offline "understanding" is word matching; it cannot interpret meaning, irony or implied people.
- Licensed, period-accurate models of most Indian historical people and forts may not exist.

## Test results (on this 2-core cloud machine)
- Alignment: 13 of 13 cuts fell 0.18–0.20 s before the true sentence start, on a clean synthetic voice.
  A real voiceover with music, breaths or few pauses will be less accurate. Not yet tested on a human voice.
- 40 s documentary rendered in about 9.5 minutes. At that rate 30 minutes takes about 7 hours.
- Not tested live: API analyser (tested against a local stand-in), Wikimedia search (site blocked here), Windows/Mac.
