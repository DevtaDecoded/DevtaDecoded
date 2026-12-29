import React from "react";
import {AbsoluteFill, useCurrentFrame} from "remotion";
import {C, SERIF, SANS, prog, ease, Grade, Dust, Corner} from "./common.jsx";

// Approximate axis of the Aravalli range (schematic, not surveyed).
const AXIS = [[72.6, 24.2], [72.8, 24.6], [73.25, 24.75], [73.5, 25.2], [73.9, 25.7], [74.4, 26.2], [74.9, 26.7], [75.5, 27.3], [76.1, 27.8], [76.8, 28.3]];
const Aravalli = ({xy, span, show}) => (
  <g opacity={show * (span < 16 ? 0.9 : 0.5)}>
    {AXIS.slice(0, -1).map((a, i) =>
      [0, 0.34, 0.67].map((s) => {
        const b = AXIS[i + 1];
        const [x, y] = xy(a[0] + (b[0] - a[0]) * s + Math.sin(i * 7 + s * 9) * 0.12, a[1] + (b[1] - a[1]) * s);
        const h = Math.min(30, 150 / span);
        return <path key={i + "-" + s} d={`M${x - h} ${y + h * 0.6}L${x} ${y - h * 0.7}L${x + h} ${y + h * 0.6}`} fill="#7a5a38" stroke={C.sand} strokeWidth={1.6} />;
      }),
    )}
  </g>
);

export const MapScene = ({p, t}) => {
  const f = useCurrentFrame();
  const m = p.map;
  const [cLon, cLat] = m.center;
  // fly from a wide view of the region down to the places being talked about
  const fly = ease(Math.min(1, f / Math.max(1, p.frames * 0.72)));
  const span = m.from * Math.pow(m.span / m.from, fly) * (1 - 0.06 * t);
  const k = 1920 / (span * 1.7);
  const cos = Math.cos((cLat * Math.PI) / 180);
  const xy = (lon, lat) => [960 + (lon - cLon) * k * cos, 560 - (lat - cLat) * k];
  const path = (lines, close) => lines.map((l) => "M" + l.map(([a, b]) => xy(a, b).map((v) => v.toFixed(1)).join(" ")).join("L") + (close ? "Z" : "")).join("");
  const zoom = 1;
  const grid = span > 20 ? 5 : span > 8 ? 2 : 1;
  const draw = prog(f, 0, Math.min(45, p.frames * 0.5));
  const pts = m.points.map((q) => ({...q, xy: xy(q.lon, q.lat)}));
  const show = prog(f, 14, 30);
  const reach = prog(f, 20, Math.max(30, p.frames - 12));
  const arrow = (from, to, color, key, bend) => {
    const mid = [(from[0] + to[0]) / 2 + bend * (to[1] - from[1]), (from[1] + to[1]) / 2 - bend * (to[0] - from[0])];
    return <path key={key} d={`M${from} Q${mid} ${to}`} fill="none" stroke={color} strokeWidth={12 / zoom} strokeLinecap="round" pathLength={1} strokeDasharray={`${reach} 1`} markerEnd={reach > 0.97 ? `url(#a-${color.slice(1)})` : undefined} />;
  };
  return (
    <AbsoluteFill style={{background: "radial-gradient(ellipse at 50% 50%, #173154, #081426 85%)"}}>
      <svg width={1920} height={1080}>
        <defs>
          {[C.red, C.blue, C.gold].map((c) => (
            <marker key={c} id={`a-${c.slice(1)}`} viewBox="0 0 10 10" refX="7" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto"><path d="M0 0L10 5L0 10Z" fill={c} /></marker>
          ))}
        </defs>
        <g transform={`translate(960 540) scale(${zoom}) translate(-960 -540)`}>
          {Array.from({length: 81}, (_, i) => i - 40).map((i) => (
            <g key={i} stroke={C.gold} strokeOpacity={0.09}>
              <line x1={xy(Math.round(cLon) + i * grid, cLat)[0]} x2={xy(Math.round(cLon) + i * grid, cLat)[0]} y1={-400} y2={1500} />
              <line y1={xy(cLon, Math.round(cLat) + i * grid)[1]} y2={xy(cLon, Math.round(cLat) + i * grid)[1]} x1={-400} x2={2300} />
            </g>
          ))}
          <path d={path(m.land, true)} fill="#4a3524" fillOpacity={0.9} />
          <path d={path(m.land, false)} fill="none" stroke={C.gold} strokeWidth={2.2} strokeOpacity={0.3 + 0.7 * draw} />
          <path d={path(m.lakes, true)} fill="#17344f" />
          <path d={path(m.rivers, false)} fill="none" stroke="#6da7c9" strokeOpacity={0.8 * draw} strokeWidth={2.6} />
          <Aravalli xy={xy} span={span} show={show} />
          {m.battle && pts.length === 1 && [arrow([pts[0].xy[0] - 330 / zoom, pts[0].xy[1] + 110], [pts[0].xy[0] - 55, pts[0].xy[1] + 16], C.red, "w", 0.18), arrow([pts[0].xy[0] + 330 / zoom, pts[0].xy[1] - 90], [pts[0].xy[0] + 55, pts[0].xy[1] - 14], C.blue, "e", 0.18)]}
          {(m.journey || (m.battle && pts.length > 1)) && pts.slice(1).map((q, i) => arrow(pts[i].xy, q.xy, C.gold, i, 0.16))}
          {pts.map((q, i) => {
            const born = prog(f, 12 + i * 8, 26 + i * 8);
            const near = pts.slice(0, i).some((o) => Math.hypot(o.xy[0] - q.xy[0], o.xy[1] - q.xy[1]) < 190);
            const pulse = ((f - i * 8) / 34) % 1;
            return (
              <g key={i} transform={`translate(${q.xy}) scale(${1 / zoom})`} opacity={born}>
                <circle r={14 + Math.max(0, pulse) * 70} fill="none" stroke={C.pale} strokeWidth={2.5} opacity={1 - Math.max(0, pulse)} />
                <circle r={13} fill={C.pale} stroke={C.gold} strokeWidth={4} />
                <text x={near ? 30 : 0} y={near ? 62 : -32} textAnchor={near ? "start" : "middle"} fontFamily={SERIF} fontWeight={700} fontSize={46} fill={C.pale} stroke="#050b16" strokeWidth={8} paintOrder="stroke">{q.name}</text>
              </g>
            );
          })}
        </g>
      </svg>
      <Dust count={25} alpha={0.35} />
      <Corner text={m.battle || m.journey ? "सांकेतिक मानचित्र · वास्तविक मार्ग या व्यूह नहीं" : "स्थान अनुमानित · मानचित्र आँकड़े: Natural Earth"} />
    </AbsoluteFill>
  );
};
