/* Story module: Kural 9 — a young percussionist learns to follow the conductor. */
'use strict';

function stage(parent) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: '#24344A'}, parent);
  S('rect', {x: 0, y: 310, width: 1080, height: 1250, fill: '#57364E'}, parent);
  S('path', {d: 'M 0 310 Q 190 420 340 310 L 340 1480 Q 170 1380 0 1500 Z', fill: '#9A4B44'}, parent);
  S('path', {d: 'M 1080 310 Q 890 420 740 310 L 740 1480 Q 910 1380 1080 1500 Z', fill: '#9A4B44'}, parent);
  S('rect', {x: 0, y: 1510, width: 1080, height: 410, fill: '#34293A'}, parent);
  S('ellipse', {cx: 540, cy: 1570, rx: 430, ry: 90, fill: '#D5A452', opacity: .18}, parent);
  for (let i = 0; i < 5; i++) S('circle', {cx: 210 + i * 165, cy: 430, r: 12, fill: '#FFE7A3'}, parent);
  S('rect', {x: 230, y: 1140, width: 620, height: 26, rx: 8, fill: '#6A3D1F'}, parent);
  S('rect', {x: 270, y: 1166, width: 22, height: 170, fill: '#4A2716'}, parent);
  S('rect', {x: 790, y: 1166, width: 22, height: 170, fill: '#4A2716'}, parent);
}

function drum(parent, x, y) {
  S('ellipse', {cx: x, cy: y, rx: 68, ry: 86, fill: '#B4471F', stroke: '#E8B84A', 'stroke-width': 8}, parent);
  S('ellipse', {cx: x, cy: y - 70, rx: 62, ry: 20, fill: '#F6E7C8', stroke: '#704321', 'stroke-width': 5}, parent);
  S('line', {x1: x - 40, y1: y - 63, x2: x - 24, y2: y + 67, stroke: '#E8B84A', 'stroke-width': 5}, parent);
  S('line', {x1: x + 40, y1: y - 63, x2: x + 24, y2: y + 67, stroke: '#E8B84A', 'stroke-width': 5}, parent);
}

function musicNotes(parent, color) {
  for (let i = 0; i < 4; i++) {
    const x = 300 + i * 150, y = 650 + (i % 2) * 55;
    S('circle', {cx: x, cy: y, r: 18, fill: color}, parent);
    S('path', {d: `M ${x + 16} ${y} L ${x + 16} ${y - 85} L ${x + 54} ${y - 70}`,
      stroke: color, 'stroke-width': 9, fill: 'none'}, parent);
  }
}

window.STORY = {
  sky: {hook: 'day', instruments: 'day', refusal: 'day', discord: 'night', harmony: 'day'},
  anchors: {arun: [330, 560], thatha: [710, 540]},
  points: {sparkle: [535, 720]},

  build({world}) {
    const instruments = S('g', {}, world); stage(instruments); drum(instruments, 410, 940); drum(instruments, 670, 940);
    musicNotes(instruments, '#F5D87B');
    R.arunInstruments = makePerson('arun'); tf(R.arunInstruments.g, 400, 760, .62); instruments.appendChild(R.arunInstruments.g);
    R.thathaInstruments = makePerson('thatha'); tf(R.thathaInstruments.g, 690, 760, .62); instruments.appendChild(R.thathaInstruments.g);
    R.groups = {instruments};

    const refusal = S('g', {}, world); stage(refusal); drum(refusal, 410, 940); drum(refusal, 670, 940);
    R.arunRefusal = makePerson('arun'); tf(R.arunRefusal.g, 400, 760, .62); refusal.appendChild(R.arunRefusal.g);
    R.thathaRefusal = makePerson('thatha'); tf(R.thathaRefusal.g, 690, 760, .62); refusal.appendChild(R.thathaRefusal.g);
    S('path', {d: 'M 575 605 L 610 570 L 645 605', stroke: '#F1CE72', 'stroke-width': 10, fill: 'none'}, refusal);
    R.groups.refusal = refusal;

    const discord = S('g', {}, world); stage(discord); drum(discord, 410, 940); drum(discord, 670, 940);
    for (let i = 0; i < 4; i++) S('path', {d: `M ${300 + i * 150} 520 Q ${330 + i * 150} 470 ${360 + i * 150} 525`,
      stroke: '#FF7664', 'stroke-width': 11, fill: 'none'}, discord);
    R.arunDiscord = makePerson('arun'); tf(R.arunDiscord.g, 400, 760, .62); discord.appendChild(R.arunDiscord.g);
    R.thathaDiscord = makePerson('thatha'); tf(R.thathaDiscord.g, 690, 760, .62); discord.appendChild(R.thathaDiscord.g);
    R.groups.discord = discord;

    const harmony = S('g', {}, world); stage(harmony); drum(harmony, 410, 940); drum(harmony, 670, 940);
    musicNotes(harmony, '#F6D779');
    S('circle', {cx: 540, cy: 700, r: 180, fill: '#EAC86C', opacity: .16}, harmony);
    R.arunHarmony = makePerson('arun'); tf(R.arunHarmony.g, 400, 760, .62); harmony.appendChild(R.arunHarmony.g);
    R.thathaHarmony = makePerson('thatha'); tf(R.thathaHarmony.g, 690, 760, .62); harmony.appendChild(R.thathaHarmony.g);
    R.groups.harmony = harmony;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 800, 1.08);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 540, 700, 1.2, .4);
    const refusal = scene('refusal'); if (refusal) add(refusal.start, 540, 760, 1.08, .5);
    const discord = scene('discord'); if (discord) add(discord.start, 540, 770, 1.15, .5);
    const harmony = scene('harmony'); if (harmony) add(harmony.start, 540, 780, 1.05, .55);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'instruments' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    if (group === 'instruments') {
      setPerson(R.arunInstruments, {L: [-22, 8], R: [20, -8], mouth: 'smile', brows: 'flat'}, t);
      setPerson(R.thathaInstruments, {L: [-12, 8], R: [12, -8], mouth: 'smile', brows: 'flat'}, t);
    }
    if (group === 'refusal') {
      setPerson(R.arunRefusal, {L: [62, 42], R: [-62, -42], mouth: 'neutral', brows: 'angry', tilt: 5}, t);
      setPerson(R.thathaRefusal, {L: [-42, 30], R: [20, -10], mouth: 'neutral', brows: 'flat'}, t);
    }
    if (group === 'discord') {
      setPerson(R.arunDiscord, {L: [-65, 34], R: [60, -35], mouth: 'o', brows: 'worry', sweat: true}, t);
      setPerson(R.thathaDiscord, {L: [48, -30], R: [-50, 28], mouth: 'worry', brows: 'worry'}, t);
    }
    if (group === 'harmony') {
      setPerson(R.arunHarmony, {L: [-24, -6], R: [24, 6], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 3) * 3}, t);
      setPerson(R.thathaHarmony, {L: [18, -8], R: [-18, 8], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 3) * 3}, t);
    }
  },
};
