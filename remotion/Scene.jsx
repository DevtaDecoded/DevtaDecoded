import React from "react";
import {AbsoluteFill, Img, staticFile, useCurrentFrame} from "remotion";
import {C, SERIF, SANS, useFonts, prog, layer, Backdrop, Foreground, Dust, Grade, LowerThird, Corner} from "./common.jsx";
import {MapScene} from "./MapScene.jsx";

const ART = "कलात्मक पुनर्रचना";
const sub = (w) => [w.role, w.period].filter(Boolean).join("  ·  ");

/** A character cutout (or a user-supplied framed reference image) standing in the scene. */
const Figure = ({art, variant, camera, t, x, height, flip}) => {
  const src = variant === "full" && art.full ? art.full : art.portrait;
  const h = height || (src === art.full ? 1030 : 1000);
  if (art.framed)
    return (
      <AbsoluteFill style={layer(camera, t, 1)}>
        <div style={{position: "absolute", left: x, top: 110, transform: "translateX(-50%)", border: `4px solid ${C.gold}`, boxShadow: "0 30px 80px #000c", background: C.brown}}>
          <Img src={staticFile(src)} style={{display: "block", height: 800, maxWidth: 760, objectFit: "cover"}} />
        </div>
      </AbsoluteFill>
    );
  return (
    <AbsoluteFill style={layer(camera, t, 1)}>
      <Img src={staticFile(src)} style={{position: "absolute", left: x, bottom: src === art.full ? 6 : -6, height: h, transform: `translateX(-50%) ${flip ? "scaleX(-1)" : ""}`, filter: "drop-shadow(0 0 28px rgba(0,0,0,.55))"}} />
    </AbsoluteFill>
  );
};

const Character = ({p, t}) =>
  p.variant === "mounted" && p.who.art.mounted ? (
    <>
      <Backdrop env={p.env} camera={p.camera} t={t} blur={4} dim={0.08} />
      <AbsoluteFill style={layer(p.camera, t, 1)}>
        <Img src={staticFile(p.who.art.mounted)} style={{position: "absolute", left: 1220 - t * 60, bottom: -10, height: 1110, transform: "translateX(-50%)"}} />
      </AbsoluteFill>
      <Dust count={80} />
      <LowerThird title={p.who.name} sub={p.intro ? sub(p.who) : ""} note={ART} />
    </>
  ) : (
  <>
    <Backdrop env={p.env} camera={p.camera} t={t} blur={6} dim={0.18} />
    <Figure art={p.who.art} variant={p.variant} camera={p.camera} t={t} x={p.index % 2 ? 1240 : 1300} />
    <Dust count={45} />
    {p.intro ? <LowerThird title={p.who.name} sub={sub(p.who)} note={ART} /> : <LowerThird title={p.who.name} />}
  </>
  );

const Duo = ({p, t}) => {
  const f = useCurrentFrame();
  const q = prog(f, 0, 22);
  const tag = (w, left) => (
    <div style={{position: "absolute", bottom: 56, [left ? "left" : "right"]: 90, textAlign: left ? "left" : "right", fontFamily: SERIF, textShadow: "0 3px 16px #000"}}>
      <div style={{fontWeight: 700, fontSize: 52, color: C.pale}}>{w.name}</div>
      <div style={{fontFamily: SANS, fontSize: 26, color: C.cream}}>{w.role}</div>
    </div>
  );
  return (
    <>
      <Backdrop env={p.env} camera={p.camera} t={t} blur={8} dim={0.3} />
      <Figure art={p.left.art} camera={p.camera} t={t} x={500 - (1 - q) * 120} height={p.left.art.framed ? 0 : 920} />
      <Figure art={p.right.art} camera={p.camera} t={t} x={1420 + (1 - q) * 120} height={p.right.art.framed ? 0 : 920} />
      <AbsoluteFill style={{background: "linear-gradient(0deg, rgba(0,0,0,.75), transparent 30%)"}} />
      {p.versus && <div style={{position: "absolute", left: 956, top: 90, width: 8, height: 900 * q, background: `linear-gradient(${C.gold}00, ${C.gold}, ${C.gold}00)`, transform: "skewX(-9deg)", boxShadow: `0 0 40px ${C.gold}`}} />}
      <Dust count={40} />
      {tag(p.left, true)}
      {tag(p.right, false)}
      <div style={{position: "absolute", top: 34, width: "100%", textAlign: "center", fontFamily: SANS, fontSize: 21, color: C.sand}}>{ART}</div>
    </>
  );
};

const Gallop = ({p, t}) => {
  const f = useCurrentFrame();
  const frames = p.who.art.gallop;
  const src = frames[Math.floor(f * 0.76) % frames.length];
  return (
    <>
      <Backdrop env={p.env} camera="pan-left" t={t} blur={5} shift={130 - t * 260} />
      <AbsoluteFill style={layer(p.camera === "pull" ? "pull" : "push", t, 1)}>
        <Img src={staticFile(src)} style={{position: "absolute", left: 720 + t * 340, bottom: 20, height: 960, transform: "translateX(-50%)"}} />
      </AbsoluteFill>
      <Dust count={160} wind={-520} seed={7} alpha={0.9} />
      <Foreground env={p.env} camera="pan-left" t={t} />
      <LowerThird title={p.who.name} sub={p.where} note={ART} />
    </>
  );
};

const Landscape = ({p, t}) => {
  const f = useCurrentFrame();
  return (
    <>
      <Backdrop env={p.env} camera={p.camera} t={t} />
      {p.env && !p.env.plate.includes("court") && <Foreground env={p.env} camera={p.camera} t={t} />}
      <AbsoluteFill style={{background: `linear-gradient(105deg, transparent 35%, rgba(255,200,120,${0.05 + 0.07 * Math.sin(f / 40)}) 55%, transparent 75%)`, mixBlendMode: "screen"}} />
      <Dust count={90} wind={55} />
      {p.where && <LowerThird title={p.where} />}
    </>
  );
};

/** For a person we have no artwork for yet: a typographic introduction, never a stand-in face. */
const Name = ({p, t}) => {
  const f = useCurrentFrame();
  const q = prog(f, 4, 30);
  return (
    <>
      <Backdrop env={p.env} camera={p.camera} t={t} blur={5} dim={0.55} />
      <Dust />
      <AbsoluteFill style={{justifyContent: "center", alignItems: "center", textShadow: "0 4px 24px #000"}}>
        <div style={{width: 700 * q, height: 2, background: C.gold}} />
        <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 118, color: C.pale, opacity: q, padding: "24px 0", transform: `scale(${0.97 + 0.05 * t})`}}>{p.who.name}</div>
        <div style={{fontFamily: SANS, fontSize: 36, color: C.cream, opacity: q}}>{sub(p.who)}</div>
        <div style={{width: 700 * q, height: 2, background: C.gold, marginTop: 28}} />
      </AbsoluteFill>
    </>
  );
};

const label = (d) => `${d.year}${d.bce ? " ई.पू." : ""}`;
const DateScene = ({p, t}) => {
  const f = useCurrentFrame();
  const q = prog(f, 3, 28);
  const dates = p.dates.length > 1 ? p.dates : null;
  return (
    <>
      <Backdrop env={p.env} camera={p.camera} t={t} blur={4} dim={0.55} />
      <Dust />
      <AbsoluteFill style={{justifyContent: "center", alignItems: "center", paddingBottom: dates ? 140 : 0}}>
        <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 250, color: C.pale, opacity: q, letterSpacing: (1 - q) * 30 + 4, textShadow: `0 0 60px ${C.gold}55`}}>{p.year}</div>
        <div style={{fontFamily: SANS, fontSize: 44, color: C.cream, opacity: q}}>{p.bce ? "ईसा पूर्व" : "ईस्वी"}</div>
      </AbsoluteFill>
      {dates && (
        <div style={{position: "absolute", left: 160, right: 160, bottom: 170, height: 3, background: `${C.gold}88`, transform: `scaleX(${q})`}}>
          {dates.map((d, i) => {
            const on = d.year === p.year && d.bce === p.bce;
            return (
              <div key={i} style={{position: "absolute", left: `${(i / (dates.length - 1)) * 100}%`, top: -11, transform: "translateX(-50%)", textAlign: "center"}}>
                <div style={{width: on ? 25 : 15, height: on ? 25 : 15, borderRadius: 20, margin: "0 auto", background: on ? C.pale : C.gold, boxShadow: on ? `0 0 28px ${C.pale}` : "none"}} />
                <div style={{fontFamily: SERIF, fontSize: on ? 36 : 26, color: on ? C.pale : C.sand, marginTop: 12, whiteSpace: "nowrap"}}>{label(d)}</div>
              </div>
            );
          })}
        </div>
      )}
    </>
  );
};

const TEMPLATES = {character: Character, duo: Duo, gallop: Gallop, landscape: Landscape, name: Name, date: DateScene, map: MapScene};

export const Scene = (p) => {
  useFonts();
  const f = useCurrentFrame();
  const t = p.frames > 1 ? f / (p.frames - 1) : 0;
  const T = TEMPLATES[p.template] || Landscape;
  const fade = Math.min(prog(f, 0, 9), 1 - prog(f, p.frames - 7, p.frames - 1) * 0.85);
  return (
    <AbsoluteFill style={{background: "#03060c"}}>
      <AbsoluteFill style={{opacity: fade}}>
        <T p={p} t={t} />
        <Grade />
        {p.stamp && (
          <div style={{position: "absolute", left: 80, top: 66, padding: "8px 30px 12px", borderLeft: `5px solid ${C.gold}`, background: "#050b16b8", opacity: prog(f, 14, 32), fontFamily: SERIF, fontWeight: 700, fontSize: 58, color: C.pale}}>
            {p.stamp.year}
            <span style={{fontFamily: SANS, fontWeight: 500, fontSize: 28, color: C.cream, marginLeft: 16}}>{p.stamp.bce ? "ई.पू." : "ईस्वी"}</span>
          </div>
        )}
        {p.title && (
          <div style={{position: "absolute", top: 70, width: "100%", textAlign: "center", opacity: prog(f, 12, 36), fontFamily: SERIF, fontWeight: 700, fontSize: 76, color: C.pale, textShadow: "0 4px 30px #000, 0 0 12px #000"}}>{p.title}</div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
