// THIRUKKURAL #2, STORYBOOK (pencil + watercolour): the approval stills. A character sheet of the
// recurring cast, and three keyframes of the episode in the one courtyard room:
//   KF1 hook: Arun taps his tall stack of books, chin up, pleased with himself.
//   KF2 story beat: Velu Thatha puts a gentle hand on Arun's shoulder and explains, smiling.
//   KF3 punchline: Arun bows with joined palms (vanakkam); Thatha raises his hand in blessing.
// Continuity lock: the lattice window is FIXED on camera-left, the brass lamp and steel tumblers sit under the window, the desk and books on the right.
import { Gfx, PENCIL, GRAPHITE, type Ctx, type Env, type P } from "./core";
import type { Film } from "./film";
import { camera, project, add, mix3, type Camera, type V3 } from "./character/math3";
import type { Pose, Scene } from "./character/types";
import { renderStorybook } from "./character/render/storybook";
import { PALETTE, tamilScene, standAt, reachTo, rigOf, DIMS, type Who } from "./characters/tamil";

export const W = 1080, H = 1920;
// ---- the room (metres): x to camera-right, y up, z toward the camera
const WALL_Z = -2.6, EAVE_Y = 2.8;
const WIN = { x0: -1.5, x1: -0.92, y0: 0.95, y1: 2.0 };
const SWING = { x0: -0.2, x1: 0.8, z: -1.75, y: 0.5 };
const TABLE = { x0: -1.42, x1: -0.92, z0: -2.35, z1: -2.0, y: 0.42 };
const DESK = { x0: 0.86, x1: 1.7, z0: -0.6, z1: -0.08, y: 0.76 };
export const BOOKS = { x0: 0.9, x1: 1.18, z0: -0.42, z1: -0.18, n: 6, h: 0.05 };
export const BOOK_TOP = DESK.y + BOOKS.n * BOOKS.h, BOOK_TOP7 = BOOK_TOP + BOOKS.h;
export const ARUN_AT: [number, number] = [0.6, 0.06], VELU_AT: [number, number] = [-0.22, 0.2];

export const roomCam = (): Camera => camera([0.12, 1.28, 5.1], [0.08, 0.98, -0.5], 2500, W / 2, H / 2);

export const drawRoom = (g: Gfx, cam: Camera, o: { flame?: number; shaft?: number; topBook?: number } = {}) => {
  const p = (x: number, y: number, z: number): P => { const q = project(cam, [x, y, z]); return [q.x, q.y]; };
  // straight edges: the brushes smooth through their points, so a bare 4-point quad comes out an oval; densify every edge in 3D
  // and CLIP to the near plane first: a close or low camera has part of the floor behind it, which would project to infinity
  const NEAR = 0.3, dz = (v: V3) => (v[0] - cam.eye[0]) * cam.fwd[0] + (v[1] - cam.eye[1]) * cam.fwd[1] + (v[2] - cam.eye[2]) * cam.fwd[2];
  const cut = (a: V3, b: V3): V3 => mix3(a, b, (NEAR - dz(a)) / (dz(b) - dz(a)));
  const clip = (vs: V3[]): V3[] => { const out: V3[] = []; vs.forEach((a, i) => { const b = vs[(i + 1) % vs.length], ia = dz(a) >= NEAR, ib = dz(b) >= NEAR; if (ia) out.push(a); if (ia !== ib) out.push(cut(a, b)); }); return out; };
  const quad = (a: V3, b: V3, c: V3, d: V3): P[] => { const vs = clip([a, b, c, d]), out: P[] = []; if (vs.length < 3) return out; for (let i = 0; i < vs.length; i++) for (let k = 0; k < 14; k++) out.push(p(...mix3(vs[i], vs[(i + 1) % vs.length], k / 14))); return out; };
  const seg = (a: V3, b: V3): P[] => { const ia = dz(a) >= NEAR, ib = dz(b) >= NEAR; if (!ia && !ib) return []; return [p(...(ia ? a : cut(a, b))), p(...(ib ? b : cut(a, b)))]; };
  const form = (pts: P[], c: string, sh: string, o?: { seed?: number; light?: P }) => { if (pts.length > 2) g.form(pts, c, sh, o); };
  const wash = (pts: P[], c: string, o?: { alpha?: number; seed?: number }) => { if (pts.length > 2) g.wash(pts, c, o); };
  const ink = (pts: P[], o: { w?: number; color?: string; closed?: boolean; alpha?: number; seed?: number } = {}) => pts.length < 2 ? undefined : g.pen(pts, { w: o.w ?? 2.2, color: o.color ?? GRAPHITE, seed: o.seed ?? (pts.length * 31 + Math.round(pts[0][0])), wobble: 0.6, boil: 0.25, taper: 0.6, opacity: o.alpha ?? 0.85, closed: o.closed, retrace: false });
  const X0 = -4, X1 = 4, NZ = Math.min(3.2, cam.eye[2] - 0.5);   // the floor stops just in front of the lens (a point behind it projects to infinity)
  const sky = [[0, 0], [W, 0], [W, p(0, EAVE_Y + 0.6, WALL_Z)[1]], [0, p(0, EAVE_Y + 0.6, WALL_Z)[1]]] as P[];
  g.group("paint", () => {
    g.wash([[0, 0], [W, 0], [W, 700], [0, 700]], "#a9cdea", { alpha: 0.75, seed: 1 });
    form(quad([X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, EAVE_Y, WALL_Z], [X0, EAVE_Y, WALL_Z]), "#f0d9a6", "#d8b57a", { seed: 2, light: [-6, -6] });
    wash(quad([X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, 0.15, WALL_Z], [X0, 0.15, WALL_Z]), "#a4523b", { alpha: 0.9, seed: 3 });
    form(quad([X0, 0, WALL_Z], [X1, 0, WALL_Z], [X1, 0, NZ], [X0, 0, NZ]), "#b45d46", "#8c4232", { seed: 4, light: [-4, -2] });
    // the light from the window falls across the floor toward camera-right
    wash(quad([WIN.x0, 0, WALL_Z + 0.05], [WIN.x1, 0, WALL_Z + 0.05], [WIN.x1 + 1.1, 0, -0.6], [WIN.x0 + 0.9, 0, -0.6]), "#f6c98f", { alpha: 0.35 * (o.shaft ?? 1), seed: 5 });
    form(quad([X0, EAVE_Y, WALL_Z], [X1, EAVE_Y, WALL_Z], [X1, EAVE_Y - 0.3, -1.9], [X0, EAVE_Y - 0.3, -1.9]), "#c4653f", "#93452a", { seed: 6, light: [-3, -5] });
    wash(quad([X0, EAVE_Y - 0.42, -1.9], [X1, EAVE_Y - 0.42, -1.9], [X1, EAVE_Y - 0.3, -1.9], [X0, EAVE_Y - 0.3, -1.9]), "#6e4526", { alpha: 0.95, seed: 7 });
    // window: frame, then the bright opening
    form(quad([WIN.x0 - 0.09, WIN.y0 - 0.09, WALL_Z + 0.01], [WIN.x1 + 0.09, WIN.y0 - 0.09, WALL_Z + 0.01], [WIN.x1 + 0.09, WIN.y1 + 0.09, WALL_Z + 0.01], [WIN.x0 - 0.09, WIN.y1 + 0.09, WALL_Z + 0.01]), "#8a5a34", "#5e3a20", { seed: 8 });
    wash(quad([WIN.x0, WIN.y0, WALL_Z + 0.02], [WIN.x1, WIN.y0, WALL_Z + 0.02], [WIN.x1, WIN.y1, WALL_Z + 0.02], [WIN.x0, WIN.y1, WALL_Z + 0.02]), "#fff2c8", { alpha: 1, seed: 9 });
    wash(quad([WIN.x0 - 0.14, WIN.y0 - 0.14, WALL_Z + 0.08], [WIN.x1 + 0.14, WIN.y0 - 0.14, WALL_Z + 0.08], [WIN.x1 + 0.14, WIN.y0 - 0.08, WALL_Z + 0.08], [WIN.x0 - 0.14, WIN.y0 - 0.08, WALL_Z + 0.08]), "#6e4526", { alpha: 1, seed: 10 });
    // low table under the window, lamp and tumblers
    form(quad([TABLE.x0, TABLE.y, TABLE.z0], [TABLE.x1, TABLE.y, TABLE.z0], [TABLE.x1, TABLE.y, TABLE.z1], [TABLE.x0, TABLE.y, TABLE.z1]), "#9a6236", "#6e4526", { seed: 13 });
    form(quad([TABLE.x0, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y - 0.06, TABLE.z1], [TABLE.x0, TABLE.y - 0.06, TABLE.z1]), "#7a4a2a", "#5e3a20", { seed: 14 });
    // desk and its front
    form(quad([DESK.x0, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z1], [DESK.x0, DESK.y, DESK.z1]), "#a46a3c", "#7a4a2a", { seed: 15 });
    form(quad([DESK.x0, DESK.y, DESK.z1], [DESK.x1, DESK.y, DESK.z1], [DESK.x1, DESK.y - 0.14, DESK.z1], [DESK.x0, DESK.y - 0.14, DESK.z1]), "#8a5530", "#5e3a20", { seed: 16 });
    [DESK.x0 + 0.04, DESK.x1 - 0.06].forEach((x, i) => form(quad([x, DESK.y - 0.14, DESK.z1 - 0.02], [x + 0.05, DESK.y - 0.14, DESK.z1 - 0.02], [x + 0.05, 0, DESK.z1 - 0.02], [x, 0, DESK.z1 - 0.02]), "#7a4a2a", "#5e3a20", { seed: 17 + i }));
    // the book stack: each a cover with a cream page edge
    const cov = [["#7b2630", "#55181f"], ["#25406e", "#172a4a"], ["#3f6b3a", "#284524"], ["#b9822e", "#8a5e1c"], ["#5a2e5e", "#3b1c3e"], ["#8a3a24", "#5e2516"]];
    for (let i = 0; i < BOOKS.n; i++) { const y0 = DESK.y + i * BOOKS.h, y1 = y0 + BOOKS.h - 0.004, dx = ((i * 5) % 3 - 1) * 0.012;
      form(quad([BOOKS.x0 + dx, y0, BOOKS.z1], [BOOKS.x1 + dx, y0, BOOKS.z1], [BOOKS.x1 + dx, y1, BOOKS.z1], [BOOKS.x0 + dx, y1, BOOKS.z1]), cov[i][0], cov[i][1], { seed: 20 + i });
      wash(quad([BOOKS.x1 + dx - 0.05, y0 + 0.01, BOOKS.z1 + 0.002], [BOOKS.x1 + dx - 0.01, y0 + 0.01, BOOKS.z1 + 0.002], [BOOKS.x1 + dx - 0.01, y1 - 0.01, BOOKS.z1 + 0.002], [BOOKS.x1 + dx - 0.05, y1 - 0.01, BOOKS.z1 + 0.002]), "#f4ead2", { alpha: 1, seed: 30 + i }); }
    form(quad([BOOKS.x0, BOOK_TOP, BOOKS.z0], [BOOKS.x1, BOOK_TOP, BOOKS.z0], [BOOKS.x1, BOOK_TOP, BOOKS.z1], [BOOKS.x0, BOOK_TOP, BOOKS.z1]), "#8a3a24", "#5e2516", { seed: 40 });
    if (o.topBook !== undefined) {   // the seventh book (the animated scenes): lifted o.topBook metres above the stack, 0 = landed
      const y0 = BOOK_TOP + o.topBook, y1 = y0 + BOOKS.h - 0.004, x0 = BOOKS.x0 - 0.01, x1 = BOOKS.x1 + 0.01;
      form(quad([x0, y0, BOOKS.z1 + 0.01], [x1, y0, BOOKS.z1 + 0.01], [x1, y1, BOOKS.z1 + 0.01], [x0, y1, BOOKS.z1 + 0.01]), "#1f5e5a", "#123e3b", { seed: 46 });
      wash(quad([x1 - 0.05, y0 + 0.01, BOOKS.z1 + 0.012], [x1 - 0.01, y0 + 0.01, BOOKS.z1 + 0.012], [x1 - 0.01, y1 - 0.01, BOOKS.z1 + 0.012], [x1 - 0.05, y1 - 0.01, BOOKS.z1 + 0.012]), "#f4ead2", { alpha: 1, seed: 47 });
      form(quad([x0, y1, BOOKS.z0 - 0.01], [x1, y1, BOOKS.z0 - 0.01], [x1, y1, BOOKS.z1 + 0.01], [x0, y1, BOOKS.z1 + 0.01]), "#2a7570", "#1f5e5a", { seed: 48 });
    }
  });
  // the brass kuthuvilakku and the steel tumblers (small: drawn as forms in screen space at their projected base)
  const lamp = p(-1.25, TABLE.y, -2.18), s = project(cam, [-1.25, TABLE.y, -2.18]).s / 1000;
  g.group("paint", () => {
    g.glow(lamp[0], lamp[1] - 520 * s, 70 * s * 1000 / 1000 * 1.6, "#ffcf6a", 0.55 * (o.flame ?? 1));
    const L = (pts: [number, number][]): P[] => pts.map(([x, y]) => [lamp[0] + x * s, lamp[1] - y * s]);
    g.form(L([[-90, 0], [90, 0], [60, 40], [-60, 40]]), "#e2b652", "#a87c22", { seed: 41 });
    g.form(L([[-14, 40], [14, 40], [14, 420], [-14, 420]]), "#d9a93e", "#a87c22", { seed: 42 });
    g.form(L([[-95, 420], [95, 420], [60, 470], [-60, 470]]), "#e2b652", "#a87c22", { seed: 43 });
    g.form(L([[-12, 470], [12, 470], [0, 560]]), "#d9a93e", "#a87c22", { seed: 44 });
    [-80, 80].forEach((x, i) => g.form(L([[x - 10, 470], [x + 10, 470], [x, 520]]), "#ffd36a", "#f0a030", { seed: 45 + i }));
    [[-0.98, -2.1], [-1.06, -2.24]].forEach(([x, z], i) => { const b = p(x, TABLE.y, z), k = project(cam, [x, TABLE.y, z]).s / 1000;
      g.form([[b[0] - 30 * k, b[1]], [b[0] + 30 * k, b[1]], [b[0] + 35 * k, b[1] - 110 * k], [b[0] - 35 * k, b[1] - 110 * k]], "#dfe5ea", "#9aa4ae", { seed: 50 + i }); });
  });
  g.group("ink", () => {
    // roof tile ribs, beam, skirting top, floor tiles
    for (let x = -4; x <= 4; x += 0.22) ink([p(x, EAVE_Y, WALL_Z), p(x, EAVE_Y - 0.3, -1.9)], { w: 2.4, color: "#7a3020", alpha: 0.7 });
    ink([p(-4, EAVE_Y - 0.42, -1.9), p(4, EAVE_Y - 0.42, -1.9)], { w: 2.6 });
    ink([p(-4, 0.15, WALL_Z), p(4, 0.15, WALL_Z)], { w: 1.8, alpha: 0.6 });
    ink([p(-4, 0, WALL_Z), p(4, 0, WALL_Z)], { w: 2.2 });
    for (let z = WALL_Z + 0.5; z < NZ; z += 0.5) ink(seg([-4, 0, z], [4, 0, z]), { w: 1.4, color: "#6e2a1e", alpha: 0.4 });
    for (let x = -4; x <= 4; x += 0.5) ink(seg([x, 0, WALL_Z], [x, 0, NZ]), { w: 1.4, color: "#6e2a1e", alpha: 0.4 });
    // the lattice (jaali): two sets of diagonal slats in the window plane
    const wz = WALL_Z + 0.03, ww = WIN.x1 - WIN.x0, wh = WIN.y1 - WIN.y0, st = 0.12;
    for (let c = -wh; c <= ww; c += st) for (const sg of [1, -1]) {
      const pts: [number, number][] = []; // x = x0 + c + sg*(y - y0) inside the opening
      for (const y of [0, wh]) { const x = c + (sg > 0 ? y : wh - y); if (x >= 0 && x <= ww) pts.push([x, y]); }
      for (const x of [0, ww]) { const y = sg > 0 ? x - c : wh - (x - c); if (y > 0 && y < wh) pts.push([x, y]); }
      if (pts.length >= 2) ink([p(WIN.x0 + pts[0][0], WIN.y0 + pts[0][1], wz), p(WIN.x0 + pts[1][0], WIN.y0 + pts[1][1], wz)], { w: 4.2, color: "#6e4526", alpha: 0.95 });
    }
    ink(quad([WIN.x0 - 0.09, WIN.y0 - 0.09, WALL_Z], [WIN.x1 + 0.09, WIN.y0 - 0.09, WALL_Z], [WIN.x1 + 0.09, WIN.y1 + 0.09, WALL_Z], [WIN.x0 - 0.09, WIN.y1 + 0.09, WALL_Z]), { closed: true, w: 2.4 });
    ink(quad([WIN.x0, WIN.y0, WALL_Z], [WIN.x1, WIN.y0, WALL_Z], [WIN.x1, WIN.y1, WALL_Z], [WIN.x0, WIN.y1, WALL_Z]), { closed: true, w: 1.8 });
    // tables and books
    ink(quad([TABLE.x0, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y, TABLE.z1], [TABLE.x1, TABLE.y - 0.06, TABLE.z1], [TABLE.x0, TABLE.y - 0.06, TABLE.z1]), { closed: true, w: 1.8 });
    [TABLE.x0 + 0.04, TABLE.x1 - 0.04].forEach((x) => ink([p(x, TABLE.y - 0.06, TABLE.z1 - 0.02), p(x, 0, TABLE.z1 - 0.02)], { w: 3, color: "#5e3a20" }));
    ink(quad([DESK.x0, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z0], [DESK.x1, DESK.y, DESK.z1], [DESK.x0, DESK.y, DESK.z1]), { closed: true, w: 2 });
    ink(quad([DESK.x0, DESK.y, DESK.z1], [DESK.x1, DESK.y, DESK.z1], [DESK.x1, DESK.y - 0.14, DESK.z1], [DESK.x0, DESK.y - 0.14, DESK.z1]), { closed: true, w: 2 });
    for (let i = 0; i <= BOOKS.n; i++) { const y = DESK.y + i * BOOKS.h, dx = ((i * 5) % 3 - 1) * 0.012; ink([p(BOOKS.x0 + dx, y, BOOKS.z1), p(BOOKS.x1 + dx, y, BOOKS.z1)], { w: 1.6, alpha: 0.75 }); }
    ink([p(BOOKS.x0, DESK.y, BOOKS.z1), p(BOOKS.x0, BOOK_TOP, BOOKS.z1), p(BOOKS.x0, BOOK_TOP, BOOKS.z0), p(BOOKS.x1, BOOK_TOP, BOOKS.z0), p(BOOKS.x1, BOOK_TOP, BOOKS.z1), p(BOOKS.x1, DESK.y, BOOKS.z1)], { w: 1.8 });
  });
};

// ---- the cast in a shot: far ones first
export type Actor = { who: Who; pose: Pose };
export const drawCast = (g: Gfx, cam: Camera, cast: Actor[]) => [...cast].sort((a, b) => a.pose.root[2] - b.pose.root[2]).forEach((a) => renderStorybook(g, tamilScene(a.who, a.pose, cam), PALETTE[a.who]));

export const hh = (w: Who) => DIMS[w].hh;
export const ap = (f: { R: number[]; p: V3 }, l: V3): V3 => [f.p[0] + f.R[0] * l[0] + f.R[1] * l[1] + f.R[2] * l[2], f.p[1] + f.R[3] * l[0] + f.R[4] * l[1] + f.R[5] * l[2], f.p[2] + f.R[6] * l[0] + f.R[7] * l[1] + f.R[8] * l[2]];

export const kf1Cast = (): Actor[] => {
  let a = standAt({ who: "arun", at: ARUN_AT, yaw: -12, joints: { headNod: -9, neckBend: -5, headTilt: -5 }, face: { smile: 0.5, cheek: 0.3, lidLower: 0.35, browRaise: 0.35, lookX: -0.2 }, hands: { L: "open", R: { relaxed: 0.4, open: 0.6 } } });
  a = reachTo("arun", a, "L", [BOOKS.x0 + 0.08, BOOK_TOP + 0.05, (BOOKS.z0 + BOOKS.z1) / 2], { shoulderSwingL: 40, shoulderRaiseL: 35, elbowL: 50 });
  const r = rigOf("arun", a), hip = ap(r.pelvis as never, [-0.76 * hh("arun"), 0.24 * hh("arun"), -0.02 * hh("arun")]);
  a = reachTo("arun", a, "R", hip, { shoulderSwingR: -12, shoulderRaiseR: 40, elbowR: 95, wristFlexR: 10, pronationR: 40, shoulderTwistR: 20 }, { shoulderSwingR: -12 });
  return [{ who: "arun", pose: a }];
};
// turn a wrist so the fingers point along `fingers` and the palm faces `palm` (world directions): a small grid
// search over pronation / flex / deviation inside the wrist's own cone. Hand frame: distal -y, palm -x (left), +x (right).
export const orientHand = (who: Who, p: Pose, s: "L" | "R", fingers: V3, palm: V3): Pose => {
  const k = s === "L" ? -1 : 1; let best = p, bv = -9;
  for (let pr = -90; pr <= 90; pr += 10) for (let fl = -70; fl <= 80; fl += 10) for (let dv = -25; dv <= 35; dv += 10) {
    if ((fl / (fl >= 0 ? 80 : 70)) ** 2 + (dv / (dv >= 0 ? 35 : 25)) ** 2 > 1) continue;
    const q = { ...p, joints: { ...p.joints, ["pronation" + s]: pr, ["wristFlex" + s]: fl, ["wristDev" + s]: dv } }, R = rigOf(who, q).hand[s].R;
    const fd: V3 = [-R[1], -R[4], -R[7]], pn: V3 = [k * R[0], k * R[3], k * R[6]];
    const v = dot(fd, fingers) + dot(pn, palm) - 0.002 * Math.abs(fl); if (v > bv) { bv = v; best = q; }
  }
  return best;
};
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const unit = (v: V3): V3 => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
// a point in a standing character's own frame (x his left, y up, z his front), to world
export const local = (at: [number, number], yaw: number, v: V3): V3 => { const c = Math.cos(yaw * Math.PI / 180), s = Math.sin(yaw * Math.PI / 180); return [at[0] + c * v[0] + s * v[2], v[1], at[1] - s * v[0] + c * v[2]]; };

export const kf2Cast = (): Actor[] => {
  const a = standAt({ who: "arun", at: ARUN_AT, yaw: -28, joints: { headNod: 4, neckTwist: -8 }, face: { browRaise: 0.55, lidUpper: 0.1, lookX: 0.6, lookY: 0.05 } });
  const ra = rigOf("arun", a), VA: [number, number] = [0.0, 0.24];
  // the palm rests ON the shoulder: the wrist sits short of it, back toward Thatha
  const shoulder = add(ra.joints.shoulderR, [-0.1, 0.06, 0.0]);
  let v = standAt({ who: "velu", at: VA, yaw: 30, joints: { headTilt: 7, neckTwist: 6, headNod: 4 }, face: { smile: 0.6, cheek: 0.45, lidLower: 0.3, browRaise: 0.15, lookX: -0.4 }, hands: { L: { relaxed: 0.5, open: 0.5 }, R: { relaxed: 0.3, open: 0.7 } } });
  v = reachTo("velu", v, "L", shoulder, { shoulderSwingL: 40, shoulderRaiseL: 45, elbowL: 60 });
  v = orientHand("velu", v, "L", unit([1, -0.2, -0.2]), [0, -1, 0]);
  v = reachTo("velu", v, "R", local(VA, 30, [-0.12, 1.05, 0.32]), { shoulderSwingR: 55, shoulderRaiseR: 15, elbowR: 95 });
  v = orientHand("velu", v, "R", unit(sub3(local(VA, 30, [0.1, 1.2, 0.6]), local(VA, 30, [0, 0, 0]))), unit([0.3, 0.5, 0.8]));
  return [{ who: "arun", pose: a }, { who: "velu", pose: v }];
};
export const sub3 = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const kf3Cast = (): Actor[] => {
  let a = standAt({ who: "arun", at: ARUN_AT, yaw: -30, joints: { spineBend: 16, neckBend: 12, headNod: 12 }, face: { smile: 0.5, cheek: 0.4, lidUpper: 0.45, lidLower: 0.15, browRaise: 0.3, lookY: -0.5 }, hands: { L: "open", R: "open" } });
  // VANAKKAM: palms pressed together in front of the chest, fingers up, elbows out
  const r = rigOf("arun", a), c = ap(r.chest as never, [0, 0.35 * hh("arun"), 0.75 * hh("arun")]), side = unit([r.chest.R[0], r.chest.R[3], r.chest.R[6]]), up = unit([r.chest.R[1], r.chest.R[4], r.chest.R[7]]);
  a = reachTo("arun", a, "L", add(c, [side[0] * 0.025, -0.02, side[2] * 0.025]), { shoulderSwingL: 35, shoulderRaiseL: 35, elbowL: 120 });
  a = reachTo("arun", a, "R", add(c, [-side[0] * 0.025, -0.02, -side[2] * 0.025]), { shoulderSwingR: 35, shoulderRaiseR: 35, elbowR: 120 });
  a = orientHand("arun", a, "L", up, [-side[0], -side[1], -side[2]]);
  a = orientHand("arun", a, "R", up, side);
  // Thatha: the right palm raised beside his head toward the boy, blessing
  const VA: [number, number] = [-0.1, 0.22];
  let v = standAt({ who: "velu", at: VA, yaw: 22, joints: { headNod: 7, headTilt: 5 }, face: { smile: 0.85, cheek: 0.6, lidLower: 0.55, lookX: -0.4, lookY: -0.2 }, hands: { L: "relaxed", R: "open" } });
  v = reachTo("velu", v, "R", local(VA, 22, [-0.33, 1.38, 0.2]), { shoulderSwingR: 70, shoulderRaiseR: 30, elbowR: 115 });
  v = orientHand("velu", v, "R", [0, 1, 0], unit(sub3(local(VA, 22, [0.35, 0, 1]), local(VA, 22, [0, 0, 0]))));
  return [{ who: "arun", pose: a }, { who: "velu", pose: v }];
};

export const paperBg = (ctx: Ctx, env: Env, col = "#fbf6ea") => { ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0); ctx.fillStyle = col; ctx.fillRect(0, 0, env.W, env.H); };
const keyframe = (cast: () => Actor[]) => (ctx: Ctx, _f: number, env: Env) => {
  paperBg(ctx, env); const g = new Gfx(ctx, env, 0, PENCIL), cam = roomCam();
  drawRoom(g, cam); drawCast(g, cam, cast()); g.paper("paper", 0.14); g.vignette("rgba(233,220,196,0.5)");
};
// character sheet: each of them front and three-quarter, on the paper, a soft ground wash
const sheet = (who: Who) => (ctx: Ctx, _f: number, env: Env) => {
  paperBg(ctx, env); const g = new Gfx(ctx, env, 0, PENCIL), cam = camera([0, 0.95, 5.6], [0, 0.86, 0], 3000, W / 2, H * 0.5);
  const gy = project(cam, [0, 0, 0]).y;
  g.group("paint", () => g.wash([[40, gy - 60], [W - 40, gy - 70], [W - 30, gy + 160], [50, gy + 150]], "#d9c7a4", { alpha: 0.45, seed: 3 }));
  const front = standAt({ who, at: [-0.42, 0], yaw: 0, face: { smile: 0.45, cheek: 0.3 } }), three = standAt({ who, at: [0.42, 0], yaw: 38, face: { smile: 0.45, cheek: 0.3, lookX: -0.3 } });
  drawCast(g, cam, [{ who, pose: front }, { who, pose: three }]);
  const [en, ta, line] = who === "velu" ? ["Velu Thatha", "வேலு தாத்தா", "grandfather · veshti, thundu, white moustache"] : ["Arun", "அருண்", "grandson · olive shirt, rolled sleeves"];
  ctx.save(); ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0); ctx.textAlign = "center"; ctx.fillStyle = "#3a2e26";
  ctx.font = "600 64px Georgia, serif"; ctx.fillText(en, W / 2, 190); ctx.font = "600 56px 'Nirmala UI', 'Latha', sans-serif"; ctx.fillText(ta, W / 2, 275);
  ctx.font = "italic 34px Georgia, serif"; ctx.fillStyle = "#6b5a4c"; ctx.fillText(line, W / 2, 335); ctx.restore();
  g.paper("paper", 0.14);
};

const SHOTS = [["sheet-velu", sheet("velu")], ["sheet-arun", sheet("arun")], ["kf1", keyframe(kf1Cast)], ["kf2", keyframe(kf2Cast)], ["kf3", keyframe(kf3Cast)]] as const;
export const tamilKural2: Film = {
  meta: { title: "Thirukkural 2, storybook stills", W, H, fps: 30, bpm: 120, durationFrames: SHOTS.length * 15 },
  assets: { images: {} },
  shots: SHOTS.map(([id, draw], i) => ({ id, start: i * 15, end: i * 15 + 15, draw })),
};
