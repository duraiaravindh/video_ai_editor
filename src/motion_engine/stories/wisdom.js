/* Story module: Kural 2 (கடவுள் வாழ்த்து) — Meena finds success in learning,
   then pauses at a temple lamp and returns to study with humility. */
'use strict';

function openBook(parent, x, y, scale = 1) {
  const g = S('g', {transform: `translate(${x},${y}) scale(${scale})`}, parent);
  S('path', {d: 'M 0 0 Q -95 -38 -190 -12 L -190 88 Q -92 58 0 92 Z', fill: '#F6E7C8', stroke: '#A8701E', 'stroke-width': 5}, g);
  S('path', {d: 'M 0 0 Q 95 -38 190 -12 L 190 88 Q 92 58 0 92 Z', fill: '#FFF4E0', stroke: '#A8701E', 'stroke-width': 5}, g);
  for (let i = 0; i < 3; i++) {
    const yy = 20 + i * 19;
    S('path', {d: `M -166 ${yy} Q -88 ${yy - 18} -18 ${yy + 4} M 18 ${yy + 4} Q 88 ${yy - 18} 166 ${yy}`, stroke: '#C8AA77', 'stroke-width': 3, fill: 'none', opacity: .7}, g);
  }
  return g;
}

function templeBackdrop(parent) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: '#211B34'}, parent);
  S('path', {d: 'M 210 1110 L 210 700 Q 210 430 540 330 Q 870 430 870 700 L 870 1110 Z',
    fill: '#47334A', stroke: '#D5A452', 'stroke-width': 18}, parent);
  S('path', {d: 'M 310 1110 L 310 730 Q 310 535 540 455 Q 770 535 770 730 L 770 1110 Z',
    fill: '#171323', stroke: '#A97739', 'stroke-width': 10}, parent);
  for (let i = 0; i < 5; i++) {
    const y = 365 + i * 58;
    const width = 90 + i * 58;
    S('path', {d: `M ${540 - width} ${y} Q 540 ${y - 46} ${540 + width} ${y}`,
      stroke: i % 2 ? '#C8912E' : '#E5C47A', 'stroke-width': 8, fill: 'none', opacity: .82}, parent);
  }
  S('rect', {x: 0, y: 1105, width: 1080, height: 18, fill: '#C8912E'}, parent);
}

window.STORY = {
  sky: {hook: 'day', study: 'day', temple: 'night', prayer: 'night', return: 'morning'},
  anchors: {meera: [440, 540]},
  points: {sparkle: [720, 600]},

  build({world}) {
    const study = S('g', {}, world);
    S('rect', {x: 584, y: 340, width: 370, height: 370, rx: 22, fill: '#233747', stroke: '#D0A54D', 'stroke-width': 10}, study);
    S('circle', {cx: 770, cy: 525, r: 118, fill: 'none', stroke: '#E8B84A', 'stroke-width': 5, opacity: .85}, study);
    S('ellipse', {cx: 770, cy: 525, rx: 164, ry: 52, fill: 'none', stroke: '#93C6D9', 'stroke-width': 5, transform: 'rotate(-28 770 525)'}, study);
    S('circle', {cx: 770, cy: 525, r: 20, fill: '#FFD36B'}, study);
    S('circle', {cx: 638, cy: 594, r: 16, fill: '#FF8C6B'}, study);
    S('circle', {cx: 910, cy: 468, r: 13, fill: '#9BE08A'}, study);
    S('rect', {x: 220, y: 1015, width: 690, height: 36, rx: 10, fill: '#6A3A1C'}, study);
    S('rect', {x: 262, y: 1050, width: 24, height: 128, fill: '#4A2716'}, study);
    S('rect', {x: 840, y: 1050, width: 24, height: 128, fill: '#4A2716'}, study);
    openBook(study, 688, 1000, .72);
    const medal = S('g', {transform: 'translate(426,917)'}, study);
    S('path', {d: 'M -24 0 L -4 46 L 0 25 L 24 46 L 12 0', fill: '#B4471F'}, medal);
    S('circle', {cy: -18, r: 34, fill: '#E8B84A', stroke: '#FFF0B8', 'stroke-width': 6}, medal);
    S('path', {d: 'M 0 -38 L 10 -24 L 27 -23 L 14 -11 L 18 7 L 0 -2 L -18 7 L -14 -11 L -27 -23 L -10 -24 Z', fill: '#FFF4C8'}, medal);
    R.meeraStudy = makePerson('meera');
    tf(R.meeraStudy.g, 394, 700, .84); study.appendChild(R.meeraStudy.g);
    R.groups = {study};

    const temple = S('g', {}, world);
    templeBackdrop(temple);
    R.meeraTemple = makePerson('meera');
    tf(R.meeraTemple.g, 840, 675, .74); temple.appendChild(R.meeraTemple.g);
    R.templeLamp = brassLamp(temple, 1.18);
    tf(R.templeLamp.g, 540, 1008, 1.18);
    R.groups.temple = temple;

    const prayer = S('g', {}, world);
    templeBackdrop(prayer);
    S('ellipse', {cx: 540, cy: 1032, rx: 360, ry: 34, fill: '#0E0B17', opacity: .65}, prayer);
    R.prayerLamp = brassLamp(prayer, 1.65);
    tf(R.prayerLamp.g, 580, 1010, 1.65);
    R.meeraPrayer = makePerson('meera', {legs: false});
    tf(R.meeraPrayer.g, 355, 790, .82); prayer.appendChild(R.meeraPrayer.g);
    R.groups.prayer = prayer;

    const ret = S('g', {}, world);
    S('rect', {x: 196, y: 1015, width: 690, height: 36, rx: 10, fill: '#6A3A1C'}, ret);
    S('rect', {x: 238, y: 1050, width: 24, height: 128, fill: '#4A2716'}, ret);
    S('rect', {x: 822, y: 1050, width: 24, height: 128, fill: '#4A2716'}, ret);
    openBook(ret, 595, 1000, .9);
    R.returnLamp = brassLamp(ret, .55);
    tf(R.returnLamp.g, 866, 969, .55);
    R.meeraReturn = makePerson('meera');
    tf(R.meeraReturn.g, 360, 700, .84); ret.appendChild(R.meeraReturn.g);
    R.groups.return = ret;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 740, 1.32);
    const sp = cue('sparkle');
    if (sp) add(sp.t - .18, 660, 620, 1.18, .45);
    const study = scene('study'); if (study) add(study.start, 620, 770, 1.05, .5);
    const temple = scene('temple'); if (temple) add(temple.start, 590, 760, 1.0, .55);
    const prayer = scene('prayer'); if (prayer) add(prayer.start, 520, 780, 1.22, .45);
    const ret = scene('return'); if (ret) add(ret.start, 550, 770, 1.02, .5);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'study' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);

    if (group === 'study') {
      setPerson(R.meeraStudy, {L: [-8, -8], R: [-142, -58], mouth: 'grin', brows: 'up',
        tilt: -5 + Math.sin(t * 1.4) * 2, nod: Math.sin(t * 2.2) * 2}, t);
    }
    if (group === 'temple') {
      setPerson(R.meeraTemple, {L: [12, -16], R: [-14, 12], mouth: 'neutral', brows: 'flat',
        look: -.4, tilt: -2 + Math.sin(t) * 1.2}, t);
      tf(R.templeLamp.flame, 86, -12, 1 + .08 * Math.sin(t * 8));
    }
    if (group === 'prayer') {
      setPerson(R.meeraPrayer, {L: [-55, 55], R: [55, -55], mouth: 'smile', brows: 'flat',
        tilt: -2 + Math.sin(t * 1.1) * 1.2, nod: 3 + Math.sin(t * 1.6) * 2}, t);
      tf(R.prayerLamp.flame, 86, -12, 1 + .08 * Math.sin(t * 8));
    }
    if (group === 'return') {
      setPerson(R.meeraReturn, {L: [-94, -4], R: [-38, 40], mouth: 'smile', brows: 'flat',
        look: -.25, tilt: -1 + Math.sin(t * 1.3) * 1.1}, t);
      tf(R.returnLamp.flame, 86, -12, 1 + .07 * Math.sin(t * 7));
    }
  },
};
