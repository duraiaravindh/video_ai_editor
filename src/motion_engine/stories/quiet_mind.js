/* Story module: Kural 7 — a family waits through a hospital night and finds calm in faith. */
'use strict';

function hospital(parent, night) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: night ? '#19283D' : '#C7DCE0'}, parent);
  S('rect', {x: 70, y: 240, width: 940, height: 880, rx: 30, fill: '#F1EBDD', stroke: '#7894A0', 'stroke-width': 12}, parent);
  S('rect', {x: 250, y: 330, width: 580, height: 340, rx: 18, fill: '#D5E7E8'}, parent);
  S('path', {d: 'M 290 620 L 790 620 M 310 620 L 310 700 M 770 620 L 770 700', stroke: '#8097A1', 'stroke-width': 14, fill: 'none'}, parent);
  S('rect', {x: 0, y: 1120, width: 1080, height: 800, fill: '#91A7A8'}, parent);
  S('rect', {x: 440, y: 440, width: 200, height: 680, rx: 16, fill: '#6E8791'}, parent);
  S('rect', {x: 475, y: 485, width: 130, height: 410, rx: 12, fill: '#BDD2D4'}, parent);
  S('rect', {x: 520, y: 510, width: 40, height: 160, fill: '#F8F5EC'}, parent);
  S('rect', {x: 460, y: 570, width: 160, height: 40, fill: '#F8F5EC'}, parent);
  S('rect', {x: 140, y: 1030, width: 800, height: 44, rx: 12, fill: '#6A4D3B'}, parent);
  S('rect', {x: 190, y: 1074, width: 28, height: 110, fill: '#574130'}, parent);
  S('rect', {x: 862, y: 1074, width: 28, height: 110, fill: '#574130'}, parent);
}

function clock(parent, x, y) {
  S('circle', {cx: x, cy: y, r: 72, fill: '#F8F4E8', stroke: '#637B85', 'stroke-width': 10}, parent);
  S('path', {d: `M ${x} ${y - 42} L ${x} ${y} L ${x + 32} ${y + 22}`, stroke: '#3D535D', 'stroke-width': 9, fill: 'none', 'stroke-linecap': 'round'}, parent);
  S('circle', {cx: x, cy: y, r: 8, fill: '#3D535D'}, parent);
}

window.STORY = {
  sky: {hook: 'night', waiting: 'night', worry: 'night', prayer: 'night', hope: 'morning'},
  anchors: {mani: [490, 600], meera: [330, 600]},
  points: {sparkle: [535, 760]},

  build({world}) {
    const waiting = S('g', {}, world); hospital(waiting, true); clock(waiting, 840, 390);
    R.maniWaiting = makePerson('mani'); tf(R.maniWaiting.g, 495, 910, .68); waiting.appendChild(R.maniWaiting.g);
    R.groups = {waiting};

    const worry = S('g', {}, world); hospital(worry, true); clock(worry, 840, 390);
    S('path', {d: 'M 428 825 Q 540 760 652 825', stroke: '#E8B84A', 'stroke-width': 8, fill: 'none', 'stroke-dasharray': '12 12'}, worry);
    R.maniWorry = makePerson('mani'); tf(R.maniWorry.g, 495, 910, .68); worry.appendChild(R.maniWorry.g);
    R.groups.worry = worry;

    const prayer = S('g', {}, world); hospital(prayer, true); clock(prayer, 840, 390);
    S('circle', {cx: 495, cy: 780, r: 135, fill: '#F3D27A', opacity: .14}, prayer);
    R.maniPrayer = makePerson('mani'); tf(R.maniPrayer.g, 495, 910, .68); prayer.appendChild(R.maniPrayer.g);
    R.meeraPrayer = makePerson('meera'); tf(R.meeraPrayer.g, 285, 910, .65); prayer.appendChild(R.meeraPrayer.g);
    R.groups.prayer = prayer;

    const hope = S('g', {}, world); hospital(hope, false); clock(hope, 840, 390);
    S('rect', {x: 470, y: 484, width: 140, height: 400, rx: 12, fill: '#F6D77E', opacity: .34}, hope);
    R.maniHope = makePerson('mani'); tf(R.maniHope.g, 495, 910, .68); hope.appendChild(R.maniHope.g);
    R.meeraHope = makePerson('meera'); tf(R.meeraHope.g, 285, 910, .65); hope.appendChild(R.meeraHope.g);
    R.groups.hope = hope;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 780, 1.08);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 540, 760, 1.22, .45);
    const worry = scene('worry'); if (worry) add(worry.start, 540, 800, 1.16, .5);
    const prayer = scene('prayer'); if (prayer) add(prayer.start, 430, 830, 1.03, .5);
    const hope = scene('hope'); if (hope) add(hope.start, 540, 770, 1.05, .55);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'waiting' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    if (group === 'waiting') setPerson(R.maniWaiting, {L: [-12, 12], R: [12, -8], mouth: 'neutral', brows: 'flat', nod: Math.sin(t * .7) * 2}, t);
    if (group === 'worry') setPerson(R.maniWorry, {L: [-60, 35], R: [52, -32], mouth: 'worry', brows: 'worry', sweat: true}, t);
    if (group === 'prayer') {
      setPerson(R.maniPrayer, {L: [-54, 50], R: [54, -50], mouth: 'neutral', brows: 'flat', eyesClosed: true, nod: 2 + Math.sin(t) * 2}, t);
      setPerson(R.meeraPrayer, {L: [-45, 42], R: [45, -42], mouth: 'smile', brows: 'flat', eyesClosed: true}, t);
    }
    if (group === 'hope') {
      setPerson(R.maniHope, {L: [-20, 12], R: [20, -8], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 1.2) * 2}, t);
      setPerson(R.meeraHope, {L: [12, -10], R: [-18, 8], mouth: 'smile', brows: 'flat'}, t);
    }
  },
};
