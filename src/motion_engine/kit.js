/* Kadhai Paalam motion kit: helpers, flat-vector characters, room props and infographic
   pieces. Everything is drawn in code (SVG/HTML/canvas); nothing is loaded from the web.
   Every animated value is a pure function of the time t, so any frame can be rendered
   on its own (the renderer steps t = 0, 1/30, 2/30 ...). */
'use strict';
const NS = 'http://www.w3.org/2000/svg';
const W = 1080, H = 1920;

function S(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function D(tag, cls, parent, html) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html != null) e.innerHTML = html;
  if (parent) parent.appendChild(e);
  return e;
}
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, k) => a + (b - a) * k;
const lerpArr = (a, b, k) => a.map((v, i) => lerp(v, b[i], k));
const E = {
  inOut: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  out: t => 1 - Math.pow(1 - t, 3),
  in: t => t * t * t,
  back: t => { const c1 = 1.9, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
};
const P = (t, a, d) => clamp((t - a) / d);                       // progress 0..1
function win(t, a, b, fi = .25, fo = .25) {                       // 0 → 1 → 0 window
  if (t < a || t > b) return 0;
  return Math.min(P(t, a, fi), 1 - P(t, b - fo, fo));
}
function rnd(i) { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
function tf(e, x, y, s = 1, r = 0, sy) {
  e.setAttribute('transform', `translate(${x.toFixed(2)},${y.toFixed(2)}) rotate(${r.toFixed(2)}) ` +
    `scale(${s.toFixed(4)},${(sy == null ? s : sy).toFixed(4)})`);
}
function op(e, v) { e.style.opacity = clamp(v).toFixed(3); e.style.display = v <= 0.001 ? 'none' : ''; }
function css(e, x, y, s = 1, r = 0) {
  e.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) rotate(${r.toFixed(2)}deg) scale(${s.toFixed(4)})`;
}
function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

const C = {
  ink: '#1A0E0A', deep: '#3B2114', glow: '#6A3D1F', amber: '#FFD54F', gold: '#E8A93B',
  brass: '#C8912E', terra: '#B4471F', cream: '#FFF4E0', parch1: '#F6E7C8', parch2: '#E9CFA0',
  wall: '#5A2F1B', wall2: '#4A2716', floor: '#2C1A10', wood: '#7A4A26', mouth: '#5A2416',
};

/* ------------------------------------------------------------------ characters
   Front-facing flat figure; origin (0,0) = base of the neck. Arms hang from round
   shoulder caps drawn ON TOP of the arm, so a raised or bent arm never shows a gap.
   Pose angles: arm.sh rotates the whole arm at the shoulder (0 = straight down,
   + = clockwise on screen), arm.el bends the forearm at the elbow. */
const LOOKS = {
  arun: {kind: 'man', skin: '#B97A4F', hair: '#1E140F', shirt: '#7E8B3A', shirt2: '#6A7530', pants: '#2F3E5C', shoe: '#2A1A12'},
  meera: {kind: 'woman', skin: '#C48A5E', hair: '#1A120D', shirt: '#8FAF8A', shirt2: '#7A9A76', pants: '#E6D3AE', shoe: '#6A3D1F'},
  thatha: {kind: 'elder', skin: '#A86F45', hair: '#F2EEE6', shirt: '#F1E6CF', shirt2: '#DCCFB4', pants: '#F7F2E8', shoe: '#5A3A22'},
  mani: {kind: 'man', skin: '#9E6A44', hair: '#8C8A86', shirt: '#3F6E9E', shirt2: '#335A82', pants: '#3A3030', shoe: '#1E1410', glasses: true},
};
const KURAL6_LOOKS = {
  arun: {skin: '#B97A4F', hair: '#211713', shirt: '#347F84', shirt2: '#28636B', pants: '#303744', shoe: '#875637', bag: '#805035'},
  meera: {skin: '#C48A5E', hair: '#241814', shirt: '#B94C3B', shirt2: '#9F3F32', pants: '#35525B', shoe: '#875637', scarf: '#F0BD58'},
};

function makeHead(o, parent) {
  const g = S('g', {}, parent);
  const h = S('g', {}, g);
  if (o.kind === 'woman')
    S('path', {d: 'M -68 -104 C -86 -30 -74 18 -44 26 L 44 26 C 74 18 86 -30 68 -104 Z', fill: o.hair}, h);
  for (const sx of [-1, 1]) S('circle', {cx: 59 * sx, cy: -92, r: 13, fill: o.skin}, h);
  S('ellipse', {cx: 0, cy: -96, rx: 60, ry: 70, fill: o.skin}, h);
  if (o.kind === 'man') {
    S('path', {d: 'M -63 -96 C -72 -170 68 -178 63 -98 C 58 -124 40 -138 12 -134 C -12 -150 -42 -138 -52 -118 C -57 -110 -61 -103 -63 -96 Z', fill: o.hair}, h);
    S('path', {d: 'M -60 -92 C -62 -100 -61 -106 -58 -110 L -54 -84 Z', fill: o.hair}, h);
    if (o.variant === 'kural6') {
      S('path', {d: 'M -44 -151 Q -19 -168 4 -155 M 10 -158 Q 30 -165 47 -147', stroke: '#76513B', 'stroke-width': 4, fill: 'none', 'stroke-linecap': 'round'}, h);
    }
  } else if (o.kind === 'woman') {
    S('path', {d: 'M -64 -90 C -74 -172 74 -172 64 -90 C 58 -128 24 -146 2 -134 C -22 -146 -58 -128 -64 -90 Z', fill: o.hair}, h);
    S('path', {d: 'M -56 -70 C -78 -20 -70 40 -86 110 C -70 116 -58 112 -52 104 C -50 40 -46 -10 -40 -62 Z', fill: o.hair}, h);
    if (o.variant === 'kural6') {
      S('path', {d: 'M 53 -94 C 76 -56 64 -22 76 9 C 91 41 99 72 81 108 L 63 116 C 52 88 76 62 61 34 C 46 7 59 -24 43 -55 Z',
        fill: o.hair, stroke: '#100C0A', 'stroke-width': 5}, h);
      S('path', {d: 'M 57 -52 L 75 -44 M 58 -18 L 78 -10 M 65 16 L 83 24 M 69 50 L 89 58 M 69 83 L 86 91',
        stroke: '#80543A', 'stroke-width': 4, fill: 'none', 'stroke-linecap': 'round'}, h);
    }
    S('circle', {cx: 0, cy: -116, r: 4.2, fill: C.terra}, h);                    // small bindi
  } else {
    for (const sx of [-1, 1]) S('ellipse', {cx: 54 * sx, cy: -112, rx: 16, ry: 24, fill: o.hair}, h);
    S('path', {d: 'M -40 -150 C -20 -164 20 -164 40 -150 C 24 -156 -24 -156 -40 -150 Z', fill: o.hair, opacity: .8}, h);
  }
  if (o.beard) S('path', {d: 'M -42 -66 Q -38 -28 0 -20 Q 38 -28 42 -66 L 28 -52 Q 0 -42 -28 -52 Z',
    fill: o.beard === true ? o.hair : o.beard}, h);
  if (o.headwear === 'braid') {
    S('path', {d: 'M 56 -54 C 79 -22 55 4 76 32 C 90 52 68 72 79 92', stroke: o.hair, 'stroke-width': 18,
      fill: 'none', 'stroke-linecap': 'round'}, h);
    S('path', {d: 'M 57 -50 L 75 -39 M 60 -22 L 78 -10 M 65 7 L 82 20 M 72 38 L 86 49 M 73 66 L 84 78',
      stroke: o.shirt2, 'stroke-width': 4, fill: 'none', 'stroke-linecap': 'round'}, h);
  }
  const hat = o.headwear;
  if (hat === 'wrap' || hat === 'scarf' || hat === 'bandana')
    S('path', {d: 'M -62 -122 Q 0 -184 62 -122 L 55 -104 Q 0 -146 -55 -104 Z',
      fill: o.scarf || o.shirt2, stroke: o.hair, 'stroke-width': 4}, h);
  if (hat === 'turban') {
    S('path', {d: 'M -62 -114 Q -74 -170 0 -182 Q 74 -170 62 -114 Q 0 -142 -62 -114 Z',
      fill: o.scarf || o.shirt2, stroke: o.hair, 'stroke-width': 4}, h);
    S('path', {d: 'M -48 -134 Q 0 -156 48 -134 M -52 -122 Q 0 -144 52 -122',
      stroke: o.detail || o.shirt, 'stroke-width': 7, fill: 'none'}, h);
  }
  if (hat === 'strawhat') {
    S('ellipse', {cx: 0, cy: -151, rx: 91, ry: 17, fill: o.shirt2, stroke: o.hair, 'stroke-width': 4}, h);
    S('path', {d: 'M -52 -150 Q -42 -202 0 -205 Q 42 -202 52 -150 Z',
      fill: o.scarf || '#C9A45B', stroke: o.hair, 'stroke-width': 4}, h);
  }
  if (hat === 'cap' || hat === 'helmet') {
    S('path', {d: 'M -64 -128 Q -58 -194 0 -194 Q 58 -194 64 -128 L 80 -116 Q 30 -100 -68 -116 Z',
      fill: hat === 'helmet' ? o.shirt2 : o.hair, stroke: o.hair, 'stroke-width': 4}, h);
    if (hat === 'helmet') S('path', {d: 'M -54 -129 Q 0 -143 55 -129', stroke: o.detail || '#F4E2B8', 'stroke-width': 5, fill: 'none'}, h);
  }
  if (hat === 'hood')
    S('path', {d: 'M -75 -86 Q -90 -180 0 -194 Q 90 -180 75 -86 L 55 -69 Q 52 -136 0 -150 Q -52 -136 -55 -69 Z',
      fill: o.shirt2, stroke: o.hair, 'stroke-width': 5}, h);
  if (hat === 'circlet') {
    S('path', {d: 'M -57 -144 Q 0 -158 57 -144', stroke: o.shirt2, 'stroke-width': 13, fill: 'none'}, h);
    S('path', {d: 'M 0 -173 L 10 -155 L 31 -154 L 15 -141 L 20 -122 L 0 -133 L -20 -122 L -15 -141 L -31 -154 L -10 -155 Z',
      fill: o.detail || '#F2D36F'}, h);
  }
  if (hat === 'flower') {
    S('circle', {cx: 51, cy: -142, r: 12, fill: o.detail || '#F2C14E'}, h);
    for (let i = 0; i < 5; i++) S('ellipse', {cx: 51, cy: -158, rx: 6, ry: 11,
      fill: o.scarf || '#E77D79', transform: `rotate(${i * 72} 51 -142)`}, h);
  }
  S('ellipse', {cx: -36, cy: -70, rx: 11, ry: 6, fill: '#E07A5F', opacity: .28}, h);
  S('ellipse', {cx: 36, cy: -70, rx: 11, ry: 6, fill: '#E07A5F', opacity: .28}, h);
  const eyes = [-22, 22].map(x => {
    const e = S('g', {}, h);
    S('ellipse', {cx: 0, cy: 0, rx: 7.5, ry: 9.5, fill: '#24160F'}, e);
    S('circle', {cx: 2.2, cy: -3, r: 2.4, fill: '#fff', opacity: .9}, e);
    return {e, x, y: -100};
  });
  const brows = [-22, 22].map(x => {
    const b = S('path', {d: 'M -14 2 Q 0 -5 14 2', stroke: o.kind === 'elder' ? '#E8E2D6' : o.hair,
      'stroke-width': 6.5, 'stroke-linecap': 'round', fill: 'none'}, h);
    return {b, x, y: -124};
  });
  S('path', {d: 'M -4 -84 Q 1 -74 7 -79', stroke: '#7A4A2C', 'stroke-width': 3.5, fill: 'none', 'stroke-linecap': 'round'}, h);
  const mg = S('g', {transform: 'translate(0,-56)'}, h);
  const sw = {'stroke-width': 5.5, stroke: C.mouth, 'stroke-linecap': 'round', fill: 'none'};
  const mouths = {
    smile: S('path', {d: 'M -18 -4 Q 0 12 18 -4', ...sw}, mg),
    grin: S('path', {d: 'M -20 -6 Q 0 20 20 -6 Z', fill: '#7A2E1E', stroke: C.mouth, 'stroke-width': 3}, mg),
    neutral: S('path', {d: 'M -12 2 L 12 2', ...sw}, mg),
    worry: S('path', {d: 'M -15 7 Q 0 -6 15 7', ...sw}, mg),
    open: S('ellipse', {cx: 0, cy: 2, rx: 10, ry: 13, fill: '#7A2E1E'}, mg),
    o: S('ellipse', {cx: 0, cy: 2, rx: 6.5, ry: 7.5, fill: '#7A2E1E'}, mg),
    sleep: S('path', {d: 'M -8 3 Q 0 7 8 3', ...sw}, mg),
  };
  if (o.kind === 'elder')
    S('path', {d: 'M -34 -64 C -16 -82 -4 -72 0 -70 C 4 -72 16 -82 34 -64 C 22 -58 8 -62 0 -64 C -8 -62 -22 -58 -34 -64 Z', fill: o.hair}, h);
  if (o.glasses) {                                          // thin round spectacles
    for (const sx of [-1, 1]) S('circle', {cx: 22 * sx, cy: -100, r: 16, fill: 'none', stroke: '#2A1A12', 'stroke-width': 3.5}, h);
    S('path', {d: 'M -6 -102 Q 0 -106 6 -102', stroke: '#2A1A12', 'stroke-width': 3.5, fill: 'none'}, h);
  }
  const sweat = S('path', {d: 'M 0 -14 C 7 -2 9 6 0 10 C -9 6 -7 -2 0 -14 Z', fill: '#9FD3F0', opacity: .9}, h);
  return {g, h, eyes, brows, mouths, sweat};
}

const BROWS = {flat: [0, 0, 0], up: [-6, 6, -7], worry: [-14, 14, -3], angry: [12, -12, 2], sad: [-10, 10, 1]};

function setHead(head, st, t, seed) {
  tf(head.h, 0, (st.nod || 0), 1, st.tilt || 0);
  let blink = st.eyesClosed ? 1 : 0;
  const ph = (t + seed * 1.7) % 3.3;                     // auto blink every ~3.3 s
  if (!st.eyesClosed && ph < 0.14) blink = 1 - Math.abs(ph - 0.07) / 0.07;
  const es = st.wide ? 1.32 : 1;                         // wide eyes for a shock / panic
  for (const e of head.eyes) tf(e.e, e.x + (st.look || 0) * 4, e.y, es, 0, es * Math.max(0.08, 1 - blink));
  const br = BROWS[st.brows || 'flat'];
  head.brows.forEach((b, i) => tf(b.b, b.x, b.y + br[2] - (st.wide ? 5 : 0), 1, br[i]));
  let mouth = st.mouth || 'smile';
  if (st.talk) {                                           // mouth flaps while the line is spoken
    const set = st.talk === 'mumble' ? ['o', 'sleep', 'neutral', 'o'] : ['open', 'o', 'grin', 'neutral', 'open', 'o'];
    mouth = set[Math.floor(rnd(Math.floor(t * 11) + seed * 17) * set.length)];
  }
  for (const k in head.mouths) head.mouths[k].style.display = (k === mouth) ? '' : 'none';
  op(head.sweat, st.sweat ? 1 : 0);
  if (st.sweat) tf(head.sweat, 58, -132 + ((t * 30) % 20), 1, 0);
}

function makeArm(o, parent, x, y) {
  const a = S('g', {}, parent);
  const sleeveLen = o.kind === 'woman' ? 112 : (o.kind === 'elder' ? 96 : 84);
  if (o.variant === 'kural6') {
    S('path', {d: 'M -17 27 Q 0 17 17 29 L 22 96 Q 19 116 6 124 Q -9 119 -19 101 Z',
      fill: o.skin, stroke: '#58372B', 'stroke-width': 3}, a);
  } else {
    S('rect', {x: -16, y: 30, width: 32, height: 102, rx: 16, fill: o.skin}, a);   // upper arm: end cap centre y=116
  }
  const fore = S('g', {}, a);
  if (o.variant === 'kural6') {
    S('path', {d: 'M -14 -10 Q 0 -18 14 -10 L 17 48 Q 14 88 8 108 Q 0 120 -9 108 Q -16 76 -17 48 Z',
      fill: o.skin, stroke: '#58372B', 'stroke-width': 3}, fore);
  } else {
    S('rect', {x: -15, y: -15, width: 30, height: 122, rx: 15, fill: o.skin}, fore); // forearm: start cap centre = elbow
    S('circle', {cx: 0, cy: 110, r: 18, fill: o.skin}, fore);
  }
  const hand = S('g', {transform: 'translate(0,110)'}, fore);
  if (o.variant === 'kural6') {
    S('path', {d: 'M -16 -7 Q -8 -17 2 -12 L 15 -3 Q 23 8 18 21 L 14 48 Q 7 59 -1 51 L -3 25 L -12 47 Q -21 54 -25 44 L -20 11 Z',
      fill: o.skin, stroke: '#58372B', 'stroke-width': 3}, hand);
    S('path', {d: 'M -22 -12 Q 0 -22 22 -12 L 19 48 Q 0 63 -19 48 Z', fill: o.shirt,
      stroke: '#58372B', 'stroke-width': 3}, a);
    S('path', {d: 'M -18 44 Q 0 53 18 44', fill: 'none', stroke: o.shirt2 || o.shirt,
      'stroke-width': 3}, a);
    S('path', {d: 'M 3 19 L 1 43 M 9 23 L 8 44', fill: 'none', stroke: '#80543A', 'stroke-width': 2}, hand);
  } else {
    S('rect', {x: -21, y: -12, width: 42, height: sleeveLen, rx: 21, fill: o.shirt}, a);
  }
  return {a, fore, hand, x, y};
}

function makePerson(look, opts = {}) {
  const base = LOOKS[look];
  if (!base) throw new Error(`Unknown character look: ${look}`);
  const o = opts.variant === 'kural6'
    ? {...base, ...(KURAL6_LOOKS[look] || {}), ...(opts.appearance || {}), variant: 'kural6'}
    : {...base, ...(opts.appearance || {})};
  const g = S('g', {filter: o.variant === 'kural6' ? 'none' : 'url(#rim)'});
  const body = S('g', {}, g);
  if (opts.legs !== false) {
    if (o.kind === 'elder') {
      S('path', {d: 'M -84 236 L -98 512 L 98 512 L 84 236 Z', fill: o.pants}, body);
      for (const sx of [-1, 1]) S('ellipse', {cx: 34 * sx, cy: 518, rx: 36, ry: 14, fill: o.shoe}, body);
    } else if (o.variant === 'kural6') {
      const top = o.kind === 'woman' ? 300 : 226;
      S('path', {d: `M -60 ${top} Q -31 ${top - 10} -5 ${top + 3} L -10 492 Q -27 516 -53 505 L -67 ${top + 55} Z`, fill: o.pants,
        stroke: '#382B29', 'stroke-width': 3}, body);
      S('path', {d: `M 7 ${top + 3} Q 34 ${top - 8} 61 ${top} L 69 ${top + 55} L 55 505 Q 29 516 10 492 Z`, fill: o.pants,
        stroke: '#382B29', 'stroke-width': 3}, body);
      for (const sx of [-1, 1]) {
        S('path', {d: `M ${sx * 34 - 32} 496 Q ${sx * 34 - 9} 488 ${sx * 34 + 19} 499 L ${sx * 34 + 39} 520 Q ${sx * 34 + 38} 535 ${sx * 34 - 24} 532 Q ${sx * 34 - 43} 525 ${sx * 34 - 32} 496 Z`,
          fill: o.shoe, stroke: '#39281F', 'stroke-width': 4}, body);
        S('path', {d: `M ${sx * 34 - 31} 525 Q ${sx * 34} 533 ${sx * 34 + 37} 523`, fill: 'none',
          stroke: '#E8D6B7', 'stroke-width': 4}, body);
      }
    } else {
      const top = o.kind === 'woman' ? 300 : 226;
      S('rect', {x: -60, y: top, width: 54, height: 512 - top, rx: 22, fill: o.pants}, body);
      S('rect', {x: 6, y: top, width: 54, height: 512 - top, rx: 22, fill: o.pants}, body);
      for (const sx of [-1, 1]) S('ellipse', {cx: 36 * sx, cy: 514, rx: 40, ry: 16, fill: o.shoe}, body);
    }
  }
  S('rect', {x: -17, y: -40, width: 34, height: 56, rx: 12, fill: o.skin}, body);          // neck
  const torso = o.kind === 'woman'
    ? 'M -64 4 C -80 6 -90 18 -92 40 L -100 330 L 100 330 L 92 40 C 90 18 80 6 64 4 Z'
    : 'M -66 4 C -82 6 -94 18 -96 40 L -86 250 L 86 250 L 96 40 C 94 18 82 6 66 4 Z';
  S('path', {d: torso, fill: o.shirt}, body);
  if (o.kind === 'man') {
    S('path', {d: 'M -24 2 L 0 44 L 24 2 Z', fill: o.skin}, body);
    S('path', {d: 'M -26 0 L -4 46 L -30 30 Z M 26 0 L 4 46 L 30 30 Z', fill: o.shirt2}, body);
    S('rect', {x: -86, y: 214, width: 172, height: 18, rx: 6, fill: o.shirt2, opacity: .7}, body);
    S('rect', {x: 30, y: 80, width: 36, height: 30, rx: 5, fill: o.shirt2}, body);
    if (o.variant === 'kural6') {
      S('path', {d: 'M -43 4 Q -18 42 -8 96 Q 3 152 51 203', fill: 'none', stroke: o.bag,
        'stroke-width': 13, 'stroke-linecap': 'round'}, body);
      S('path', {d: 'M -43 4 Q -18 42 -8 96 Q 3 152 51 203', fill: 'none', stroke: '#39281F', 'stroke-width': 3}, body);
      S('path', {d: 'M 28 178 Q 48 164 72 176 L 93 220 Q 83 244 47 237 L 27 214 Z', fill: o.bag,
        stroke: '#39281F', 'stroke-width': 4}, body);
      S('path', {d: 'M 37 191 L 75 188 M 40 207 L 81 203', fill: 'none', stroke: '#D5A361', 'stroke-width': 3}, body);
      S('path', {d: 'M -70 130 Q -42 142 -16 133 M -65 172 Q -40 181 -12 173', fill: 'none',
        stroke: '#A8D0C2', 'stroke-width': 3, opacity: .75}, body);
    }
  } else if (o.kind === 'woman') {
    S('path', {d: 'M -26 2 Q 0 40 26 2 Z', fill: o.skin}, body);
    S('path', {d: 'M -40 60 L 40 60 L 34 74 L -34 74 Z', fill: o.shirt2}, body);
    if (o.variant === 'kural6') {
      S('path', {d: 'M -59 3 Q -23 18 -9 72 L 33 216 Q 18 230 -3 218 L -38 112 Q -54 54 -76 32 Z',
        fill: o.scarf, stroke: '#493428', 'stroke-width': 4}, body);
      S('path', {d: 'M -55 18 Q -31 35 -18 77 L 15 190', fill: 'none', stroke: '#F6D778', 'stroke-width': 4}, body);
      S('path', {d: 'M -68 106 Q -42 119 -19 108 M -58 153 Q -35 165 -4 153', fill: 'none',
        stroke: '#D45B40', 'stroke-width': 3}, body);
      S('path', {d: 'M -68 272 Q 0 284 68 272', fill: 'none', stroke: '#EAA17B', 'stroke-width': 4}, body);
    }
  } else {
    S('path', {d: 'M -20 2 L 0 34 L 20 2 Z', fill: o.skin}, body);
    S('path', {d: 'M -96 60 C -40 40 40 120 96 90 L 92 120 C 40 150 -40 70 -94 92 Z', fill: '#FFFFFF', opacity: .85}, body);
  }
  if (o.scarf && o.variant !== 'kural6')
    S('path', {d: 'M -70 18 Q -38 28 -22 82 L 30 226 Q 14 238 -8 220 L -52 112 Q -66 66 -88 46 Z',
      fill: o.scarf, stroke: '#493428', 'stroke-width': 4}, body);
  if (o.apron)
    S('path', {d: 'M -64 78 Q 0 98 64 78 L 77 236 Q 0 254 -77 236 Z',
      fill: o.apron, stroke: '#39281F', 'stroke-width': 4}, body);
  if (o.bag)
    S('path', {d: 'M 30 72 Q 65 62 82 90 L 94 204 Q 78 224 48 212 L 32 118 Z',
      fill: o.bag, stroke: '#39281F', 'stroke-width': 5}, body);
  const armL = makeArm(o, body, -78, 34), armR = makeArm(o, body, 78, 34);
  for (const sx of [-1, 1]) S('circle', {cx: 78 * sx, cy: 36, r: 28, fill: o.shirt}, body);  // shoulder caps
  const head = makeHead(o, body);
  if (o.variant === 'kural6') head.g.setAttribute('transform', 'translate(0,-96) scale(.9) translate(0,96)');
  return {g, body, armL, armR, head, look, seed: look.length};
}

function setPerson(p, st, t) {
  const breath = Math.sin((t + p.seed) * 2.1) * 0.006;
  tf(p.body, st.bodyX || 0, st.bodyY || 0, 1 + breath, st.bodyTilt || 0, 1 + breath);
  const L = st.L || [10, -6], R = st.R || [-10, 6];
  tf(p.armL.a, p.armL.x, p.armL.y, 1, L[0]); tf(p.armL.fore, 0, 116, 1, L[1]);
  tf(p.armR.a, p.armR.x, p.armR.y, 1, R[0]); tf(p.armR.fore, 0, 116, 1, R[1]);
  setHead(p.head, st, t, p.seed);
}

/* ------------------------------------------------------------------ props */
let _clipN = 0;
function phone(parent, glow = '#FFE3A1') {                // phone with a scrolling reels feed
  const g = S('g', {}, parent);
  S('rect', {x: -20, y: -38, width: 40, height: 70, rx: 8, fill: '#201410'}, g);
  S('rect', {x: -16, y: -33, width: 32, height: 58, rx: 5, fill: glow}, g);
  const id = 'phClip' + (++_clipN);
  const cp = S('clipPath', {id}, g);
  S('rect', {x: -16, y: -33, width: 32, height: 58, rx: 5}, cp);
  const tiles = S('g', {}, S('g', {'clip-path': `url(#${id})`}, g));
  const cols = ['#E86A4A', '#4AA3E8', '#F2C14E'];
  for (let i = 0; i < 6; i++) {
    S('rect', {x: -14, y: -31 + i * 30, width: 28, height: 26, rx: 3, fill: cols[i % 3]}, tiles);
    S('circle', {cx: 0, cy: -20 + i * 30, r: 5, fill: '#fff', opacity: .7}, tiles);
  }
  return {g, tiles};
}
function setPhone(ph, t) {                                 // a thumb-swipe to the next reel every 1.3 s
  const n = Math.floor(t / 1.3), k = E.inOut(P(t - n * 1.3, 1.0, 0.3));
  tf(ph.tiles, 0, -(((n + k) * 30) % 90));
}

function brassLamp(parent, scale = 1) {
  const g = S('g', {transform: `scale(${scale})`}, parent);
  S('ellipse', {cx: 0, cy: 70, rx: 70, ry: 14, fill: '#000', opacity: .25}, g);
  S('path', {d: 'M -26 64 L 26 64 L 16 36 L -16 36 Z', fill: '#B07A22'}, g);
  S('rect', {x: -8, y: 6, width: 16, height: 32, rx: 6, fill: '#C8912E'}, g);
  S('path', {d: 'M -78 -6 C -70 22 -30 30 0 30 C 30 30 70 22 78 -6 Z', fill: 'url(#brassG)'}, g);
  S('path', {d: 'M -78 -6 C -40 4 40 4 78 -6', stroke: '#F3CD72', 'stroke-width': 4, fill: 'none'}, g);
  S('path', {d: 'M 70 -8 C 84 -14 96 -10 98 -2 C 90 -4 82 -2 74 2 Z', fill: '#C8912E'}, g);
  const flame = S('g', {transform: 'translate(86,-12)'}, g);
  S('circle', {cx: 0, cy: -26, r: 46, fill: 'url(#flameGlow)'}, flame);
  S('path', {d: 'M 0 -58 C 14 -36 16 -20 0 -6 C -16 -20 -14 -36 0 -58 Z', fill: '#FFB43C'}, flame);
  S('path', {d: 'M 0 -42 C 7 -30 8 -20 0 -12 C -8 -20 -7 -30 0 -42 Z', fill: '#FFF1B8'}, flame);
  return {g, flame};
}

function trophy(parent, scale = 1) {                     // gold award cup, origin at its base
  const g = S('g', {transform: `scale(${scale})`}, parent);
  S('rect', {x: -34, y: -22, width: 68, height: 22, rx: 5, fill: '#7A4A1A'}, g);
  S('rect', {x: -10, y: -56, width: 20, height: 36, fill: '#D9A43A'}, g);
  for (const sx of [-1, 1]) S('path', {d: `M ${46 * sx} -126 C ${78 * sx} -126 ${76 * sx} -84 ${34 * sx} -80`, stroke: '#E8B84A', 'stroke-width': 9, fill: 'none'}, g);
  S('path', {d: 'M -50 -140 L 50 -140 C 50 -90 26 -60 0 -58 C -26 -60 -50 -90 -50 -140 Z', fill: 'url(#brassG)'}, g);
  S('path', {d: 'M -36 -132 C -34 -104 -22 -84 -10 -76', stroke: '#FFF1B8', 'stroke-width': 6, fill: 'none', opacity: .7, 'stroke-linecap': 'round'}, g);
  S('path', {d: 'M 0 -124 L 6 -110 L 21 -110 L 9 -101 L 14 -87 L 0 -96 L -14 -87 L -9 -101 L -21 -110 L -6 -110 Z', fill: '#FFF4C8'}, g);
  return g;
}

function sageIcon(parent) {                                // neutral Thiruvalluvar medallion
  const g = S('g', {}, parent);
  S('circle', {r: 78, fill: 'url(#medalG)', stroke: C.brass, 'stroke-width': 5}, g);
  S('circle', {r: 66, fill: 'none', stroke: '#F3CD72', 'stroke-width': 2, 'stroke-dasharray': '6 6'}, g);
  S('path', {d: 'M -48 60 C -44 26 -22 14 0 14 C 22 14 44 26 48 60 Z', fill: '#FBF3E2'}, g);
  S('circle', {cx: 0, cy: -18, r: 24, fill: '#9C6A45'}, g);
  S('circle', {cx: 0, cy: -48, r: 10, fill: '#F4EEE4'}, g);
  S('path', {d: 'M -22 -28 C -26 -10 -20 6 0 4 C 20 6 26 -10 22 -28 C 14 -40 -14 -40 -22 -28 Z', fill: '#F4EEE4'}, g);
  S('path', {d: 'M -20 -6 C -16 24 -4 34 0 36 C 4 34 16 24 20 -6 C 8 4 -8 4 -20 -6 Z', fill: '#F4EEE4'}, g);
  S('rect', {x: 22, y: 26, width: 30, height: 8, rx: 3, fill: '#D9B46A', transform: 'rotate(-18)'}, g);
  return g;
}

/* ------------------------------------------------------------------ infographic kit */
function rings(parent, r = 120, color = C.gold) {
  const g = S('g', {}, parent);
  const rs = [r, r * 0.78, r * 1.22].map((rr, i) => S('circle', {r: rr, fill: 'none', stroke: color,
    'stroke-width': i === 0 ? 3 : 2, 'stroke-dasharray': i === 1 ? '4 10' : '14 10', opacity: i === 2 ? .45 : .8}, g));
  return {g, rs};
}
function setRings(rg, t, x, y, s, a) {
  tf(rg.g, x, y, s); op(rg.g, a);
  rg.rs.forEach((c, i) => c.setAttribute('transform', `rotate(${(t * (i === 1 ? -40 : 24) * (i + 1)) % 360})`));
}

function alertRings(parent, color = '#FF7A45') {
  const g = S('g', {}, parent);
  const cs = [0, 1, 2].map(() => S('circle', {r: 10, fill: 'none', stroke: color, 'stroke-width': 5}, g));
  return {g, cs};
}
function setAlert(ar, t, x, y, a, base = 50) {
  tf(ar.g, x, y); op(ar.g, a);
  ar.cs.forEach((c, i) => { const k = ((t * 1.4) + i / 3) % 1; c.setAttribute('r', (base + k * 90).toFixed(1));
    c.setAttribute('opacity', ((1 - k) * 0.9).toFixed(3)); });
}

function sparkle(parent, size = 26, color = '#FFE7A3') {
  const g = S('g', {}, parent);
  S('path', {d: `M 0 ${-size} C 3 -4 4 -3 ${size} 0 C 4 3 3 4 0 ${size} C -3 4 -4 3 ${-size} 0 C -4 -3 -3 -4 0 ${-size} Z`, fill: color}, g);
  S('circle', {r: size * 0.9, fill: 'url(#sparkG)'}, g);
  return g;
}

const ICONS = {
  sun: '<circle cx="24" cy="24" r="9" fill="#FFD54F"/><g stroke="#FFD54F" stroke-width="3.5" stroke-linecap="round">' +
    [0, 45, 90, 135, 180, 225, 270, 315].map(a => `<line x1="24" y1="6" x2="24" y2="10" transform="rotate(${a} 24 24)"/>`).join('') + '</g>',
  moon: '<path d="M30 8 A16 16 0 1 0 40 32 A13 13 0 1 1 30 8 Z" fill="#F4E2A8"/>',
  rain: '<path d="M14 26 A9 9 0 0 1 20 10 A12 12 0 0 1 40 16 A8 8 0 0 1 38 30 L 16 30 A6 6 0 0 1 14 26 Z" fill="#CFD8E6"/>' +
    '<g stroke="#8FC4FF" stroke-width="3" stroke-linecap="round"><line x1="18" y1="35" x2="15" y2="42"/><line x1="27" y1="35" x2="24" y2="42"/><line x1="36" y1="35" x2="33" y2="42"/></g>',
  question: '<text x="24" y="36" text-anchor="middle" font-size="34" font-weight="800" fill="#FFD54F" font-family="Georgia">?</text>',
  check: '<path d="M12 25 L21 34 L37 15" stroke="#9BE08A" stroke-width="5.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
  clock: '<circle cx="24" cy="24" r="15" fill="none" stroke="#FFD54F" stroke-width="3.5"/><path d="M24 15 L24 24 L31 28" stroke="#FFD54F" stroke-width="3.5" fill="none" stroke-linecap="round"/>',
  comment: '<path d="M8 12 Q8 6 14 6 L34 6 Q40 6 40 12 L40 26 Q40 32 34 32 L20 32 L12 40 L13 32 Q8 31 8 26 Z" fill="#FFD54F"/>' +
    '<g fill="#3B2114"><circle cx="17" cy="19" r="2.6"/><circle cx="24" cy="19" r="2.6"/><circle cx="31" cy="19" r="2.6"/></g>',
  trophy: '<path d="M14 8 L34 8 C34 20 30 26 24 27 C18 26 14 20 14 8 Z" fill="#FFD54F"/><path d="M14 11 C6 11 7 20 15 21 M34 11 C42 11 41 20 33 21" stroke="#FFD54F" stroke-width="3" fill="none"/><rect x="21" y="27" width="6" height="8" fill="#E8A93B"/><rect x="15" y="35" width="18" height="6" rx="2" fill="#C8912E"/>',
  home: '<path d="M8 24 L24 9 L40 24" stroke="#FFD54F" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M13 22 L13 39 L35 39 L35 22" fill="#FFD54F" opacity=".85"/><rect x="21" y="28" width="7" height="11" fill="#3B2114"/>',
  history: '<circle cx="24" cy="25" r="14" fill="none" stroke="#E9CFA0" stroke-width="3.5"/><path d="M24 17 L24 25 L30 29" stroke="#E9CFA0" stroke-width="3.5" fill="none" stroke-linecap="round"/><path d="M6 14 L10 22 L16 16" stroke="#E9CFA0" stroke-width="3" fill="none"/>',
  phone: '<rect x="15" y="6" width="18" height="36" rx="4" fill="#FFD54F"/><rect x="18" y="11" width="12" height="22" rx="2" fill="#3B2114"/>',
  heart: '<path d="M24 40 C10 30 6 22 9 15 C12 9 20 8 24 15 C28 8 36 9 39 15 C42 22 38 30 24 40 Z" fill="#FF6B6B"/>',
  cross: '<path d="M14 14 L34 34 M34 14 L14 34" stroke="#FF6B5A" stroke-width="6" stroke-linecap="round"/>',
  lamp: '<path d="M6 26 C9 34 18 36 24 36 C30 36 39 34 42 26 Z" fill="#E8A93B"/><rect x="21" y="36" width="6" height="6" fill="#C8912E"/>' +
    '<path d="M39 25 C41 17 44 13 45 9 C47 14 46 19 43 25 Z" fill="#FFB43C"/>',
};
function iconSVG(name, size = 48) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 48 48">${ICONS[name] || ''}</svg>`;
}
