// THE THIRUKKURAL CAST: Velu Thatha and Arun, two recurring characters for Tamil Thirukkural Shorts.
// Built the way theo/baker.ts builds a specific man: the skeleton is the realistic adult canon, and
// everything SEEN is a designed sweep along the joints (character/design.ts). Shots pose them; they
// never redraw them.
//
// VELU THATHA (வேலு தாத்தா): a grandfather in his late sixties, 1.70 m, soft middle, sloping shoulders.
//   Short grey hair receding at the temples, a full WHITE moustache, warm brown skin; a cream
//   half-sleeve shirt worn over a white VESHTI with a gold border, a white thundu over his left
//   shoulder, leather sandals.
// ARUN (அருண்): a young man in his twenties, 1.75 m, slim. Black hair with a soft quiff, warm brown
//   skin, a muted olive shirt with sleeves rolled past the elbow, dark trousers, brown shoes.
// Reference opened: Hogarth "Dynamic Wrinkles and Drapery" (a wrapped cloth falls straight from the
// waist and breaks over the feet); the baker module for sleeve, forearm and boot tables.
import type { P } from "../../core";
import { Blob, Camera, V3, add, mix3, mul, mv, norm, project, sub, DEG } from "../../character/math3";
import { type Section, type Station, jointed, station, stationU, sweep } from "../../character/design";
import { type BlobPart, toPart } from "../../character/build";
import type { Character, Part, Pose, Scene } from "../../character/types";
import { type Rig, SIDES, sgn, dimsFromCanon, fk } from "../../character/human/skeleton";
import { assemble, build, checkPose, type FigureSpec } from "../../character/human/figure";
import { hairCap, type Ell } from "../../character/human/head";
import { viewOf } from "../../character/view25d";
import { reach, stand } from "../../character/human/balance";
import { THEO_SPEC } from "../theo/index";
import type { Palette } from "../../character/render/storybook";

export type Who = "velu" | "arun";
export const SPEC: Record<Who, FigureSpec> = { velu: { ...THEO_SPEC, height: 1.7 }, arun: { ...THEO_SPEC, height: 1.75 } };
export const DIMS = { velu: dimsFromCanon(SPEC.velu.canon, 1.7), arun: dimsFromCanon(SPEC.arun.canon, 1.75) };

const COMMON = { white: { base: "#fffaf3", shade: "#e6dccd" }, pupil: { base: "#3a2a20", shade: "#22180f" }, mouth: { base: "#5e2b26", shade: "#40201a" }, lip: { base: "#9c5a4c", shade: "#7a4236" },
  blush: { base: "#c9715e", shade: "#a85a48" }, nail: { base: "#d9a888", shade: "#b98a6c" }, hairLine: { base: "#2a201c", shade: "#1c1512" } };
export const PALETTE: Record<Who, Palette> = {
  velu: { ...COMMON, skin: { base: "#b47c55", shade: "#8c5b3c" }, hair: { base: "#d8d4cc", shade: "#a9a39a" }, hairLine: { base: "#8d877e", shade: "#6c665e" }, stache: { base: "#f6f3ec", shade: "#cfc9be" },
    shirt: { base: "#f1e3c2", shade: "#cdb98f" }, veshti: { base: "#fbf8f0", shade: "#d9d2c3" }, gold: { base: "#d9a93e", shade: "#a87c22" }, maroon: { base: "#8e2a22", shade: "#6a1d17" },
    thundu: { base: "#fdfbf6", shade: "#dcd5c6" }, sandal: { base: "#7a4a2a", shade: "#5a3420" } },
  arun: { ...COMMON, skin: { base: "#a66c45", shade: "#7d4e30" }, hair: { base: "#2a2322", shade: "#161212" },
    shirt: { base: "#7d8752", shade: "#596238" }, shirtDark: { base: "#4f5730", shade: "#3a4122" }, trousers: { base: "#3d4256", shade: "#282c3c" }, shoes: { base: "#5a3828", shade: "#3c2418" } },
};

// ---- designed masses (head units: [u, lateral, medial, front, back])
const SHIRT_VELU: Section[] = [[0, 0.7, 0.7, 0.5, 0.5], [0.24, 0.68, 0.68, 0.55, 0.44], [0.5, 0.7, 0.7, 0.52, 0.42], [0.76, 0.69, 0.69, 0.4, 0.37], [0.86, 0.64, 0.64, 0.33, 0.31], [0.93, 0.46, 0.46, 0.27, 0.27], [1, 0.24, 0.24, 0.22, 0.22]];   // a soft middle, worn loose over the veshti
const SHIRT_ARUN: Section[] = [[0, 0.58, 0.58, 0.41, 0.43], [0.24, 0.56, 0.56, 0.42, 0.38], [0.5, 0.6, 0.6, 0.42, 0.38], [0.76, 0.66, 0.66, 0.38, 0.35], [0.86, 0.63, 0.63, 0.32, 0.3], [0.93, 0.45, 0.45, 0.26, 0.26], [1, 0.23, 0.23, 0.21, 0.21]];
const HALF_SLEEVE: Section[] = [[0, 0.13, 0.11, 0.15, 0.15], [0.2, 0.22, 0.19, 0.22, 0.21], [0.7, 0.23, 0.2, 0.22, 0.21], [1, 0.24, 0.22, 0.23, 0.22]];      // a wide short sleeve, open at the hem
const SLEEVE: Section[] = [[0, 0.12, 0.1, 0.14, 0.14], [0.12, 0.2, 0.17, 0.2, 0.19], [0.3, 0.21, 0.18, 0.21, 0.2], [0.58, 0.175, 0.165, 0.18, 0.18], [0.84, 0.17, 0.165, 0.17, 0.17], [0.9, 0.21, 0.21, 0.21, 0.21], [1, 0.21, 0.21, 0.21, 0.21]];
// the bare arm, upper arm into forearm: e = where the elbow falls along it
const BARE_ARM = (e: number): Section[] => [[0, 0.16, 0.15, 0.16, 0.16], [e, 0.15, 0.145, 0.15, 0.155], [e + 0.2 * (1 - e), 0.185, 0.16, 0.165, 0.16], [e + 0.55 * (1 - e), 0.145, 0.13, 0.125, 0.125], [1, 0.1, 0.09, 0.075, 0.075]];
const FOREARM: Section[] = [[0, 0.165, 0.155, 0.16, 0.165], [0.2, 0.19, 0.16, 0.165, 0.16], [0.55, 0.145, 0.13, 0.125, 0.125], [1, 0.1, 0.09, 0.075, 0.075]];
const TROUSER: Section[] = [[0, 0.33, 0.29, 0.32, 0.36], [0.3, 0.29, 0.25, 0.29, 0.29], [0.5, 0.22, 0.2, 0.22, 0.2], [0.66, 0.22, 0.2, 0.2, 0.23], [0.94, 0.19, 0.19, 0.19, 0.19], [1, 0.2, 0.2, 0.2, 0.2]];
const VESHTI: Section[] = [[0, 0.7, 0.7, 0.52, 0.5], [0.3, 0.74, 0.74, 0.5, 0.5], [0.7, 0.77, 0.77, 0.48, 0.48], [1, 0.84, 0.84, 0.55, 0.55]];        // one wrapped tube from the waist, widening a little to the hem
const SHOE: Section[] = [[0, 0.14, 0.14, 0.14, 0.14], [0.45, 0.17, 0.17, 0.12, 0.12], [0.85, 0.165, 0.165, 0.1, 0.1], [1, 0.13, 0.13, 0.07, 0.07]];
const SANDAL: Section[] = [[0, 0.13, 0.13, 0.09, 0.09], [0.45, 0.16, 0.16, 0.08, 0.08], [0.85, 0.155, 0.155, 0.07, 0.07], [1, 0.12, 0.12, 0.05, 0.05]];
const THUNDU: Section[] = [[0, 0.13, 0.13, 0.02, 0.02], [0.5, 0.15, 0.15, 0.02, 0.02], [1, 0.16, 0.16, 0.02, 0.02]];                                 // a narrow flat cloth

const P2 = (cam: Camera, v: V3): P => { const q = project(cam, v); return [q.x, q.y]; };
const mk = (id: string, role: string, polys: P[][], cam: Camera, at: V3, bias: number, o: Partial<Part> = {}): Part => { const q = project(cam, at); return { id, role, depth: q.z + bias, polys, size: q.s * 0.14, marks: [], ...o }; };
const faces = (cam: Camera, at: V3, n: V3) => { const v = norm(sub(cam.eye, at)); return n[0] * v[0] + n[1] * v[1] + n[2] * v[2]; };

const drawn = (who: Who, r: Rig, cam: Camera): Part[] => {
  const hh = r.dims.hh, out: Part[] = [], C = r.chest, velu = who === "velu";
  const shirtSt: Station[] = [station(r.pelvis, [0, velu ? -0.12 * hh : -0.02 * hh, 0]), station(r.lumbar), station(C, [0, 0.45 * hh, 0]), station(C, [0, 1.0 * hh, 0]), station(C, [0, 1.24 * hh, -0.05 * hh])];
  const shirt = mk("shirt", "shirt", sweep(cam, shirtSt, velu ? SHIRT_VELU : SHIRT_ARUN, { hh, side: 1, n: 12, caps: [false, false] }), cam, r.joints.chest, 0, { over: velu ? ["veshti"] : ["legL", "legR", "seat"] });
  // the placket and buttons down the front, and a breast pocket on his left
  if (faces(cam, apply0(C, [0, 0.5 * hh, 0.5 * hh]), mv(C.R, [0, 0, 1])) > 0.1) {
    const w = Math.max(0.8, project(cam, r.joints.chest).s * hh * 0.012);
    shirt.marks.push({ kind: "line", pts: [0.95, 0.6, 0.25, -0.05].map((y) => P2(cam, apply0(C, [0.02 * hh, y * hh, (velu ? 0.56 : 0.45) * hh]))).concat([P2(cam, apply0(r.pelvis, [0.02 * hh, (velu ? -0.1 : 0) * hh, (velu ? 0.52 : 0.43) * hh]))]), role: velu ? "gold" : "shirtDark", w, alpha: 0.5 });
    [0.8, 0.5, 0.2, -0.1].forEach((y) => { const q = P2(cam, apply0(C, [0.05 * hh, y * hh, (velu ? 0.58 : 0.47) * hh])); shirt.marks.push({ kind: "dot", at: q, rx: w * 1.6, ry: w * 1.6, rot: 0, role: velu ? "gold" : "white", alpha: 0.85 }); });
    const pk = [[0.18, 0.78], [0.42, 0.78], [0.42, 0.5], [0.18, 0.5]].map(([x, y]) => P2(cam, apply0(C, [x * hh, y * hh, (velu ? 0.55 : 0.45) * hh])));
    shirt.marks.push({ kind: "line", pts: [...pk, pk[0]], role: velu ? "veshti" : "shirtDark", w: w * 0.9, alpha: velu ? 0 : 0.6 });
    if (velu) shirt.marks.push({ kind: "line", pts: [...pk, pk[0]], role: "line", w: w * 0.8, alpha: 0.35 });
  }
  out.push(shirt);
  for (const s of SIDES) {
    const k = sgn(s) as 1 | -1;
    if (velu) {   // a half sleeve to just above the elbow, the brown arm below it
      const sl: Station[] = [station(r.upper[s], [-k * 0.03 * hh, -0.02 * hh, 0]), station(r.upper[s], [0, -0.7 * r.dims.upperArm, 0])];
      out.push(mk("sleeve" + s, "shirt", sweep(cam, sl, HALF_SLEEVE, { hh, side: k, n: 8, caps: [false, true] }), cam, apply0(r.upper[s], [0, -0.4 * r.dims.upperArm, 0]), -0.07 * hh, { seams: [{ at: P2(cam, r.joints["shoulder" + s]), r: 0.3 * hh * project(cam, r.joints["shoulder" + s]).s, with: "shirt" }] }));
      // ONE bare arm from under the sleeve to the wrist, bent at the elbow (no seam line across it)
      const ua: Station[] = [station(r.upper[s], [0, -0.4 * r.dims.upperArm, 0]), station(r.fore[s]), station(r.hand[s], [0, 0.02 * hh, 0])];
      out.push(mk("forearm" + s, "skin", jointed(cam, ua, BARE_ARM(stationU(ua, 1)), { hh, side: k, n: 12, cuts: [stationU(ua, 1)], caps: [false, true] }), cam, apply0(r.fore[s], [0, -0.4 * r.dims.forearm, 0]), -0.055 * hh, { over: [] }));
    } else {
      const sl: Station[] = [station(r.upper[s], [-k * 0.03 * hh, -0.02 * hh, 0]), station(r.fore[s]), station(r.fore[s], [0, -0.35 * r.dims.forearm, 0])];
      out.push(mk("sleeve" + s, "shirt", jointed(cam, sl, SLEEVE, { hh, side: k, n: 10, cuts: [stationU(sl, 1)] }), cam, r.joints["elbow" + s], -0.06 * hh, { seams: [{ at: P2(cam, r.joints["shoulder" + s]), r: 0.3 * hh * project(cam, r.joints["shoulder" + s]).s, with: "shirt" }] }));
    }
    if (!velu) { const fa: Station[] = [station(r.fore[s], [0, -0.05 * hh, 0]), station(r.hand[s], [0, 0.02 * hh, 0])];
      out.push(mk("forearm" + s, "skin", sweep(cam, fa, FOREARM, { hh, side: k, n: 10, caps: [false, true] }), cam, apply0(r.fore[s], [0, -0.6 * r.dims.forearm, 0]), -0.055 * hh, { over: [] })); }
    const ft: Station[] = [station(r.foot[s], [0, -0.22 * hh, -0.18 * hh]), station(r.foot[s], [0, -0.22 * hh, 0.25 * hh]), station(r.toes[s], [0, -0.03 * hh, 0.14 * hh])];
    if (velu) {
      out.push(mk("foot" + s, "sandal", sweep(cam, ft, SANDAL, { hh, side: k, n: 8 }), cam, apply0(r.foot[s], [0, 0, 0.1 * hh]), -0.03 * hh));
      const top: Station[] = [station(r.foot[s], [0, -0.12 * hh, -0.1 * hh]), station(r.foot[s], [0, -0.14 * hh, 0.22 * hh]), station(r.toes[s], [0, 0.0, 0.12 * hh])];
      out.push(mk("toes" + s, "skin", sweep(cam, top, [[0, 0.11, 0.11, 0.07, 0.07], [0.6, 0.13, 0.13, 0.06, 0.06], [1, 0.1, 0.1, 0.04, 0.04]], { hh, side: k, n: 8 }), cam, apply0(r.foot[s], [0, 0.02 * hh, 0.12 * hh]), -0.035 * hh, { over: ["foot" + s] }));
    } else {
      const lg: Station[] = [station(r.thigh[s]), station(r.shin[s]), station(r.foot[s], [0, 0.04 * hh, 0])];
      out.push(mk("leg" + s, "trousers", jointed(cam, lg, TROUSER, { hh, side: k, n: 10, cuts: [stationU(lg, 1)] }), cam, r.joints["knee" + s], -0.02 * hh));
      out.push(mk("foot" + s, "shoes", sweep(cam, ft, SHOE, { hh, side: k, n: 8 }), cam, apply0(r.foot[s], [0, 0, 0.1 * hh]), -0.03 * hh, { over: ["leg" + s] }));
    }
  }
  if (!velu) {   // the trouser SEAT: waistband to crotch, so no gap shows between the legs under the shirt hem
    const se: Station[] = [station(r.pelvis, [0, 0.2 * hh, 0]), station(r.pelvis, [0, -0.42 * hh, 0.01 * hh])];
    out.push(mk("seat", "trousers", sweep(cam, se, [[0, 0.6, 0.6, 0.4, 0.44], [0.6, 0.62, 0.62, 0.38, 0.46], [1, 0.4, 0.4, 0.3, 0.36]], { hh, side: 1, n: 8, caps: [false, false] }), cam, r.joints.pelvis, 0.01 * hh, { over: [] }));
  }
  if (velu) {
    // the VESHTI: one wrapped tube from the waist to just above the ankles, centred between the legs
    const knees = mix3(r.joints.kneeL, r.joints.kneeR, 0.5), ankles = mix3(r.joints.ankleL, r.joints.ankleR, 0.5);
    const vs: Station[] = [station(r.pelvis, [0, 0.18 * hh, 0.02 * hh]), { at: add(knees, [0, 0, -0.04 * hh]), frame: r.pelvis }, { at: add(ankles, [0, 0.06 * hh, -0.02 * hh]), frame: r.pelvis }];
    const veshti = mk("veshti", "veshti", sweep(cam, vs, VESHTI, { hh, side: 1, n: 12, caps: [false, true] }), cam, r.joints.pelvis, 0.05 * hh);
    const fwd = norm(mv(r.pelvis.R, [0, 0, 1])), side = norm(mv(r.pelvis.R, [1, 0, 0])), w = Math.max(0.9, project(cam, r.joints.pelvis).s * hh * 0.013);
    const hemC = add(ankles, [0, 0.08 * hh, -0.02 * hh]), ring = (y: number, rad: number) => Array.from({ length: 19 }, (_, i) => { const a = (-90 + i * 10) * DEG; return add(add(hemC, [0, y, 0]), add(mul(side, Math.sin(a) * rad * hh), mul(fwd, Math.cos(a) * 0.56 * hh))); });
    if (faces(cam, add(hemC, mul(fwd, 0.5 * hh)), fwd) > 0) {
      // the gold zari border above the hem and its thin maroon line, the front pleat falling from the tuck
      veshti.marks.push({ kind: "line", pts: ring(0.1 * hh, 0.83).map((v) => P2(cam, v)), role: "gold", w: w * 4.2, alpha: 0.95 });
      veshti.marks.push({ kind: "line", pts: ring(0.2 * hh, 0.82).map((v) => P2(cam, v)), role: "maroon", w: w * 1.1, alpha: 0.8 });
      const tuck = apply0(r.pelvis, [0.12 * hh, 0.1 * hh, 0.52 * hh]);
      veshti.marks.push({ kind: "line", pts: [0, 0.3, 0.6, 1].map((t) => P2(cam, add(mix3(tuck, add(hemC, add(mul(side, 0.18 * hh), mul(fwd, 0.5 * hh))), t), mul(side, Math.sin(t * Math.PI) * 0.03 * hh)))), role: "line", w: w * 0.9, alpha: 0.5 });
      veshti.marks.push({ kind: "line", pts: [0, 0.5, 1].map((t) => P2(cam, add(mix3(apply0(r.pelvis, [-0.3 * hh, 0, 0.48 * hh]), add(hemC, add(mul(side, -0.35 * hh), mul(fwd, 0.47 * hh))), t), [0, 0, 0]))), role: "line", w: w * 0.7, alpha: 0.3 });
    }
    out.push(veshti);
    // the THUNDU over his left shoulder: from behind the shoulder, over it, down his chest
    const th: Station[] = [station(C, [0.36 * hh, 1.15 * hh, -0.25 * hh]), station(C, [0.38 * hh, 1.3 * hh, 0.15 * hh]), station(C, [0.36 * hh, 0.7 * hh, 0.6 * hh]), station(r.lumbar, [0.36 * hh, 0.0, 0.6 * hh])];
    const front = faces(cam, apply0(C, [0.36 * hh, 0.6 * hh, 0.6 * hh]), mv(C.R, [0, 0, 1])) > 0;
    const thundu = mk("thundu", "thundu", sweep(cam, th, THUNDU, { hh, side: 1, n: 10, caps: [false, true] }), cam, apply0(C, [0.36 * hh, 0.7 * hh, 0.6 * hh]), front ? -0.25 * hh : 0.4 * hh, { over: front ? ["shirt", "veshti"] : [] });
    if (front) { const e0 = apply0(r.lumbar, [0.36 * hh, 0.18 * hh, 0.62 * hh]); thundu.marks.push({ kind: "line", pts: [P2(cam, add(e0, mul(side, -0.15 * hh))), P2(cam, add(e0, mul(side, 0.15 * hh)))], role: "gold", w: w * 3, alpha: 0.9 }); }
    out.push(thundu);
  }
  return out;
};
const apply0 = (f: { R: import("../../character/math3").M3; p: V3 }, l: V3): V3 => add(f.p, mv(f.R, l));

// the white moustache (Velu): fuller than the baker's, the ends dropping past the corners of the mouth
const moustache = (r: Rig, cam: Camera, headM: (q: V3) => V3, headR: import("../../character/math3").M3): Part => {
  const hh = r.dims.hh, B = (c: V3, rr: V3): Blob => ({ c: headM(c), R: headR, r: mul(rr, hh) });
  const bp: BlobPart = { id: "moustache", role: "stache", groups: [{ blobs: [B([-0.13, 0.205, 0.39], [0.055, 0.04, 0.035]), B([-0.075, 0.245, 0.44], [0.065, 0.035, 0.035]), B([0, 0.262, 0.47], [0.055, 0.03, 0.035]), B([0.075, 0.245, 0.44], [0.065, 0.035, 0.035]), B([0.13, 0.205, 0.39], [0.055, 0.04, 0.035])], mode: "chain" }], over: ["head", "nose"], depthAt: headM([0, 0.26, 0.5]) };
  return toPart(cam, bp);
};
const QUIFF: Ell[] = [{ c: [-0.03, 0.98, 0.16], r: [0.34, 0.12, 0.25] }];
const FACE = { line: "line", pupil: "pupil", white: "white", blush: "blush", brow: "hairLine", mouth: "mouth", lip: "lip" };

export const tamilScene = (who: Who, p: Pose, cam: Camera): Scene => {
  const spec = SPEC[who], b = build(spec, p, cam), r = b.rig, h = b.head, velu = who === "velu";
  const hidden = new Set(["torso", "hips", "upperArmL", "upperArmR", "foreArmL", "foreArmR", "thighL", "thighR", "shinL", "shinR", "footL", "footR"]);
  b.parts = b.parts.filter((q) => !hidden.has(q.id));
  const sc = assemble(cam, b, p, { ...FACE, brow: velu ? "hair" : "hairLine" }, { character: who, version: "1.0.0" }, (parts) => {
    const head = parts.find((q) => q.id === "head")!, out: Part[] = [...drawn(who, r, cam)];
    if (velu) {
      const st = moustache(r, cam, h.M, h.f.R); if (Math.abs(viewOf(cam, h.f).yaw) > 100) { st.over = []; st.depth = head.depth + 0.2 * r.dims.hh; }
      const lipMarks = head.marks.filter((m) => m.kind !== "dot" && m.tag === "mouth"); head.marks = head.marks.filter((m) => !lipMarks.includes(m)); st.marks.push(...lipMarks);
      out.push(st);
      // short grey hair, high at the temples; a few strokes of darker grey where it turns
      const hair = hairCap(h, "hair", { front: 0.93, side: 0.5, back: 0.22, lift: 0.03, sideburn: 0.12 });
      [-1, 1].forEach((s) => { const pts: P[] = [0, 1, 2, 3].map((i) => P2(cam, h.M([s * 0.37, 0.5 + i * 0.05, 0.1 - i * 0.02]))); if (faces(cam, h.M([s * 0.37, 0.55, 0.1]), mv(h.f.R, [s, 0, 0.2])) > 0.15) hair.marks.push({ kind: "line", pts, role: "hairLine", w: Math.max(1, head.size * 0.025), alpha: 0.7 }); });
      out.push(hair);
    } else out.push(hairCap(h, "hair", { front: 0.84, side: 0.6, back: 0.3, lift: 0.045, sideburn: 0.16, volume: QUIFF }));
    return out;
  });
  return sc;
};

export const makeCharacter = (who: Who): Character => ({
  id: who, name: who === "velu" ? "Velu Thatha" : "Arun", version: "1.0.0", canonId: "adult",
  description: who === "velu" ? "Grandfather, late sixties: short grey hair, white moustache, cream half-sleeve shirt, white veshti with gold border, thundu, sandals." : "Young man, twenties: black hair with a quiff, olive shirt with rolled sleeves, dark trousers, brown shoes.",
  roles: {}, features: [], pose: (p: Pose) => { checkPose(p, who); return p; }, toScene: (p: Pose, cam: Camera) => tamilScene(who, p, cam),
});

// ---- POSES. Feet placed, legs solved, weight over the support, hands sent to targets (world metres).
const turnY = (yaw: number) => (v: V3): V3 => mv([Math.cos(yaw * DEG), 0, Math.sin(yaw * DEG), 0, 1, 0, -Math.sin(yaw * DEG), 0, Math.cos(yaw * DEG)], v);
export type Stance = { who: Who; at: [number, number]; yaw: number; joints?: Record<string, number>; face?: Record<string, number>; hands?: Pose["hands"] };
export const standAt = (o: Stance): Pose => {
  const D = DIMS[o.who], T = turnY(o.yaw), at: V3 = [o.at[0], 0, o.at[1]];
  let p: Pose = { root: [o.at[0], D.root, o.at[1]], yaw: o.yaw, joints: { shoulderRaiseL: 7, shoulderRaiseR: 7, shoulderSwingL: 15, shoulderSwingR: 15, elbowL: 12, elbowR: 12, ...(o.joints ?? {}) }, expression: o.face ?? {}, hands: o.hands ?? { L: "relaxed", R: "relaxed" }, plant: false };
  const feet = { L: add(at, T([0.1, D.ankleH, 0])), R: add(at, T([-0.1, D.ankleH, 0.02])) };
  return stand(D, p, feet, [o.at[0], o.at[1] + 0.03], {});
};
export const reachTo = (who: Who, p: Pose, s: "L" | "R", target: V3, seed: Record<string, number> = {}, keep: Record<string, number> = {}): Pose => {
  const D = DIMS[who]; let q = { ...p, joints: { ...p.joints, ...seed } };
  for (let k = 0; k < 2; k++) q = reach(D, q, s, target, keep);
  return q;
};
export const rigOf = (who: Who, p: Pose) => fk(DIMS[who], p);
