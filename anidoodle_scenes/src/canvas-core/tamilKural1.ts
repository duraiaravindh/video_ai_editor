// THIRUKKURAL #1 (அகர முதல எழுத்தெல்லாம் ஆதி பகவன் முதற்றே உலகு), MARKER COMIC: the five silent scene
// clips for the Shorts pipeline. 8 s each (240 frames at 30 fps); the pipeline trims each to its beat.
//   1 kural          Thiruvalluvar on his golden platform, writing the kural on a palm leaf; the halo breathes
//   2 hook_line      Arun thrusts a trophy over his head (moving on frame 0), grinning down at us
//   3 story_beat     Arun brags by his desk of trophies and certificates, thumping his chest; Thatha watches,
//                    hands folded, then gives a small knowing shake of the head
//   4 dialogue_line  "No tree grows toward the sky without its roots": Thatha, the courtyard neem behind him,
//                    points DOWN to the roots, then sweeps his hand UP to the sky
//   5 punchline      Thatha's hand on Arun's shoulder; Arun nods, humbled and smiling; the camera pulls back
// Same cast and courtyard as Kural 2 (Velu Thatha, Arun), drawn in the marker-comic hand: flat cels,
// hard shadows, swelling ink. The courtyard here is flat comic paint, not storybook wash.
import { Gfx, PENCIL, type Ctx, type Env, type P, halftone } from "./core";
import type { Film } from "./film";
import { camera, project, add, mul, sub, dot, mix3, type Camera, type V3 } from "./character/math3";
import type { Pose } from "./character/types";
import { renderMarker } from "./character/render/marker";
import { standAt, reachTo, rigOf, tamilScene, type Who } from "./characters/tamil";
import { orientHand, unit, local, sub3, ap, hh, ARUN_AT } from "./tamilKural2";
import { lerpPose, life, K as K2 } from "./tamilKural2Anim";
import { MARKER } from "./tamilStyles";
import { seated, valluvarRig, valluvarScene, VDIMS } from "./characters/valluvar";
import { SEAT, platFaces, halo, MARK_PAL } from "./valluvar";
import { reach } from "./character/human/balance";

const W = 1080, H = 1920, N = 240, INK = "#15122a";
const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const ramp = (f: number, a: number, b: number) => ease((f - a) / (b - a));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const memo = <T,>(fn: () => T) => { let v: T | undefined; return () => (v ??= fn()); };
const bump = (f: number, a: number, up: number, hold: number, down: number) => ramp(f, a, a + up) * (1 - ramp(f, a + up + hold, a + up + hold + down));
const addJ = (p: Pose, j: Record<string, number>): Pose => { const o = { ...p.joints }; for (const [k, v] of Object.entries(j)) o[k] = (o[k] ?? 0) + v; return { ...p, joints: o }; };
const withJ = (p: Pose, j: Record<string, number>, e?: Record<string, number>): Pose => ({ ...p, joints: { ...p.joints, ...j }, expression: e ? { ...e } : p.expression });
const cam = (eye: V3, target: V3, f: number): Camera => camera(eye, target, f, W / 2, H / 2);
const scaled = (ctx: Ctx, env: Env) => ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0);

// ---------------------------------------------------------------- flat comic drawing in projected 3D
const pp = (c: Camera, v: V3): P => { const q = project(c, v); return [q.x, q.y]; };
const NEAR = 0.3;
const clip = (c: Camera, vs: V3[]): V3[] => { const dz = (v: V3) => dot(sub(v, c.eye), c.fwd), out: V3[] = [];
  vs.forEach((a, i) => { const b = vs[(i + 1) % vs.length], ia = dz(a) >= NEAR, ib = dz(b) >= NEAR; if (ia) out.push(a); if (ia !== ib) out.push(mix3(a, b, (NEAR - dz(a)) / (dz(b) - dz(a)))); }); return out; };
const Q = (c: Camera, vs: V3[]): P[] => clip(c, vs).map((v) => pp(c, v));
const path = (ctx: Ctx, pts: P[], closed = true) => { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); if (closed) ctx.closePath(); };
const fill = (ctx: Ctx, pts: P[], col: string, lw = 4) => { if (pts.length < 3) return; path(ctx, pts); ctx.fillStyle = col; ctx.fill(); if (lw > 0) { ctx.lineWidth = lw; ctx.strokeStyle = INK; ctx.lineJoin = "round"; ctx.stroke(); } };
const line = (ctx: Ctx, pts: P[], col = INK, lw = 3) => { if (pts.length < 2) return; path(ctx, pts, false); ctx.lineWidth = lw; ctx.strokeStyle = col; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.stroke(); };
const dots = (ctx: Ctx, pts: P[], col: string, gap: number, dens: (x: number, y: number) => number) => {
  if (pts.length < 3) return; ctx.save(); path(ctx, pts); ctx.clip(); const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  ctx.fillStyle = col; ctx.beginPath(); halftone({ x0: Math.max(-50, Math.min(...xs)), y0: Math.max(-50, Math.min(...ys)), x1: Math.min(W + 50, Math.max(...xs)), y1: Math.min(H + 50, Math.max(...ys)) }, gap, 45, dens).forEach(([x, y, r]) => { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, Math.PI * 2); }); ctx.fill(); ctx.restore(); };

// a gold cup: base on the floor point (x, y), k px per metre, h metres tall
const trophy = (ctx: Ctx, x: number, y: number, k: number, h: number) => {
  const u = h * k, gold = "#ffc933", dark = "#d18f00";
  fill(ctx, [[x - 0.3 * u, y], [x + 0.3 * u, y], [x + 0.26 * u, y - 0.12 * u], [x - 0.26 * u, y - 0.12 * u]], dark, 3);
  fill(ctx, [[x - 0.06 * u, y - 0.12 * u], [x + 0.06 * u, y - 0.12 * u], [x + 0.05 * u, y - 0.38 * u], [x - 0.05 * u, y - 0.38 * u]], gold, 3);
  ctx.beginPath(); ctx.moveTo(x - 0.32 * u, y - u); ctx.lineTo(x + 0.32 * u, y - u); ctx.quadraticCurveTo(x + 0.3 * u, y - 0.42 * u, x, y - 0.38 * u); ctx.quadraticCurveTo(x - 0.3 * u, y - 0.42 * u, x - 0.32 * u, y - u); ctx.closePath();
  ctx.fillStyle = gold; ctx.fill(); ctx.lineWidth = 3.5; ctx.strokeStyle = INK; ctx.stroke();
  [-1, 1].forEach((s) => { ctx.beginPath(); ctx.arc(x + s * 0.34 * u, y - 0.8 * u, 0.13 * u, s > 0 ? -Math.PI / 2 : Math.PI / 2, s > 0 ? Math.PI / 2 : (3 * Math.PI) / 2); ctx.lineWidth = Math.max(3, 0.05 * u); ctx.strokeStyle = dark; ctx.stroke(); });
  line(ctx, [[x - 0.18 * u, y - 0.92 * u], [x - 0.12 * u, y - 0.55 * u]], "#fff3b0", Math.max(2, 0.05 * u));
};

// ---- the courtyard (metres; x to camera-right, z toward the camera)
const WALL_Z = -2.6, EAVE_Y = 2.8, WIN = { x0: -1.5, x1: -0.92, y0: 0.95, y1: 2.0 }, DOOR = { x0: -0.75, x1: 0.35, y1: 2.35 };
const TABLE = { x0: -1.42, x1: -0.92, z0: -2.35, z1: -2.0, y: 0.42 }, DESK = { x0: 0.86, x1: 1.7, z0: -0.6, z1: -0.08, y: 0.76 };
const drawRoom = (ctx: Ctx, c: Camera, f: number) => {
  const X0 = -4, X1 = 4, FZ = 3.5;
  ctx.fillStyle = "#8fd0ea"; ctx.fillRect(0, 0, W, H);
  // the courtyard seen through the doorway: ground, the neem tree with its roots
  const door = Q(c, [[DOOR.x0, 0, WALL_Z], [DOOR.x1, 0, WALL_Z], [DOOR.x1, DOOR.y1, WALL_Z], [DOOR.x0, DOOR.y1, WALL_Z]]);
  ctx.save(); path(ctx, door); ctx.clip();
  ctx.fillStyle = "#9fdcf0"; ctx.fillRect(0, 0, W, H);
  fill(ctx, Q(c, [[-4, 0, WALL_Z], [4, 0, WALL_Z], [4, 0, -7], [-4, 0, -7]]), "#d7b06a", 0);
  const TZ = -4.4, tk = project(c, [-0.2, 0, TZ]).s;
  fill(ctx, Q(c, [[-0.38, 0, TZ], [-0.02, 0, TZ], [-0.08, 2.0, TZ], [-0.3, 2.0, TZ]]), "#7a4a24", 4);
  [[-0.2, 1.7, -0.75, 2.3], [-0.2, 1.8, 0.45, 2.5]].forEach(([x0, y0, x1, y1]) => line(ctx, [pp(c, [x0, y0, TZ]), pp(c, [x1, y1, TZ])], "#7a4a24", 0.11 * tk));
  // the ROOTS, spread over the ground at the trunk's foot (the dialogue's image)
  [[-0.38, -0.9, 0.5], [-0.3, -0.75, 0.9], [-0.05, 0.35, 0.8], [0.0, 0.6, 0.35], [-0.2, -0.25, 1.0]].forEach(([x0, x1, dzz], i) => line(ctx, [pp(c, [x0, 0.02, TZ]), pp(c, [(x0 + x1) / 2, 0.01, TZ + dzz * 0.6]), pp(c, [x1, 0, TZ + dzz])], "#6b3e1f", Math.max(4, (0.07 - i * 0.008) * tk)));
  const sway = Math.sin(f / 40) * 0.03;
  [[-0.7, 2.35], [0.35, 2.4], [-0.2, 2.75], [0.75, 2.05], [-1.05, 2.0], [0.15, 2.2]].forEach(([x, y], i) => { const q = project(c, [x + sway, y, TZ]); ctx.beginPath(); ctx.arc(q.x, q.y, q.s * (0.55 - (i % 3) * 0.06), 0, Math.PI * 2); ctx.fillStyle = i % 2 ? "#3f8f3a" : "#4fa646"; ctx.fill(); ctx.lineWidth = 4; ctx.strokeStyle = INK; ctx.stroke(); });
  ctx.restore();
  // back wall around the doorway (a ring polygon via even-odd), with halftone
  const wall = Q(c, [[X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, EAVE_Y, WALL_Z], [X0, EAVE_Y, WALL_Z]]);
  ctx.save(); ctx.beginPath(); [wall, door].forEach((pts) => { pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); }); ctx.fillStyle = "#f6dca2"; ctx.fill("evenodd"); ctx.clip("evenodd");
  ctx.fillStyle = "#ebc77f"; ctx.beginPath(); halftone({ x0: 0, y0: 0, x1: W, y1: H }, 16, 45, (_x, y) => 0.12 + 0.25 * (y / H)).forEach(([x, y, r]) => { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, Math.PI * 2); }); ctx.fill(); ctx.restore();
  // the door frame: two posts and a lintel
  [[DOOR.x0 - 0.1, DOOR.x0], [DOOR.x1, DOOR.x1 + 0.1]].forEach(([a, b]) => fill(ctx, Q(c, [[a, 0, WALL_Z + 0.02], [b, 0, WALL_Z + 0.02], [b, DOOR.y1, WALL_Z + 0.02], [a, DOOR.y1, WALL_Z + 0.02]]), "#8a5530", 4));
  fill(ctx, Q(c, [[DOOR.x0 - 0.14, DOOR.y1, WALL_Z + 0.03], [DOOR.x1 + 0.14, DOOR.y1, WALL_Z + 0.03], [DOOR.x1 + 0.14, DOOR.y1 + 0.14, WALL_Z + 0.03], [DOOR.x0 - 0.14, DOOR.y1 + 0.14, WALL_Z + 0.03]]), "#6b3e1f", 4);
  // floor, skirting, tile lines
  fill(ctx, Q(c, [[X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, 0, FZ], [X0, 0, FZ]]), "#c8553d", 0);
  dots(ctx, Q(c, [[X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, 0, FZ], [X0, 0, FZ]]), "#b04632", 14, () => 0.3);
  for (let z = WALL_Z + 0.5; z < FZ; z += 0.5) line(ctx, Q(c, [[-4, 0, z], [4, 0, z]]).slice(0, 2), "#9a3a28", 2);
  for (let x = -4; x <= 4; x += 0.5) { const s = clip(c, [[x, 0, WALL_Z], [x, 0, FZ]]); if (s.length >= 2) line(ctx, [pp(c, s[0]), pp(c, s[1])], "#9a3a28", 2); }
  fill(ctx, Q(c, [[X0, 0, WALL_Z + 0.01], [X1, 0, WALL_Z + 0.01], [X1, 0.14, WALL_Z + 0.01], [X0, 0.14, WALL_Z + 0.01]]), "#9a3a28", 3);
  // the tiled eave and its beam
  fill(ctx, Q(c, [[X0, EAVE_Y, WALL_Z], [X1, EAVE_Y, WALL_Z], [X1, EAVE_Y - 0.3, -1.9], [X0, EAVE_Y - 0.3, -1.9]]), "#d0613d", 4);
  for (let x = -4; x <= 4; x += 0.22) line(ctx, [pp(c, [x, EAVE_Y, WALL_Z]), pp(c, [x, EAVE_Y - 0.3, -1.9])], "#8a3020", 2.5);
  fill(ctx, Q(c, [[X0, EAVE_Y - 0.42, -1.9], [X1, EAVE_Y - 0.42, -1.9], [X1, EAVE_Y - 0.3, -1.9], [X0, EAVE_Y - 0.3, -1.9]]), "#6b3e1f", 4);
  // the lattice window
  fill(ctx, Q(c, [[WIN.x0 - 0.09, WIN.y0 - 0.09, WALL_Z + 0.01], [WIN.x1 + 0.09, WIN.y0 - 0.09, WALL_Z + 0.01], [WIN.x1 + 0.09, WIN.y1 + 0.09, WALL_Z + 0.01], [WIN.x0 - 0.09, WIN.y1 + 0.09, WALL_Z + 0.01]]), "#8a5530", 4);
  const wp = Q(c, [[WIN.x0, WIN.y0, WALL_Z + 0.02], [WIN.x1, WIN.y0, WALL_Z + 0.02], [WIN.x1, WIN.y1, WALL_Z + 0.02], [WIN.x0, WIN.y1, WALL_Z + 0.02]]); fill(ctx, wp, "#fff2c8", 4);
  if (wp.length > 2) { ctx.save(); path(ctx, wp); ctx.clip(); for (let t = -1.2; t <= 1.2; t += 0.12) { line(ctx, [pp(c, [WIN.x0 + t, WIN.y0, WALL_Z + 0.03]), pp(c, [WIN.x0 + t + 1.1, WIN.y1 + 0.05, WALL_Z + 0.03])], "#6b3e1f", 5); line(ctx, [pp(c, [WIN.x1 - t, WIN.y0, WALL_Z + 0.03]), pp(c, [WIN.x1 - t - 1.1, WIN.y1 + 0.05, WALL_Z + 0.03])], "#6b3e1f", 5); } ctx.restore(); }
  // the low table, the brass lamp (its flame flickers) and two steel tumblers
  fill(ctx, Q(c, [[TABLE.x0, TABLE.y, TABLE.z0], [TABLE.x1, TABLE.y, TABLE.z0], [TABLE.x1, TABLE.y, TABLE.z1], [TABLE.x0, TABLE.y, TABLE.z1]]), "#a0602f", 4);
  fill(ctx, Q(c, [[TABLE.x0, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y - 0.06, TABLE.z1], [TABLE.x0, TABLE.y - 0.06, TABLE.z1]]), "#7a4a24", 4);
  [TABLE.x0 + 0.04, TABLE.x1 - 0.04].forEach((x) => line(ctx, [pp(c, [x, TABLE.y - 0.06, TABLE.z1 - 0.02]), pp(c, [x, 0, TABLE.z1 - 0.02])], "#5a3418", 5));
  const L0 = project(c, [-1.25, TABLE.y, -2.18]), s = L0.s, lp = (x: number, y: number): P => [L0.x + x * s, L0.y - y * s];
  fill(ctx, [lp(-0.09, 0), lp(0.09, 0), lp(0.06, 0.04), lp(-0.06, 0.04)], "#e0a020", 3); fill(ctx, [lp(-0.014, 0.04), lp(0.014, 0.04), lp(0.014, 0.42), lp(-0.014, 0.42)], "#ffc933", 3);
  fill(ctx, [lp(-0.095, 0.42), lp(0.095, 0.42), lp(0.06, 0.47), lp(-0.06, 0.47)], "#ffc933", 3);
  [-0.08, 0.08].forEach((x, i) => { const fl = 1 + 0.15 * Math.sin(f * 0.9 + i * 2); fill(ctx, [lp(x - 0.012, 0.47), lp(x + 0.012, 0.47), lp(x, 0.47 + 0.05 * fl)], "#ff8a1f", 2); });
  [[-0.98, -2.1], [-1.06, -2.24]].forEach(([x, z]) => { const b = project(c, [x, TABLE.y, z]); fill(ctx, [[b.x - 0.03 * b.s, b.y], [b.x + 0.03 * b.s, b.y], [b.x + 0.035 * b.s, b.y - 0.11 * b.s], [b.x - 0.035 * b.s, b.y - 0.11 * b.s]], "#dfe5ea", 3); });
  // the desk of ACHIEVEMENTS: two trophies, two framed certificates, an open notebook
  fill(ctx, Q(c, [[DESK.x0, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z1], [DESK.x0, DESK.y, DESK.z1]]), "#b06a35", 4);
  fill(ctx, Q(c, [[DESK.x0, DESK.y, DESK.z1], [DESK.x1, DESK.y, DESK.z1], [DESK.x1, DESK.y - 0.14, DESK.z1], [DESK.x0, DESK.y - 0.14, DESK.z1]]), "#7a4a24", 4);
  [DESK.x0 + 0.04, DESK.x1 - 0.06].forEach((x) => fill(ctx, Q(c, [[x, DESK.y - 0.14, DESK.z1 - 0.02], [x + 0.05, DESK.y - 0.14, DESK.z1 - 0.02], [x + 0.05, 0, DESK.z1 - 0.02], [x, 0, DESK.z1 - 0.02]]), "#6b3e1f", 3));
  [[1.36, 1.6, -0.52, -0.46], [1.12, 1.34, -0.56, -0.5]].forEach(([x0, x1, z0, z1]) => { const fr = Q(c, [[x0, DESK.y, z1], [x1, DESK.y, z1], [x1, DESK.y + 0.24, z0], [x0, DESK.y + 0.24, z0]]); fill(ctx, fr, "#c9a03a", 4);
    fill(ctx, Q(c, [[x0 + 0.025, DESK.y + 0.025, z1 - 0.003], [x1 - 0.025, DESK.y + 0.025, z1 - 0.003], [x1 - 0.025, DESK.y + 0.215, z0 - 0.003], [x0 + 0.025, DESK.y + 0.215, z0 - 0.003]]), "#fff7e0", 2);
    [0.09, 0.14].forEach((y) => line(ctx, [pp(c, [x0 + 0.05, DESK.y + y, (z0 + z1) / 2 - 0.004]), pp(c, [x1 - 0.05, DESK.y + y, (z0 + z1) / 2 - 0.004])], "#b04632", 2)); });
  fill(ctx, Q(c, [[0.94, DESK.y + 0.002, -0.26], [1.2, DESK.y + 0.002, -0.26], [1.2, DESK.y + 0.002, -0.12], [0.94, DESK.y + 0.002, -0.12]]), "#ffffff", 3);
  line(ctx, [pp(c, [1.07, DESK.y + 0.003, -0.26]), pp(c, [1.07, DESK.y + 0.003, -0.12])], INK, 2);
  [[1.0, -0.38, 0.3], [1.24, -0.3, 0.22]].forEach(([x, z, h]) => { const b = project(c, [x, DESK.y, z]); trophy(ctx, b.x, b.y, b.s, h); });
};

// ---- key poses
const VA: [number, number] = [0.08, 0.24];
const SMUG = { smile: 0.8, cheek: 0.55, lidLower: 0.5, lidUpper: 0.2, browRaise: 0.6 };
const hipPt = (who: Who, p: Pose, s: "L" | "R"): V3 => { const r = rigOf(who, p), k = s === "L" ? 1 : -1; return ap(r.pelvis as never, [k * 0.76 * hh(who), 0.24 * hh(who), -0.02 * hh(who)]); };
const palm = (who: Who, p: Pose, s: "L" | "R"): V3 => { const f = rigOf(who, p).hand[s]; return add(f.p, [-f.R[1] * 0.07, -f.R[4] * 0.07, -f.R[7] * 0.07]); };
const K: Record<string, () => Pose> = {
  // 2: the trophy
  arunDown: memo(() => { const a = standAt({ who: "arun", at: ARUN_AT, yaw: -6, joints: { headNod: -2 }, face: { smile: 0.4, browRaise: 0.3 }, hands: { L: { relaxed: 0.6, fist: 0.4 }, R: "grip" } });
    return reachTo("arun", a, "L", hipPt("arun", a, "L"), { shoulderSwingL: -12, shoulderRaiseL: 40, elbowL: 95, wristFlexL: 10, pronationL: 40, shoulderTwistL: 20 }, { shoulderSwingL: -12 }); }),
  arunUp: memo(() => { let a = K.arunDown(); a = reachTo("arun", { ...a, joints: { ...a.joints, shoulderRaiseR: 150, shoulderSwingR: 20, elbowR: 30 } }, "R", local(ARUN_AT, -6, [-0.2, 2.0, 0.12]));
    return withJ(a, { headNod: -10, neckBend: -5, spineBend: -5, headTilt: -6 }, { ...SMUG, lookY: 0.2 }); }),
  // 3: the brag
  arunBrag: memo(() => { let a = standAt({ who: "arun", at: ARUN_AT, yaw: -20, joints: { headNod: -9, spineBend: -5, headTilt: -5 }, face: { ...SMUG, lookX: -0.5 }, hands: { L: "open", R: "fist" } });
    a = reachTo("arun", a, "L", local(ARUN_AT, -20, [0.42, 1.08, 0.22]), { shoulderSwingL: 30, shoulderRaiseL: 55, elbowL: 40 });
    a = orientHand("arun", a, "L", unit(sub3(local(ARUN_AT, -20, [1, 0.1, 0.2]), local(ARUN_AT, -20, [0, 0, 0]))), [0, 1, 0]);
    const r = rigOf("arun", a); return reachTo("arun", a, "R", ap(r.chest as never, [-0.18 * hh("arun"), 0.7 * hh("arun"), 0.75 * hh("arun")]), { shoulderSwingR: 45, shoulderRaiseR: 25, elbowR: 120 }); }),
  arunThump: memo(() => { const a = K.arunBrag(), r = rigOf("arun", a); return reachTo("arun", a, "R", ap(r.chest as never, [-0.18 * hh("arun"), 0.68 * hh("arun"), 0.45 * hh("arun")])); }),
  veluWatch: memo(() => { let v = standAt({ who: "velu", at: VA, yaw: 32, joints: { headTilt: 8, headNod: 4 }, face: { smile: 0.35, cheek: 0.3, browRaise: 0.45, lidLower: 0.3, lookX: -0.5 }, hands: { L: "relaxed", R: "relaxed" } });
    const r = rigOf("velu", v);   // hands folded in front at the waist
    v = reachTo("velu", v, "L", ap(r.pelvis as never, [-0.08 * hh("velu"), 0.35 * hh("velu"), 0.7 * hh("velu")]), { shoulderSwingL: 30, elbowL: 80 });
    return reachTo("velu", v, "R", ap(r.pelvis as never, [0.1 * hh("velu"), 0.4 * hh("velu"), 0.72 * hh("velu")]), { shoulderSwingR: 30, elbowR: 80 }); }),
  // 4: roots, then sky
  veluSpeak: memo(() => standAt({ who: "velu", at: VA, yaw: 18, joints: { headTilt: 5 }, face: { smile: 0.55, cheek: 0.4, browRaise: 0.3, lookX: 0.4 }, hands: { L: "relaxed", R: "point" } })),
  veluRoots: memo(() => { let v = reachTo("velu", K.veluSpeak(), "R", local(VA, 18, [-0.3, 0.78, 0.32]), { shoulderSwingR: 40, shoulderRaiseR: 25, elbowR: 30 }); v = orientHand("velu", v, "R", unit([-0.2, -1, 0.3]), unit([0, 0, 1]));
    return withJ(v, { headNod: 14, neckBend: 6 }, { smile: 0.5, browRaise: 0.35, lookY: -0.6, lookX: -0.2 }); }),
  veluSky: memo(() => { let v = reachTo("velu", K.veluSpeak(), "R", local(VA, 18, [-0.3, 1.6, 0.42]), { shoulderSwingR: 85, shoulderRaiseR: 25, elbowR: 70 }); v = orientHand("velu", v, "R", unit([0, 1, 0.1]), unit([0, 0, 1]));
    return withJ(v, { headNod: -12, neckBend: -6 }, { smile: 0.75, cheek: 0.5, browRaise: 0.6, lookY: 0.7, lookX: -0.1 }); }),
  // 5: the nod
  arunHumble: memo(() => withJ(K2.arunListen(), { headNod: 14, neckBend: 4 }, { smile: 0.5, cheek: 0.35, lidUpper: 0.4, browSad: 0.25, lookX: -0.5, lookY: -0.2 })),
  veluHand: memo(() => { const r = K2.veluRest().joints, j: Record<string, number> = {}; ["shoulderRaiseR", "shoulderSwingR", "shoulderTwistR", "elbowR", "pronationR", "wristFlexR", "wristDevR"].forEach((k) => (j[k] = r[k] ?? 0)); const v = withJ(K2.veluTalkA(), j, { smile: 0.85, cheek: 0.6, lidLower: 0.45, lookX: -0.4 }); return { ...v, hands: { ...v.hands, R: "relaxed" } }; }),   // the free hand at his side
};

// ---- Thiruvalluvar writing: the leaf in his left hand across his lap, the stylus point running along it
const leafFrame = memo(() => {
  let p = seated({ seat: SEAT, yaw: 4, joints: { headNod: 16, neckBend: 8, spineBend: 9 }, face: { smile: 0.2, lidUpper: 0.45, lookY: -0.8 }, hands: { L: "grip", R: "grip" } });
  for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingL: 45, elbowL: 95 } }, "L", [0.17, SEAT + 0.4, 0.36]);
  const a = palm2(p, "L"), d = unit([-1, 0.1, 0.12]);
  return { base: p, at: (t: number): V3 => add(a, mul(d, 0.03 + 0.25 * t)), a, d };
});
const palm2 = (p: Pose, s: "L" | "R"): V3 => { const f = valluvarRig(p).hand[s]; return add(f.p, [-f.R[1] * 0.07, -f.R[4] * 0.07, -f.R[7] * 0.07]); };
const TS = [0.1, 0.4, 0.7, 1.0];
const writeKeys = memo(() => TS.map((t) => { const L = leafFrame(); let p = L.base; const tip = L.at(t); for (let i = 0; i < 2; i++) p = reach(VDIMS, { ...p, joints: { ...p.joints, shoulderSwingR: 40, elbowR: 90 } }, "R", add(tip, [-0.05, 0.13, 0.05])); return p; }));
const writeT = (f: number) => { const ph = f % 80; return ph < 68 ? 0.1 + 0.9 * (ph / 68) : 1 - 0.9 * ((ph - 68) / 12); };
const writePose = (t: number): Pose => { const ks = writeKeys(), u = Math.max(0, Math.min(0.999, (t - 0.1) / 0.9)) * 3, i = Math.floor(u); return lerpPose(ks[i], ks[i + 1], u - i); };

const s1 = (ctx: Ctx, f: number, env: Env) => {
  const c = camera([0, 1.2, 5.6], [0, 0.8, 0], lerp(4600, 4950, ease(f / N)), W / 2, H * 0.55), t = writeT(f), p = life(writePose(t), f, 0.5), hl = halo(c, p), L = leafFrame();
  scaled(ctx, env); ctx.fillStyle = "#c62a1f"; ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = "#a81d14"; ctx.beginPath(); halftone({ x0: 0, y0: 0, x1: W, y1: H }, 18, 45, (_x, y) => 0.1 + 0.3 * (y / H)).forEach(([x, y, r]) => { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, Math.PI * 2); }); ctx.fill();
  const pulse = 1 + 0.04 * Math.sin(f / 12); ctx.beginPath(); ctx.arc(hl.x, hl.y, hl.r * 1.25 * pulse, 0, Math.PI * 2); ctx.fillStyle = "#ffd23a"; ctx.fill(); ctx.lineWidth = 6; ctx.strokeStyle = INK; ctx.stroke();
  for (let i = 0; i < 16; i++) { const a = (i / 16) * Math.PI * 2 + f / 90, r0 = hl.r * 1.4 * pulse, r1 = hl.r * (1.75 + 0.1 * Math.sin(f / 8 + i)); line(ctx, [[hl.x + Math.cos(a) * r0, hl.y + Math.sin(a) * r0], [hl.x + Math.cos(a) * r1, hl.y + Math.sin(a) * r1]], "#ffd23a", 7); }
  const F = platFaces(c); fill(ctx, F.front, "#e09a10", 4); fill(ctx, F.top, "#ffc933", 4); F.diamonds.forEach((d) => fill(ctx, d, "#b8322a", 3));
  const g = new Gfx(ctx, env, Math.floor(f / 3), PENCIL); renderMarker(g, valluvarScene(p, c), MARK_PAL, { weight: 1.15 }); scaled(ctx, env);
  // the leaf, the lines already written (rows of little loops), the stylus
  const u: V3 = [0, 0.35, 0.94], lf = [add(L.at(-0.08), mul(u, -0.028)), add(L.at(1.08), mul(u, -0.028)), add(L.at(1.08), mul(u, 0.028)), add(L.at(-0.08), mul(u, 0.028))].map((v) => pp(c, v));
  fill(ctx, lf, "#f2cf6a", 3.5);
  const row = Math.floor(f / 80) % 3, rows = [0.014, 0, -0.014];
  for (let r = 0; r <= row; r++) { const end = r < row ? 1 : (f % 80 < 68 ? t : 1); if (end <= 0.1) continue; const pts: P[] = []; for (let s = 0.1; s <= end; s += 0.02) pts.push(pp(c, add(add(L.at(s), mul(u, rows[r])), [0, 0.004 * Math.sin(s * 60), 0]))); line(ctx, pts, "#5a1a10", 2.2); }
  const tip = add(L.at(t), mul(u, rows[row])); line(ctx, [pp(c, add(tip, [-0.05, 0.14, 0.06])), pp(c, tip)], "#2f2a28", 7);
};

// ---- the courtyard scenes
const actorsFrame = (camOf: (f: number) => Camera, cast: (f: number) => { who: Who; pose: Pose }[], props?: (ctx: Ctx, c: Camera, f: number, cast: { who: Who; pose: Pose }[]) => void) => (ctx: Ctx, f: number, env: Env) => {
  const c = camOf(f), cs = cast(f); scaled(ctx, env); drawRoom(ctx, c, f);
  const g = new Gfx(ctx, env, Math.floor(f / 3), PENCIL);
  [...cs].sort((a, b) => a.pose.root[2] - b.pose.root[2]).forEach((a) => renderMarker(g, tamilScene(a.who, a.pose, c), MARKER[a.who], { weight: 1.15 }));
  scaled(ctx, env); props?.(ctx, c, f, cs);
};
const s2 = actorsFrame((f) => cam([0.42, 1.1, 2.75], [0.64, 1.38, 0], lerp(2150, 2300, ease(f / N))), (f) => {
  let a = lerpPose(K.arunDown(), K.arunUp(), ramp(f, 0, 12));
  a = addJ(a, { elbowR: 18 * (bump(f, 70, 6, 2, 8) + bump(f, 120, 6, 2, 8)), shoulderRaiseR: -10 * (bump(f, 70, 6, 2, 8) + bump(f, 120, 6, 2, 8)) });   // two pumps of the trophy
  return [{ who: "arun", pose: life(a, f, 0.4) }];
}, (ctx, c, _f, cs) => { const pa = palm("arun", cs[0].pose, "R"), b = project(c, add(pa, [0, 0.03, 0.02])); trophy(ctx, b.x, b.y, b.s, 0.3); });
const s3 = actorsFrame((f) => cam([-0.35, 1.34, 3.0], [0.36, 1.12, -0.2], lerp(2750, 2920, ease(f / N))), (f) => {
  const th = bump(f, 30, 5, 3, 8) + bump(f, 80, 5, 3, 8) + bump(f, 130, 5, 3, 8);
  const a = lerpPose(K.arunBrag(), K.arunThump(), th);
  const v = addJ(K.veluWatch(), { neckTwist: 7 * Math.sin(((f - 160) / 14) * Math.PI) * bump(f, 160, 6, 30, 8) });   // the small shake of the head
  return [{ who: "arun", pose: life(a, f, 1.3) }, { who: "velu", pose: life(v, f, 2.1) }];
});
const s4 = actorsFrame((f) => cam([-0.12, 1.42, 2.35], [0.06, 1.3, -0.1], lerp(2600, 2820, ease(f / N))), (f) => {
  let v = lerpPose(K.veluSpeak(), K.veluRoots(), ramp(f, 4, 24));
  v = lerpPose(v, K.veluSky(), ramp(f, 95, 140));
  return [{ who: "arun", pose: life(K2.arunListen(), f, 1.1) }, { who: "velu", pose: life(v, f, 2.6) }];
});
const s5 = actorsFrame((f) => cam([-0.35, 1.34, 3.0], [0.34, 1.12, -0.2], lerp(3000, 2700, ease(f / N))), (f) => {
  const a = addJ(lerpPose(K2.arunListen(), K.arunHumble(), ramp(f, 8, 40)), { headNod: 8 * (bump(f, 60, 7, 2, 9) + bump(f, 92, 7, 2, 9)) });
  return [{ who: "arun", pose: life(a, f, 0.8) }, { who: "velu", pose: life(K.veluHand(), f, 1.9) }];
});

const SCENES = [["s1-kural", s1], ["s2-hook", s2], ["s3-story", s3], ["s4-dialogue", s4], ["s5-punchline", s5]] as const;
export const tamilKural1: Film = {
  meta: { title: "Thirukkural 1, marker comic scenes", W, H, fps: 30, bpm: 120, durationFrames: SCENES.length * N, kind: "story" },
  assets: { images: {} },
  shots: SCENES.map(([id, draw], i) => ({ id, start: i * N, end: (i + 1) * N, draw })),
};
