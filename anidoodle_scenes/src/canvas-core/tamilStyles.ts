// THE THIRUKKURAL CAST IN OTHER HANDS: Velu Thatha and Arun, same rig, same poses, drawn by the
// marker-comic, coloured-pencil and woodcut hands (and the approved storybook hand, for comparison).
// Two moments each: the hand on the shoulder (story beat) and the vanakkam + blessing (punchline).
// A two-character picture is ONE merged Scene: the far character's parts first, ids prefixed, so
// each hand's occlusion (later parts cover earlier) works across the pair.
import { Gfx, PENCIL, type Ctx, type Env, halftone } from "./core";
import type { Film } from "./film";
import { camera, project, type Camera } from "./character/math3";
import type { Pose, Scene } from "./character/types";
import { renderMarker } from "./character/render/marker";
import { renderPencil } from "./character/render/pencil";
import { renderWoodcut } from "./character/render/woodcut";
import { renderStorybook, type Palette } from "./character/render/storybook";
import { PALETTE, tamilScene, type Who } from "./characters/tamil";
import { K } from "./tamilKural2Anim";

const W = 1080, H = 1920;
const cam = (): Camera => camera([0.15, 1.05, 4.3], [0.25, 0.95, 0.1], 3150, W / 2, H * 0.56);
const HORIZON = () => project(cam(), [0, 0, -2.4]).y;

const merge = (cast: { who: Who; pose: Pose }[], c: Camera): Scene => {
  const ss = [...cast].sort((a, b) => a.pose.root[2] - b.pose.root[2]).map((a) => tamilScene(a.who, a.pose, c));
  const parts = ss.flatMap((s, i) => { const P = (id: string) => `c${i}:${id}`; return s.parts.map((p) => ({ ...p, id: P(p.id), over: p.over?.map(P), clipTo: p.clipTo ? P(p.clipTo) : undefined, seams: p.seams?.map((q) => ({ ...q, with: P(q.with) })) })); });
  const sh = ss.flatMap((s) => s.ground?.shadow ?? []);
  // one soft shadow under the pair: the hull-ish band spanning both characters' own shadows
  const xs = sh.map((p) => p[0]), ys = sh.map((p) => p[1]);
  const shadow = sh.length ? Array.from({ length: 24 }, (_, i) => { const a = (i / 24) * Math.PI * 2, cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2; return [cx + Math.cos(a) * (Math.max(...xs) - Math.min(...xs)) * 0.5, cy + Math.sin(a) * Math.max(12, (Math.max(...ys) - Math.min(...ys)) * 0.5)] as [number, number]; }) : [];
  return { ...ss[ss.length - 1], parts, ground: ss[0].ground ? { y: ss[0].ground.y, shadow } : null };
};
// the pair's palettes are one table: the two characters share role names only where the colour is the same (skin differs: prefix-free roles would clash)

export const MARKER: Record<Who, Palette> = {
  velu: { ...PALETTE.velu, skin: { base: "#c98a5e", shade: "#9a6340" }, hair: { base: "#e6e3dc", shade: "#b5b0a6" }, stache: { base: "#ffffff", shade: "#d9d4ca" }, shirt: { base: "#ffe9b8", shade: "#e8c27a" },
    veshti: { base: "#ffffff", shade: "#dcd6c8" }, gold: { base: "#ffc21f", shade: "#d18f00" }, maroon: { base: "#b3261e", shade: "#7a120c" }, thundu: { base: "#ffffff", shade: "#d9d4ca" }, sandal: { base: "#8a4a22", shade: "#5a2c10" } },
  arun: { ...PALETTE.arun, skin: { base: "#b87548", shade: "#8a5230" }, hair: { base: "#1d1a1f", shade: "#0d0b10" }, shirt: { base: "#7fa63a", shade: "#55761f" }, shirtDark: { base: "#4c6a1a", shade: "#344b10" },
    trousers: { base: "#2f4f9a", shade: "#1d3266" }, shoes: { base: "#6b3a1f", shade: "#44230f" } },
};
const PENCIL_PAL: Record<Who, Palette> = {
  velu: { ...PALETTE.velu, skin: { base: "#a8683e", shade: "#7a4526" }, hair: { base: "#c9c4ba", shade: "#8f897f" }, shirt: { base: "#ecd39a", shade: "#c49a55" }, veshti: { base: "#f4efe4", shade: "#c9c0ae" }, gold: { base: "#e0a020", shade: "#a87010" }, maroon: { base: "#a3241c", shade: "#6e140e" }, sandal: { base: "#6e3a1a", shade: "#4a240e" } },
  arun: { ...PALETTE.arun, skin: { base: "#9a5c34", shade: "#6e3c1e" }, hair: { base: "#1d1717", shade: "#0c0909" }, shirt: { base: "#6f8f30", shade: "#46601a" }, shirtDark: { base: "#3e5414", shade: "#2a3a0c" }, trousers: { base: "#26407e", shade: "#162a58" }, shoes: { base: "#5a2e16", shade: "#3a1c0c" } },
};
const flat = (p: Palette): Record<string, string> => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, v.base]));
const WOOD = { ...flat({ ...PALETTE.arun, ...PALETTE.velu }), skin: "#c48a62", hair: "#ddd8cc", shirt: "#ead6a6", veshti: "#f3ecdc", thundu: "#f6f0e2", trousers: "#2f4f86", white: "#efe6d1", pupil: "#1d1916" };

// the two characters share role NAMES with different colours (skin, hair, brows, shirt): in a merged scene Arun's get their own
const OWN = new Set(["skin", "hair", "hairLine", "shirt"]);
const own = (r: string) => (OWN.has(r) ? r + "Arun" : r);
const roleFix = (s: Scene): Scene => ({ ...s, parts: s.parts.map((p) => !isArun(s, p.id) ? p : ({ ...p, role: own(p.role), marks: p.marks.map((m) => ({ ...m, role: own(m.role) })) })) });
const ARUN_IDS = new Set<string>();
const isArun = (_s: Scene, id: string) => ARUN_IDS.has(id.split(":")[0]);
const pairScene = (cast: { who: Who; pose: Pose }[]) => {
  const c = cam(), order = [...cast].sort((a, b) => a.pose.root[2] - b.pose.root[2]);
  ARUN_IDS.clear(); order.forEach((a, i) => { if (a.who === "arun") ARUN_IDS.add(`c${i}`); });
  return roleFix(merge(cast, c));
};
const both = (pv: Palette, pa: Palette): Palette => ({ ...pa, ...pv, skinArun: pa.skin, hairArun: pa.hair, hairLineArun: pa.hairLine, shirtArun: pa.shirt });

const SHOULDER = () => [{ who: "arun" as Who, pose: K.arunListen() }, { who: "velu" as Who, pose: K.veluTalkA() }];
const BLESS = () => [{ who: "arun" as Who, pose: K.bow() }, { who: "velu" as Who, pose: K.bless() }];

const plain = (ctx: Ctx, env: Env, col: string) => { ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0); ctx.fillStyle = col; ctx.fillRect(0, 0, env.W, env.H); };
const title = (ctx: Ctx, env: Env, t: string, col = "#2a211c") => { ctx.save(); ctx.setTransform(env.scale, 0, 0, env.scale, 0, 0); ctx.textAlign = "center"; ctx.fillStyle = col; ctx.font = "700 58px Georgia, serif"; ctx.fillText(t, W / 2, 150); ctx.font = "600 44px 'Nirmala UI', 'Latha', sans-serif"; ctx.fillText("வேலு தாத்தா · அருண்", W / 2, 220); ctx.restore(); };

type Draw = (ctx: Ctx, env: Env, s: Scene) => void;
const HANDS: [string, string, Draw][] = [
  ["marker", "MARKER COMIC", (ctx, env, s) => { plain(ctx, env, "#ffd77a"); const g = new Gfx(ctx, env, 0, PENCIL), c = g.cur; g.group("plain", () => { g.touch(0, 0, env.W, env.H); c.fillStyle = "#f6b84a"; c.beginPath(); halftone({ x0: 0, y0: 0, x1: env.W, y1: env.H }, 18, 45, (_x, y) => 0.12 + 0.35 * (y / env.H)).forEach(([x, y, r]) => { c.moveTo(x + r, y); c.arc(x, y, r, 0, Math.PI * 2); }); c.fill(); c.fillStyle = "#c8553d"; c.fillRect(0, HORIZON(), env.W, env.H); }); renderMarker(g, s, both(MARKER.velu, MARKER.arun), { weight: 1.15 }); title(ctx, env, "MARKER COMIC"); }],
  ["pencil", "COLOURED PENCIL", (ctx, env, s) => { plain(ctx, env, "#fbf7ee"); renderPencil(new Gfx(ctx, env, 0, PENCIL), env, s, both(PENCIL_PAL.velu, PENCIL_PAL.arun), { horizon: HORIZON(), ground: "#a8452e" }); title(ctx, env, "COLOURED PENCIL"); }],
  ["woodcut", "WOODCUT", (ctx, env, s) => { renderWoodcut(new Gfx(ctx, env, 0, PENCIL), env, s, { ...WOOD, skinArun: "#b07850", hairArun: "#231d1d", hairLineArun: "#231d1d", shirtArun: "#6f7d44" }, { horizon: HORIZON(), sky: "#3b5f8f", ground: "#c9a27a" }); title(ctx, env, "WOODCUT", "#f6efe0"); }],
  ["storybook", "STORYBOOK", (ctx, env, s) => { plain(ctx, env, "#fbf6ea"); const g = new Gfx(ctx, env, 0, PENCIL); g.group("paint", () => g.wash([[30, HORIZON()], [env.W - 30, HORIZON() - 10], [env.W - 20, env.H - 40], [40, env.H - 30]], "#d9b38f", { alpha: 0.5, seed: 4 })); renderStorybook(g, s, both(PALETTE.velu, PALETTE.arun)); g.paper("paper", 0.12); title(ctx, env, "STORYBOOK"); }],
];
const SHOTS = HANDS.flatMap(([id, , draw]) => [[`${id}-shoulder`, SHOULDER], [`${id}-bless`, BLESS]].map(([sid, cast]) => [sid as string, (ctx: Ctx, _f: number, env: Env) => draw(ctx, env, pairScene((cast as typeof SHOULDER)()))] as const));
export const tamilStyles: Film = {
  meta: { title: "Thirukkural cast in four hands", W, H, fps: 30, bpm: 120, durationFrames: SHOTS.length * 15 },
  assets: { images: {} },
  shots: SHOTS.map(([id, draw], i) => ({ id, start: i * 15, end: i * 15 + 15, draw })),
};
