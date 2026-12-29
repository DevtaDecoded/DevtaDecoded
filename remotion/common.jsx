import React, {useEffect, useLayoutEffect, useRef, useState} from "react";
import {AbsoluteFill, Img, staticFile, useCurrentFrame, interpolate, continueRender, delayRender, Easing} from "remotion";
import "@fontsource/noto-serif-devanagari/500.css";
import "@fontsource/noto-serif-devanagari/700.css";
import "@fontsource/noto-sans-devanagari/500.css";
import "@fontsource/cinzel/600.css";

export const C = {navy: "#07101f", brown: "#1a0f08", gold: "#d4a853", pale: "#f1dba3", cream: "#f0e4c8", sand: "#c8a679", red: "#b4462c", blue: "#3c6e8f"};
export const SERIF = "'Noto Serif Devanagari', serif";
export const SANS = "'Noto Sans Devanagari', sans-serif";

export const useFonts = () => {
  const [h] = useState(() => delayRender("fonts"));
  useEffect(() => {
    Promise.all(["700 40px 'Noto Serif Devanagari'", "500 40px 'Noto Serif Devanagari'", "500 40px 'Noto Sans Devanagari'", "600 40px Cinzel"].map((f) => document.fonts.load(f, "कखग abc")))
      .catch(() => {})
      .then(() => continueRender(h));
  }, [h]);
};

export const ease = Easing.bezier(0.42, 0, 0.3, 1);
export const prog = (f, a, b, e = ease) => interpolate(f, [a, b], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: e});

/** Virtual camera for layered scenes. depth 0 = far, 1 = subject, 1.6 = foreground. */
export const layer = (camera, t, depth) => {
  const u = ease(t) - 0.5;
  const d = 0.25 + depth;
  let x = 0, y = 0, s = 1.08;
  if (camera === "push") s = 1.07 + (u + 0.5) * 0.11 * d;
  else if (camera === "pull") s = 1.07 + (0.5 - u) * 0.11 * d;
  else if (camera === "pan-right") x = -u * 90 * d;
  else if (camera === "pan-left") x = u * 90 * d;
  else if (camera === "rise") { y = u * 60 * d; s = 1.09 + u * 0.03 * d; }
  else if (camera === "orbit") { x = -u * 110 * (depth - 0.45); s = 1.09 + u * 0.05 * d; }
  if (depth > 1.2) s += 0.06;
  return {transform: `translate(${x}px, ${y}px) scale(${s})`, transformOrigin: "50% 62%"};
};

export const Backdrop = ({env, camera, t, blur = 0, dim = 0, shift = 0, noFg}) => (
  <>
    <AbsoluteFill style={{background: `radial-gradient(ellipse at 60% 35%, #3b2a1d, ${C.navy} 75%)`}} />
    {env && (
      <AbsoluteFill style={layer(camera, t, 0)}>
        <Img src={staticFile(env.plate)} style={{width: "100%", height: "100%", objectFit: "cover", filter: blur ? `blur(${blur}px)` : undefined, transform: shift ? `translateX(${shift}px) scale(1.14)` : undefined}} />
      </AbsoluteFill>
    )}
    <AbsoluteFill style={{background: C.navy, opacity: dim}} />
  </>
);

export const Foreground = ({env, camera, t}) =>
  env?.foreground ? (
    <AbsoluteFill style={layer(camera, t, 1.6)}>
      <Img src={staticFile(env.foreground)} style={{width: "100%", height: "100%", objectFit: "cover", filter: "blur(3px)"}} />
    </AbsoluteFill>
  ) : null;

const rnd = (i, k) => { const x = Math.sin(i * 91.7 + k * 47.3) * 43758.5453; return x - Math.floor(x); };

export const Dust = ({count = 70, wind = 40, seed = 1, alpha = 0.55}) => {
  const ref = useRef(null);
  const f = useCurrentFrame();
  useLayoutEffect(() => {
    const g = ref.current.getContext("2d");
    g.clearRect(0, 0, 1920, 1080);
    g.globalCompositeOperation = "lighter";
    for (let i = 0; i < count; i++) {
      const z = rnd(i, seed);
      const x = (((rnd(i, seed + 1) * 1920 + (f / 30) * wind * (0.3 + z) * 2) % 1920) + 1920) % 1920;
      const y = (((rnd(i, seed + 2) * 1080 - (f / 30) * 9 * (0.3 + z) + Math.sin(f / 25 + i) * 9) % 1080) + 1080) % 1080;
      const r = 3 + z * z * 11;
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(245,205,145,${alpha * (0.25 + 0.6 * z) * 0.6})`);
      gr.addColorStop(1, "rgba(245,205,145,0)");
      g.fillStyle = gr;
      g.fillRect(x - r, y - r, r * 2, r * 2);
    }
  });
  return <canvas ref={ref} width={1920} height={1080} style={{position: "absolute", inset: 0}} />;
};

export const Grade = () => (
  <>
    <AbsoluteFill style={{background: "linear-gradient(180deg, rgba(10,24,52,.55), rgba(0,0,0,0) 45%, rgba(120,60,15,.45))", mixBlendMode: "soft-light"}} />
    <AbsoluteFill style={{background: "radial-gradient(ellipse at 50% 46%, rgba(0,0,0,0) 52%, rgba(2,5,12,.72))"}} />
  </>
);

export const LowerThird = ({title, sub, note, delay = 10}) => {
  const f = useCurrentFrame();
  const p = prog(f, delay, delay + 18);
  return (
    <div style={{position: "absolute", left: 110, bottom: 96, opacity: p, transform: `translateX(${(1 - p) * -30}px)`, textShadow: "0 3px 18px #000"}}>
      <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 68, color: C.pale, lineHeight: 1.35}}>{title}</div>
      <div style={{width: 420 * p, height: 3, background: C.gold, margin: "4px 0 12px"}} />
      {sub && <div style={{fontFamily: SANS, fontSize: 32, color: C.cream}}>{sub}</div>}
      {note && <div style={{fontFamily: SANS, fontSize: 21, color: C.sand, opacity: 0.85, marginTop: 8}}>{note}</div>}
    </div>
  );
};

export const Corner = ({text}) => <div style={{position: "absolute", right: 46, bottom: 34, fontFamily: SANS, fontSize: 24, color: C.cream, opacity: 0.85, textShadow: "0 2px 8px #000"}}>{text}</div>;
