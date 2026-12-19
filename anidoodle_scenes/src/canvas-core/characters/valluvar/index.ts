// THIRUVALLUVAR (திருவள்ளுவர்), the poet of the Thirukkural, as a recurring character, after the
// traditional iconography: seated cross-legged on a low golden platform; hair in a TOPKNOT; a full
// black BEARD and moustache; bare chest and right shoulder; a white cloth over the left shoulder
// falling diagonally to the right hip, a white veshti over the crossed legs; an iron stylus
// (ezhuthani) in the right hand, a palm-leaf manuscript (olai) in the left.
// Built like the tamil cast: the realistic adult skeleton, the mannequin's bare skin where he is
// bare, designed cloth where he is dressed. Shots pose him; they never redraw him.
import type { P } from "../../core";
import { type Blob, type Camera, type V3, add, mul, mv, project } from "../../character/math3";
import { type Section, type Station, station, sweep } from "../../character/design";
import { type BlobPart, toPart } from "../../character/build";
import type { Part, Pose, Scene } from "../../character/types";
import { type Rig, SIDES, dimsFromCanon, fk } from "../../character/human/skeleton";
import { assemble, build, type FigureSpec } from "../../character/human/figure";
import { hairCap } from "../../character/human/head";
import { hull } from "../../character/shape2d";
import { solve } from "../../character/human/balance";
import { THEO_SPEC } from "../theo/index";
import type { Palette } from "../../character/render/storybook";

export const VALLUVAR_SPEC: FigureSpec = { ...THEO_SPEC, height: 1.72, roles: { skin: "skin" }, inflate: { torso: 0.012, hips: 0.02 } };
export const VDIMS = dimsFromCanon(VALLUVAR_SPEC.canon, 1.72);
export const VALLUVAR_PALETTE: Palette = {
  skin: { base: "#c98a5a", shade: "#9c6640" }, hair: { base: "#231c1a", shade: "#120e0d" }, hairLine: { base: "#1a1412", shade: "#0e0b0a" }, beard: { base: "#231c1a", shade: "#120e0d" },
  cloth: { base: "#fdfaf2", shade: "#d9d1c0" }, clothFold: { base: "#cfc6b4", shade: "#b0a690" }, nail: { base: "#e2b090", shade: "#c49070" },
  white: { base: "#fffaf3", shade: "#e6dccd" }, pupil: { base: "#2a1a12", shade: "#160d08" }, mouth: { base: "#6e2a24", shade: "#4a1a16" }, lip: { base: "#a85a4c", shade: "#80402f" }, blush: { base: "#c9715e", shade: "#a85a48" },
};

const P2 = (cam: Camera, v: V3): P => { const q = project(cam, v); return [q.x, q.y]; };
const ap = (f: { R: import("../../character/math3").M3; p: V3 }, l: V3): V3 => add(f.p, mv(f.R, l));
const ring = (c: V3, r: number, n = 12): V3[] => Array.from({ length: n }, (_, i) => { const a = (i / n) * Math.PI * 2; return [c[0] + Math.cos(a) * r, c[1] + Math.sin(a) * r * 0.8, c[2] + Math.sin(a) * r * 0.6] as V3; });
const SLEEVE_DRAPE: Section[] = [[0, 0.3, 0.24, 0.3, 0.3], [0.4, 0.26, 0.21, 0.26, 0.26], [0.85, 0.21, 0.18, 0.21, 0.21], [1, 0.16, 0.14, 0.16, 0.16]];   // the cloth tapers to its edge, no square end

const cloth = (r: Rig, cam: Camera): Part[] => {
  const hh = r.dims.hh, C = r.chest, J = r.joints, out: Part[] = [];
  // the VESHTI over the crossed legs: one soft mass, the hull of the hips, the knees and the ankles
  const pts: V3[] = [...ring(add(J.hipL, [0.04, 0.04, 0]), 0.13), ...ring(add(J.hipR, [-0.04, 0.04, 0]), 0.13), ...ring(J.kneeL, 0.1), ...ring(J.kneeR, 0.1), ...ring(J.ankleL, 0.075), ...ring(J.ankleR, 0.075), ...ring(add(mul(add(J.kneeL, J.ankleL), 0.5), [0, 0.02, 0.02]), 0.1), ...ring(add(mul(add(J.kneeR, J.ankleR), 0.5), [0, 0.02, 0.02]), 0.1)];   // knees, shins, ankles: a wide rounded lap, not a wedge
  const vesh: Part = { id: "veshti", role: "cloth", depth: project(cam, J.pelvis).z - 0.04, polys: [hull(pts.map((v) => P2(cam, v)))], size: project(cam, J.pelvis).s * 0.14, marks: [], over: ["hips", "thighL", "thighR", "shinL", "shinR", "footL"] };
  const w = Math.max(1, project(cam, J.pelvis).s * hh * 0.012), lap = add(mul(add(J.kneeL, J.kneeR), 0.5), [0, 0.02, 0.06]);
  for (const s of SIDES) { const k = J["knee" + s]; vesh.marks.push({ kind: "line", pts: [0, 0.35, 0.7, 1].map((t) => P2(cam, add(add(mul(lap, 1 - t), mul(k, t)), [0, -0.04 * Math.sin(t * Math.PI), 0.02]))), role: "clothFold", w, alpha: 0.75 }); }
  vesh.marks.push({ kind: "line", pts: [P2(cam, add(J.pelvis, [0, 0.02, 0.14])), P2(cam, add(lap, [0, 0.0, 0.02]))], role: "clothFold", w, alpha: 0.6 });
  out.push(vesh);
  // the UPPER CLOTH over his left shoulder, falling diagonally across the chest to the right hip (the right breast and shoulder bare)
  const L = (x: number, y: number, z: number): V3 => ap(C, [x * hh, y * hh, z * hh]);
  const panel = [L(0.12, 1.24, 0.3), L(0.45, 1.24, 0.12), L(0.76, 1.02, -0.05), L(0.8, 0.5, 0.12), L(0.72, -0.1, 0.32), L(0.62, -0.6, 0.44), L(0.15, -0.72, 0.5), L(-0.5, -0.7, 0.48), L(-0.58, -0.5, 0.5), L(-0.35, -0.12, 0.54), L(-0.12, 0.35, 0.56)].map((v) => P2(cam, v));
  const up: Part = { id: "upperCloth", role: "cloth", depth: project(cam, J.chest).z - 0.2 * hh, polys: [panel], size: project(cam, J.chest).s * 0.14, marks: [], over: ["torso", "hips", "veshti"] };
  [[0.55, 1.1, 0.25, -0.45, -0.6, 0.5], [0.62, 0.7, 0.35, -0.2, -0.75, 0.52], [0.7, 0.3, 0.4, 0.15, -0.8, 0.5]].forEach(([x0, y0, z0, x1, y1, z1]) => up.marks.push({ kind: "line", pts: [0, 0.5, 1].map((t) => P2(cam, L(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - 0.04 * Math.sin(t * Math.PI), z0 + (z1 - z0) * t + 0.03))), role: "clothFold", w: w * 0.9, alpha: 0.6 }));
  out.push(up);
  // ...and over the left upper arm, to just above the elbow
  const sl: Station[] = [station(r.upper.L, [0.02 * hh, 0.02 * hh, 0]), station(r.upper.L, [0, -0.7 * r.dims.upperArm, 0])];
  out.push({ id: "armCloth", role: "cloth", depth: project(cam, ap(r.upper.L, [0, -0.4 * r.dims.upperArm, 0])).z - 0.08 * hh, polys: sweep(cam, sl, SLEEVE_DRAPE, { hh, side: 1, n: 8, caps: [false, false] }), size: project(cam, J.shoulderL).s * 0.12, marks: [], over: ["upperArmL", "torso"], seams: [{ at: P2(cam, J.shoulderL), r: 0.3 * hh * project(cam, J.shoulderL).s, with: "upperCloth" }] });
  return out;
};

// the beard frames the mouth: two cheek masses and a chin mass that starts below the lower lip
const beard = (r: Rig, cam: Camera, M: (q: V3) => V3, R: import("../../character/math3").M3): Part => {
  const hh = r.dims.hh, B = (c: V3, rr: V3): Blob => ({ c: M(c), R, r: mul(rr, hh) });
  const side = (k: number) => [B([k * 0.34, 0.42, -0.02], [0.07, 0.1, 0.08]), B([k * 0.31, 0.22, 0.06], [0.09, 0.11, 0.1]), B([k * 0.24, 0.06, 0.18], [0.1, 0.1, 0.11]), B([k * 0.15, -0.06, 0.24], [0.1, 0.1, 0.1])];
  const bp: BlobPart = { id: "beard", role: "beard", groups: [{ blobs: side(1), mode: "hull" }, { blobs: side(-1), mode: "hull" },
    { blobs: [B([0, 0.02, 0.3], [0.13, 0.07, 0.1]), B([0.12, -0.08, 0.25], [0.12, 0.1, 0.1]), B([-0.12, -0.08, 0.25], [0.12, 0.1, 0.1]), B([0, -0.3, 0.24], [0.2, 0.14, 0.12]), B([0, -0.5, 0.2], [0.14, 0.1, 0.1])], mode: "hull" }],
    over: ["head", "neck", "torso", "upperCloth"], depthAt: M([0, 0.05, 0.5]) };
  return toPart(cam, bp);
};
const moustache = (r: Rig, cam: Camera, M: (q: V3) => V3, R: import("../../character/math3").M3): Part => {
  const hh = r.dims.hh, B = (c: V3, rr: V3): Blob => ({ c: M(c), R, r: mul(rr, hh) });
  return toPart(cam, { id: "moustache", role: "beard", groups: [{ blobs: [B([-0.15, 0.17, 0.36], [0.05, 0.05, 0.035]), B([-0.08, 0.235, 0.44], [0.06, 0.03, 0.035]), B([0, 0.255, 0.47], [0.045, 0.025, 0.035]), B([0.08, 0.235, 0.44], [0.06, 0.03, 0.035]), B([0.15, 0.17, 0.36], [0.05, 0.05, 0.035])], mode: "chain" }], over: ["head", "nose", "beard"], depthAt: M([0, 0.26, 0.52]) });
};
const FACE = { line: "line", pupil: "pupil", white: "white", blush: "blush", brow: "hairLine", mouth: "mouth", lip: "lip" };

export const valluvarScene = (p: Pose, cam: Camera): Scene => {
  const b = build(VALLUVAR_SPEC, p, cam), r = b.rig, h = b.head;
  const hidden = new Set(["hips", "thighL", "thighR", "shinL", "shinR", "footL", "footR"]);   // the feet tuck under the veshti
  b.parts = b.parts.filter((q) => !hidden.has(q.id));
  const sc = assemble(cam, b, p, FACE, { character: "valluvar", version: "1.0.0" }, (parts) => {
    const head = parts.find((q) => q.id === "head")!, st = moustache(r, cam, h.M, h.f.R), bd = beard(r, cam, h.M, h.f.R);
    // the lips sit in the beard's gap: carry the mouth marks onto the moustache so the beard never paints over them
    const lip = head.marks.filter((m) => m.kind !== "dot" && m.tag === "mouth"); head.marks = head.marks.filter((m) => !lip.includes(m)); st.marks.push(...lip);
    const hair = hairCap(h, "hair", { front: 0.9, side: 0.7, back: 0.55, lift: 0.03, sideburn: 0.2, volume: [{ c: [0, 1.1, -0.12], r: [0.2, 0.17, 0.2] }] });
    return [...cloth(r, cam), bd, st, hair];
  });
  return { ...sc, ground: null };   // seated on a platform: no floor shadow (the shot paints its own)
};

// ---- the seated pose: sukhasana, legs crossed (right shin in front), on a platform whose top is at `seat`
export const seated = (o: { x?: number; z?: number; yaw?: number; seat: number; joints?: Record<string, number>; face?: Record<string, number>; hands?: Pose["hands"] }): Pose => {
  const D = VDIMS, x = o.x ?? 0, z = o.z ?? 0, yaw = o.yaw ?? 0, c = Math.cos((yaw * Math.PI) / 180), s = Math.sin((yaw * Math.PI) / 180);
  const W = (v: V3): V3 => [x + c * v[0] + s * v[2], v[1], z - s * v[0] + c * v[2]];
  const Y = o.seat;
  let p: Pose = { root: [x, Y + 0.1, z], yaw, joints: { hipFlexL: 80, hipFlexR: 80, hipAbdL: 35, hipAbdR: 35, hipRotL: 40, hipRotR: 40, kneeL: 130, kneeR: 130, spineBend: 4, shoulderRaiseL: 8, shoulderRaiseR: 8, shoulderSwingL: 15, shoulderSwingR: 15, elbowL: 20, elbowR: 20, ...(o.joints ?? {}) }, expression: o.face ?? {}, hands: o.hands ?? { L: "relaxed", R: "relaxed" }, plant: false };
  const T = { kneeL: W([0.44, Y + 0.13, 0.26]), kneeR: W([-0.44, Y + 0.13, 0.26]), ankleL: W([-0.16, Y + 0.07, 0.2]), ankleR: W([0.14, Y + 0.12, 0.26]) };
  const d = (a: V3, b: V3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  for (const sd of ["L", "R"] as const) p = solve(p, ["hipFlex", "hipAbd", "hipRot", "knee"].map((k) => k + sd), (q) => { const r = fk(D, q); return d(r.joints["knee" + sd], T[("knee" + sd) as "kneeL"]) + d(r.joints["ankle" + sd], T[("ankle" + sd) as "ankleL"]); }, 80, 12);
  return p;
};
export const valluvarRig = (p: Pose) => fk(VDIMS, p);
