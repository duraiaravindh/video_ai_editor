/* Story module: Kural 6 — a passerby finds a wallet and chooses to return it. */
'use strict';

function street(parent, dusk) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: dusk ? '#956d76' : '#a9d8d6'}, parent);
  S('circle', {cx: 870, cy: 250, r: 118, fill: dusk ? '#f3a268' : '#ffe4a0', opacity: .8}, parent);
  S('path', {d: 'M 0 690 Q 250 625 510 680 T 1080 654 L 1080 920 L 0 920 Z', fill: dusk ? '#6d7164' : '#839477'}, parent);
  const facades = ['#d99b69', '#e4bd83', '#c87958', '#d2a27b', '#a97d67'];
  for (let i = 0; i < 5; i++) {
    const x = 24 + i * 210, y = 360 + (i % 2) * 34, w = 184, h = 500 - (i % 3) * 22;
    S('path', {d: `M ${x - 8} ${y + 22} L ${x + w / 2} ${y - 30} L ${x + w + 8} ${y + 20} L ${x + w} ${y + 56} L ${x} ${y + 54} Z`,
      fill: dusk ? '#5d4c55' : '#8d5b44', stroke: '#49332b', 'stroke-width': 7, 'stroke-linejoin': 'round'}, parent);
    S('rect', {x, y, width: w, height: h, fill: dusk ? '#77616a' : facades[i], stroke: '#49332b', 'stroke-width': 7}, parent);
    S('path', {d: `M ${x + 8} ${y + h - 58} L ${x + w - 8} ${y + h - 58}`, stroke: '#70493a', 'stroke-width': 7}, parent);
    for (let row = 0; row < 3; row++) for (let col = 0; col < 2; col++) {
      const wx = x + 24 + col * 78, wy = y + 62 + row * 104;
      S('rect', {x: wx, y: wy, width: 48, height: 65, rx: 4, fill: dusk ? '#ffd48c' : '#7b9d9a',
        stroke: '#49332b', 'stroke-width': 6}, parent);
      S('line', {x1: wx + 24, y1: wy + 2, x2: wx + 24, y2: wy + 63, stroke: '#49332b', 'stroke-width': 4}, parent);
      S('line', {x1: wx + 2, y1: wy + 34, x2: wx + 46, y2: wy + 34, stroke: '#49332b', 'stroke-width': 4}, parent);
      S('path', {d: `M ${wx + 7} ${wy + 9} L ${wx + 18} ${wy + 9}`, stroke: '#fff0c4', 'stroke-width': 3, opacity: .8}, parent);
    }
    if (i === 2) {
      S('rect', {x: x + 34, y: y + h - 148, width: 116, height: 90, rx: 8, fill: '#6f4939', stroke: '#49332b', 'stroke-width': 6}, parent);
      S('path', {d: `M ${x + 26} ${y + h - 150} L ${x + w / 2} ${y + h - 190} L ${x + w - 24} ${y + h - 150}`,
        fill: 'none', stroke: '#f0bd58', 'stroke-width': 11, 'stroke-linecap': 'round'}, parent);
    }
  }
  S('path', {d: 'M 0 842 Q 260 824 540 845 T 1080 830 L 1080 1018 Q 780 1001 520 1016 T 0 1010 Z',
    fill: '#e5cda0', stroke: '#513c32', 'stroke-width': 8}, parent);
  S('path', {d: 'M 0 861 Q 270 846 540 864 T 1080 850', fill: 'none', stroke: '#fff0ca', 'stroke-width': 8, opacity: .8}, parent);
  S('path', {d: 'M 0 978 Q 250 959 540 978 T 1080 966', fill: 'none', stroke: '#9a7656', 'stroke-width': 8}, parent);
  S('rect', {x: 0, y: 1008, width: 1080, height: 912, fill: dusk ? '#3d4549' : '#55585c'}, parent);
  for (let i = 0; i < 12; i++) {
    const x = 36 + i * 94;
    S('path', {d: `M ${x} ${1070 + (i % 3) * 72} l 34 -3`, fill: 'none', stroke: '#d8d2bd',
      'stroke-width': 5, opacity: .42}, parent);
  }
  S('line', {x1: 0, y1: 1235, x2: 1080, y2: 1235, stroke: '#f1dda8', 'stroke-width': 12, 'stroke-dasharray': '82 58', opacity: .78}, parent);
  S('ellipse', {cx: 208, cy: 1430, rx: 92, ry: 28, fill: '#272c31', stroke: '#9a9a8f', 'stroke-width': 5, opacity: .8}, parent);
  S('ellipse', {cx: 208, cy: 1430, rx: 62, ry: 14, fill: 'none', stroke: '#b7b3a5', 'stroke-width': 3, opacity: .7}, parent);
  for (let i = 0; i < 24; i++) {
    const x = 34 + (i * 43) % 1010, y = 1310 + (i * 71) % 520;
    S('circle', {cx: x, cy: y, r: 2 + i % 3, fill: '#c5c1b6', opacity: .13}, parent);
  }
  S('path', {d: 'M 30 845 Q 18 781 34 714 M 35 785 Q 3 764 7 731 M 34 764 Q 65 739 69 712',
    fill: 'none', stroke: '#5a3d2e', 'stroke-width': 12, 'stroke-linecap': 'round'}, parent);
  [[8, 714, 48], [48, 700, 58], [76, 728, 48], [26, 745, 56]].forEach(([x, y, r]) =>
    S('circle', {cx: x, cy: y, r, fill: dusk ? '#617a5d' : '#617c53', stroke: '#394b3b', 'stroke-width': 5}, parent));
}

function wallet(parent, x, y) {
  const g = S('g', {transform: `translate(${x},${y})`}, parent);
  S('ellipse', {cx: 0, cy: 37, rx: 53, ry: 10, fill: '#211d1a', opacity: .24}, g);
  S('path', {d: 'M -47 -31 Q -46 -40 -35 -39 L 40 -35 Q 51 -34 51 -24 L 47 24 Q 45 34 35 33 L -42 29 Q -52 28 -51 17 Z',
    fill: '#70432f', stroke: '#38261f', 'stroke-width': 6, 'stroke-linejoin': 'round'}, g);
  S('path', {d: 'M -39 -23 Q 0 -18 41 -21 L 39 -5 Q 1 1 -40 -7 Z', fill: '#a76b43', stroke: '#d8a85c', 'stroke-width': 4}, g);
  S('path', {d: 'M -39 13 Q 0 20 39 15', fill: 'none', stroke: '#d8a85c', 'stroke-width': 3, 'stroke-dasharray': '5 6'}, g);
  S('rect', {x: 22, y: -3, width: 19, height: 18, rx: 4, fill: '#c88d45', stroke: '#38261f', 'stroke-width': 3}, g);
  S('circle', {cx: 31, cy: 6, r: 3, fill: '#fff0bd'}, g);
  S('path', {d: 'M -28 -29 L -16 -28 M -23 -25 L -21 -15', stroke: '#e5bb79', 'stroke-width': 3, 'stroke-linecap': 'round'}, g);
  return g;
}

function halo(parent, x, y) {
  const g = S('g', {transform: `translate(${x},${y})`}, parent);
  S('circle', {r: 88, fill: 'none', stroke: '#f5cb67', 'stroke-width': 7, 'stroke-dasharray': '15 14', opacity: .9}, g);
  S('circle', {r: 104, fill: 'none', stroke: '#fff0bd', 'stroke-width': 3, opacity: .5}, g);
  return g;
}

function whisper(parent, x, y) {
  const g = S('g', {transform: `translate(${x},${y})`}, parent);
  S('path', {d: 'M -54 -30 Q -54 -48 -36 -48 L 36 -48 Q 54 -48 54 -30 L 54 8 Q 54 26 36 26 L -8 26 L -23 42 L -21 26 L -36 26 Q -54 26 -54 8 Z',
    fill: '#fff0c8', stroke: '#49332b', 'stroke-width': 5, 'stroke-linejoin': 'round', opacity: .92}, g);
  [-17, 0, 17].forEach(cx => S('circle', {cx, cy: -11, r: 4, fill: '#70432f', opacity: .8}, g));
  return g;
}

function ease01(x) {
  x = clamp(x);
  return x * x * (3 - 2 * x);
}

window.STORY = {
  sky: {hook: 'day', find: 'day', temptation: 'day', choice: 'day', return: 'day'},
  anchors: {arun: [330, 590], meera: [790, 590], mani: [735, 600]},
  points: {sparkle: [530, 900]},

  build({world}) {
    const find = S('g', {}, world); street(find, false);
    R.walletFind = wallet(find, 535, 1128);
    R.haloFind = halo(find, 535, 1128);
    R.arunFind = makePerson('arun', {variant: 'kural6'}); tf(R.arunFind.g, 325, 700, .84); find.appendChild(R.arunFind.g);
    R.groups = {find};

    const temptation = S('g', {}, world); street(temptation, false);
    R.whispers = S('g', {}, temptation);
    R.whisperLeft = whisper(R.whispers, 170, 590);
    R.whisperRight = whisper(R.whispers, 975, 545);
    R.walletTemptation = wallet(temptation, 535, 1128);
    R.haloTemptation = halo(temptation, 535, 1128);
    R.arunTemptation = makePerson('arun', {variant: 'kural6'}); tf(R.arunTemptation.g, 390, 700, .84); temptation.appendChild(R.arunTemptation.g);
    R.groups.temptation = temptation;

    const choice = S('g', {}, world); street(choice, false);
    R.arunChoice = makePerson('arun', {variant: 'kural6'}); tf(R.arunChoice.g, 420, 700, .84); choice.appendChild(R.arunChoice.g);
    R.meeraChoice = makePerson('meera', {variant: 'kural6'}); tf(R.meeraChoice.g, 735, 700, .8); choice.appendChild(R.meeraChoice.g);
    R.walletChoice = wallet(choice, 574, 850);
    R.haloChoice = halo(choice, 574, 850);
    R.groups.choice = choice;

    const ret = S('g', {}, world); street(ret, true);
    R.arunReturn = makePerson('arun', {variant: 'kural6'}); tf(R.arunReturn.g, 420, 700, .84); ret.appendChild(R.arunReturn.g);
    R.meeraReturn = makePerson('meera', {variant: 'kural6'}); tf(R.meeraReturn.g, 735, 700, .8); ret.appendChild(R.meeraReturn.g);
    R.walletReturn = wallet(ret, 500, 930);
    R.haloReturn = halo(ret, 500, 930);
    R.groups.return = ret;
  },

  shots({scene, cue, add}) {
    add(-1, 510, 880, 1.1);
    const find = scene('find'); if (find) add(find.start, 435, 900, 1.2, .55);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 535, 1128, 1.3, .45);
    const temptation = scene('temptation'); if (temptation) add(temptation.start, 570, 920, 1.14, .5);
    const choice = scene('choice'); if (choice) add(choice.start, 570, 900, 1.2, .5);
    const ret = scene('return'); if (ret) add(ret.start, 585, 900, 1.18, .55);
  },

  render({t, id, sc}) {
    const group = id === 'hook' ? 'find' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    const start = sc ? sc.start : 0, end = sc ? sc.end : 1;
    const p = ease01((t - start) / Math.max(.1, end - start));
    if (group === 'find') {
      const reach = ease01((p - .14) / .56);
      const crouch = Math.sin(Math.PI * clamp((p - .08) / .8));
      setPerson(R.arunFind, {L: [-15 - 10 * reach, 8 + 14 * reach], R: [-20 - 42 * reach, 6 + 30 * reach],
        mouth: p > .7 ? 'smile' : 'neutral', brows: 'up', look: .4, tilt: -2 - 5 * reach,
        bodyY: 18 * crouch, bodyTilt: -2.5 * reach + Math.sin(t * 2) * .5}, t);
      tf(R.walletFind, 535, 1128, 1 + .025 * Math.sin(t * 3), Math.sin(t * 1.4) * 2);
      tf(R.haloFind, 535, 1128, 1 + .08 * Math.sin(t * 4));
    }
    if (group === 'temptation') {
      const sway = Math.sin(t * 2.2);
      setPerson(R.arunTemptation, {L: [-8, 8], R: [-8 - 7 * sway, 8 + 8 * sway], mouth: 'neutral', brows: 'worry',
        look: .3, nod: Math.sin(t * 1.3) * 2, bodyTilt: 1.5 * sway}, t);
      tf(R.whisperLeft, 170, 590 + 3 * Math.sin(t * 2));
      tf(R.whisperRight, 975, 545 + 3 * Math.sin(t * 2 + 1));
      tf(R.walletTemptation, 535, 1128, 1 + .04 * Math.sin(t * 4), 0);
      tf(R.haloTemptation, 535, 1128, 1 + .08 * Math.sin(t * 4));
    }
    if (group === 'choice') {
      const resolve = ease01((p - .2) / .55);
      setPerson(R.arunChoice, {L: [-8 - 28 * resolve, 8 + 14 * resolve], R: [-8, 8],
        mouth: 'neutral', brows: 'flat', look: .3, eyesClosed: p > .36 && p < .54,
        bodyTilt: -2.5 * resolve, nod: 2 * resolve}, t);
      setPerson(R.meeraChoice, {L: [14, -10], R: [-12, 8], mouth: 'neutral', brows: 'worry',
        bodyTilt: Math.sin(t * 1.4) * .8}, t);
      tf(R.walletChoice, 574, 850, 1, 0);
      tf(R.haloChoice, 574, 850, .94 + .05 * Math.sin(t * 3));
    }
    if (group === 'return') {
      const handoff = ease01((p - .16) / .58);
      setPerson(R.arunReturn, {L: [-18, 10], R: [-36 - 10 * handoff, 18], mouth: 'smile',
        brows: 'flat', bodyTilt: 1.2 * (1 - handoff), nod: 2 * handoff}, t);
      setPerson(R.meeraReturn, {L: [12 + 30 * handoff, -8], R: [-18, 10], mouth: 'smile',
        brows: 'up', bodyTilt: -1.5 * handoff, nod: 2 * handoff}, t);
      const wx = 500 + 200 * handoff, wy = 930 - 28 * Math.sin(Math.PI * handoff);
      tf(R.walletReturn, wx, wy, 1, -3 + 6 * handoff);
      tf(R.haloReturn, wx, wy, .9 + .08 * Math.sin(t * 4));
    }
  },
};
