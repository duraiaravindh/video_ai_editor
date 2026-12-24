/* Story module: Kural 10 — a lost boat follows a lighthouse safely to shore. */
'use strict';

function sea(parent, storm) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: storm ? '#17263C' : '#29465D'}, parent);
  S('circle', {cx: 220, cy: 300, r: 74, fill: '#E7E1C5', opacity: .88}, parent);
  S('path', {d: 'M 0 820 Q 210 740 420 820 T 840 820 T 1260 820 L 1080 1920 L 0 1920 Z', fill: '#23677A'}, parent);
  const waves = [];
  for (let i = 0; i < 8; i++) {
    const y = 930 + i * 120;
    waves.push(S('path', {d: `M 0 ${y} Q 120 ${y - 50} 240 ${y} T 480 ${y} T 720 ${y} T 960 ${y} T 1200 ${y}`,
      stroke: i % 2 ? '#4C9AAA' : '#76B3B7', 'stroke-width': 16, fill: 'none', opacity: .75}, parent));
  }
  S('path', {d: 'M 810 930 L 810 470 L 1000 470 L 1000 930 Z', fill: '#E6D3AE', stroke: '#6A5041', 'stroke-width': 12}, parent);
  S('path', {d: 'M 775 475 L 905 300 L 1035 475 Z', fill: '#B4471F', stroke: '#6A5041', 'stroke-width': 10}, parent);
  S('rect', {x: 860, y: 545, width: 90, height: 120, rx: 15, fill: '#F7E5AB'}, parent);
  S('rect', {x: 870, y: 570, width: 70, height: 65, rx: 10, fill: storm ? '#42536B' : '#FFE17C'}, parent);
  return waves;
}

function boat(parent, x, y, light) {
  const g = S('g', {transform: `translate(${x},${y})`}, parent);
  S('path', {d: 'M -190 0 L 190 0 L 140 90 L -130 90 Z', fill: '#8B522F', stroke: '#E6BB72', 'stroke-width': 10}, g);
  S('path', {d: 'M -12 0 L -12 -210 L 115 -30 Z', fill: '#F4E2B8', stroke: '#9A7546', 'stroke-width': 7}, g);
  S('line', {x1: -18, y1: -215, x2: -18, y2: 12, stroke: '#5A3A25', 'stroke-width': 12}, g);
  if (light) S('path', {d: 'M 215 -220 L 480 -285 L 480 80 L 215 10 Z', fill: '#F8DF8F', opacity: .22}, g);
  return g;
}

window.STORY = {
  sky: {hook: 'night', waves: 'night', storm: 'night', light: 'night', shore: 'morning'},
  anchors: {thatha: [460, 570]},
  points: {sparkle: [900, 520]},

  build({world}) {
    const waves = S('g', {}, world); R.waterWaves = {waves: sea(waves, false)};
    R.boatWaves = boat(waves, 410, 1050, false);
    R.thathaWaves = makePerson('thatha'); tf(R.thathaWaves.g, 390, 950, .39); waves.appendChild(R.thathaWaves.g);
    R.groups = {waves};

    const storm = S('g', {}, world); R.waterWaves.storm = sea(storm, true);
    for (let i = 0; i < 4; i++) S('path', {d: `M ${i * 180} 690 L ${i * 180 + 150} 450`, stroke: '#88BBD0', 'stroke-width': 14, opacity: .6}, storm);
    R.boatStorm = boat(storm, 410, 1050, false);
    R.thathaStorm = makePerson('thatha'); tf(R.thathaStorm.g, 390, 950, .39); storm.appendChild(R.thathaStorm.g);
    R.groups.storm = storm;

    const light = S('g', {}, world); R.waterWaves.light = sea(light, true);
    S('path', {d: 'M 905 555 L 210 940 L 950 900 Z', fill: '#F7DF8A', opacity: .2}, light);
    S('circle', {cx: 905, cy: 560, r: 180, fill: '#FFE79A', opacity: .25}, light);
    R.boatLight = boat(light, 410, 1050, true);
    R.thathaLight = makePerson('thatha'); tf(R.thathaLight.g, 390, 950, .39); light.appendChild(R.thathaLight.g);
    R.groups.light = light;

    const shore = S('g', {}, world); R.waterWaves.shore = sea(shore, false);
    S('path', {d: 'M 0 860 Q 260 780 560 865 L 1080 880 L 1080 1920 L 0 1920 Z', fill: '#B99460'}, shore);
    R.boatShore = boat(shore, 470, 1000, true);
    S('circle', {cx: 905, cy: 560, r: 170, fill: '#FFE79A', opacity: .22}, shore);
    R.thathaShore = makePerson('thatha'); tf(R.thathaShore.g, 450, 900, .39); shore.appendChild(R.thathaShore.g);
    R.groups.shore = shore;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 820, 1.08);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 900, 550, 1.25, .4);
    const storm = scene('storm'); if (storm) add(storm.start, 500, 780, 1.15, .5);
    const light = scene('light'); if (light) add(light.start, 690, 750, 1.05, .5);
    const shore = scene('shore'); if (shore) add(shore.start, 540, 800, 1.08, .55);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'waves' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    R.waterWaves[group].forEach((wave, i) => tf(wave, ((t * 150 + i * 130) % 150) - 75, 0));
    const boatPosition = group === 'waves' ? [410, 1050] : group === 'shore' ? [470, 1000] : [410, 1050];
    tf(R[`boat${group[0].toUpperCase()}${group.slice(1)}`], boatPosition[0], boatPosition[1], 1, Math.sin(t * 2) * 2);
    if (group === 'waves') setPerson(R.thathaWaves, {L: [-38, 22], R: [44, -30], mouth: 'worry', brows: 'worry', tilt: Math.sin(t * 2) * 3}, t);
    if (group === 'storm') setPerson(R.thathaStorm, {L: [-75, 35], R: [60, -35], mouth: 'open', brows: 'worry', sweat: true, tilt: Math.sin(t * 5) * 5}, t);
    if (group === 'light') setPerson(R.thathaLight, {L: [-12, 8], R: [44, -28], mouth: 'neutral', brows: 'up', look: .4}, t);
    if (group === 'shore') setPerson(R.thathaShore, {L: [-18, 8], R: [18, -8], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 1.1) * 2}, t);
  },
};
