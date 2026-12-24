/* Story module: Kural 3 — a lotus rises from pond mud and opens toward the light. */
'use strict';

function lotusFlower(parent, x, y, open) {
  const g = S('g', {}, parent);
  tf(g, x, y, .9);
  const petals = [];
  for (let i = 0; i < 8; i++) {
    const p = S('ellipse', {cx: 0, cy: -42, rx: 24, ry: 55, fill: i % 2 ? '#F5A6B6' : '#FFD2D8',
      stroke: '#D56B86', 'stroke-width': 3}, g);
    petals.push(p);
  }
  S('ellipse', {cx: 0, cy: 0, rx: 26, ry: 15, fill: '#E8B84A'}, g);
  S('ellipse', {cx: 0, cy: 6, rx: 48, ry: 15, fill: '#3E8D72'}, g);
  return {g, petals, open};
}

function lotusPond(parent, night) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: night ? '#131E38' : '#F4B96F'}, parent);
  S('circle', {cx: night ? 830 : 810, cy: 350, r: 88, fill: night ? '#F3E6B5' : '#FFE395'}, parent);
  const clouds = [];
  for (const [x, y, scale] of [[-80, 260, 1.25], [520, 440, .85]]) {
    const cloud = S('g', {}, parent);
    for (const [cx, cy, rx, ry] of [[0, 0, 105, 42], [72, -20, 86, 54], [145, 0, 100, 38]]) {
      S('ellipse', {cx, cy, rx, ry, fill: night ? '#C3CDD8' : '#FFF0D7', opacity: .27}, cloud);
    }
    clouds.push({g: cloud, x, y, scale});
  }
  S('path', {d: 'M 0 760 Q 230 680 460 765 T 1080 740 L 1080 1920 L 0 1920 Z', fill: '#245B60'}, parent);
  S('path', {d: 'M 0 900 Q 260 820 520 900 T 1080 870 L 1080 1920 L 0 1920 Z', fill: '#123E47'}, parent);
  for (let i = 0; i < 7; i++) {
    const x = 70 + i * 155;
    S('ellipse', {cx: x, cy: 1070 + (i % 2) * 55, rx: 86, ry: 25, fill: i % 2 ? '#408C68' : '#66A86E',
      transform: `rotate(${i % 2 ? -14 : 12} ${x} ${1070 + (i % 2) * 55})`}, parent);
    S('path', {d: `M ${x - 86} ${1070 + (i % 2) * 55} Q ${x} ${1020 + (i % 2) * 55} ${x + 86} ${1070 + (i % 2) * 55}`,
      stroke: '#A5CC88', 'stroke-width': 4, fill: 'none', opacity: .7}, parent);
  }
  return clouds;
}

window.STORY = {
  sky: {hook: 'night', night: 'night', rise: 'morning', bloom: 'morning', light: 'day'},
  points: {sparkle: [535, 650]},

  build({world}) {
    const night = S('g', {}, world); R.nightClouds = lotusPond(night, true);
    S('path', {d: 'M 520 1070 Q 545 935 522 865', stroke: '#4CA479', 'stroke-width': 16, fill: 'none'}, night);
    R.nightFlower = lotusFlower(night, 522, 850, .12);

    const rise = S('g', {}, world); R.riseClouds = lotusPond(rise, false);
    S('path', {d: 'M 520 1070 Q 535 890 525 760', stroke: '#55AA76', 'stroke-width': 16, fill: 'none'}, rise);
    R.riseFlower = lotusFlower(rise, 525, 735, .48);

    const bloom = S('g', {}, world); R.bloomClouds = lotusPond(bloom, false);
    S('path', {d: 'M 520 1070 Q 530 880 525 740', stroke: '#55AA76', 'stroke-width': 16, fill: 'none'}, bloom);
    R.bloomFlower = lotusFlower(bloom, 525, 715, 1);
    R.groups = {night, rise, bloom};

    const light = S('g', {}, world); R.lightClouds = lotusPond(light, false);
    S('circle', {cx: 530, cy: 400, r: 210, fill: 'url(#flameGlow)', opacity: .5}, light);
    S('path', {d: 'M 520 1070 Q 530 880 525 740', stroke: '#55AA76', 'stroke-width': 16, fill: 'none'}, light);
    R.lightFlower = lotusFlower(light, 525, 715, 1);
    R.groups.light = light;
  },

  shots({scene, cue, add}) {
    add(-1, 520, 800, 1.15);
    const sp = cue('sparkle'); if (sp) add(sp.t - .12, 530, 720, 1.35, .5);
    const rise = scene('rise'); if (rise) add(rise.start, 525, 800, 1.08, .5);
    const bloom = scene('bloom'); if (bloom) add(bloom.start, 525, 730, 1.25, .5);
    const light = scene('light'); if (light) add(light.start, 525, 650, 1.05, .6);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'night' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    for (const key of ['night', 'rise', 'bloom', 'light']) {
      R[`${key}Clouds`].forEach(cloud => tf(cloud.g, ((cloud.x + t * 170) % 1360) - 140, cloud.y, cloud.scale));
    }
    for (const [key, amount] of [['night', .12], ['rise', .48], ['bloom', 1], ['light', 1]]) {
      const flower = R[`${key}Flower`];
      flower.petals.forEach((p, i) => {
        const angle = i * 45 + (amount > .5 ? 0 : (i % 2 ? -30 : 30));
        p.setAttribute('transform', `rotate(${angle} 0 0) scale(${amount.toFixed(2)},1)`);
      });
      if (group === key) tf(flower.g, 525, (key === 'night' ? 850 : 720) + Math.sin(t * 1.4) * 4, .9 + .02 * Math.sin(t));
    }
  },
};
