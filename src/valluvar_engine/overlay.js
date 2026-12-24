/* Valluvar episode overlay: everything drawn ON TOP of the Flow clips (transparent page).
   window.init(TL) builds it; window.renderAt(t) draws one moment. TL comes from build.py:
   caps (speaker captions with word timings), chapter chip, Kural panel, pop-up words,
   the golden அ, a scene label, the handle, and the end card. */
'use strict';
let TL = null;
const R = {};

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
const WHO = {Valluvar: 'வள்ளுவர்', Arun: 'அருண்'};

function build() {
  const st = document.getElementById('stage');
  R.scrimT = D('div', 'scrim-t', st);
  R.scrimB = D('div', 'scrim-b', st);

  // Kural panel + chapter chip
  const k = TL.kural;
  R.chip = D('div', 'chip', st, iconSVG('lamp', 40) +
    `<span>திருக்குறள் ${k.number} · அதிகாரம் ${k.chapter_number} · <b>${esc(k.chapter)}</b></span>`);
  R.panel = D('div', 'panel', st);
  R.kl = TL.panel.lines.map(ws => ({ws, spans: buildWords(D('div', 'kl', R.panel), ws)}));
  R.ken = D('div', 'ken en', R.panel, esc(k.english));

  // golden அ
  R.biga = S('svg', {class: 'biga', width: 1080, height: 1920, viewBox: '0 0 1080 1920'}, st);
  R.agRings = rings(R.biga, 190);
  R.bigaT = D('div', 'biga-t', st, 'அ');

  // pops
  R.pops = TL.pops.map(p => {
    const el = D('div', 'pop' + (p.kind ? ' ' + p.kind : ''), st, p.kind === 'formula' ? `<span>${esc(p.text)}</span>` : esc(p.text));
    return {p, el};
  });

  // scene label
  R.label = TL.label ? D('div', 'label', st, iconSVG('history', 44) + `<span>${esc(TL.label.text)}</span>`) : null;

  // captions
  R.caps = TL.caps.map(c => {
    const el = D('div', 'cap', st);
    D('div', 'who' + (c.who === 'Arun' ? ' arun' : ''), el, esc(WHO[c.who] || c.who));
    const ta = D('div', 'cap-ta', el);
    const spans = buildWords(ta, c.words);
    if (c.en) D('div', 'cap-en en', el, esc(c.en));
    return {c, el, spans};
  });

  R.handle = D('div', 'handle', st, iconSVG('lamp', 30) + `<span>${esc(TL.brand.handle)}</span>`);

  // end card
  const e = TL.endcard;
  R.end = D('div', 'abs end', st);
  const svg = S('svg', {width: 800, height: 560, viewBox: '-300 -230 600 420', class: 'end-lamp'}, R.end);
  const defs = S('defs', {}, svg);
  defs.innerHTML = '<radialGradient id="brassG" cx="50%" cy="20%" r="80%"><stop offset="0" stop-color="#F6D57A"/><stop offset="1" stop-color="#A8701E"/></radialGradient>' +
    '<radialGradient id="flameGlow"><stop offset="0" stop-color="#FFD27A" stop-opacity=".85"/><stop offset="1" stop-color="#FF9A3C" stop-opacity="0"/></radialGradient>';
  R.endRings = rings(svg, 150);
  R.lamp = brassLamp(svg, 1.5);
  D('div', 'end-name', R.end, esc(TL.brand.name));
  D('div', 'end-sub', R.end, `திருக்குறள் ${k.number} · அதிகாரம் ${k.chapter_number} · ${esc(k.chapter)}`);
  D('div', 'end-handle', R.end, esc(TL.brand.handle));
  R.endQ = D('div', 'end-q', R.end);
  D('div', '', R.endQ, iconSVG('comment', 70));
  const qt = D('div', '', R.endQ);
  R.endSpans = buildWords(D('div', 'qt', qt), e.words);
  D('div', 'qe en', qt, esc(e.en));
}

function render(t) {
  const end = TL.endcard, inEnd = t >= end.start;
  const ek = E.out(P(t, end.start, 0.45));

  // scrims: always on (lighter during the Kural panel, which has its own card)
  op(R.scrimB, inEnd ? 1 - ek : 1);
  op(R.scrimT, inEnd ? 1 - ek : 1);

  // chapter chip + Kural panel
  const pn = TL.panel, ch = TL.chapter;
  op(R.chip, win(t, ch.start - 0.2, pn.end, 0.3, 0.3));
  css(R.chip, 0, (1 - E.out(P(t, ch.start - 0.2, 0.4))) * -40);
  R.chip.style.transform = `translateX(-50%) translateY(${((1 - E.out(P(t, ch.start - 0.2, 0.4))) * -40).toFixed(1)}px)`;
  const pa = win(t, pn.start - 0.3, pn.end, 0.35, 0.35);
  op(R.panel, pa);
  R.panel.style.transform = `translateY(${((1 - E.out(P(t, pn.start - 0.3, 0.45))) * 40).toFixed(1)}px)`;
  R.kl.forEach(({ws, spans}) => setWords(spans, ws, t));
  op(R.ken, E.out(P(t, pn.en_at, 0.5)));

  // golden அ
  const g = TL.glowA;
  const ga = g ? win(t, g.t - 0.1, g.end, 0.35, 0.4) : 0;
  op(R.bigaT, ga); op(R.biga, ga);
  if (ga) {
    const pk = E.back(P(t, g.t - 0.1, 0.5));
    R.bigaT.style.top = (g.y - 210) + 'px';
    const gs = g.scale || 1;
    R.bigaT.style.transform = `scale(${((0.6 + 0.4 * pk + 0.03 * Math.sin(t * 3)) * gs).toFixed(3)})`;
    setRings(R.agRings, t, 540, g.y, (0.8 + 0.2 * pk) * gs, ga);
  }

  // pops
  R.pops.forEach(({p, el}) => {
    const a = win(t, p.t - 0.08, p.t + p.dur, 0.12, 0.3);
    op(el, a);
    if (a) el.style.transform = `scale(${(0.55 + 0.45 * E.back(P(t, p.t - 0.08, 0.35))).toFixed(3)})`;
  });

  // label
  if (R.label) {
    const la = win(t, TL.label.start, TL.label.end, 0.3, 0.3);
    op(R.label, la);
    R.label.style.transform = `translateX(${((1 - E.out(P(t, TL.label.start, 0.4))) * -60).toFixed(1)}px)`;
  }

  // captions (one at a time)
  R.caps.forEach(({c, el, spans}) => {
    const a = win(t, c.start, c.end, 0.12, 0.15);
    op(el, a);
    if (a) { setWords(spans, c.words, t); el.style.transform = `scale(${(0.94 + 0.06 * E.out(P(t, c.start, 0.2))).toFixed(3)})`; }
  });

  op(R.handle, inEnd ? 1 - ek : 1);

  // end card
  op(R.end, ek);
  if (ek) {
    setRings(R.endRings, t, 0, -40, 1, ek);
    const f = 1 + 0.06 * Math.sin(t * 13) + 0.04 * Math.sin(t * 7.3);
    tf(R.lamp.flame, 86, -12, f, Math.sin(t * 5) * 3);
    const qk = E.back(P(t, end.words[0][1] - 0.2, 0.35));
    R.endQ.style.opacity = clamp(qk * 1.4).toFixed(3);
    R.endQ.style.transform = `translateY(${((1 - clamp(qk)) * 40).toFixed(1)}px)`;
    setWords(R.endSpans, end.words, t);
  }
}

window.init = async function (tl) {
  TL = tl;
  build();
  await document.fonts.ready;
  // shrink any one-line text that would overflow its box
  for (const el of document.querySelectorAll('.panel .kl, .end-sub, .chip')) {
    let fs = parseFloat(getComputedStyle(el).fontSize);
    const max = el.classList.contains('chip') ? 1000 : el.clientWidth;
    while ((el.classList.contains('chip') ? el.scrollWidth > max : el.scrollWidth > max + 1) && fs > 22) el.style.fontSize = (--fs) + 'px';
  }
  // captions: at most 2 lines of Tamil
  for (const {el} of R.caps) {
    const ta = el.querySelector('.cap-ta');
    let fs = 60;
    el.style.display = ''; el.style.opacity = 0;
    while (ta.scrollHeight > 2 * 1.3 * fs + 4 && fs > 40) ta.style.fontSize = (--fs) + 'px';
    el.style.display = 'none';
  }
  window.__ready = true;
};
window.renderAt = function (t) { render(t); };
