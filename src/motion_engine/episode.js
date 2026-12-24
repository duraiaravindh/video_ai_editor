/* Kadhai Paalam 5-act episode: builds the layers from the timeline (window.TL, made by
   build.py) and draws any moment with renderAt(t).
   Acts: hook (in the story room) → Kural card → story → word-by-word decode → outro. */
'use strict';
let TL = null;
const SWIPE = 0.5;
const R = {};                          // built elements

/* ------------------------------------------------------------------ words */
function buildWords(parent, words) {
  return words.map(([w], i) => {
    const s = D('span', 'w', parent, esc(w));
    if (i < words.length - 1) parent.appendChild(document.createTextNode(' '));
    return s;
  });
}
function setWords(spans, words, t) {
  spans.forEach((s, i) => {
    const st = words[i][1], next = i + 1 < words.length ? words[i + 1][1] : words[i][2] + 0.25;
    const cls = t < st - 0.03 ? 'w' : (t < Math.max(next, words[i][2]) ? 'w on' : 'w done');
    if (s.className !== cls) s.className = cls;
  });
}

/* ------------------------------------------------------------------ layout helpers */
function layerFor(id) { return {hook: 'story', story: 'story', card: 'card', decode: 'decode', outro: 'outro'}[id]; }
function sceneAt(t) {
  let cur = TL.scenes[0];
  for (const s of TL.scenes) if (t >= s.start - 0.01) cur = s;
  return cur;
}
/* ------------------------------------------------------------------ story layer (shared)
   Shared here: the room, the virtual camera, sky/tint moods, scene labels, speech bubbles and
   the "?" callout. Each episode's story module (stories/<name>.js, chosen by "story" in the
   episode JSON) sets window.STORY = {sky, anchors, points, build(ctx), shots(h), render(s)}:
   its own scene groups, props, poses and camera shots. */
const TINTS = {day: ['rgba(0,0,0,0)', 'multiply'], night: ['rgba(18,28,70,0.42)', 'multiply'],
               storm: ['rgba(12,20,48,0.50)', 'multiply'], morning: ['rgba(255,170,90,0.10)', 'screen'],
               sepia: ['rgba(150,100,40,0.22)', 'multiply']};
function buildStory(layer) {
  const svg = S('svg', {width: W, height: H, viewBox: `0 0 ${W} ${H}`, class: 'abs'}, layer);
  svg.innerHTML = `
  <defs>
    <filter id="rim" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="7" flood-color="#FFB35C" flood-opacity="0.55"/></filter>
    <radialGradient id="brassG" cx="50%" cy="20%" r="80%"><stop offset="0" stop-color="#F6D57A"/><stop offset="1" stop-color="#A8701E"/></radialGradient>
    <radialGradient id="flameGlow"><stop offset="0" stop-color="#FFD27A" stop-opacity=".85"/><stop offset="1" stop-color="#FF9A3C" stop-opacity="0"/></radialGradient>
    <radialGradient id="sparkG"><stop offset="0" stop-color="#FFE7A3" stop-opacity=".7"/><stop offset="1" stop-color="#FFE7A3" stop-opacity="0"/></radialGradient>
    <radialGradient id="medalG" cx="50%" cy="35%" r="70%"><stop offset="0" stop-color="#F7D58A"/><stop offset="1" stop-color="#C8862E"/></radialGradient>
    <radialGradient id="laptopGlow"><stop offset="0" stop-color="#CFE4FF" stop-opacity=".75"/><stop offset="1" stop-color="#8FB8FF" stop-opacity="0"/></radialGradient>
    <radialGradient id="lampGlow"><stop offset="0" stop-color="#FFC56E" stop-opacity=".55"/><stop offset="1" stop-color="#FF9A3C" stop-opacity="0"/></radialGradient>
    <linearGradient id="wallG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3E2113"/><stop offset=".55" stop-color="#5A2F1B"/><stop offset="1" stop-color="#6A3A20"/></linearGradient>
    <linearGradient id="floorG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A2214"/><stop offset="1" stop-color="#150B07"/></linearGradient>
    <linearGradient id="skyDay" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F7B866"/><stop offset="1" stop-color="#FBE2A8"/></linearGradient>
    <linearGradient id="skyNight" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B1430"/><stop offset="1" stop-color="#243258"/></linearGradient>
    <linearGradient id="skyStorm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1A2233"/><stop offset="1" stop-color="#3C4A60"/></linearGradient>
    <linearGradient id="skyMorning" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F59A5B"/><stop offset=".6" stop-color="#FFD08A"/><stop offset="1" stop-color="#FFEAB8"/></linearGradient>
    <clipPath id="winClip"><rect x="112" y="316" width="328" height="428" rx="6"/></clipPath>
    <clipPath id="lensClip"><circle r="142"/></clipPath>
  </defs>`;
  R.svg = svg;
  R.world = S('g', {}, svg);                              // everything the camera films
  const room = S('g', {}, R.world);
  S('rect', {x: 0, y: 0, width: W, height: 1110, fill: 'url(#wallG)'}, room);
  for (let i = 0; i < 9; i++) S('rect', {x: i * 128 - 20, y: 0, width: 2, height: 1110, fill: '#000', opacity: .06}, room);
  S('rect', {x: 0, y: 1110, width: W, height: 810, fill: 'url(#floorG)'}, room);
  for (let i = 0; i < 7; i++) S('rect', {x: 0, y: 1150 + i * 60 + i * i * 6, width: W, height: 2, fill: '#000', opacity: .18}, room);
  S('rect', {x: 0, y: 1096, width: W, height: 18, fill: '#2A170D'}, room);
  // window + skies
  const sky = S('g', {'clip-path': 'url(#winClip)'}, room);
  R.sky = {};
  for (const [k, f] of [['day', 'skyDay'], ['night', 'skyNight'], ['storm', 'skyStorm'], ['morning', 'skyMorning']])
    R.sky[k] = S('rect', {x: 112, y: 316, width: 328, height: 428, fill: `url(#${f})`}, sky);
  R.sun = S('circle', {cx: 330, cy: 430, r: 46, fill: '#FFE9A6'}, sky);
  R.sunrise = S('circle', {cx: 276, cy: 700, r: 70, fill: '#FFF0C2', opacity: .95}, sky);
  R.moon = S('g', {}, sky);
  S('circle', {cx: 360, cy: 410, r: 34, fill: '#F4E2A8'}, R.moon);
  S('circle', {cx: 376, cy: 400, r: 30, fill: '#0F1A3A'}, R.moon);
  for (let i = 0; i < 18; i++) S('circle', {cx: 120 + rnd(i) * 320, cy: 330 + rnd(i + 40) * 300, r: 1.5 + rnd(i + 9) * 2, fill: '#FFF3C8'}, R.moon);
  S('path', {d: 'M 112 690 C 200 640 300 660 440 620 L 440 744 L 112 744 Z', fill: '#000', opacity: .22}, sky);
  R.winRain = S('g', {}, sky);
  for (let i = 0; i < 26; i++) S('line', {x1: 0, y1: 0, x2: -10, y2: 34, stroke: '#A9C4E8', 'stroke-width': 2.5, opacity: .7}, R.winRain);
  S('rect', {x: 104, y: 308, width: 344, height: 444, rx: 10, fill: 'none', stroke: C.wood, 'stroke-width': 18}, room);
  S('rect', {x: 271, y: 316, width: 10, height: 428, fill: C.wood}, room);
  S('rect', {x: 112, y: 525, width: 328, height: 10, fill: C.wood}, room);
  S('rect', {x: 86, y: 752, width: 380, height: 20, rx: 6, fill: '#8A5530'}, room);
  S('path', {d: 'M 70 286 C 110 420 74 640 104 790 L 60 790 C 40 600 70 420 40 286 Z', fill: C.terra, opacity: .92}, room);
  S('path', {d: 'M 482 286 C 442 420 478 640 448 790 L 492 790 C 512 600 482 420 512 286 Z', fill: C.terra, opacity: .92}, room);
  S('rect', {x: 30, y: 276, width: 500, height: 14, rx: 7, fill: '#3A2214'}, room);
  const plant = S('g', {transform: 'translate(150,1010)'}, room);
  [[-30, -90, -25], [0, -120, 0], [30, -95, 25], [-10, -70, -45], [16, -66, 45]].forEach(([x, y, r]) =>
    S('ellipse', {cx: x, cy: y, rx: 18, ry: 52, fill: '#4F7A3A', transform: `rotate(${r} ${x} ${y + 40})`}, plant));
  S('path', {d: 'M -46 -20 L 46 -20 L 34 96 L -34 96 Z', fill: C.terra}, plant);
  S('rect', {x: -50, y: -28, width: 100, height: 16, rx: 6, fill: '#9C3A1A'}, plant);
  const fl = S('g', {transform: 'translate(935,760)'}, room);
  R.lampGlow = S('circle', {cx: 0, cy: -10, r: 160, fill: 'url(#lampGlow)'}, fl);
  S('rect', {x: -5, y: 20, width: 10, height: 320, fill: '#A8701E'}, fl);
  S('path', {d: 'M -46 30 L 46 30 L 30 -40 L -30 -40 Z', fill: '#E3B35A'}, fl);
  S('ellipse', {cx: 0, cy: 344, rx: 44, ry: 10, fill: '#7A4A1A'}, fl);

  // screen-space layers above the world: mood tint, kit graphics, html callouts
  R.tint = D('div', 'abs tint', layer);
  R.kit = S('g', {}, S('svg', {width: W, height: H, viewBox: `0 0 ${W} ${H}`, class: 'abs'}, layer));
  R.html = D('div', 'abs', layer);
  R.label = D('div', 'label', R.html);
  STORY.build({world: R.world, room, kit: R.kit, html: R.html, layer});
  R.spark = sparkle(R.kit, 30);
  R.qRings = rings(R.kit, 70);
  R.qMark = S('text', {'text-anchor': 'middle', 'font-size': 140, 'font-weight': 800, fill: C.amber, 'font-family': 'Georgia'}, R.kit);
  R.qMark.textContent = '?';
  for (const c of TL.cues) c.scene = c.t < TL.acts[1].start ? 'hook' : sceneAt(c.t).id;   // a cue lives in its own scene
  R.bubbles = TL.cues.filter(c => c.type === 'bubble').map(c => ({c, el: D('div', 'bubble' + (c.think ? ' think' : ''), R.html, esc(c.text))}));
}

/* ------------------------------------------------------------------ camera
   The room is drawn once in "world" units; a virtual camera films it. A shot puts the world
   point (x, y) at screen point (SX, SY) with zoom s. Shots either CUT or MOVE (eased), and
   every shot creeps in slowly while it holds, so the picture never sits dead still.
   A cue with "shake": true shakes the camera for half a second. */
const SX = 540, SY = 735, CREEP = 0.035;
function buildShots() {
  const sh = [];
  const h = {
    scene: id => TL.scenes.find(s => s.id === id),
    cue: (type, who) => TL.cues.find(c => c.type === type && (!who || c.who === who) && !c.stack),
    add: (t, x, y, s, move = 0) => sh.push({t, x, y, s, move}),
  };
  STORY.shots(h);
  if (!sh.length) h.add(-1, 540, 720, 1.1);
  return sh.sort((p, q) => p.t - q.t);
}
function camAt(t) {
  const sh = R.shots;
  let i = 0;
  for (let k = 0; k < sh.length; k++) if (t >= sh[k].t) i = k;
  const cur = sh[i], next = sh[i + 1];
  const hold = next ? Math.max(next.t - cur.t, 0.5) : 6;
  let {x, y, s} = cur;
  if (cur.move && i > 0 && t < cur.t + cur.move) {           // ease from where the last shot ended
    const prev = sh[i - 1], k = E.inOut(P(t, cur.t, cur.move));
    x = lerp(prev.x, cur.x, k); y = lerp(prev.y, cur.y, k); s = lerp(prev.s * (1 + CREEP), cur.s, k);
  }
  s *= 1 + CREEP * P(t, cur.t + (cur.move || 0), hold);
  let shake = 0;
  for (const c of TL.cues) if (c.shake && t > c.t - 0.12 && t < c.t + 0.5) shake = Math.max(shake, (1 - P(t, c.t - 0.12, 0.62)) * 9);
  return {x: x + Math.sin(t * 0.7) * 3 + Math.sin(t * 61) * shake, y: y + Math.sin(t * 0.9 + 1) * 3 + Math.cos(t * 53) * shake, s};
}
const toScreen = (cam, wx, wy) => [SX + (wx - cam.x) * cam.s, SY + (wy - cam.y) * cam.s];
const cueOf = (type, who) => TL.cues.find(c => c.type === type && (!who || c.who === who) && !c.stack);

function renderStory(t, act) {
  const sc = act === 'hook' ? TL.scenes[0] : sceneAt(t);
  const id = act === 'hook' ? 'hook' : sc.id;
  const cam = camAt(t);
  R.world.setAttribute('transform', `translate(${(SX - cam.x * cam.s).toFixed(2)},${(SY - cam.y * cam.s).toFixed(2)}) scale(${cam.s.toFixed(4)})`);
  const mood = (STORY.sky || {})[id] || 'day', skyK = mood === 'sepia' ? 'day' : mood;
  for (const k in R.sky) op(R.sky[k], k === skyK ? 1 : 0);
  op(R.sun, skyK === 'day' ? 1 : 0); op(R.moon, skyK === 'night' ? 1 : 0);
  op(R.sunrise, skyK === 'morning' ? 1 : 0); op(R.winRain, skyK === 'storm' ? 1 : 0);
  if (skyK === 'morning') tf(R.sunrise, 0, -P(t, sc.start, 3) * 60);
  if (skyK === 'storm') [...R.winRain.children].forEach((l, i) => {
    const y = 300 + ((rnd(i) * 460 + t * 900) % 460), x = 120 + rnd(i + 3) * 330 + (y - 300) * 0.3;
    tf(l, x, y);
  });
  op(R.lampGlow, skyK === 'night' ? 0.9 : (skyK === 'storm' ? 0 : 0.35));
  R.tint.style.background = TINTS[mood][0];
  R.tint.style.mixBlendMode = TINTS[mood][1];
  const flt = mood === 'sepia' ? 'sepia(0.75) saturate(0.85) contrast(0.95)' : 'none';
  if (R.svg.style.filter !== flt) R.svg.style.filter = flt;   // flashback look

  STORY.render({t, act, id, sc, cam});

  const pt = name => toScreen(cam, ...((STORY.points || {})[name] || [540, 560]));
  // sparkle (hook): on the story's "sparkle" point
  const sp = cueOf('sparkle');
  const spA = sp && id === sp.scene ? win(t, sp.t, sp.t + 2.6, 0.2, 0.5) : 0;
  op(R.spark, spA);
  if (spA) { const [x, y] = pt('sparkle'); tf(R.spark, x, y, 0.8 + 0.35 * Math.abs(Math.sin(t * 5)), t * 60); }
  // "?" above someone's head
  const q = cueOf('question');
  const qA = q && id === q.scene ? win(t, q.t - 0.2, q.t + q.dur + 1.0, 0.25, 0.3) : 0;
  op(R.qMark, qA);
  if (qA) {
    const [qx, qy] = q.who ? toScreen(cam, ...STORY.anchors[q.who]) : pt('question');
    setRings(R.qRings, t, qx, qy - 48, 1, qA);
    tf(R.qMark, qx, qy + Math.sin(t * 4) * 6, 0.6 + 0.4 * E.back(P(t, q.t - 0.2, 0.35)), Math.sin(t * 3) * 8);
  } else op(R.qRings.g, 0);
  // bubbles: anchored to the speaker in the world, so they ride the camera; only in their scene
  const stackOff = [[0, 0], [-530, 170], [-490, 320]];      // echoes stack down the left of the head
  R.bubbles.forEach(({c, el}) => {
    const a = id === c.scene ? win(t, c.t - 0.05, c.t + c.dur, 0.18, 0.2) : 0;
    op(el, a);
    if (!a) return;
    const [ax, ay] = toScreen(cam, ...(STORY.anchors[c.who] || [540, 560]));
    const [ox, oy] = stackOff[c.stack || 0];
    const w = el.offsetWidth, h = el.offsetHeight;          // box = anchor - (40, 120): keep it all on screen
    const x = clamp(ax + ox, 24 + 40, 1056 - w + 40), y = clamp(ay + oy, 260 + 120, 1180 - h + 120);
    css(el, x, y, 0.5 + 0.5 * E.back(P(t, c.t - 0.05, 0.28)));
  });
  // scene label
  const lk = act === 'story' && sc.label ? win(t, sc.start, sc.end, 0.25, 0.2) : 0;
  op(R.label, lk);
  if (lk) {
    if (R.label.dataset.id !== sc.id) { R.label.innerHTML = iconSVG(sc.icon || 'sun', 46) + `<span>${esc(sc.label)}</span>`; R.label.dataset.id = sc.id; }
    css(R.label, (1 - E.out(P(t, sc.start, 0.35))) * -60, 0);
  }
}

/* ------------------------------------------------------------------ Kural card */
function buildCard(layer) {
  const k = TL.kural;
  const card = D('div', 'card', layer);
  D('div', 'card-frame', card);
  const head = D('div', 'card-head', card);
  const med = S('svg', {width: 190, height: 190, viewBox: '-95 -95 190 190', class: 'medal'}, head);
  sageIcon(med);
  const ttl = D('div', 'card-title', head);
  D('div', 'ct1', ttl, 'திருக்குறள்');
  D('div', 'ct2', ttl, `<span class="pill">குறள் ${k.number}</span>`);
  R.chapChip = D('div', 'ct3 fit', ttl, `அதிகாரம் ${k.chapter_number} · <b>${esc(k.chapter)}</b>`);
  R.plaques = TL.card.lines.map((ln, i) => {
    const p = D('div', 'plaque', card);
    p.style.top = (318 + i * 166) + 'px';
    return {p, spans: buildWords(D('div', 'pl-text fit', p), ln.words), ln};
  });
  R.kuralEn = D('div', 'kural-en', card, esc(k.english));
  R.ribbon = D('div', 'ribbon', card);
  R.ribTa = D('div', 'rib-ta', R.ribbon);
  R.ribEn = D('div', 'rib-en', R.ribbon);
  for (const [x, y] of [[40, 40], [880, 40], [40, 850], [880, 850]]) {
    const o = D('div', 'corner', card, iconSVG('lamp', 46)); o.style.left = x + 'px'; o.style.top = y + 'px';
  }
}
function renderCard(t) {
  const c = TL.card;
  R.plaques.forEach(({p, spans, ln}) => {
    const a = E.out(P(t, ln.start - 0.35, 0.4));
    p.style.opacity = a.toFixed(3);
    p.style.transform = `translateY(${((1 - a) * 30).toFixed(1)}px)`;
    const live = t >= ln.start - 0.1 && t <= ln.end + 0.2;
    const g = live ? 0.55 + 0.45 * Math.sin(t * 6) : 0.15;
    p.style.boxShadow = `0 0 ${(12 + 26 * g).toFixed(0)}px rgba(255,190,80,${(0.25 + 0.5 * g).toFixed(2)}), inset 0 0 0 3px #C8912E`;
    setWords(spans, ln.words, t);
  });
  // athigaram chip: pops and glows while Thatha names the chapter
  const ch = c.chapter, chk = E.back(P(t, ch.start - 0.15, 0.35));
  const chLive = t >= ch.start - 0.1 && t <= ch.end + 0.25;
  const chg = chLive ? 0.55 + 0.45 * Math.sin(t * 6) : 0;
  R.chapChip.style.transform = `scale(${(1 + 0.08 * chk * (chLive ? 1 : 0)).toFixed(3)})`;
  R.chapChip.style.boxShadow = `0 0 ${(28 * chg).toFixed(0)}px rgba(255,170,60,${(0.7 * chg).toFixed(2)}), inset 0 0 0 3px #C8912E`;
  const l2 = c.lines[c.lines.length - 1];
  op(R.kuralEn, E.out(P(t, l2.end - 0.2, 0.5)));
  // ribbon: announce -> athigaram (from when Thatha names it) -> teaser
  const k = t >= c.teaser.start - 0.2 ? 't' : t >= ch.start - 0.15 ? 'c' : 'a';
  const cur = {t: c.teaser, c: ch, a: c.announce}[k];
  if (R.ribbon.dataset.k !== k) {
    R.ribTa.innerHTML = esc(cur.ta); R.ribEn.innerHTML = esc(cur.en); R.ribbon.dataset.k = k;
    R.ribTa.classList.toggle('one', k === 'c'); R.ribTa.style.fontSize = '';
    if (k === 'c') {                       // the athigaram stays on one line: shrink to fit
      let fs = 44;
      while (R.ribTa.scrollWidth > R.ribTa.clientWidth + 1 && fs > 28) R.ribTa.style.fontSize = (--fs) + 'px';
    }
  }
  const rk = E.back(P(t, cur.start - (k === 'a' ? 0.1 : 0.15), 0.35));
  R.ribbon.style.transform = `scale(${(0.7 + 0.3 * rk).toFixed(3)})`;
  R.ribbon.style.opacity = clamp(rk).toFixed(3);
}

/* ------------------------------------------------------------------ decode card */
function buildDecode(layer) {
  const d = TL.decode;
  D('div', 'dec-tag', layer, iconSVG('question', 40) + '<span>சொல்லுக்குச் சொல்</span>');
  const bar = D('div', 'dec-bar', layer);
  R.decMarks = [];
  R.decLines = TL.kural.lines.map(l => {
    const marks = [];
    d.rows.forEach((r, ri) => {                              // first free spot of each decoded word
      const parts = l.includes(r.classic) ? [r.classic] : r.classic.split(/\s+/);   // a phrase may wrap lines
      for (const w of parts) {
        let from = 0, at;
        while ((at = l.indexOf(w, from)) >= 0 && marks.some(m => at < m[1] && at + w.length > m[0])) from = at + 1;
        if (at >= 0) marks.push([at, at + w.length, ri]);
      }
    });
    marks.sort((p, q) => p[0] - q[0]);
    let html = '', pos = 0;
    for (const [a, b, ri] of marks) { html += esc(l.slice(pos, a)) + `<span class="dk" data-r="${ri}">${esc(l.slice(a, b))}</span>`; pos = b; }
    const el = D('div', 'dec-line fit', bar, html + esc(l.slice(pos)));
    R.decMarks.push(...el.querySelectorAll('.dk'));
    return el;
  });
  R.rows = d.rows.map((r, i) => {
    const row = D('div', 'row', layer);
    row.style.top = (560 + i * 168) + 'px';
    D('div', 'row-classic fit', row, esc(r.classic));
    const ar = D('div', 'row-arrow', row, '<svg width="110" height="40" viewBox="0 0 110 40"><path d="M4 20 L96 20 M80 6 L98 20 L80 34" stroke="#E8A93B" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round" pathLength="100" stroke-dasharray="100"/></svg>');
    const right = D('div', 'row-right', row);
    D('div', 'row-spoken', right, esc(r.spoken));
    D('div', 'row-en', right, esc(r.en));
    return {row, path: ar.querySelector('path'), r};
  });
  R.plaqueD = D('div', 'takeaway', layer);
  const face = S('svg', {width: 120, height: 120, viewBox: '-60 -170 120 120', class: 'tk-face'}, R.plaqueD);
  R.thathaHead = makeHead(LOOKS.thatha, face);
  const txt = D('div', 'tk-text', R.plaqueD);
  R.tkSpans = buildWords(D('div', 'tk-ta', txt), d.plaque.words);
  D('div', 'tk-en', txt, esc(d.plaque.en));
}
function renderDecode(t) {
  const d = TL.decode;
  R.rows.forEach(({row, path, r}, i) => {
    const k = E.back(P(t, r.t - 0.1, 0.32));
    row.style.opacity = clamp(k * 1.2).toFixed(3);
    row.style.transform = `translateX(${((1 - clamp(k)) * 60).toFixed(1)}px) scale(${(0.85 + 0.15 * k).toFixed(3)})`;
    path.setAttribute('stroke-dashoffset', (100 - 100 * E.out(P(t, r.t + 0.05, 0.35))).toFixed(1));
    const next = i + 1 < d.rows.length ? d.rows[i + 1].t : d.plaque.t;
    const live = t >= r.t - 0.1 && t < next - 0.1;
    row.classList.toggle('live', live);
    R.decMarks.forEach(m => { if (+m.dataset.r === i) m.classList.toggle('on', live); });
  });
  const pk = E.back(P(t, d.plaque.t - 0.15, 0.4));
  R.plaqueD.style.opacity = clamp(pk * 1.5).toFixed(3);
  R.plaqueD.style.transform = `scale(${(1.35 - 0.35 * clamp(pk)).toFixed(3)})`;
  const flash = Math.max(0, 1 - P(t, d.plaque.t, 0.6));
  R.plaqueD.style.boxShadow = `0 0 ${(30 + 50 * flash).toFixed(0)}px rgba(255,200,90,${(0.35 + 0.5 * flash).toFixed(2)}), inset 0 0 0 4px #E8A93B`;
  const tw = d.plaque.words, talking = tw.length && t >= tw[0][1] && t <= tw[tw.length - 1][2];
  setHead(R.thathaHead, {mouth: 'smile', brows: 'flat', talk: talking, nod: talking ? Math.sin(t * 7) * 2 : 0}, t, 5);
  setWords(R.tkSpans, d.plaque.words, t);
}

/* ------------------------------------------------------------------ outro */
function buildOutro(layer) {
  const o = TL.outro;
  D('div', 'out-glow', layer);
  const svg = S('svg', {width: 800, height: 560, viewBox: '-300 -230 600 420', class: 'out-lamp'}, layer);
  R.outRings = rings(svg, 150);
  R.lamp = brassLamp(svg, 1.5);
  D('div', 'out-name', layer, esc(TL.brand.name));
  D('div', 'out-handle', layer, `${esc(TL.brand.handle)} · திருக்குறள் ${TL.kural.number}`);
  D('div', 'out-chapter fit', layer, `அதிகாரம் ${TL.kural.chapter_number} · ${esc(TL.kural.chapter)}`);
  const punch = D('div', 'out-punch fit-punch', layer);
  R.punchSpans = buildWords(punch, o.punch.words); R.punch = punch;
  R.qBox = D('div', 'out-q', layer);
  D('div', 'q-icon', R.qBox, iconSVG('comment', 64));
  const qt = D('div', 'q-text', R.qBox);
  R.qSpans = buildWords(D('div', 'q-ta', qt), o.question.words);
  D('div', 'q-en', qt, esc(o.question.en));
}
function renderOutro(t) {
  const o = TL.outro, a0 = TL.acts[TL.acts.length - 1].start;
  setRings(R.outRings, t, 0, -40, 1, E.out(P(t, a0, 0.6)));
  const f = 1 + 0.06 * Math.sin(t * 13) + 0.04 * Math.sin(t * 7.3);
  tf(R.lamp.flame, 86 * 1, -12, f, Math.sin(t * 5) * 3);
  const pk = E.back(P(t, o.punch.start - 0.15, 0.35));
  R.punch.style.opacity = clamp(pk * 1.4).toFixed(3); R.punch.style.transform = `scale(${(0.7 + 0.3 * pk).toFixed(3)})`;
  setWords(R.punchSpans, o.punch.words, t);
  const qk = E.back(P(t, o.question.start - 0.15, 0.35));
  R.qBox.style.opacity = clamp(qk * 1.4).toFixed(3); R.qBox.style.transform = `translateY(${((1 - clamp(qk)) * 40).toFixed(1)}px)`;
  setWords(R.qSpans, o.question.words, t);
}

/* ------------------------------------------------------------------ captions + particles */
function buildCaptions(stage) {
  R.cap = D('div', 'caption', stage);
  R.capTa = D('div', 'cap-ta', R.cap);
  R.capEn = D('div', 'cap-en', R.cap);
  R.capIdx = -1;
}
function renderCaptions(t, act) {
  const show = act === 'hook' || act === 'story';
  let idx = -1;
  if (show) TL.captions.forEach((c, i) => { if (t >= c.start - 0.12 && t <= c.end + 0.35) idx = i; });
  if (idx < 0) { op(R.cap, 0); return; }
  const c = TL.captions[idx];
  if (idx !== R.capIdx) {
    R.capTa.innerHTML = ''; R.capSpans = buildWords(R.capTa, c.words);
    R.capTa.style.fontSize = (c.size || 56) + 'px';
    R.capEn.textContent = c.en; R.capIdx = idx;
  }
  const a = win(t, c.start - 0.12, c.end + 0.35, 0.12, 0.15);
  op(R.cap, a);
  R.cap.style.transform = `translateX(-50%) scale(${(0.94 + 0.06 * E.out(P(t, c.start - 0.12, 0.2))).toFixed(3)})`;
  setWords(R.capSpans, c.words, t);
}

function renderParticles(t, rain, lightning) {
  const cx = R.ctx;
  cx.clearRect(0, 0, W, H);
  for (let i = 0; i < 10; i++) {                                     // soft bokeh
    const x = rnd(i + 500) * W + Math.sin(t * 0.3 + i) * 30, y = ((rnd(i + 600) * H) - t * (6 + i)) % H;
    const r = 30 + rnd(i + 700) * 50, a = 0.05 + 0.04 * Math.sin(t * 0.8 + i);
    const g = cx.createRadialGradient(x, (y + H) % H, 0, x, (y + H) % H, r);
    g.addColorStop(0, `rgba(255,190,110,${a.toFixed(3)})`); g.addColorStop(1, 'rgba(255,190,110,0)');
    cx.fillStyle = g; cx.beginPath(); cx.arc(x, (y + H) % H, r, 0, 7); cx.fill();
  }
  for (let i = 0; i < 70; i++) {                                     // golden dust
    const vy = 10 + rnd(i + 200) * 26;
    const x = rnd(i) * W + Math.sin(t * (0.4 + rnd(i + 300)) + i) * (10 + rnd(i + 400) * 22);
    const y = (((rnd(i + 100) * H - t * vy) % H) + H) % H;
    const r = 1.2 + rnd(i + 800) * 3.0, a = (0.25 + 0.45 * rnd(i + 900)) * (0.6 + 0.4 * Math.sin(t * 2 + i));
    cx.fillStyle = `rgba(255,214,140,${a.toFixed(3)})`; cx.beginPath(); cx.arc(x, y, r, 0, 7); cx.fill();
  }
  if (rain > 0.01) {
    cx.strokeStyle = `rgba(180,205,255,${(0.42 * rain).toFixed(3)})`; cx.lineWidth = 2.4; cx.beginPath();
    for (let j = 0; j < 170; j++) {
      const y = ((rnd(j + 50) * (H + 200) + t * (1300 + rnd(j) * 500)) % (H + 200)) - 100;
      const x = (rnd(j + 1000) * (W + 300) - y * 0.22 + W) % (W + 300) - 150;
      cx.moveTo(x, y); cx.lineTo(x - 9, y + 46);
    }
    cx.stroke();
  }
  R.flash.style.opacity = lightning.toFixed(3);
}

/* ------------------------------------------------------------------ init + frame */
window.init = async function (tl) {
  TL = tl;
  const stage = document.getElementById('stage');
  await new Promise((ok, fail) => {                         // the episode's own story scenes
    const sc = document.createElement('script');
    sc.src = `stories/${TL.story}.js`;
    sc.onload = ok; sc.onerror = () => fail(new Error(`story module not found: stories/${TL.story}.js`));
    document.head.appendChild(sc);
  });
  R.layers = {};
  for (const id of ['story', 'card', 'decode', 'outro']) R.layers[id] = D('div', 'layer layer-' + id, stage);
  buildStory(R.layers.story); R.shots = buildShots(); buildCard(R.layers.card); buildDecode(R.layers.decode); buildOutro(R.layers.outro);
  const cv = D('canvas', 'abs fx', stage); cv.width = W; cv.height = H; R.ctx = cv.getContext('2d');
  R.flash = D('div', 'abs flash', stage);
  buildCaptions(stage);
  R.wm = D('div', 'watermark', stage, iconSVG('lamp', 40) + `<span>${esc(TL.brand.handle)}</span>`);
  await document.fonts.load('700 56px "KP Tamil"', 'தமிழ் அ');
  await document.fonts.load('800 96px "KP Display"', 'தமிழ் அ');
  await document.fonts.ready;
  const kuralEn = document.querySelector('.kural-en');
  let kuralEnSize = parseFloat(getComputedStyle(kuralEn).fontSize);
  while (kuralEn.scrollHeight > kuralEn.clientHeight + 1 && kuralEnSize > 22) {
    kuralEnSize -= 1;
    kuralEn.style.fontSize = kuralEnSize + 'px';
  }
  if (kuralEn.scrollHeight > kuralEn.clientHeight + 1) {
    throw new Error('Kural English translation exceeds its reserved space');
  }
  // caption font size: shrink so the Tamil line fits on at most 2 lines
  const probe = D('div', 'caption', stage); const pt = D('div', 'cap-ta', probe);
  probe.style.opacity = 0;
  for (const c of TL.captions) {
    let size = 56;
    pt.textContent = c.words.map(w => w[0]).join(' ');
    while (size > 40) {
      pt.style.fontSize = size + 'px';
      if (Math.round(pt.scrollHeight / (size * 1.38)) <= 2) break;
      size -= 2;
    }
    c.size = size;
  }
  probe.remove();
  // one-line texts (Kural lines, decode words): shrink until they fit their box
  for (const el of document.querySelectorAll('.fit')) {
    let size = parseFloat(getComputedStyle(el).fontSize);
    while (el.scrollWidth > el.clientWidth + 1 && size > 24) { size -= 1; el.style.fontSize = size + 'px'; }
  }
  for (const el of document.querySelectorAll('.fit-punch')) {
    let size = parseFloat(getComputedStyle(el).fontSize);
    while (el.scrollHeight > el.clientHeight + 1 && size > 40) {
      size -= 1; el.style.fontSize = size + 'px';
    }
    if (el.scrollHeight > el.clientHeight + 1) throw new Error('Outro closing line exceeds its reserved space');
  }
  window.__ready = true;
};

/* slow camera: push-in across each act + a gentle float, so no moment ever sits dead still */
function camera(act, t) {
  const a = TL.acts.find(x => x.id === act);
  const k = E.inOut(P(t, a.start, Math.max(a.end - a.start, 0.1)));
  const push = act === 'outro' ? 0.035 : 0.06;
  const fy = Math.sin(t * 1.1) * 7, fx = Math.sin(t * 0.7 + 1) * 5;
  return ` translate(${fx.toFixed(2)}px, ${fy.toFixed(2)}px) scale(${(1.016 + push * k).toFixed(4)})`;
}

window.renderAt = function (t) {
  const acts = TL.acts;
  const pos = {};
  acts.forEach((a, i) => {
    const inT = i ? a.start : -1e9, outT = i < acts.length - 1 ? a.end : 1e9;
    if (t < inT - SWIPE / 2 || t > outT + SWIPE / 2) return;
    let x = 0;
    if (t < inT + SWIPE / 2) x = (1 - E.inOut(P(t, inT - SWIPE / 2, SWIPE))) * W;
    else if (t > outT - SWIPE / 2) x = -E.inOut(P(t, outT - SWIPE / 2, SWIPE)) * W;
    const L = layerFor(a.id);
    if (!(L in pos) || Math.abs(x) < Math.abs(pos[L].x)) pos[L] = {x, act: a.id};
  });
  let main = acts[0].id;
  for (const a of acts) if (t >= a.start) main = a.id;
  for (const id in R.layers) {
    const p = pos[id];
    R.layers[id].style.display = p ? '' : 'none';
    if (p) R.layers[id].style.transform = `translateX(${p.x.toFixed(1)}px)` + (id === 'story' ? '' : camera(p.act, t));
  }
  if (pos.story) renderStory(t, pos.story.act);
  if (pos.card) renderCard(t);
  if (pos.decode) renderDecode(t);
  if (pos.outro) renderOutro(t);
  renderCaptions(t, main);
  const sc = sceneAt(t);
  const storm = TL.scenes.find(s => s.id === 'storm');
  const rain = pos.story && pos.story.act === 'story' && storm ? win(t, storm.start - 0.2, storm.end + 0.1, 0.5, 0.4) : 0;
  let lightning = 0;
  for (const c of TL.cues) if (c.type === 'lightning') {
    const k = t - c.t;
    if (k >= 0 && k < 0.5) lightning = Math.max(lightning, k < 0.08 ? 0.8 : (k < 0.16 ? 0.25 : (k < 0.24 ? 0.6 : 0.6 * (1 - (k - 0.24) / 0.26))));
  }
  renderParticles(t, rain, lightning * (sc.id === 'storm' ? 1 : 0));
  const out = acts[acts.length - 1];
  op(R.wm, 0.85 * (1 - P(t, out.start - 0.3, 0.4)));
};
