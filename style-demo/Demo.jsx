// Style study: paper infographics, map rings, torn document, word montage, pinboard.
import React from "react";
import {AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame, interpolate, Easing, random} from "remotion";
import {useFonts, SERIF, SANS} from "../remotion/common.jsx";
import "@fontsource/playfair-display/700.css";
import "@fontsource/playfair-display/900.css";

const INK = "#2a211d", RED = "#b8432c", CREAM = "#f3ead2";
const NUM = "'Playfair Display', serif";
const out = Easing.bezier(0.16, 0.8, 0.25, 1);
const io = Easing.bezier(0.6, 0, 0.3, 1);
const p = (f, a, b, e = out) => interpolate(f, [a, b], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: e});

const Bg = ({wood}) => <Img src={staticFile(`style/${wood ? "wood" : "paper"}.jpg`)} style={{position: "absolute", width: "100%", height: "100%"}} />;

/** Every shot lands with a short blur-zoom and keeps drifting. */
const Shot = ({len, children}) => {
  const f = useCurrentFrame();
  const inn = p(f, 0, 9), exit = p(f, len - 6, len, io);
  const s = 1.14 - 0.14 * inn + 0.035 * (f / len) + 0.08 * exit;
  return <AbsoluteFill style={{transform: `scale(${s})`, filter: `blur(${(1 - inn) * 14 + exit * 12}px)`}}>{children}</AbsoluteFill>;
};

const Tag = ({children, at, style}) => {
  const f = useCurrentFrame();
  const q = p(f, at, at + 12);
  return (
    <div style={{display: "inline-block", background: RED, color: CREAM, padding: "6px 30px 12px", fontFamily: SERIF, fontWeight: 700, fontSize: 46, boxShadow: "0 8px 18px #0004", clipPath: `inset(0 ${(1 - q) * 100}% 0 0)`, ...style}}>{children}</div>
  );
};

/** A marker-pen circle that draws itself. */
const Scribble = ({cx, cy, rx, ry, at}) => {
  const f = useCurrentFrame();
  const q = p(f, at, at + 16, io);
  const pts = Array.from({length: 61}, (_, i) => {
    const a = -2.2 + (i / 60) * 6.9;
    const w = 1 + 0.035 * Math.sin(i * 0.7) + i * 0.0011;
    return `${cx + Math.cos(a) * rx * w},${cy + Math.sin(a) * ry * w}`;
  });
  return (
    <svg width={1920} height={1080} style={{position: "absolute", inset: 0}}>
      <path d={"M" + pts.join("L")} fill="none" stroke={RED} strokeWidth={9} strokeLinecap="round" pathLength={1} strokeDasharray={`${q} 1`} opacity={q > 0 ? 0.92 : 0} />
    </svg>
  );
};

const Years = () => {
  const f = useCurrentFrame();
  const year = Math.round(1540 + 36 * p(f, 12, 80, io));
  const x = (y) => 960 + (y - year) * 46;
  return (
    <Shot len={150}>
      <Bg wood />
      <div style={{position: "absolute", left: 150, top: 110, width: 1620, height: 860, overflow: "hidden", boxShadow: "0 40px 90px #000a", transform: "rotate(-0.6deg)"}}>
        <Img src={staticFile("style/paper.jpg")} style={{width: "100%", height: "100%"}} />
      </div>
      <div style={{position: "absolute", width: "100%", top: 200, textAlign: "center"}}><Tag at={6}>महाराणा प्रताप</Tag></div>
      <div style={{position: "absolute", width: "100%", top: 300, textAlign: "center", fontFamily: NUM, fontWeight: 900, fontSize: 250, color: INK}}>{year}</div>
      <svg width={1920} height={1080} style={{position: "absolute", inset: 0}}>
        {Array.from({length: 58}, (_, i) => 1540 + i).map((y) =>
          x(y) > 230 && x(y) < 1690 ? (
            <g key={y}>
              <line x1={x(y)} x2={x(y)} y1={760} y2={y % 5 === 0 ? 820 : 790} stroke={INK} strokeWidth={y % 5 === 0 ? 4 : 2} />
              {y % 5 === 0 && <text x={x(y)} y={872} textAnchor="middle" fontFamily={NUM} fontSize={42} fill={INK}>{y}</text>}
            </g>
          ) : null,
        )}
        <line x1={960} x2={960} y1={700} y2={840} stroke={RED} strokeWidth={6} />
      </svg>
      <Scribble cx={960} cy={470} rx={330} ry={150} at={84} />
      <div style={{position: "absolute", width: "100%", top: 900, textAlign: "center", fontFamily: SERIF, fontSize: 40, color: INK, opacity: p(f, 100, 112)}}>हल्दीघाटी का युद्ध</div>
    </Shot>
  );
};

const km = (a, b) => {
  const R = 6371, r = Math.PI / 180;
  const h = Math.sin(((b.lat - a.lat) * r) / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(((b.lon - a.lon) * r) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
};

const MapRings = ({m}) => {
  const f = useCurrentFrame();
  const c = m.points[0];
  const px = 13; // pixels per km
  const cos = Math.cos((c.lat * Math.PI) / 180);
  const xy = (lon, lat) => [960 + (lon - c.lon) * 111.3 * cos * px, 520 - (lat - c.lat) * 111.3 * px];
  const path = (lines) => lines.map((l) => "M" + l.map(([a, b]) => xy(a, b).join(" ")).join("L")).join("");
  const rings = [10, 20, 30];
  const zoom = 1.25 - 0.25 * p(f, 0, 90, io);
  return (
    <Shot len={150}>
      <Bg />
      <svg width={1920} height={1080} style={{position: "absolute", inset: 0}}>
        <g transform={`translate(960 520) scale(${zoom}) translate(-960 -520)`}>
          <path d={path(m.rivers)} fill="none" stroke="#6e8f94" strokeWidth={4} opacity={0.7} />
          {rings.map((r, i) => {
            const q = p(f, 20 + i * 18, 44 + i * 18);
            return (
              <g key={r} opacity={q}>
                <circle cx={960} cy={520} r={r * px * q} fill={RED} fillOpacity={0.07} stroke="#8a4a2c" strokeWidth={3} />
                <text x={960 + r * px * q * 0.707 + 10} y={520 + r * px * q * 0.707 + 24} fontFamily={NUM} fontWeight={700} fontSize={34} fill="#8a4a2c">{r} KM</text>
              </g>
            );
          })}
          {m.points.slice(1).map((t, i) => {
            const [x, y] = xy(t.lon, t.lat);
            const q = p(f, 70 + i * 16, 92 + i * 16, io);
            return (
              <g key={t.name}>
                <line x1={960} y1={520} x2={960 + (x - 960) * q} y2={520 + (y - 520) * q} stroke={INK} strokeWidth={4} strokeDasharray="14 12" />
                <g opacity={p(q, 0.85, 1)}>
                  <circle cx={x} cy={y} r={13} fill={INK} />
                  <text x={x} y={y - 30} textAnchor="middle" fontFamily={SERIF} fontWeight={700} fontSize={44} fill={INK}>{t.name}</text>
                  <text x={x} y={y + 52} textAnchor="middle" fontFamily={SANS} fontSize={30} fill="#6b4a35">लगभग {Math.round(km(c, t))} किमी (सीधी दूरी)</text>
                </g>
              </g>
            );
          })}
          <circle cx={960} cy={520} r={16 + 30 * ((f / 30) % 1)} fill="none" stroke={RED} strokeWidth={3} opacity={1 - ((f / 30) % 1)} />
          <circle cx={960} cy={520} r={15} fill={RED} />
          <text x={960} y={478} textAnchor="middle" fontFamily={SERIF} fontWeight={700} fontSize={56} fill={INK}>{c.name}</text>
        </g>
      </svg>
      <div style={{position: "absolute", right: 40, bottom: 30, fontFamily: SANS, fontSize: 22, color: "#6b4a35"}}>स्थान अनुमानित · नदी आँकड़े: Natural Earth</div>
    </Shot>
  );
};

/** A symbolic document that rips along a jagged line. */
const Torn = () => {
  const f = useCurrentFrame();
  const drop = p(f, 0, 14);
  const t = p(f, 62, 92, io);
  const edge = Array.from({length: 17}, (_, i) => [50 + (i % 2 ? 3.2 : -3.2) + (random("t" + i) - 0.5) * 2.4, (i / 16) * 100]);
  const half = (left) => (
    <div
      style={{
        position: "absolute", left: 460, top: 130, width: 1000, height: 820,
        clipPath: left ? `polygon(0 0, ${edge.map(([x, y]) => `${x}% ${y}%`).join(",")}, 0 100%)` : `polygon(100% 0, ${edge.map(([x, y]) => `${x}% ${y}%`).join(",")}, 100% 100%)`,
        transform: `translate(${(left ? -1 : 1) * t * 110}px, ${t * (left ? 46 : 18)}px) rotate(${(left ? -1 : 1) * t * 5}deg)`,
        filter: "drop-shadow(0 30px 30px #000a)",
      }}
    >
      <Img src={staticFile("style/paper.jpg")} style={{position: "absolute", width: "100%", height: "100%"}} />
      <div style={{position: "absolute", inset: 60, border: `5px double ${INK}`, textAlign: "center", color: INK}}>
        <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 84, marginTop: 40}}>अधीनता का प्रस्ताव</div>
        <div style={{height: 3, background: INK, margin: "24px 90px 40px"}} />
        {Array.from({length: 8}, (_, i) => (
          <div key={i} style={{height: 16, margin: "34px auto", width: `${72 - (i % 3) * 9}%`, background: "#2a211d55", borderRadius: 8}} />
        ))}
      </div>
    </div>
  );
  return (
    <Shot len={135}>
      <Bg wood />
      <AbsoluteFill style={{transform: `translateY(${(1 - drop) * -90}px) rotate(${-1.5 + (1 - drop) * -4}deg)`}}>
        {half(true)}
        {half(false)}
      </AbsoluteFill>
      <div style={{position: "absolute", right: 40, bottom: 30, fontFamily: SANS, fontSize: 24, color: CREAM, opacity: 0.8}}>प्रतीकात्मक चित्रण</div>
    </Shot>
  );
};

const LINES = ["मेवाड़ का", "प्रताप का", "झुका नहीं", "अटल रहा", "अरावली का", "वीरों का", "गाथा में", "आज भी"];
const Montage = () => {
  const f = useCurrentFrame();
  const page = Math.floor(f / 6);
  const fonts = [SERIF, SANS];
  const iris = p(f, 48, 62, io);
  return (
    <AbsoluteFill style={{background: page % 2 ? "#ece7da" : "#e6dcc2"}}>
      <AbsoluteFill style={{transform: `scale(${1 + f * 0.0022}) rotate(${(random("r" + page) - 0.5) * 3}deg)`}}>
        {Array.from({length: 11}, (_, row) => {
          const mid = row === 5;
          const pick = (k) => LINES[Math.floor(random(`${page}-${row}-${k}`) * LINES.length)];
          return (
            <div key={row} style={{position: "absolute", top: row * 104 - 36, left: -400, right: -400, display: "flex", justifyContent: "center", gap: 28, whiteSpace: "nowrap", fontFamily: fonts[page % 2], fontWeight: 700, fontSize: 60, color: INK, opacity: mid ? 1 : 0.78}}>
              <span>{pick(0)} स्वाभिमान {pick(1)}</span>
              <span style={{background: mid ? "#f2d94e" : "transparent", padding: "0 14px"}}>{mid ? "स्वाभिमान" : pick(2)}</span>
              <span>{pick(3)} स्वाभिमान {pick(4)}</span>
            </div>
          );
        })}
      </AbsoluteFill>
      <AbsoluteFill style={{background: "#15121a", clipPath: `circle(${iris * 1200}px at 50% 50%)`, justifyContent: "center", alignItems: "center"}}>
        <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 150, color: "#fff", transform: `scale(${0.96 + 0.06 * p(f, 48, 90)})`}}>स्वाभिमान</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const CARDS = [
  {src: "characters/maharana-pratap/portrait.png", name: "महाराणा प्रताप", x: 130, y: 150, r: -4, at: 4},
  {src: "characters/akbar/portrait.png", name: "अकबर", x: 1310, y: 130, r: 3.5, at: 22},
  {src: "environments/aravalli-valley/plate.jpg", name: "हल्दीघाटी", x: 700, y: 620, r: -1, at: 40, wide: true},
];
const Board = () => {
  const f = useCurrentFrame();
  return (
    <Shot len={195}>
      <Bg wood />
      {CARDS.map((c) => {
        const q = p(f, c.at, c.at + 13);
        const w = c.wide ? 520 : 480, h = c.wide ? 300 : 500;
        return (
          <div key={c.name} style={{position: "absolute", left: c.x, top: c.y, padding: "20px 20px 0", background: "#f4efe2", boxShadow: "0 30px 50px #000a", opacity: q, transform: `translateY(${(1 - q) * -70}px) rotate(${c.r + (1 - q) * 8}deg) scale(${1.15 - 0.15 * q})`}}>
            <div style={{width: w, height: h, overflow: "hidden", background: "linear-gradient(#5c4634, #2b1f17)"}}>
              <Img src={staticFile(c.src)} style={{width: "100%", height: "100%", objectFit: "cover", filter: "sepia(.35) contrast(1.06)"}} />
            </div>
            <div style={{fontFamily: SERIF, fontWeight: 700, fontSize: 42, color: INK, textAlign: "center", padding: "8px 0 14px"}}>{c.name}</div>
          </div>
        );
      })}
      <svg width={1920} height={1080} style={{position: "absolute", inset: 0}}>
        {[[[390, 165], [1570, 145]], [[390, 165], [970, 635]], [[1570, 145], [970, 635]]].map(([a, b], i) => {
          const q = p(f, 62 + i * 10, 80 + i * 10, io);
          return (
            <g key={i}>
              <path d={`M${a} Q${(a[0] + b[0]) / 2} ${(a[1] + b[1]) / 2 + 55} ${b}`} fill="none" stroke={RED} strokeWidth={5} pathLength={1} strokeDasharray={`${q} 1`} />
              {q > 0 && <circle cx={a[0]} cy={a[1]} r={13} fill={RED} stroke="#5c1d12" strokeWidth={3} />}
              {q > 0.98 && <circle cx={b[0]} cy={b[1]} r={13} fill={RED} stroke="#5c1d12" strokeWidth={3} />}
            </g>
          );
        })}
      </svg>
      <div style={{position: "absolute", width: "100%", top: 330, textAlign: "center", fontFamily: SERIF, fontWeight: 700, fontSize: 96, color: "#e8563c", transform: `rotate(-4deg) scale(${1.5 - 0.5 * p(f, 98, 110)})`, opacity: p(f, 98, 108), textShadow: "0 4px 14px #000"}}>आमने-सामने</div>
      <div style={{position: "absolute", right: 40, bottom: 30, fontFamily: SANS, fontSize: 24, color: CREAM, opacity: 0.8}}>कलात्मक चित्रण</div>
    </Shot>
  );
};

export const Demo = ({map}) => {
  useFonts();
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: "#000"}}>
      <Sequence durationInFrames={150}><Years /></Sequence>
      <Sequence from={150} durationInFrames={150}><MapRings m={map} /></Sequence>
      <Sequence from={300} durationInFrames={135}><Torn /></Sequence>
      <Sequence from={435} durationInFrames={90}><Montage /></Sequence>
      <Sequence from={525} durationInFrames={195}><Board /></Sequence>
      <AbsoluteFill style={{background: "#000", opacity: Math.max(1 - p(f, 0, 8), p(f, 706, 719))}} />
    </AbsoluteFill>
  );
};
