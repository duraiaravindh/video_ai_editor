/* Story module: Kural 5 — a shopkeeper notices an extra payment and returns it. */
'use strict';

function market(parent, evening) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: evening ? '#382D45' : '#E5B980'}, parent);
  S('rect', {x: 0, y: 840, width: 1080, height: 1080, fill: '#B97A45'}, parent);
  S('rect', {x: 90, y: 360, width: 900, height: 600, rx: 30, fill: '#F3D6A4', stroke: '#7C4928', 'stroke-width': 14}, parent);
  S('path', {d: 'M 90 470 L 990 470 L 930 330 L 150 330 Z', fill: '#B4471F'}, parent);
  for (let i = 0; i < 6; i++) S('path', {d: `M ${160 + i * 145} 340 L ${230 + i * 145} 465`,
    stroke: '#F5D99C', 'stroke-width': 14}, parent);
  S('rect', {x: 120, y: 850, width: 840, height: 70, rx: 10, fill: '#704321'}, parent);
  S('rect', {x: 170, y: 540, width: 250, height: 210, rx: 18, fill: '#D99A57'}, parent);
  S('rect', {x: 660, y: 550, width: 250, height: 200, rx: 18, fill: '#E8C06F'}, parent);
}

function scale(parent) {
  S('path', {d: 'M 540 620 L 540 790 M 470 790 L 610 790 M 455 645 L 625 645',
    stroke: '#704321', 'stroke-width': 14, fill: 'none', 'stroke-linecap': 'round'}, parent);
  S('path', {d: 'M 472 650 L 440 735 L 505 735 Z M 608 650 L 575 735 L 642 735 Z',
    fill: '#D4A04E', stroke: '#704321', 'stroke-width': 5}, parent);
  S('circle', {cx: 540, cy: 630, r: 22, fill: '#E8B84A'}, parent);
}

function coin(parent, x, y, color = '#E8B84A', r = 30) {
  S('circle', {cx: x, cy: y, r, fill: color, stroke: '#A66B29', 'stroke-width': 6}, parent);
  S('text', {x, y: y + 12, 'text-anchor': 'middle', 'font-size': r, fill: '#8C5A25', 'font-family': 'Georgia'}, parent).textContent = '₹';
}

window.STORY = {
  sky: {hook: 'day', mistake: 'day', choice: 'day', return: 'day', light: 'morning'},
  anchors: {mani: [510, 610], arun: [750, 590]},
  points: {sparkle: [535, 625]},

  build({world}) {
    const mistake = S('g', {}, world); market(mistake, false); scale(mistake);
    coin(mistake, 620, 752, '#F5D76E', 28);
    R.maniMistake = makePerson('mani'); tf(R.maniMistake.g, 500, 700, .76); mistake.appendChild(R.maniMistake.g);
    R.arunMistake = makePerson('arun'); tf(R.arunMistake.g, 820, 705, .6); mistake.appendChild(R.arunMistake.g);
    R.groups = {mistake};

    const choice = S('g', {}, world); market(choice, false); scale(choice);
    S('circle', {cx: 618, cy: 747, r: 56, fill: 'none', stroke: '#F8E27A', 'stroke-width': 10}, choice);
    coin(choice, 620, 752, '#F5D76E', 28);
    R.maniChoice = makePerson('mani'); tf(R.maniChoice.g, 500, 700, .76); choice.appendChild(R.maniChoice.g);
    R.groups.choice = choice;

    const ret = S('g', {}, world); market(ret, false); scale(ret);
    coin(ret, 620, 752, '#F5D76E', 28);
    R.maniReturn = makePerson('mani'); tf(R.maniReturn.g, 500, 700, .76); ret.appendChild(R.maniReturn.g);
    R.arunReturn = makePerson('arun'); tf(R.arunReturn.g, 810, 705, .6); ret.appendChild(R.arunReturn.g);
    R.groups.return = ret;

    const light = S('g', {}, world); market(light, true); scale(light);
    S('circle', {cx: 540, cy: 585, r: 170, fill: '#F3D27A', opacity: .2}, light);
    R.maniLight = makePerson('mani'); tf(R.maniLight.g, 520, 700, .8); light.appendChild(R.maniLight.g);
    R.groups.light = light;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 790, 1.12);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 620, 735, 1.25, .45);
    const choice = scene('choice'); if (choice) add(choice.start, 560, 740, 1.1, .5);
    const ret = scene('return'); if (ret) add(ret.start, 690, 790, 1.12, .5);
    const light = scene('light'); if (light) add(light.start, 540, 650, 1.08, .55);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'mistake' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    if (group === 'mistake') {
      setPerson(R.maniMistake, {L: [-18, 12], R: [-28, 8], mouth: 'neutral', brows: 'flat', look: .2}, t);
      setPerson(R.arunMistake, {L: [12, 8], R: [-10, -5], mouth: 'smile', brows: 'flat'}, t);
    }
    if (group === 'choice') setPerson(R.maniChoice, {L: [-20, 12], R: [-42, -20], mouth: 'o', brows: 'up', look: .2}, t);
    if (group === 'return') {
      setPerson(R.maniReturn, {L: [-20, 10], R: [-64, -35], mouth: 'smile', brows: 'flat'}, t);
      setPerson(R.arunReturn, {L: [42, -26], R: [-12, 8], mouth: 'smile', brows: 'up'}, t);
    }
    if (group === 'light') setPerson(R.maniLight, {L: [-18, 8], R: [18, -8], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 1.4) * 2}, t);
  },
};
