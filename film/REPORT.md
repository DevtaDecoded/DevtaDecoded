# Ramprasad film - production report

Video: https://github.com/DevtaDecoded/DevtaDecoded/releases/download/ramprasad-v2/Ramprasad_Film.mp4
1080x1920, 30 fps, 84.93 s (2548 frames), H.264 + AAC, -13.8 LUFS, no watermark, no on-screen text.
Small check copy: `Ramprasad_Film.mp4` on the `preview` branch.

## Scene timeline (seconds, follows the voice-over)

| Time | Scene |
|---|---|
| 0.0 - 6.2 | 1. Chetak rears with the Maharana, then the reveal of Ramprasad |
| 6.2 - 9.3 | Ramprasad raises his trunk and trumpets |
| 9.3 - 15.1 | 2. Maharana Pratap and Ramprasad, trunk to hand |
| 15.1 - 21.7 | 3. Two armies, the charge into the Mughal line |
| 21.7 - 25.4 | 4. Pratap on Chetak rides the lane towards Man Singh |
| 25.4 - 29.4 | 5. The arrow; the mahout falls |
| 29.4 - 32.3 | 6. Ramprasad fights on alone |
| 32.3 - 38.0 | 7. Gajraj and Ranmadar |
| 38.0 - 46.8 | 8. Hussain Khan's leap and the chains |
| 46.8 - 53.0 | 9. The court of Akbar |
| 53.0 - 58.5 | 10. The fruit refused |
| 58.5 - 64.6 | 11. Loyalty, with the memory of Mewar |
| 64.6 - 71.9 | 12. Hunger and loyalty |
| 71.9 - 80.5 | 13. The 18th day (the narration presents it as a tradition) |
| 80.5 - 84.9 | 14. Pratap and Ramprasad, slow pull back |

## How it was made
- Blender (3D scenes, moving camera), Python + FFmpeg (edit, grade, sound). The Remotion / Three.js engine
  in this repository was left untouched; this cut does not use it.
- Music: an original composition written for this film, played with the FluidR3 GM soundfont (MIT licence).
- Sound effects: synthesised in code.
- Code: `cinema/film.py`, `filmplan.py`, `filmpost.py`, `filmsound.py`; workflows `film-frames.yml`, `film-edit.yml`.

## New reusable assets
Aravalli-style crag rocks, ring mountains, distant fort, Mughal court, enclosed stable, Gajraj and Ranmadar
variants, Hussain Khan, chains, arrow, fruit offering, army crowd system.

## Limitations
- Characters are 3D models and look doll-like in close shots; this is not film or Pixar quality.
- The jewel on the elephant's forehead cloth can read as a large cartoon eye.
- Man Singh is seen only at a distance, on his elephant.
- The 3D animation is rendered at 15 fps and delivered at 30 fps.
- Rocks and vegetation are stylised. The elephant model is African, standing in for an Indian war elephant.
- Faces and the reconstruction are artistic interpretations, not historical footage or verified likenesses.
- The sound mix was measured but not listened to.

## Credits to paste into the video description
- "African Elephant Bull 3D model by AnimalAnimator.com (https://animalanimator.com), licensed under CC BY 4.0" (modified)
- Horse: "Bay Horse" by vinish.dev, CC BY 4.0, https://vinish.dev/free-3d-models/ (modified)
