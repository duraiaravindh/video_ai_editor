// SILAPPATIKARAM, SHORT 1: "பதிகம்" (the Prologue): how the epic was born. Ancient MURAL hand: flat
// ochre, terracotta red, leaf green and gold, black ink outlines, an aged-plaster grain and a painted
// border, after the old temple walls. Five silent scene clips for the Shorts pipeline (10 s each).
//   1 verse      Ilango Adigal (saffron, topknot) writing on a palm leaf before a gold sunburst
//   2 hook       the Vengai tree on the hill: a divine chariot comes down in light and rises again with
//                two figures of light; two hill men, seen from behind, look up and point (no detail on
//                the ascending pair: light and ascension only)
//   3 story      the hill men tell Ilango at Kunavayil Kottam; one points back to the far hill
//   4 dialogue   Seethalai Sathanar: "யான் அறிகுவன் அது பட்டது"; Ilango listens and nods
//   5 punchline  Ilango writes; three medallions light in turn: அறம் (scales), கற்பு (lamp), ஊழ்வினை (wheel)
import { Gfx, PENCIL, type Ctx, type Env, type P } from "./core";
import type { Film } from "./film";
import { camera, project, add, mul, sub, dot, mix3, type Camera, type V3 } from "./character/math3";
import type { Pose } from "./character/types";
import { renderMarker } from "./character/render/marker";
import type { Palette } from "./character/render/storybook";
import { VALLUVAR_PALETTE, VDIMS, seated, valluvarRig, valluvarScene } from "./characters/valluvar";
import { reach, stand } from "./character/human/balance";
import { lerpPose, life } from "./tamilKural2Anim";
import { halo } from "./valluvar";
import { S4_MOUTH } from "./lipsync/silambu1_s4";   // made from the finished voice by thirukkural_prod/tools/lipsync.py

const W = 1080, H = 1920, N = 300, LEN = { s1: 540, s2: 300, s3: 540, s4: 300, s5: 300 }, INK = "#1b120c";
const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const ramp = (f: number, a: number, b: number) => ease((f - a) / (b - a));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const memo = <T,>(fn: () => T) => { let v: T | undefined; return () => (v ??= fn()); };
const bump = (f: number, a: number, up: number, hold: number, down: number) => ramp(f, a, a + up) * (1 - ramp(f, a + up + hold, a + up + hold + down));
const addJ = (p: Pose, j: Record<string, number>): Pose => { const o = { ...p.joints }; for (const [k, v] of Object.entries(j)) o[k] = (o[k] ?? 0) + v; return { ...p, joints: o }; };
const withJ = (p: Pose, j: Record<string, number>, e?: Record<string, number>): Pose => ({ ...p, joints: { ...p.joints, ...j }, expression: e ? { ...e } : p.expression });
const cam = (eye: V3, target: V3, f: number, cy = H / 2): Camera => camera(eye, target, f, W / 2, cy);
const scaled = (ctx: Ctx, env: Env) => ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0);
const rnd = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const unit = (v: V3): V3 => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
// a point in a character's own frame (x = the character's LEFT, z = forward), placed at (x, z) turned by yaw
const loc = (x: number, z: number, yaw: number, v: V3): V3 => { const c = Math.cos(yaw * Math.PI / 180), s = Math.sin(yaw * Math.PI / 180); return [x + c * v[0] + s * v[2], v[1], z - s * v[0] + c * v[2]]; };

// ---------------------------------------------------------------- flat mural drawing in projected 3D
const pp = (c: Camera, v: V3): P => { const q = project(c, v); return [q.x, q.y]; };
const NEAR = 0.3;
const clip = (c: Camera, vs: V3[]): V3[] => { const dz = (v: V3) => dot(sub(v, c.eye), c.fwd), out: V3[] = [];
  vs.forEach((a, i) => { const b = vs[(i + 1) % vs.length], ia = dz(a) >= NEAR, ib = dz(b) >= NEAR; if (ia) out.push(a); if (ia !== ib) out.push(mix3(a, b, (NEAR - dz(a)) / (dz(b) - dz(a)))); }); return out; };
const Q = (c: Camera, vs: V3[]): P[] => clip(c, vs).map((v) => pp(c, v));
const path = (ctx: Ctx, pts: P[], closed = true) => { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); if (closed) ctx.closePath(); };
const fill = (ctx: Ctx, pts: P[], col: string, lw = 4) => { if (pts.length < 3) return; path(ctx, pts); ctx.fillStyle = col; ctx.fill(); if (lw > 0) { ctx.lineWidth = lw; ctx.strokeStyle = INK; ctx.lineJoin = "round"; ctx.stroke(); } };
const line = (ctx: Ctx, pts: P[], col = INK, lw = 3) => { if (pts.length < 2) return; path(ctx, pts, false); ctx.lineWidth = lw; ctx.strokeStyle = col; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.stroke(); };
const disc = (ctx: Ctx, x: number, y: number, r: number, col: string, lw = 4) => { ctx.beginPath(); ctx.arc(x, y, Math.max(0.5, r), 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill(); if (lw > 0) { ctx.lineWidth = lw; ctx.strokeStyle = INK; ctx.stroke(); } };

// ---- the mural colours
const M = { red: "#a3301f", red2: "#7c2016", ochre: "#dc9e3a", ochre2: "#b9792a", yellow: "#f3c640", green: "#2f6a40", green2: "#20492c", green3: "#4f8a48", cream: "#f5e5c3", gold: "#f5c542", gold2: "#d29a1c",
  stone: "#c8ae80", stone2: "#9a8158", indigo: "#2c3a62", sky1: "#f6d48a", sky2: "#eca85a", sky3: "#c9622f" };
const base = (o: Partial<Palette>): Palette => ({ ...VALLUVAR_PALETTE, ...o } as Palette);
const PAL = {
  ilango: base({ skin: { base: "#d9955e", shade: "#a8683c" }, cloth: { base: "#f28c28", shade: "#c4611a" }, clothFold: { base: "#b5521a", shade: "#8c3c10" } }),
  sathan: base({ skin: { base: "#c98657", shade: "#9a6238" }, hair: { base: "#d6d1c7", shade: "#a29b8f" }, beard: { base: "#e4dfd5", shade: "#b0a99d" }, hairLine: { base: "#8d877e", shade: "#6c665e" }, cloth: { base: "#fffdf6", shade: "#dcd4c2" } }),
  kurA: base({ skin: { base: "#97582f", shade: "#6c3b1d" }, cloth: { base: "#4f8a3a", shade: "#35622a" }, clothFold: { base: "#2f5622", shade: "#22401a" } }),
  kurB: base({ skin: { base: "#8a4f2a", shade: "#603519" }, cloth: { base: "#c2562e", shade: "#8f3a1c" }, clothFold: { base: "#7c2c14", shade: "#5c1e0c" } }),
};
type Who = keyof typeof PAL;
const SEAT = 0.3;

// ---- the painted border and the plaster: every scene sits in the same old wall frame
const border = (ctx: Ctx) => {
  const B = 54;
  ctx.fillStyle = M.red2; ctx.fillRect(0, 0, W, B); ctx.fillRect(0, H - B, W, B); ctx.fillRect(0, 0, 16, H); ctx.fillRect(W - 16, 0, 16, H);
  for (const top of [true, false]) {
    const y0 = top ? B : H - B, dir = top ? 1 : -1;
    for (let x = 0; x < W + 40; x += 40) { ctx.beginPath(); ctx.arc(x, y0, 20, top ? 0 : Math.PI, top ? Math.PI : Math.PI * 2); ctx.fillStyle = M.gold; ctx.fill(); ctx.lineWidth = 3; ctx.strokeStyle = INK; ctx.stroke(); disc(ctx, x, y0 + dir * 8, 4.5, M.red, 0); }
    line(ctx, [[0, y0], [W, y0]], INK, 4);
    for (let x = 20; x < W; x += 40) disc(ctx, x, top ? B / 2 : H - B / 2, 6, M.cream, 2.5);
  }
  line(ctx, [[16, B], [16, H - B]], M.gold, 4); line(ctx, [[W - 16, B], [W - 16, H - B]], M.gold, 4);
};
const finish = (ctx: Ctx, env: Env, g: Gfx) => { scaled(ctx, env); border(ctx); g.paper("paper", 0.2); scaled(ctx, env);
  const v = ctx.createRadialGradient(W / 2, H / 2, H * 0.3, W / 2, H / 2, H * 0.75); v.addColorStop(0, "rgba(60,30,10,0)"); v.addColorStop(1, "rgba(60,30,10,0.28)"); ctx.fillStyle = v; ctx.fillRect(0, 0, W, H); };

// ---- landscape pieces (screen space)
const hill = (ctx: Ctx, y: number, amp: number, k: number, ph: number, col: string, lw = 4) => {
  const pts: P[] = []; for (let x = -20; x <= W + 20; x += 12) pts.push([x, y - amp * (0.6 * Math.sin(x * k + ph) + 0.4 * Math.sin(x * k * 2.3 + ph * 1.7))]);
  fill(ctx, [...pts, [W + 20, H + 20], [-20, H + 20]], col, lw);
};
const cloud = (ctx: Ctx, x: number, y: number, s: number) => {
  ctx.beginPath(); ctx.moveTo(x - 1.1 * s, y);
  [[-0.7, -0.1, 0.42], [-0.2, -0.32, 0.5], [0.35, -0.2, 0.46], [0.8, -0.02, 0.34]].forEach(([dx, dy, r]) => ctx.arc(x + dx * s, y + dy * s, r * s, Math.PI, 0));
  ctx.lineTo(x + 1.1 * s, y); ctx.closePath(); ctx.fillStyle = M.cream; ctx.fill(); ctx.lineWidth = 3.5; ctx.strokeStyle = INK; ctx.stroke();
  for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.arc(x + (-0.6 + i * 0.55) * s, y - 0.12 * s, 0.13 * s, Math.PI * 0.2, Math.PI * 1.6); ctx.lineWidth = 2.5; ctx.stroke(); }   // the mural curl
};
// the Vengai tree: dark trunk, a round green crown starred with its golden blossom
const vengai = (ctx: Ctx, x: number, y: number, s: number, f: number, glow = 0) => {
  if (glow > 0) { const g = ctx.createRadialGradient(x, y - 0.8 * s, 0, x, y - 0.8 * s, 1.6 * s); g.addColorStop(0, `rgba(255,236,160,${0.85 * glow})`); g.addColorStop(1, "rgba(255,236,160,0)"); ctx.fillStyle = g; ctx.fillRect(x - 2 * s, y - 2.6 * s, 4 * s, 3 * s); }
  fill(ctx, [[x - 0.1 * s, y], [x + 0.1 * s, y], [x + 0.06 * s, y - 0.55 * s], [x - 0.05 * s, y - 0.55 * s]], "#5a3218", 4);
  [[-0.35, -0.85], [0.38, -0.9], [0.02, -1.05]].forEach(([dx, dy]) => line(ctx, [[x, y - 0.5 * s], [x + dx * s, y + dy * s]], "#5a3218", 0.06 * s));
  const sway = Math.sin(f / 45) * 0.015 * s;
  [[-0.55, -0.9, 0.36], [0.55, -0.92, 0.36], [-0.25, -1.2, 0.4], [0.28, -1.22, 0.4], [0, -0.92, 0.42], [0, -1.42, 0.32]].forEach(([dx, dy, r], i) => disc(ctx, x + dx * s + sway, y + dy * s, r * s, i % 2 ? M.green : M.green3, 4));
  for (let i = 0; i < 46; i++) { const a = rnd(i) * Math.PI * 2, rr = Math.sqrt(rnd(i + 99)) * 0.78 * s; disc(ctx, x + Math.cos(a) * rr * 1.05 + sway, y - 1.1 * s + Math.sin(a) * rr * 0.62, 0.035 * s, M.yellow, 1.5); }
};
// a stone platform (box) in world space
const box = (ctx: Ctx, c: Camera, x0: number, x1: number, z0: number, z1: number, y: number, top: string, front: string, side: string) => {
  const sideX = c.eye[0] < x0 ? x0 : c.eye[0] > x1 ? x1 : null;
  if (sideX !== null) fill(ctx, Q(c, [[sideX, 0, z0], [sideX, 0, z1], [sideX, y, z1], [sideX, y, z0]]), side, 4);
  fill(ctx, Q(c, [[x0, 0, z1], [x1, 0, z1], [x1, y, z1], [x0, y, z1]]), front, 4);
  fill(ctx, Q(c, [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]]), top, 4);
  line(ctx, Q(c, [[x0, y * 0.72, z1 + 0.003], [x1, y * 0.72, z1 + 0.003]]).slice(0, 2), M.stone2, 3);
};

// ---- the people. Every one is the seated/standing adult rig in the mural hand; only the cloth changes.
const draw = (g: Gfx, c: Camera, cast: { who: Who; pose: Pose }[], weight = 1.2) =>
  [...cast].sort((a, b) => dot(sub(a.pose.root, c.eye), c.fwd) < dot(sub(b.pose.root, c.eye), c.fwd) ? 1 : -1).forEach((a) => renderMarker(g, valluvarScene(a.pose, c), PAL[a.who], { weight }));
const standV = (x: number, z: number, yaw: number, joints: Record<string, number> = {}, face: Record<string, number> = {}, hands: Pose["hands"] = { L: "relaxed", R: "relaxed" }): Pose => {
  const D = VDIMS, at: V3 = [x, 0, z];
  const p: Pose = { root: [x, D.root, z], yaw, joints: { shoulderRaiseL: 7, shoulderRaiseR: 7, shoulderSwingL: 12, shoulderSwingR: 12, elbowL: 12, elbowR: 12, ...joints }, expression: face, hands, plant: false };
  return stand(D, p, { L: add(at, sub(loc(0, 0, yaw, [0.11, D.ankleH, 0]), [0, 0, 0])), R: add(at, loc(0, 0, yaw, [-0.11, D.ankleH, 0.02])) }, [x, z + 0.02], {});
};
const reachV = (p: Pose, s: "L" | "R", target: V3, seed: Record<string, number> = {}): Pose => { let q = { ...p, joints: { ...p.joints, ...seed } }; for (let k = 0; k < 2; k++) q = reach(VDIMS, q, s, target); return q; };
const palmOf = (p: Pose, s: "L" | "R"): V3 => { const f = valluvarRig(p).hand[s]; return add(f.p, [-f.R[1] * 0.07, -f.R[4] * 0.07, -f.R[7] * 0.07]); };
const shadow = (ctx: Ctx, c: Camera, x: number, z: number, r: number) => { const pts = Array.from({ length: 24 }, (_, i) => { const a = (i / 24) * Math.PI * 2; return pp(c, [x + Math.cos(a) * r, 0.002, z + Math.sin(a) * r * 0.7]); }); ctx.save(); path(ctx, pts); ctx.fillStyle = "rgba(60,30,10,0.28)"; ctx.fill(); ctx.restore(); };

// ---- Ilango writing (scenes 1 and 5): the leaf in his left hand across his lap, the stylus running along it
const leafFrame = memo(() => {
  let p = seated({ seat: SEAT, yaw: 4, joints: { headNod: 16, neckBend: 8, spineBend: 9 }, face: { smile: 0.15, lidUpper: 0.45, lookY: -0.8 }, hands: { L: "grip", R: "grip" } });
  for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingL: 45, elbowL: 95 } }, "L", [0.17, SEAT + 0.4, 0.36]);
  const a = palmOf(p, "L"), d = unit([-1, 0.1, 0.12]);
  return { base: p, at: (t: number): V3 => add(a, mul(d, 0.03 + 0.25 * t)) };
});
const TS = [0.1, 0.4, 0.7, 1.0];
const writeKeys = memo(() => TS.map((t) => { const L = leafFrame(); let p = L.base; const tip = L.at(t); for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingR: 40, elbowR: 90 } }, "R", add(tip, [-0.05, 0.13, 0.05])); return p; }));
const writeT = (f: number) => { const ph = f % 80; return ph < 68 ? 0.1 + 0.9 * (ph / 68) : 1 - 0.9 * ((ph - 68) / 12); };
const writePose = (t: number): Pose => { const ks = writeKeys(), u = Math.max(0, Math.min(0.999, (t - 0.1) / 0.9)) * 3, i = Math.floor(u); return lerpPose(ks[i], ks[i + 1], u - i); };
const leafAndStylus = (ctx: Ctx, c: Camera, f: number, t: number) => {
  const L = leafFrame(), u: V3 = [0, 0.35, 0.94];
  fill(ctx, [add(L.at(-0.08), mul(u, -0.028)), add(L.at(1.08), mul(u, -0.028)), add(L.at(1.08), mul(u, 0.028)), add(L.at(-0.08), mul(u, 0.028))].map((v) => pp(c, v)), "#f2cf6a", 3.5);
  const row = Math.floor(f / 80) % 3, rows = [0.014, 0, -0.014];
  for (let r = 0; r <= row; r++) { const end = r < row ? 1 : (f % 80 < 68 ? t : 1); if (end <= 0.1) continue; const pts: P[] = []; for (let s = 0.1; s <= end; s += 0.02) pts.push(pp(c, add(add(L.at(s), mul(u, rows[r])), [0, 0.004 * Math.sin(s * 60), 0]))); line(ctx, pts, "#5a1a10", 2.2); }
  const tip = add(L.at(t), mul(u, rows[row])); line(ctx, [pp(c, add(tip, [-0.05, 0.14, 0.06])), pp(c, tip)], "#2f2a28", 7);
};
const sunburst = (ctx: Ctx, x: number, y: number, r: number, f: number) => {
  const pulse = 1 + 0.035 * Math.sin(f / 12);
  for (let i = 0; i < 24; i++) { const a = (i / 24) * Math.PI * 2 + f / 160, a2 = a + Math.PI / 24, R = r * (i % 2 ? 2.2 : 2.6) * pulse;
    fill(ctx, [[x + Math.cos(a - 0.06) * r * 1.3, y + Math.sin(a - 0.06) * r * 1.3], [x + Math.cos(a) * R, y + Math.sin(a) * R], [x + Math.cos(a2 - 0.07) * r * 1.3, y + Math.sin(a2 - 0.07) * r * 1.3]], i % 2 ? M.ochre : M.gold, 3); }
  disc(ctx, x, y, r * 1.32 * pulse, M.gold, 5); disc(ctx, x, y, r * 1.12 * pulse, M.yellow, 3);
  for (let i = 0; i < 16; i++) { const a = (i / 16) * Math.PI * 2; disc(ctx, x + Math.cos(a) * r * 1.22 * pulse, y + Math.sin(a) * r * 1.22 * pulse, r * 0.05, M.red, 2); }
};

// ================================================================ 1: the verse, Ilango writing
const s1 = (ctx: Ctx, f: number, env: Env) => {
  const c = cam([0, 1.2, 5.6], [0, 0.8, 0], lerp(3900, 4250, ease(f / LEN.s1)), H * 0.5), t = writeT(f), p = life(writePose(t), f, 0.5), hl = halo(c, p);
  scaled(ctx, env); ctx.fillStyle = M.red; ctx.fillRect(0, 0, W, H);
  for (let i = 0; i < 9; i++) { const y = 260 + i * 190; line(ctx, [[0, y], [W, y]], M.red2, 3); }   // faint plaster courses
  sunburst(ctx, hl.x, hl.y, hl.r, f);
  // the lotus seat
  const lp = project(c, [0, SEAT, 0.1]); for (let i = -5; i <= 5; i++) { const x = lp.x + i * lp.s * 0.14; fill(ctx, [[x - lp.s * 0.09, lp.y + lp.s * 0.12], [x, lp.y - lp.s * 0.12], [x + lp.s * 0.09, lp.y + lp.s * 0.12]], i % 2 ? "#e9806a" : "#f3a48a", 3); }
  fill(ctx, [[lp.x - lp.s * 0.85, lp.y + lp.s * 0.1], [lp.x + lp.s * 0.85, lp.y + lp.s * 0.1], [lp.x + lp.s * 0.72, lp.y + lp.s * 0.34], [lp.x - lp.s * 0.72, lp.y + lp.s * 0.34]], M.gold2, 4);
  const g = new Gfx(ctx, env, Math.floor(f / 4), PENCIL); renderMarker(g, valluvarScene(p, c), PAL.ilango, { weight: 1.2 }); scaled(ctx, env);
  leafAndStylus(ctx, c, f, t);
  finish(ctx, env, g);
};

// ================================================================ 2: the hook, the Vengai tree and the chariot of light
const glowFigure = (ctx: Ctx, x: number, y: number, h: number, woman: boolean, a: number) => {
  if (a <= 0) return; ctx.save(); ctx.globalAlpha = a;
  const g = ctx.createRadialGradient(x, y - h * 0.5, 0, x, y - h * 0.5, h * 0.9); g.addColorStop(0, "rgba(255,246,200,0.9)"); g.addColorStop(1, "rgba(255,246,200,0)"); ctx.fillStyle = g; ctx.fillRect(x - h, y - h * 1.4, 2 * h, 1.8 * h);
  ctx.fillStyle = "#fffbea";
  if (woman) { ctx.beginPath(); ctx.moveTo(x + h * 0.02, y - h * 0.9); ctx.quadraticCurveTo(x + h * 0.2, y - h * 0.6, x + h * 0.14, y - h * 0.38); ctx.lineTo(x + h * 0.04, y - h * 0.6); ctx.closePath(); ctx.fill(); }   // the long hair down her back
  ctx.beginPath(); ctx.arc(x, y - h * 0.9, h * 0.085, 0, Math.PI * 2); ctx.fill();
  if (!woman) { ctx.beginPath(); ctx.arc(x, y - h * 1.0, h * 0.045, 0, Math.PI * 2); ctx.fill(); }
  ctx.beginPath(); ctx.moveTo(x - h * 0.12, y - h * 0.78); ctx.lineTo(x + h * 0.12, y - h * 0.78); ctx.quadraticCurveTo(x + h * 0.14, y - h * 0.4, x + h * (woman ? 0.2 : 0.13), y); ctx.lineTo(x - h * (woman ? 0.2 : 0.13), y); ctx.quadraticCurveTo(x - h * 0.14, y - h * 0.4, x - h * 0.12, y - h * 0.78); ctx.fill();
  ctx.restore();
};
const vimana = (ctx: Ctx, x: number, y: number, s: number, f: number, fig: number) => {
  // light falling from it
  const lg = ctx.createLinearGradient(x, y, x, y + 4 * s); lg.addColorStop(0, "rgba(255,240,180,0.55)"); lg.addColorStop(1, "rgba(255,240,180,0)");
  ctx.fillStyle = lg; ctx.beginPath(); ctx.moveTo(x - 0.5 * s, y); ctx.lineTo(x + 0.5 * s, y); ctx.lineTo(x + 1.2 * s, y + 4 * s); ctx.lineTo(x - 1.2 * s, y + 4 * s); ctx.closePath(); ctx.fill();
  for (let i = 0; i < 18; i++) { const a = (i / 18) * Math.PI * 2 + f / 200; line(ctx, [[x + Math.cos(a) * 0.9 * s, y - 0.35 * s + Math.sin(a) * 0.9 * s], [x + Math.cos(a) * 1.5 * s, y - 0.35 * s + Math.sin(a) * 1.5 * s]], "rgba(255,226,130,0.75)", 6); }
  // the lotus under it
  for (let i = -4; i <= 4; i++) { const px = x + i * 0.13 * s; fill(ctx, [[px - 0.1 * s, y + 0.05 * s], [px, y + 0.32 * s - Math.abs(i) * 0.03 * s], [px + 0.1 * s, y + 0.05 * s]], i % 2 ? "#e9806a" : "#f3a48a", 3); }
  fill(ctx, [[x - 0.62 * s, y - 0.05 * s], [x + 0.62 * s, y - 0.05 * s], [x + 0.55 * s, y + 0.08 * s], [x - 0.55 * s, y + 0.08 * s]], M.gold2, 4);
  // pillars, the two of light between them, the domed canopy and its finial
  [-0.5, 0.5].forEach((k) => fill(ctx, [[x + k * s - 0.035 * s, y - 0.05 * s], [x + k * s + 0.035 * s, y - 0.05 * s], [x + k * s + 0.035 * s, y - 0.62 * s], [x + k * s - 0.035 * s, y - 0.62 * s]], M.gold, 3));
  glowFigure(ctx, x - 0.17 * s, y - 0.06 * s, 0.5 * s, false, fig); glowFigure(ctx, x + 0.17 * s, y - 0.06 * s, 0.47 * s, true, fig);
  fill(ctx, [[x - 0.66 * s, y - 0.6 * s], [x + 0.66 * s, y - 0.6 * s], [x + 0.6 * s, y - 0.72 * s], [x - 0.6 * s, y - 0.72 * s]], M.red, 4);
  ctx.beginPath(); ctx.moveTo(x - 0.52 * s, y - 0.72 * s); ctx.quadraticCurveTo(x - 0.5 * s, y - 1.15 * s, x, y - 1.2 * s); ctx.quadraticCurveTo(x + 0.5 * s, y - 1.15 * s, x + 0.52 * s, y - 0.72 * s); ctx.closePath(); ctx.fillStyle = M.gold; ctx.fill(); ctx.lineWidth = 4; ctx.strokeStyle = INK; ctx.stroke();
  [-0.3, 0, 0.3].forEach((k) => line(ctx, [[x + k * s, y - 0.74 * s], [x + k * 0.6 * s, y - 1.12 * s]], M.gold2, 3));
  fill(ctx, [[x - 0.05 * s, y - 1.18 * s], [x + 0.05 * s, y - 1.18 * s], [x, y - 1.38 * s]], M.gold, 3); disc(ctx, x, y - 1.3 * s, 0.05 * s, M.gold, 3);
  [-1, 1].forEach((k) => { const fx = x + k * 0.62 * s, fy = y - 0.72 * s, wv = Math.sin(f / 6 + k) * 0.04 * s; line(ctx, [[fx, fy], [fx, fy - 0.42 * s]], INK, 3); fill(ctx, [[fx, fy - 0.42 * s], [fx + k * 0.22 * s, fy - 0.36 * s + wv], [fx, fy - 0.28 * s]], M.red, 2.5); });
};
const S2: Record<string, () => Pose> = {
  kurA: memo(() => standV(-0.72, 0.1, 172, { headNod: -24, neckBend: -10 }, {}, { L: "relaxed", R: "relaxed" })),
  kurAPoint: memo(() => withJ(reachV(S2.kurA(), "R", [-0.2, 2.55, -0.9], { shoulderRaiseR: 140, shoulderSwingR: 30, elbowR: 15 }), {}, {})),
  kurB: memo(() => standV(0.74, 0.35, 190, { headNod: -20, neckBend: -8, spineBend: -4 }, {}, { L: "grip", R: "relaxed" })),
};
const s2 = (ctx: Ctx, f: number, env: Env) => {
  scaled(ctx, env);
  // the sky in flat painted bands, darkening upward
  const bands = [M.indigo, "#5a3a5e", M.sky3, M.sky2, M.sky1];
  bands.forEach((col, i) => { const y0 = -40 + i * 230; ctx.beginPath(); ctx.moveTo(-10, y0 + 18 * Math.sin(i)); for (let x = 0; x <= W + 10; x += 20) ctx.lineTo(x, y0 + 14 * Math.sin(x / 90 + i * 1.3)); ctx.lineTo(W + 10, H); ctx.lineTo(-10, H); ctx.closePath(); ctx.fillStyle = col; ctx.fill(); });
  for (let i = 0; i < 30; i++) disc(ctx, rnd(i + 7) * W, 70 + rnd(i + 3) * 300, 2 + rnd(i) * 2.5, "#fff3c4", 0);   // stars in the upper dark
  const drift = f * 0.15;
  cloud(ctx, 190 + drift, 610, 90); cloud(ctx, 880 - drift, 470, 74); cloud(ctx, 760 + drift * 0.6, 800, 60);
  // the chariot: comes down to the tree, waits, then rises with the two of light
  const down = ramp(f, 0, 95), up = ramp(f, 165, 290), vy = lerp(lerp(-260, 740, down), 330, up), fig = ramp(f, 120, 160);
  const glow = 0.4 + 0.6 * ramp(f, 60, 110) * (1 - 0.5 * up);
  hill(ctx, 1220, 46, 0.006, 1.2, "#3d7a52", 4);
  // the tree on the near crest, and the light pouring onto it
  vengai(ctx, W / 2, 1270, 300, f, glow);
  vimana(ctx, W / 2, vy, 190, f, fig);
  hill(ctx, 1330, 30, 0.009, 2.6, M.green, 4);
  for (let i = 0; i < 26; i++) { const x = rnd(i + 40) * W, y = 1380 + rnd(i + 60) * 420; line(ctx, [[x, y], [x - 8, y - 22]], M.green2, 3); line(ctx, [[x, y], [x + 7, y - 20]], M.green2, 3); }   // grass tufts
  // the two hill men seen from behind, at the bottom of the frame, looking up
  const c = cam([0, 1.45, 4.6], [0, 1.55, 0], 1500, H * 0.63);
  shadow(ctx, c, -0.72, 0.1, 0.32); shadow(ctx, c, 0.74, 0.35, 0.32);
  const a = lerpPose(S2.kurA(), S2.kurAPoint(), ramp(f, 100, 135));
  const g = new Gfx(ctx, env, Math.floor(f / 4), PENCIL);
  draw(g, c, [{ who: "kurA", pose: life(a, f, 0.7) }, { who: "kurB", pose: life(S2.kurB(), f, 1.9) }], 1.25); scaled(ctx, env);
  // kurB's spear
  const h = palmOf(life(S2.kurB(), f, 1.9), "L"); line(ctx, [pp(c, add(h, [0, -0.95, 0])), pp(c, add(h, [0, 0.95, 0]))], "#5a3218", 9);
  const tip = add(h, [0, 0.95, 0]); fill(ctx, [pp(c, add(tip, [-0.04, 0, 0])), pp(c, add(tip, [0, 0.2, 0])), pp(c, add(tip, [0.04, 0, 0]))], "#cfd2d4", 3);
  finish(ctx, env, g);
};

// ================================================================ the pavilion: Kunavayil Kottam (scenes 3 and 4)
const pavilion = (ctx: Ctx, c: Camera, f: number, treeGlow = 0) => {
  const hz = project(c, [0, 0, -80]).y;
  const bands = [M.sky2, M.sky1, M.cream]; bands.forEach((col, i) => { ctx.fillStyle = col; ctx.fillRect(0, i === 0 ? 0 : hz - 420 + i * 160, W, H); });
  cloud(ctx, 220 + f * 0.1, hz - 300, 70); cloud(ctx, 860 - f * 0.1, hz - 380, 56);
  hill(ctx, hz - 40, 70, 0.005, 0.4, "#5f9460", 4);
  vengai(ctx, W * 0.76, hz - 98, 80, f, treeGlow);   // the far hill with the Vengai tree on it
  hill(ctx, hz + 10, 40, 0.008, 2.1, "#3d7a52", 4);
  // the stone floor of the hall
  const fz0 = -2.6, fz1 = 4;
  fill(ctx, Q(c, [[-5, 0, fz0], [5, 0, fz0], [5, 0, fz1], [-5, 0, fz1]]), M.stone, 4);
  for (let z = fz0 + 0.6; z < fz1; z += 0.6) { const s = clip(c, [[-5, 0, z], [5, 0, z]]); if (s.length >= 2) line(ctx, [pp(c, s[0]), pp(c, s[1])], M.stone2, 2.5); }
  for (let x = -5; x <= 5; x += 0.8) { const s = clip(c, [[x, 0, fz0], [x, 0, fz1]]); if (s.length >= 2) line(ctx, [pp(c, s[0]), pp(c, s[1])], M.stone2, 2.5); }
  fill(ctx, Q(c, [[-5, 0, fz0], [5, 0, fz0], [5, -0.25, fz0], [-5, -0.25, fz0]]), M.stone2, 4);
  // two carved pillars and the beam across the top
  [-2.1, 2.1].forEach((x) => { const z = -2.2, w = 0.18;
    fill(ctx, Q(c, [[x - w, 0, z], [x + w, 0, z], [x + w, 3.4, z], [x - w, 3.4, z]]), M.ochre, 4);
    [0.35, 1.6, 2.9].forEach((y) => fill(ctx, Q(c, [[x - w - 0.04, y, z + 0.01], [x + w + 0.04, y, z + 0.01], [x + w + 0.04, y + 0.22, z + 0.01], [x - w - 0.04, y + 0.22, z + 0.01]]), M.red, 3));
    const m = project(c, [x, 2.3, z]); disc(ctx, m.x, m.y, m.s * 0.09, M.gold, 3); });
  fill(ctx, Q(c, [[-2.5, 3.4, -2.2], [2.5, 3.4, -2.2], [2.5, 3.8, -2.2], [-2.5, 3.8, -2.2]]), M.red2, 4);
};

// ================================================================ 3: the story, the hill men tell Ilango
const ILA3 = { x: -0.5, z: 0.2, yaw: 42 };
const S3: Record<string, () => Pose> = {
  ilango: memo(() => { let p = seated({ x: ILA3.x, z: ILA3.z, yaw: ILA3.yaw, seat: SEAT, joints: { headTilt: 4, neckTwist: 8 }, face: { smile: 0.15, browRaise: 0.35, lookX: 0.5 }, hands: { L: "relaxed", R: "relaxed" } });
    p = reachV(p, "L", loc(ILA3.x, ILA3.z, ILA3.yaw, [0.12, SEAT + 0.24, 0.3]), { shoulderSwingL: 30, elbowL: 70 }); return reachV(p, "R", loc(ILA3.x, ILA3.z, ILA3.yaw, [-0.1, SEAT + 0.26, 0.32]), { shoulderSwingR: 30, elbowR: 70 }); }),
  ilangoLook: memo(() => withJ(S3.ilango(), { neckTwist: -14, headNod: -6 }, { smile: 0.1, browRaise: 0.6, lookX: -0.4, lookY: 0.3 })),
  kurA: memo(() => standV(0.55, -0.25, -58, { headTilt: -3 }, { smile: 0.3, browRaise: 0.6, lookX: -0.3 }, { L: "relaxed", R: "relaxed" })),
  kurAPoint: memo(() => { const p = withJ(reachV(S3.kurA(), "L", [1.3, 2.15, -1.1], { shoulderRaiseL: 100, shoulderSwingL: -10, elbowL: 10 }), { neckTwist: 18 }, { smile: 0.4, browRaise: 0.7, lookX: 0.6 }); return { ...p, hands: { L: "point", R: "relaxed" } }; }),
  kurB: memo(() => standV(1.55, -0.75, -40, { headTilt: 3 }, { smile: 0.2, browRaise: 0.3, lookX: -0.4 }, { L: "grip", R: "relaxed" })),
};
const s3 = (ctx: Ctx, f: number, env: Env) => {
  const c = cam([0.15, 1.3, 6.2], [0.25, 1.0, -0.3], lerp(2150, 2300, ease(f / LEN.s3)), H * 0.56), F = f * N / LEN.s3;   // gestures paced to the scene's length
  scaled(ctx, env); pavilion(ctx, c, f, 0.4 * ramp(F, 50, 80));
  box(ctx, c, ILA3.x - 0.6, ILA3.x + 0.6, ILA3.z - 0.5, ILA3.z + 0.5, SEAT, M.stone, M.stone2, "#7d6844");
  shadow(ctx, c, 0.55, -0.25, 0.3); shadow(ctx, c, 1.55, -0.75, 0.3);
  const a = lerpPose(S3.kurA(), S3.kurAPoint(), ramp(F, 30, 60) * (1 - ramp(F, 200, 235)));
  const il = lerpPose(S3.ilango(), S3.ilangoLook(), ramp(F, 70, 100) * (1 - ramp(F, 210, 245)));
  const g = new Gfx(ctx, env, Math.floor(f / 4), PENCIL);
  const kb = life(S3.kurB(), f, 1.3);
  draw(g, c, [{ who: "ilango", pose: life(il, f, 0.4) }, { who: "kurA", pose: life(a, f, 2.2) }, { who: "kurB", pose: kb }]); scaled(ctx, env);
  const h = palmOf(kb, "L"); line(ctx, [pp(c, add(h, [0, -0.9, 0])), pp(c, add(h, [0, 1.0, 0]))], "#5a3218", 7);
  const tip = add(h, [0, 1.0, 0]); fill(ctx, [pp(c, add(tip, [-0.035, 0, 0])), pp(c, add(tip, [0, 0.18, 0])), pp(c, add(tip, [0.035, 0, 0]))], "#cfd2d4", 3);
  finish(ctx, env, g);
};

// ================================================================ 4: the dialogue, Sathanar speaks
const SAT = { x: 0.5, z: 0.75, yaw: -38 }, ILA4 = { x: -0.62, z: -0.45, yaw: 36 };
const S4: Record<string, () => Pose> = {
  sathan: memo(() => { let p = seated({ x: SAT.x, z: SAT.z, yaw: SAT.yaw, seat: SEAT, joints: { headTilt: -4 }, face: { smile: 0.35, cheek: 0.3, browRaise: 0.4, lookX: -0.4 }, hands: { L: "relaxed", R: "open" } });
    p = reachV(p, "L", loc(SAT.x, SAT.z, SAT.yaw, [0.16, SEAT + 0.26, 0.34]), { shoulderSwingL: 25, elbowL: 60 }); return p; }),
  sathanSpeak: memo(() => withJ(reachV(S4.sathan(), "R", loc(SAT.x, SAT.z, SAT.yaw, [-0.22, SEAT + 0.82, 0.42]), { shoulderSwingR: 60, shoulderRaiseR: 30, elbowR: 100 }), { headNod: -3 }, { smile: 0.5, cheek: 0.4, browRaise: 0.6, lookX: -0.4 })),
  ilango: memo(() => { let p = seated({ x: ILA4.x, z: ILA4.z, yaw: ILA4.yaw, seat: SEAT, joints: { headTilt: 5, spineBend: 6 }, face: { smile: 0.2, browRaise: 0.45, lookX: 0.45 }, hands: { L: "relaxed", R: "relaxed" } });
    p = reachV(p, "L", loc(ILA4.x, ILA4.z, ILA4.yaw, [0.12, SEAT + 0.24, 0.3]), { shoulderSwingL: 30, elbowL: 70 }); return reachV(p, "R", loc(ILA4.x, ILA4.z, ILA4.yaw, [-0.1, SEAT + 0.26, 0.32]), { shoulderSwingR: 30, elbowR: 70 }); }),
};
const lamp = (ctx: Ctx, c: Camera, x: number, z: number, f: number) => {   // the kuthuvilakku: base, stem, oil bowl, five flames
  const b = project(c, [x, 0, z]), s = b.s, P2 = (dx: number, dy: number): P => [b.x + dx * s, b.y - dy * s];
  fill(ctx, [P2(-0.16, 0), P2(0.16, 0), P2(0.1, 0.06), P2(-0.1, 0.06)], M.gold2, 3);
  fill(ctx, [P2(-0.02, 0.06), P2(0.02, 0.06), P2(0.02, 0.62), P2(-0.02, 0.62)], M.gold, 3);
  fill(ctx, [P2(-0.15, 0.62), P2(0.15, 0.62), P2(0.09, 0.69), P2(-0.09, 0.69)], M.gold, 3);
  fill(ctx, [P2(-0.025, 0.69), P2(0.025, 0.69), P2(0, 0.8)], M.gold, 2.5);
  [-0.13, -0.065, 0, 0.065, 0.13].forEach((dx, i) => { const fl = 1 + 0.18 * Math.sin(f * 0.8 + i * 1.7), y0 = 0.64 + (Math.abs(dx) < 0.01 ? 0.02 : 0); fill(ctx, [P2(dx - 0.014, y0), P2(dx + 0.014, y0), P2(dx, y0 + 0.07 * fl)], "#ff9a24", 2); });
  const g = ctx.createRadialGradient(b.x, b.y - 0.68 * s, 0, b.x, b.y - 0.68 * s, 0.5 * s); g.addColorStop(0, "rgba(255,210,110,0.45)"); g.addColorStop(1, "rgba(255,210,110,0)"); ctx.fillStyle = g; ctx.fillRect(b.x - 0.6 * s, b.y - 1.3 * s, 1.2 * s, 1.2 * s);
};
const s4 = (ctx: Ctx, f: number, env: Env) => {
  const c = cam([0.3, 1.25, 5.2], [0.0, 0.8, 0], lerp(2650, 2800, ease(f / N)), H * 0.58);
  scaled(ctx, env); pavilion(ctx, c, f);
  box(ctx, c, ILA4.x - 0.55, ILA4.x + 0.55, ILA4.z - 0.45, ILA4.z + 0.45, SEAT, M.stone, M.stone2, "#7d6844");
  box(ctx, c, SAT.x - 0.55, SAT.x + 0.55, SAT.z - 0.45, SAT.z + 0.45, SEAT, M.stone, M.stone2, "#7d6844");
  lamp(ctx, c, 0.02, -0.25, f);
  const beat = Math.sin(f / 11) * bump(f, 40, 10, 150, 20);
  const sa0 = addJ(lerpPose(S4.sathan(), S4.sathanSpeak(), ramp(f, 8, 32)), { shoulderSwingR: 6 * beat, elbowR: -8 * beat });
  const sa = { ...sa0, expression: { ...sa0.expression, mouthOpen: 0.75 * (S4_MOUTH[f] ?? 0) } };   // lip-sync to his line
  const il = addJ(S4.ilango(), { headNod: 10 * (bump(f, 170, 8, 4, 10) + bump(f, 200, 8, 4, 10)), spineBend: 4 * ramp(f, 60, 140) });
  const g = new Gfx(ctx, env, Math.floor(f / 4), PENCIL);
  draw(g, c, [{ who: "ilango", pose: life(il, f, 0.4) }, { who: "sathan", pose: life(sa, f, 1.7) }]);
  scaled(ctx, env);
  finish(ctx, env, g);
};

// ================================================================ 5: the punchline, the three truths
const medallion = (ctx: Ctx, x: number, y: number, r: number, kind: 0 | 1 | 2, a: number, f: number) => {
  if (a <= 0) return; const s = r * (0.6 + 0.4 * a) * (1 + 0.08 * Math.sin(Math.PI * Math.min(1, a * 1.2)));
  ctx.save(); ctx.globalAlpha = Math.min(1, a * 1.5);
  const g = ctx.createRadialGradient(x, y, 0, x, y, s * 1.8); g.addColorStop(0, "rgba(255,226,130,0.7)"); g.addColorStop(1, "rgba(255,226,130,0)"); ctx.fillStyle = g; ctx.fillRect(x - 2 * s, y - 2 * s, 4 * s, 4 * s);
  disc(ctx, x, y, s, M.gold, 5); disc(ctx, x, y, s * 0.82, M.red, 4);
  for (let i = 0; i < 12; i++) { const t = (i / 12) * Math.PI * 2; disc(ctx, x + Math.cos(t) * s * 0.91, y + Math.sin(t) * s * 0.91, s * 0.04, M.cream, 0); }
  const C = M.cream;
  if (kind === 0) {   // அறம்: the balance
    line(ctx, [[x, y - s * 0.55], [x, y + s * 0.45]], C, s * 0.07); line(ctx, [[x - s * 0.45, y - s * 0.38], [x + s * 0.45, y - s * 0.38]], C, s * 0.07); line(ctx, [[x - s * 0.22, y + s * 0.45], [x + s * 0.22, y + s * 0.45]], C, s * 0.08);
    [-1, 1].forEach((k) => { line(ctx, [[x + k * s * 0.45, y - s * 0.38], [x + k * s * 0.3, y + s * 0.05]], C, s * 0.03); line(ctx, [[x + k * s * 0.45, y - s * 0.38], [x + k * s * 0.6, y + s * 0.05]], C, s * 0.03);
      ctx.beginPath(); ctx.arc(x + k * s * 0.45, y + s * 0.05, s * 0.17, 0, Math.PI); ctx.fillStyle = C; ctx.fill(); });
  } else if (kind === 1) {   // கற்பு: the lamp
    const fl = 1 + 0.1 * Math.sin(f / 5);
    ctx.beginPath(); ctx.moveTo(x - s * 0.45, y + s * 0.12); ctx.quadraticCurveTo(x, y + s * 0.55, x + s * 0.45, y + s * 0.12); ctx.closePath(); ctx.fillStyle = C; ctx.fill();
    fill(ctx, [[x - s * 0.12, y + s * 0.32], [x + s * 0.12, y + s * 0.32], [x + s * 0.2, y + s * 0.55], [x - s * 0.2, y + s * 0.55]], C, 0);
    ctx.beginPath(); ctx.moveTo(x, y - s * 0.55 * fl); ctx.quadraticCurveTo(x + s * 0.2, y - s * 0.1, x, y + s * 0.08); ctx.quadraticCurveTo(x - s * 0.2, y - s * 0.1, x, y - s * 0.55 * fl); ctx.fillStyle = M.yellow; ctx.fill();
  } else {   // ஊழ்வினை: the wheel, turning
    ctx.beginPath(); ctx.arc(x, y, s * 0.5, 0, Math.PI * 2); ctx.lineWidth = s * 0.08; ctx.strokeStyle = C; ctx.stroke(); disc(ctx, x, y, s * 0.1, C, 0);
    for (let i = 0; i < 8; i++) { const t = (i / 8) * Math.PI * 2 + f / 40; line(ctx, [[x + Math.cos(t) * s * 0.1, y + Math.sin(t) * s * 0.1], [x + Math.cos(t) * s * 0.5, y + Math.sin(t) * s * 0.5]], C, s * 0.045); }
  }
  ctx.restore();
};
const s5 = (ctx: Ctx, f: number, env: Env) => {
  const c = cam([0, 1.3, 6.4], [0, 0.95, 0], lerp(3500, 2900, ease(f / N)), H * 0.64), t = writeT(f), p = life(writePose(t), f, 0.5), hl = halo(c, p);
  scaled(ctx, env); ctx.fillStyle = M.green2; ctx.fillRect(0, 0, W, H);
  for (let i = 0; i < 7; i++) { const y = 220 + i * 240; line(ctx, [[0, y], [W, y]], "#1a3d25", 3); }
  // the temple arch (thoranam) behind him
  const ax = W / 2, ay = hl.y + 40, ar = 360;
  ctx.beginPath(); ctx.arc(ax, ay, ar, Math.PI, 0); ctx.lineTo(ax + ar, H); ctx.lineTo(ax - ar, H); ctx.closePath(); ctx.fillStyle = M.ochre; ctx.fill(); ctx.lineWidth = 5; ctx.strokeStyle = INK; ctx.stroke();
  ctx.beginPath(); ctx.arc(ax, ay, ar - 40, Math.PI, 0); ctx.lineTo(ax + ar - 40, H); ctx.lineTo(ax - ar + 40, H); ctx.closePath(); ctx.fillStyle = M.red; ctx.fill(); ctx.stroke();
  for (let i = 0; i <= 14; i++) { const a = Math.PI + (i / 14) * Math.PI; disc(ctx, ax + Math.cos(a) * (ar - 20), ay + Math.sin(a) * (ar - 20), 9, M.gold, 2.5); }
  disc(ctx, hl.x, hl.y, hl.r * 1.2 * (1 + 0.03 * Math.sin(f / 12)), M.gold, 5);
  // the lotus seat and the figure
  const lp = project(c, [0, SEAT, 0.1]); for (let i = -5; i <= 5; i++) { const x = lp.x + i * lp.s * 0.14; fill(ctx, [[x - lp.s * 0.09, lp.y + lp.s * 0.12], [x, lp.y - lp.s * 0.12], [x + lp.s * 0.09, lp.y + lp.s * 0.12]], i % 2 ? "#e9806a" : "#f3a48a", 3); }
  fill(ctx, [[lp.x - lp.s * 0.85, lp.y + lp.s * 0.1], [lp.x + lp.s * 0.85, lp.y + lp.s * 0.1], [lp.x + lp.s * 0.72, lp.y + lp.s * 0.34], [lp.x - lp.s * 0.72, lp.y + lp.s * 0.34]], M.gold2, 4);
  const g = new Gfx(ctx, env, Math.floor(f / 4), PENCIL); renderMarker(g, valluvarScene(p, c), PAL.ilango, { weight: 1.2 }); scaled(ctx, env);
  leafAndStylus(ctx, c, f, t);
  // the three truths light one by one above him, in an arc
  const my = Math.min(hl.y - hl.r * 2.6, 560), R = 112;
  ([[W / 2 - 300, my + 70], [W / 2, my - 20], [W / 2 + 300, my + 70]] as P[]).forEach(([x, y], i) => medallion(ctx, x, y, R, i as 0 | 1 | 2, ramp(f, 40 + i * 60, 60 + i * 60), f));
  finish(ctx, env, g);
};

// scene lengths follow the classical narration (verse and story ~17 s each); cut the MP4 at these
const SCENES = [["s1-verse", s1, LEN.s1], ["s2-hook", s2, LEN.s2], ["s3-story", s3, LEN.s3], ["s4-dialogue", s4, LEN.s4], ["s5-punchline", s5, LEN.s5]] as const;
const STARTS = SCENES.map((_, i) => SCENES.slice(0, i).reduce((t, s) => t + s[2], 0));
export const silambu1: Film = {
  meta: { title: "Silappatikaram 1, the Prologue (mural)", W, H, fps: 30, bpm: 120, durationFrames: SCENES.reduce((t, s) => t + s[2], 0), kind: "story" },
  assets: { images: {} },
  shots: SCENES.map(([id, draw, len], i) => ({ id, start: STARTS[i], end: STARTS[i] + len, draw })),
};
