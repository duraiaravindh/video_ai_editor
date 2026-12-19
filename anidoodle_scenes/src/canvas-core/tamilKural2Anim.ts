// THIRUKKURAL #2, STORYBOOK: the five silent scene clips for the Shorts pipeline (scene1..5.mp4).
// Same cast, same courtyard as tamilKural2.ts (the approved stills). v2: CLOSER shots (faces 2-3x
// bigger on a phone), a hook that moves in frame 0, and broader acting.
// Every scene is 9 s (270 frames at 30 fps); the pipeline trims each to its narration beat.
//   1 kural          SLAM: Arun drops a seventh book on his stack (frame 0 is already moving), then
//                    turns to the lens with a smug grin. Close on him and the books.
//   2 hook_line      low angle (he thinks he is big): hands on hips, chest out, chin up, a little strut
//   3 story_beat     two-shot: Arun looks away, smug; Thatha's hand lands on his shoulder; Arun's head
//                    snaps round (surprised), his hands come off his hips, he listens; Thatha explains broadly
//   4 dialogue_line  close-up: Arun's head sinks to his books, brows up in the middle, a hand to his heart
//   5 punchline      two-shot: a deep vanakkam bow; Thatha beams, raises his hand in blessing, nods twice
// Poses between keys are joint-space blends of solved, balanced key poses (each actor keeps his feet).
import { Gfx, PENCIL, type Ctx, type Env } from "./core";
import type { Film } from "./film";
import { camera, type Camera, type V3 } from "./character/math3";
import type { HandPose, Pose } from "./character/types";
import { standAt, reachTo, rigOf, type Who } from "./characters/tamil";
import { W, H, BOOKS, BOOK_TOP7, ARUN_AT, drawRoom, drawCast, paperBg, orientHand, unit, local, sub3, ap, hh, type Actor } from "./tamilKural2";

const N = 270;
const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const ramp = (f: number, a: number, b: number) => ease((f - a) / (b - a));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const memo = <T,>(fn: () => T) => { let v: T | undefined; return () => (v ??= fn()); };
const bump = (f: number, a: number, up: number, hold: number, down: number) => ramp(f, a, a + up) * (1 - ramp(f, a + up + hold, a + up + hold + down));

const handRec = (h?: HandPose): Record<string, number> => (!h ? { relaxed: 1 } : typeof h === "string" ? { [h]: 1 } : "angles" in h ? { relaxed: 1 } : (h as Record<string, number>));
const mixHand = (a: HandPose | undefined, b: HandPose | undefined, t: number): Record<string, number> => {
  const A = handRec(a), B = handRec(b), sa = Object.values(A).reduce((x, y) => x + y, 0) || 1, sb = Object.values(B).reduce((x, y) => x + y, 0) || 1, o: Record<string, number> = {};
  for (const [k, v] of Object.entries(A)) o[k] = (o[k] ?? 0) + (v / sa) * (1 - t);
  for (const [k, v] of Object.entries(B)) o[k] = (o[k] ?? 0) + (v / sb) * t;
  return o;
};
const mixRec = (a: Record<string, number>, b: Record<string, number>, t: number) => { const o: Record<string, number> = {}; for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) o[k] = lerp(a[k] ?? 0, b[k] ?? 0, t); return o; };
export const lerpPose = (a: Pose, b: Pose, t: number): Pose => t <= 0 ? a : t >= 1 ? b : ({
  root: [lerp(a.root[0], b.root[0], t), lerp(a.root[1], b.root[1], t), lerp(a.root[2], b.root[2], t)], yaw: lerp(a.yaw, b.yaw, t),
  joints: mixRec(a.joints, b.joints, t), expression: mixRec(a.expression, b.expression, t),
  hands: { L: mixHand(a.hands?.L, b.hands?.L, t), R: mixHand(a.hands?.R, b.hands?.R, t) }, plant: false,
});
const withJ = (p: Pose, j: Record<string, number>, e?: Record<string, number>): Pose => ({ ...p, joints: { ...p.joints, ...j }, expression: e ? { ...e } : p.expression });
const addJ = (p: Pose, j: Record<string, number>): Pose => { const o = { ...p.joints }; for (const [k, v] of Object.entries(j)) o[k] = (o[k] ?? 0) + v; return { ...p, joints: o }; };
// breathing, a slow head drift and blinks (a 5-frame lid close every ~3.5 s, offset per character)
export const life = (p: Pose, f: number, seed: number): Pose => {
  const e = { ...p.expression }, tau = Math.PI * 2;
  const q = addJ(p, { spineBend: 0.9 * Math.sin((tau * f) / 100 + seed), headNod: 0.8 * Math.sin((tau * f) / 150 + seed * 2), headTilt: 0.6 * Math.sin((tau * f) / 190 + seed * 3) });
  const ph = (f + Math.round(seed * 41)) % 104, bl = ph < 5 ? 1 - Math.abs(ph - 2) / 2.5 : 0;
  if (bl > 0) { e.lidUpper = Math.max(e.lidUpper ?? 0, bl); e.lidLower = Math.max(e.lidLower ?? 0, bl * 0.5); }
  return { ...q, expression: e };
};

const VA: [number, number] = [0.08, 0.24];              // Thatha in the two-shots
const BOOK_C: V3 = [(BOOKS.x0 + BOOKS.x1) / 2, BOOK_TOP7, (BOOKS.z0 + BOOKS.z1) / 2];
const hipPt = (who: Who, p: Pose, s: "L" | "R"): V3 => { const r = rigOf(who, p), k = s === "L" ? 1 : -1; return ap(r.pelvis as never, [k * 0.76 * hh(who), 0.24 * hh(who), -0.02 * hh(who)]); };
const handsOnHips = (who: Who, p: Pose): Pose => {
  let a = reachTo(who, p, "L", hipPt(who, p, "L"), { shoulderSwingL: -12, shoulderRaiseL: 40, elbowL: 95, wristFlexL: 10, pronationL: 40, shoulderTwistL: 20 }, { shoulderSwingL: -12 });
  a = reachTo(who, a, "R", hipPt(who, a, "R"), { shoulderSwingR: -12, shoulderRaiseR: 40, elbowR: 95, wristFlexR: 10, pronationR: 40, shoulderTwistR: 20 }, { shoulderSwingR: -12 });
  return a;
};
const SMUG = { smile: 0.78, cheek: 0.55, lidLower: 0.5, lidUpper: 0.2, browRaise: 0.55 };

// ---- key poses (solved once)
export const K: Record<string, () => Pose> = {
  // 1: the slam
  slamUp: memo(() => { let a = standAt({ who: "arun", at: ARUN_AT, yaw: 10, joints: { headNod: -6, neckTwist: 10 }, face: { smile: 0.45, browRaise: 0.4, lookX: 0.5, lookY: -0.2 }, hands: { L: "open", R: "relaxed" } });
    a = reachTo("arun", a, "L", [BOOK_C[0] - 0.02, BOOK_C[1] + 0.3, BOOK_C[2]], { shoulderSwingL: 60, shoulderRaiseL: 50, elbowL: 60 });
    return orientHand("arun", a, "L", unit([0.2, 0, -1]), [0, -1, 0]); }),
  slamDown: memo(() => { let a = K.slamUp(); a = reachTo("arun", a, "L", [BOOK_C[0] - 0.02, BOOK_C[1] + 0.07, BOOK_C[2]]); return orientHand("arun", a, "L", unit([0.2, -0.1, -1]), [0, -1, 0]); }),
  slamSmug: memo(() => withJ(K.slamDown(), { headNod: -12, neckBend: -6, neckTwist: -14, headTilt: -6, spineBend: -6 }, { ...SMUG, lookX: -0.15 })),
  // 2: the boast, from below
  boast: memo(() => handsOnHips("arun", standAt({ who: "arun", at: ARUN_AT, yaw: -6, joints: { spineBend: -4, headNod: -8, neckBend: -3, headTilt: -5 }, face: { ...SMUG, lookY: 0.05 }, hands: { L: { relaxed: 0.6, fist: 0.4 }, R: { relaxed: 0.6, fist: 0.4 } } }))),
  // 3: the two-shot. Arun smug, looking AWAY from Thatha (to his own left)...
  arunAway: memo(() => withJ(K.boast(), { neckTwist: 28, headNod: -9, spineBend: -4 }, { ...SMUG, lookX: 0.6 })),
  // ...then caught: the head snaps round, brows up
  arunCaught: memo(() => withJ(K.boast(), { neckTwist: -26, headNod: 2, spineBend: -2 }, { browRaise: 0.95, lidUpper: 0, lidLower: 0, mouthOpen: 0.25, lookX: -0.8 })),
  arunListen: memo(() => standAt({ who: "arun", at: ARUN_AT, yaw: -26, joints: { headNod: 6, neckTwist: -10, headTilt: 4 }, face: { browRaise: 0.5, browSad: 0.2, lidUpper: 0.1, lookX: -0.6, lookY: 0.05 } })),
  veluRest: memo(() => standAt({ who: "velu", at: VA, yaw: 30, joints: { headTilt: 3 }, face: { smile: 0.45, cheek: 0.3, lookX: -0.3 } })),
  veluTalkA: memo(() => {
    const ra = rigOf("arun", K.arunListen()), shoulder: V3 = [ra.joints.shoulderR[0] - 0.1, ra.joints.shoulderR[1] + 0.06, ra.joints.shoulderR[2]];
    let v = standAt({ who: "velu", at: VA, yaw: 30, joints: { headTilt: 8, neckTwist: 6, headNod: 5 }, face: { smile: 0.8, cheek: 0.6, lidLower: 0.35, browRaise: 0.3, lookX: -0.4 }, hands: { L: { relaxed: 0.5, open: 0.5 }, R: "open" } });
    v = reachTo("velu", v, "L", shoulder, { shoulderSwingL: 40, shoulderRaiseL: 45, elbowL: 60 });
    v = orientHand("velu", v, "L", unit([1, -0.2, -0.2]), [0, -1, 0]);
    v = reachTo("velu", v, "R", local(VA, 30, [-0.1, 1.0, 0.34]), { shoulderSwingR: 55, shoulderRaiseR: 15, elbowR: 95 });
    return orientHand("velu", v, "R", unit(sub3(local(VA, 30, [0.1, 1.2, 0.6]), local(VA, 30, [0, 0, 0]))), unit([0.3, 0.5, 0.8])); }),
  veluTalkB: memo(() => { let v = K.veluTalkA(); v = reachTo("velu", v, "R", local(VA, 30, [-0.3, 1.18, 0.24])); v = orientHand("velu", v, "R", unit([0.1, 1, 0.2]), unit(sub3(local(VA, 30, [0.4, 0, 1]), local(VA, 30, [0, 0, 0]))));
    return withJ(v, { headTilt: -2, headNod: 10 }, { ...v.expression, browRaise: 0.6, smile: 0.7, mouthOpen: 0.15 }); }),
  // 4: the realisation, close
  booksLook: memo(() => { let a = standAt({ who: "arun", at: ARUN_AT, yaw: 12, joints: { headNod: 4, neckTwist: -16 }, face: { browRaise: 0.45, lidUpper: 0.1, lookX: -0.5 }, hands: { L: { relaxed: 0.5, open: 0.5 }, R: "relaxed" } });
    a = reachTo("arun", a, "L", [BOOK_C[0] - 0.02, BOOK_C[1] + 0.06, BOOK_C[2]], { shoulderSwingL: 45, shoulderRaiseL: 35, elbowL: 50 });
    return orientHand("arun", a, "L", unit([0.2, -0.1, -1]), [0, -1, 0]); }),
  slump: memo(() => withJ(K.booksLook(), { neckTwist: 2, headNod: 17, neckBend: 9, spineBend: 9, clavFwdL: 10, clavFwdR: 10 }, { browSad: 0.9, browRaise: 0.25, lidUpper: 0.6, smile: 0, lookX: 0.35, lookY: -0.85 })),
  heart: memo(() => { const s = K.slump(), r = rigOf("arun", s), c = ap(r.chest as never, [-0.12 * hh("arun"), 0.55 * hh("arun"), 0.62 * hh("arun")]);
    let a = reachTo("arun", { ...s, hands: { ...s.hands, R: "open" } }, "R", c, { shoulderSwingR: 50, shoulderRaiseR: 15, elbowR: 125 });
    return orientHand("arun", a, "R", unit([0.6, 0.6, -0.2]), unit(sub3([0, 0, 0], [0, 0, 1]))); }),
  // 5: the bow and the blessing
  bowBefore: memo(() => standAt({ who: "arun", at: ARUN_AT, yaw: -30, joints: { headNod: 6 }, face: { smile: 0.25, browSad: 0.3, lidUpper: 0.25, lookX: -0.6 } })),
  bow: memo(() => {
    let a = standAt({ who: "arun", at: ARUN_AT, yaw: -30, joints: { spineBend: 28, neckBend: 14, headNod: 14 }, face: { smile: 0.6, cheek: 0.5, lidUpper: 0.55, lidLower: 0.15, browRaise: 0.3, lookY: -0.6 }, hands: { L: "open", R: "open" } });
    const r = rigOf("arun", a), c = ap(r.chest as never, [0, 0.35 * hh("arun"), 0.75 * hh("arun")]), side = unit([r.chest.R[0], r.chest.R[3], r.chest.R[6]]), up = unit([r.chest.R[1], r.chest.R[4], r.chest.R[7]]);
    a = reachTo("arun", a, "L", [c[0] + side[0] * 0.025, c[1] - 0.02, c[2] + side[2] * 0.025], { shoulderSwingL: 35, shoulderRaiseL: 35, elbowL: 120 });
    a = reachTo("arun", a, "R", [c[0] - side[0] * 0.025, c[1] - 0.02, c[2] - side[2] * 0.025], { shoulderSwingR: 35, shoulderRaiseR: 35, elbowR: 120 });
    a = orientHand("arun", a, "L", up, [-side[0], -side[1], -side[2]]);
    return orientHand("arun", a, "R", up, side); }),
  veluWarm: memo(() => standAt({ who: "velu", at: VA, yaw: 24, joints: { headTilt: 4 }, face: { smile: 0.6, cheek: 0.45, lookX: -0.3 } })),
  bless: memo(() => { let v = standAt({ who: "velu", at: VA, yaw: 24, joints: { headNod: 8, headTilt: 7 }, face: { smile: 0.95, cheek: 0.75, lidLower: 0.55, browRaise: 0.2, lookX: -0.3, lookY: -0.25 }, hands: { L: "relaxed", R: "open" } });
    v = reachTo("velu", v, "R", local(VA, 24, [-0.36, 1.4, 0.1]), { shoulderSwingR: 30, shoulderRaiseR: 60, elbowR: 100 });
    return orientHand("velu", v, "R", [0, 1, 0], unit(sub3(local(VA, 24, [0.35, 0, 1]), local(VA, 24, [0, 0, 0])))); }),
};

// ---- cameras
const cam = (eye: V3, target: V3, f: number): Camera => camera(eye, target, f, W / 2, H / 2);
const CLOSE_BOOKS = (t: number) => cam([0.3, 1.38, 2.3], [0.84, 1.22, -0.25], lerp(2450, 2700, ease(t)));
const LOW = (t: number) => cam([0.42, 1.08, 2.6], [0.64, 1.3, 0], lerp(2250, 2420, ease(t)));   // a mild low angle: lower than that and the head reads from behind
const TWO = (t: number, f0 = 2800, f1 = 3000) => cam([-0.35, 1.34, 3.0], [0.34, 1.12, -0.2], lerp(f0, f1, ease(t)));
const CLOSE_FACE = (t: number) => cam([0.36, 1.36, 1.9], [0.7, 1.36, -0.05], lerp(2600, 3000, ease(t)));   // at his eye level, so the lowered face stays readable

type RoomO = { flame?: number; shaft?: number; topBook?: number };
const frame = (camOf: (f: number) => Camera, cast: (f: number) => Actor[], room: (f: number) => RoomO = () => ({})) =>
  (ctx: Ctx, f: number, env: Env) => {
    paperBg(ctx, env);
    const g = new Gfx(ctx, env, Math.floor(f / 3), PENCIL), c = camOf(f);   // the pencil line boils on threes: calm, hand-made
    drawRoom(g, c, { topBook: 0, ...room(f) }); drawCast(g, c, cast(f)); g.paper("paper", 0.14); g.vignette("rgba(233,220,196,0.45)");
  };
const flame = (f: number) => 1 + 0.12 * Math.sin(f * 0.9) + 0.07 * Math.sin(f * 2.3 + 1);
// the book falls under his hand (accelerating), lands on frame 7, a 2 cm bounce
const drop = (f: number) => (f < 7 ? 0.3 * (1 - (f / 7) ** 2) : f < 12 ? 0.02 * Math.sin(((f - 7) / 5) * Math.PI) : 0);

const s1 = frame((f) => CLOSE_BOOKS(f / N), (f) => {
  const h = drop(f) / 0.3;   // 1 = up, 0 = landed
  let a = lerpPose(K.slamDown(), K.slamUp(), h);
  a = lerpPose(a, K.slamSmug(), ramp(f, 22, 52));
  if (f < 14) a = addJ(a, { spineBend: 4 * bump(f, 6, 2, 1, 5), headNod: 5 * bump(f, 6, 2, 1, 5) });   // the follow-through of the slam
  return [{ who: "arun", pose: life(a, f, 0.3) }];
}, (f) => ({ flame: flame(f), topBook: drop(f), shaft: 1.2 }));

const s2 = frame((f) => LOW(f / N), (f) => {
  let a = lerpPose(K.slamSmug(), K.boast(), ramp(f, 0, 26));
  a = addJ(a, { spineSide: 3.5 * Math.sin((f / 45) * Math.PI) * ramp(f, 20, 40), pelvisSide: -2 * Math.sin((f / 45) * Math.PI) * ramp(f, 20, 40), headTilt: -3 * Math.sin((f / 45) * Math.PI + 0.6) });
  return [{ who: "arun", pose: life(a, f, 0.8) }];
}, (f) => ({ flame: flame(f) }));

const s3 = frame((f) => TWO(f / N), (f) => {
  let v = lerpPose(K.veluRest(), K.veluTalkA(), ramp(f, 10, 42));
  if (f > 70) v = lerpPose(v, K.veluTalkB(), 0.5 - 0.5 * Math.cos(((f - 70) / 56) * Math.PI * 2));
  let a = lerpPose(K.arunAway(), K.arunCaught(), ramp(f, 38, 46));   // the head snaps: 8 frames
  a = lerpPose(a, K.arunListen(), ramp(f, 80, 130));
  return [{ who: "arun", pose: life(a, f, 1.1) }, { who: "velu", pose: life(v, f, 2.3) }];
}, (f) => ({ flame: flame(f) }));

const s4 = frame((f) => CLOSE_FACE(f / N), (f) => {
  let a = lerpPose(K.booksLook(), K.slump(), ramp(f, 30, 140));
  a = addJ(a, { headNod: 3 * bump(f, 225, 10, 4, 14) });   // a small nod: he accepts it
  return [{ who: "arun", pose: life(a, f, 0.7) }];
}, (f) => ({ flame: flame(f) }));

const s5 = frame((f) => cam([-0.45, 1.34, 3.0], [0.22, 1.12, -0.2], lerp(2800, 2980, ease(f / N))), (f) => {
  const a = lerpPose(K.bowBefore(), K.bow(), ramp(f, 14, 56));
  let v = lerpPose(K.veluWarm(), K.bless(), ramp(f, 50, 88));
  v = addJ(v, { headNod: 10 * (bump(f, 110, 9, 2, 11) + bump(f, 142, 9, 2, 11)) });
  return [{ who: "arun", pose: life(a, f, 1.7) }, { who: "velu", pose: life(v, f, 0.9) }];
}, (f) => ({ flame: flame(f) }));

const SCENES = [["s1-kural", s1], ["s2-hook", s2], ["s3-story", s3], ["s4-dialogue", s4], ["s5-punchline", s5]] as const;
export const tamilKural2Anim: Film = {
  meta: { title: "Thirukkural 2, storybook scenes", W, H, fps: 30, bpm: 120, durationFrames: SCENES.length * N, kind: "story" },
  assets: { images: {} },
  shots: SCENES.map(([id, draw], i) => ({ id, start: i * N, end: (i + 1) * N, draw })),
};
