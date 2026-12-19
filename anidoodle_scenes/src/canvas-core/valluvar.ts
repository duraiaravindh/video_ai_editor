// THIRUVALLUVAR, the approval portrait: seated on the golden platform against a deep red ground with a
// halo, stylus in the right hand, palm leaf in the left. In the storybook hand (the channel's style)
// and, for comparison, the marker-comic, coloured-pencil and woodcut hands.
import { Gfx, PENCIL, GRAPHITE, type Ctx, type Env, type P, halftone } from "./core";
import type { Film } from "./film";
import { camera, project, add, mul, type Camera, type V3 } from "./character/math3";
import type { Pose, Scene } from "./character/types";
import { renderStorybook } from "./character/render/storybook";
import { renderMarker } from "./character/render/marker";
import { renderPencil } from "./character/render/pencil";
import { renderWoodcut } from "./character/render/woodcut";
import { reach } from "./character/human/balance";
import { VALLUVAR_PALETTE as PAL, VDIMS, seated, valluvarRig, valluvarScene } from "./characters/valluvar";

const W = 1080, H = 1920;
export const SEAT = 0.3;
export const PLAT = { x0: -0.72, x1: 0.72, z0: -0.5, z1: 0.56 };
export const vCam = (): Camera => camera([0, 1.2, 5.6], [0, 0.8, 0], 4700, W / 2, H * 0.55);   // a long lens: no wide-angle swelling of the lap

const pose = (): Pose => {
  let p = seated({ seat: SEAT, yaw: 6, joints: { headNod: 3, headTilt: -3, neckTwist: -4 }, face: { smile: 0.25, cheek: 0.2, lidUpper: 0.15, browRaise: 0.1, lookX: 0.05 }, hands: { L: "grip", R: "grip" } });
  for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingR: 25, elbowR: 60 } }, "R", [-0.37, SEAT + 0.26, 0.36]);
  for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingL: 40, elbowL: 80 } }, "L", [0.3, SEAT + 0.4, 0.38]);
  return p;
};

// the props, in world space from the hands
const props = (p: Pose) => {
  const r = valluvarRig(p), palm = (s: "L" | "R"): V3 => { const f = r.hand[s]; return add(f.p, [-f.R[1] * 0.07, -f.R[4] * 0.07, -f.R[7] * 0.07]); };
  const sR = palm("R"), sL = palm("L");
  const stylus: [V3, V3] = [add(sR, [0.05, 0.06, -0.03]), add(sR, mul([-0.5, -0.62, 0.6], 0.2))];
  const d: V3 = [0.62, 0.55, 0.35], u: V3 = [-0.6, 0.7, 0.1], a = add(sL, mul(d, -0.04)), b = add(sL, mul(d, 0.22));
  const leaf: V3[] = [add(a, mul(u, -0.022)), add(b, mul(u, -0.022)), add(b, mul(u, 0.022)), add(a, mul(u, 0.022))];
  const lines: [V3, V3][] = [-0.01, 0.0, 0.01].map((o) => [add(add(a, mul(d, 0.07)), mul(u, o)), add(add(b, mul(d, -0.03)), mul(u, o))]);
  return { stylus, leaf, lines };
};
const pp = (c: Camera, v: V3): P => { const q = project(c, v); return [q.x, q.y]; };
const dense = (c: Camera, vs: V3[]): P[] => vs.flatMap((v, i) => Array.from({ length: 10 }, (_, k) => { const w = vs[(i + 1) % vs.length], t = k / 10; return pp(c, [v[0] + (w[0] - v[0]) * t, v[1] + (w[1] - v[1]) * t, v[2] + (w[2] - v[2]) * t]); }));
export const platFaces = (c: Camera) => {
  const { x0, x1, z0, z1 } = PLAT, Y = SEAT;
  return { top: dense(c, [[x0, Y, z0], [x1, Y, z0], [x1, Y, z1], [x0, Y, z1]]), front: dense(c, [[x0, Y, z1], [x1, Y, z1], [x1, 0, z1], [x0, 0, z1]]), band: [[x0, Y - 0.04, z1 + 0.002], [x1, Y - 0.04, z1 + 0.002]].map((v) => pp(c, v as V3)), band2: [[x0, 0.04, z1 + 0.002], [x1, 0.04, z1 + 0.002]].map((v) => pp(c, v as V3)),
    diamonds: Array.from({ length: 7 }, (_, i) => { const x = x0 + ((i + 0.5) / 7) * (x1 - x0), y = Y / 2; return [[x, y + 0.05], [x + 0.05, y], [x, y - 0.05], [x - 0.05, y]].map(([a, b]) => pp(c, [a, b, z1 + 0.003])); }) };
};
export const halo = (c: Camera, p: Pose) => { const r = valluvarRig(p), q = project(c, add(r.joints.head ?? r.joints.neck, [0, 0.1, -0.2])); return { x: q.x, y: q.y, r: q.s * 0.24 }; };

// ---- STORYBOOK (the channel's hand)
const storybook = (ctx: Ctx, _f: number, env: Env) => {
  const c = vCam(), p = pose(), g = new Gfx(ctx, env, 0, PENCIL), F = platFaces(c), hl = halo(c, p), pr = props(p);
  ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0); ctx.fillStyle = "#fbf6ea"; ctx.fillRect(0, 0, W, H);
  g.group("paint", () => {
    g.wash([[0, 0], [W, 0], [W, H], [0, H]], "#a3241c", { alpha: 0.92, seed: 1, shrink: 1.02 });
    g.glow(hl.x, hl.y, hl.r * 2.2, "#f7a23a", 0.55); g.glow(hl.x, hl.y, hl.r * 1.1, "#ffe08a", 0.95);
    g.form(F.front, "#d9a93e", "#a87c22", { seed: 3 }); g.form(F.top, "#f0c75a", "#c99a30", { seed: 4 });
    F.diamonds.forEach((d, i) => g.form(d, "#b8322a", "#8a1e18", { seed: 10 + i }));
  });
  g.group("ink", () => { g.pen(Array.from({ length: 41 }, (_, i) => [hl.x + Math.cos(i * Math.PI / 20) * hl.r * 1.15, hl.y + Math.sin(i * Math.PI / 20) * hl.r * 1.15] as P), { w: 5, color: "#f6c24a", seed: 9, wobble: 0.6, boil: 0, taper: 0, opacity: 0.85, retrace: false }); g.pen(F.band, { w: 3, color: "#7a4a12", seed: 5, wobble: 0.4, boil: 0, taper: 0.5, opacity: 0.8, retrace: false }); g.pen(F.band2, { w: 3, color: "#7a4a12", seed: 6, wobble: 0.4, boil: 0, taper: 0.5, opacity: 0.8, retrace: false }); g.pen(F.front, { w: 2.4, color: GRAPHITE, seed: 7, closed: true, wobble: 0.5, boil: 0, taper: 0.4, opacity: 0.85, retrace: false }); });
  renderStorybook(g, valluvarScene(p, c), PAL);
  g.group("paint", () => { g.form(pr.leaf.map((v) => pp(c, v)), "#f2cf6a", "#c99a30", { seed: 20 }); });
  g.group("ink", () => {
    g.pen(pr.leaf.map((v) => pp(c, v)), { w: 2.2, color: "#6e4a12", closed: true, seed: 21, wobble: 0.4, boil: 0, taper: 0.4, opacity: 0.9, retrace: false });
    pr.lines.forEach((l, i) => g.pen(l.map((v) => pp(c, v)), { w: 1.6, color: "#7a2a12", seed: 22 + i, wobble: 1.2, boil: 0, taper: 0.3, opacity: 0.7, retrace: false }));
    g.pen(pr.stylus.map((v) => pp(c, v)), { w: 6, color: "#3a3330", seed: 30, wobble: 0.2, boil: 0, taper: 0.9, opacity: 0.95, retrace: false });
  });
  g.paper("paper", 0.14);
  title(ctx, env, "#fff4dc");
};

// ---- the other hands: flat platform + props, then the hand's own figure
const flatBits = (ctx: Ctx, c: Camera, p: Pose, gold: string, dark: string, ink: string, before: boolean) => {
  ctx.save(); const F = platFaces(c), pr = props(p), path = (pts: P[]) => { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); };
  ctx.lineJoin = "round"; ctx.lineWidth = 4; ctx.strokeStyle = ink;
  if (before) { path(F.front); ctx.fillStyle = dark; ctx.fill(); ctx.stroke(); path(F.top); ctx.fillStyle = gold; ctx.fill(); ctx.stroke(); F.diamonds.forEach((d) => { path(d); ctx.fillStyle = "#b8322a"; ctx.fill(); ctx.stroke(); }); }
  else { path(pr.leaf.map((v) => pp(c, v))); ctx.fillStyle = "#f2cf6a"; ctx.fill(); ctx.lineWidth = 3; ctx.stroke(); ctx.lineWidth = 2; ctx.strokeStyle = "#7a2a12"; pr.lines.forEach((l) => { ctx.beginPath(); const [a, b] = l.map((v) => pp(c, v)); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); });
    ctx.lineWidth = 7; ctx.lineCap = "round"; ctx.strokeStyle = "#2f2a28"; const [s0, s1] = pr.stylus.map((v) => pp(c, v)); ctx.beginPath(); ctx.moveTo(s0[0], s0[1]); ctx.lineTo(s1[0], s1[1]); ctx.stroke(); }
  ctx.restore();
};
const scaled = (ctx: Ctx, env: Env) => ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0);
const title = (ctx: Ctx, env: Env, col: string, style?: string) => { scaled(ctx, env); ctx.save(); ctx.textAlign = "center"; ctx.fillStyle = col; ctx.font = "700 76px 'Nirmala UI', 'Latha', sans-serif"; ctx.fillText("திருவள்ளுவர்", W / 2, 190); ctx.font = "italic 40px Georgia, serif"; ctx.fillText(style ? `Thiruvalluvar · ${style}` : "Thiruvalluvar", W / 2, 260); ctx.restore(); };
export const MARK_PAL = { ...PAL, skin: { base: "#d9955e", shade: "#a8683c" }, cloth: { base: "#ffffff", shade: "#d6d0c4" } };
const marker = (ctx: Ctx, _f: number, env: Env) => {
  const c = vCam(), p = pose(), hl = halo(c, p); scaled(ctx, env); ctx.fillStyle = "#c62a1f"; ctx.fillRect(0, 0, W, H);
  const g = new Gfx(ctx, env, 0, PENCIL), cc = g.cur;
  g.group("plain", () => { g.touch(0, 0, W, H); cc.fillStyle = "#a81d14"; cc.beginPath(); halftone({ x0: 0, y0: 0, x1: W, y1: H }, 18, 45, (_x, y) => 0.1 + 0.3 * (y / H)).forEach(([x, y, r]) => { cc.moveTo(x + r, y); cc.arc(x, y, r, 0, Math.PI * 2); }); cc.fill();
    cc.fillStyle = "#ffd23a"; cc.beginPath(); cc.arc(hl.x, hl.y, hl.r * 1.25, 0, Math.PI * 2); cc.fill(); cc.lineWidth = 6; cc.strokeStyle = "#15122a"; cc.stroke(); });
  scaled(ctx, env); flatBits(ctx, c, p, "#ffc933", "#e09a10", "#15122a", true);
  renderMarker(g, valluvarScene(p, c), MARK_PAL, { weight: 1.15 }); scaled(ctx, env); flatBits(ctx, c, p, "", "", "#15122a", false); title(ctx, env, "#fff4dc", "marker comic");
};
const pencil = (ctx: Ctx, _f: number, env: Env) => {
  const c = vCam(), p = pose(), hl = halo(c, p); scaled(ctx, env); ctx.fillStyle = "#fbf7ee"; ctx.fillRect(0, 0, W, H);
  const g = new Gfx(ctx, env, 0, PENCIL); g.group("paint", () => { g.wash([[0, 0], [W, 0], [W, H], [0, H]], "#b8382c", { alpha: 0.55, seed: 2, shrink: 1.02 }); g.glow(hl.x, hl.y, hl.r * 1.5, "#ffd76a", 0.85); });
  scaled(ctx, env); flatBits(ctx, c, p, "#e8b84a", "#c08a28", "#5a3a1a", true);
  renderPencil(g, env, valluvarScene(p, c), { ...PAL, skin: { base: "#b8743f", shade: "#84502a" }, beard: { base: "#1a1412", shade: "#0a0807" }, hair: { base: "#1a1412", shade: "#0a0807" } }, { horizon: H }); scaled(ctx, env); flatBits(ctx, c, p, "", "", "#5a3a1a", false); title(ctx, env, "#3a1a10", "coloured pencil");
};
const woodcut = (ctx: Ctx, _f: number, env: Env) => {
  const c = vCam(), p = pose(), hl = halo(c, p), g = new Gfx(ctx, env, 0, PENCIL), flat = Object.fromEntries(Object.entries(PAL).map(([k, v]) => [k, v.base]));
  renderWoodcut(g, env, valluvarScene(p, c), { ...flat, skin: "#c48a5c", cloth: "#f3ecdc", clothFold: "#c9bfa8" }, { horizon: project(c, [0, SEAT, PLAT.z0]).y, sky: "#a3241c", ground: "#d9a93e" });
  scaled(ctx, env); ctx.save(); ctx.globalCompositeOperation = "multiply"; ctx.fillStyle = "rgba(255,214,110,0.55)"; ctx.beginPath(); ctx.arc(hl.x, hl.y, hl.r * 1.2, 0, Math.PI * 2); ctx.fill(); ctx.restore();
  flatBits(ctx, c, p, "", "", "#1d1916", false); title(ctx, env, "#fff4dc", "woodcut");
};

const SHOTS = [["storybook", storybook], ["marker", marker], ["pencil", pencil], ["woodcut", woodcut]] as const;
export const valluvar: Film = {
  meta: { title: "Thiruvalluvar", W, H, fps: 30, bpm: 120, durationFrames: SHOTS.length * 15 },
  assets: { images: {} },
  shots: SHOTS.map(([id, draw], i) => ({ id, start: i * 15, end: i * 15 + 15, draw })),
};
// a Scene export for other films (the channel's intro card, etc.)
export const valluvarPortrait = (): { scene: Scene; pose: Pose } => { const p = pose(); return { scene: valluvarScene(p, vCam()), pose: p }; };
