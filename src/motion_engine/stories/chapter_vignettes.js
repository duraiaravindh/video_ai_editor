/* Individual visual worlds for Kurals 11–30. */
'use strict';

const V = TL.visual_profile;
const SCENES = TL.scenes.filter(s => s.id !== 'hook');
const SKY = {hook: V.moods[0]};
SCENES.forEach((s, i) => { SKY[s.id] = V.moods[i] || 'day'; });
const PALETTE = V.palette;

function rect(g, x, y, w, h, fill, rx = 0) {
  return S('rect', {x, y, width: w, height: h, fill, rx}, g);
}
function path(g, d, fill, stroke = 'none', width = 0) {
  return S('path', {d, fill, stroke, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}, g);
}
function ellipse(g, x, y, rx, ry, fill, opacity = 1) {
  return S('ellipse', {cx: x, cy: y, rx, ry, fill, opacity}, g);
}

function sky(g, stage) {
  rect(g, 0, 0, 1080, 1920, PALETTE.sky);
  const night = ['night', 'storm', 'sepia'].includes(V.moods[stage]);
  S('circle', {cx: 820 - stage * 75, cy: 290 + stage * 18, r: 82,
    fill: night ? PALETTE.detail : '#FFE7A0', opacity: .9}, g);
  for (let i = 0; i < 5; i++) {
    const x = ((i * 251 + 92) % 1080), y = 180 + (i % 3) * 92;
    ellipse(g, x, y, 80 + (i % 2) * 24, 20, night ? PALETTE.detail : '#FFF4D8', .12);
  }
  if (night) for (let i = 0; i < 28; i++)
    S('circle', {cx: (i * 173 + 41) % 1080, cy: 100 + (i * 89) % 620, r: 2 + i % 3, fill: '#FFF1C2', opacity: .7}, g);
}

function drawPlace(g, stage) {
  sky(g, stage);
  const ground = PALETTE.ground, far = PALETTE.far, accent = PALETTE.accent, detail = PALETTE.detail;
  switch (V.setting) {
    case 'stepwell':
      path(g, 'M 0 760 Q 540 650 1080 760 L 1080 1920 L 0 1920 Z', far);
      for (let i = 0; i < 6; i++)
        path(g, `M ${140 + i * 36} ${810 + i * 55} Q 540 ${720 + i * 55} ${940 - i * 36} ${810 + i * 55}`,
          'none', i % 2 ? '#9D8160' : '#D0AF7B', 17);
      S('ellipse', {cx: 540, cy: 1040, rx: 236, ry: 118, fill: '#594B42', stroke: detail, 'stroke-width': 20}, g);
      S('ellipse', {cx: 540, cy: 1040, rx: 178, ry: 70, fill: stage > 1 ? accent : '#1E2831'}, g);
      break;
    case 'paddy_seedbed':
      path(g, 'M 0 700 Q 300 560 600 700 T 1080 660 L 1080 1920 L 0 1920 Z', far);
      for (let i = 0; i < 5; i++) {
        const y = 790 + i * 115;
        path(g, `M 0 ${y} Q 250 ${y - 85} 540 ${y} T 1080 ${y - 20}`, 'none', i % 2 ? accent : '#8BAE53', 30);
        path(g, `M 0 ${y + 28} Q 260 ${y - 50} 540 ${y + 28} T 1080 ${y + 8}`, 'none', '#D6C276', 6);
      }
      path(g, 'M 720 690 L 900 570 L 1080 690 Z', ground);
      rect(g, 770, 690, 250, 150, ground);
      break;
    case 'public_tap':
      rect(g, 0, 760, 1080, 1160, ground);
      for (let i = 0; i < 5; i++) {
        const x = 45 + i * 215;
        rect(g, x, 360 + (i % 2) * 95, 170, 460 - (i % 2) * 95, far, 10);
        for (let w = 0; w < 3; w++) rect(g, x + 24 + w * 46, 410 + (i % 2) * 95, 20, 42, detail, 5);
      }
      rect(g, 450, 740, 330, 48, accent, 12);
      rect(g, 500, 785, 34, 120, '#B4B5A4', 9);
      path(g, 'M 535 890 Q 590 900 590 945', 'none', '#C9D0C6', 20);
      for (let i = 0; i < 4; i++) S('path', {d: `M ${590 + i * 95} 1030 Q ${620 + i * 95} 940 ${650 + i * 95} 1030 Z`,
        fill: i % 2 ? '#B96E43' : '#658B91'}, g);
      break;
    case 'canal_plough':
      path(g, 'M 0 680 Q 260 590 520 690 T 1080 650 L 1080 1920 L 0 1920 Z', far);
      path(g, 'M 0 900 Q 300 820 600 900 T 1080 850 L 1080 1070 Q 700 1130 400 1030 T 0 1100 Z', accent);
      for (let i = 0; i < 7; i++) path(g, `M ${i * 180 - 80} 730 Q ${i * 180 + 45} 980 ${i * 180 + 120} 1210`,
        'none', '#D6B66C', 9);
      path(g, 'M 790 900 L 965 1030 L 930 1050 L 765 930 Z', ground, detail, 8);
      for (let i = 0; i < 3; i++) S('circle', {cx: 850 + i * 44, cy: 1000 + i * 14, r: 9, fill: detail}, g);
      break;
    case 'rooftop_tanks':
      rect(g, 0, 900, 1080, 1020, ground);
      for (let i = 0; i < 4; i++) {
        const x = i * 270;
        rect(g, x, 560 - (i % 2) * 70, 260, 390 + (i % 2) * 70, far, 8);
        rect(g, x + 24, 610 - (i % 2) * 70, 210, 230, '#D7B98F', 16);
        rect(g, x + 48, 690 - (i % 2) * 70, 34, 44, detail, 4);
      }
      for (let i = 0; i < 3; i++) {
        const x = 100 + i * 390;
        rect(g, x, 470, 250, 112, accent, 24);
        ellipse(g, x + 125, 470, 125, 28, '#A6C5C6');
        path(g, `M ${x + 80} 465 L ${x + 80} 420 L ${x + 118} 420`, 'none', detail, 10);
      }
      break;
    case 'rocky_plateau':
      path(g, 'M 0 930 L 210 530 L 430 850 L 690 430 L 1080 920 L 1080 1920 L 0 1920 Z', far);
      path(g, 'M 0 1070 L 1080 880 L 1080 1920 L 0 1920 Z', ground);
      for (let i = 0; i < 28; i++) {
        const x = (i * 139 + 20) % 1080, y = 1050 + (i * 71) % 540;
        path(g, `M ${x} ${y} l 8 -${24 + i % 20} l 8 ${24 + i % 20}`, 'none', accent, 5);
      }
      break;
    case 'salt_coast':
      rect(g, 0, 830, 1080, 450, accent);
      path(g, 'M 0 1200 Q 270 1120 540 1200 T 1080 1180 L 1080 1920 L 0 1920 Z', ground);
      for (let i = 0; i < 4; i++) {
        const x = 55 + i * 255;
        path(g, `M ${x} 900 L ${x + 190} 900 L ${x + 155} 1120 L ${x - 25} 1120 Z`, i % 2 ? '#D4D3C0' : '#B8C6C1', detail, 8);
        path(g, `M ${x - 15} 1080 Q ${x + 70} 1050 ${x + 175} 1080`, 'none', '#F3EED8', 8);
      }
      break;
    case 'temple_festival':
      rect(g, 0, 910, 1080, 1010, ground);
      path(g, 'M 345 920 L 365 520 L 715 520 L 735 920 Z', far, detail, 12);
      for (let i = 0; i < 5; i++) {
        const y = 530 + i * 74, inset = i * 25;
        path(g, `M ${360 + inset} ${y} L 540 ${y - 68} L ${720 - inset} ${y} Z`, i % 2 ? accent : '#B47751', detail, 6);
        for (let j = 0; j < 3; j++) ellipse(g, 440 + j * 100, y + 34, 18, 30, detail);
      }
      for (let i = 0; i < 7; i++) {
        const x = 95 + i * 145;
        path(g, `M ${x} 950 L ${x + 18} 870 L ${x + 36} 950 Z`, '#D59A46');
        ellipse(g, x + 18, 866, 14, 18, '#FFD86A');
      }
      break;
    case 'community_kitchen':
      rect(g, 0, 840, 1080, 1080, ground);
      path(g, 'M 110 670 L 540 430 L 970 670 Z', far, detail, 10);
      rect(g, 155, 670, 770, 310, '#8B684D');
      rect(g, 110, 640, 860, 42, accent, 8);
      ellipse(g, 550, 895, 190, 90, '#44352E');
      rect(g, 430, 770, 240, 165, '#A78357', 30);
      ellipse(g, 550, 780, 120, 34, '#D9C08E');
      path(g, 'M 510 770 Q 540 700 570 770 M 555 760 Q 590 680 620 760', 'none', detail, 12);
      break;
    case 'reservoir_gate':
      rect(g, 0, 740, 1080, 550, accent);
      path(g, 'M 0 970 L 230 850 L 850 850 L 1080 980 L 1080 1920 L 0 1920 Z', far);
      path(g, 'M 190 850 L 310 1140 L 770 1140 L 890 850 Z', ground, detail, 14);
      rect(g, 445, 830, 190, 260, '#8A9B9A', 12);
      for (let i = 0; i < 5; i++) rect(g, 465 + i * 34, 850, 12, 210, '#D2C7A7', 4);
      path(g, 'M 500 1090 Q 540 1160 580 1090', 'none', '#BEE2DC', 22);
      break;
    case 'banyan_hermitage':
      rect(g, 0, 950, 1080, 970, ground);
      path(g, 'M 430 1100 Q 480 650 500 330 L 700 330 Q 660 720 770 1100 Z', '#5D4934');
      ellipse(g, 500, 430, 270, 170, far);
      ellipse(g, 720, 470, 230, 150, '#547148');
      ellipse(g, 330, 480, 210, 145, '#617B4D');
      for (let i = 0; i < 8; i++) {
        const x = 315 + i * 80;
        path(g, `M ${x} 435 Q ${x - 45} 700 ${x + 25} 980`, 'none', '#8F7754', 12);
      }
      break;
    case 'shell_cave':
      rect(g, 0, 920, 1080, 1000, accent);
      path(g, 'M 0 1050 L 0 310 Q 160 160 350 280 Q 540 70 740 270 Q 940 130 1080 320 L 1080 1050 Z', '#49464C');
      path(g, 'M 230 980 Q 260 560 540 500 Q 820 560 850 980 Z', '#172C3C');
      ellipse(g, 540, 1020, 310, 80, '#367E8B');
      for (let i = 0; i < 9; i++) path(g, `M ${130 + i * 100} 300 l 18 ${90 + (i % 3) * 40} l 22 -${60 + (i % 3) * 25} Z`, far);
      for (let i = 0; i < 7; i++) S('path', {d: `M ${300 + i * 80} 1110 q 16 -18 32 0 q -16 18 -32 0`, fill: detail}, g);
      break;
    case 'crossroads_shrine':
      rect(g, 0, 850, 1080, 1070, ground);
      path(g, 'M 420 1920 L 500 900 L 620 900 L 710 1920 Z', '#B19A74');
      path(g, 'M 0 1310 L 1080 920 L 1080 1030 L 0 1450 Z', '#C3A77B');
      path(g, 'M 0 780 Q 540 680 1080 780', 'none', far, 34);
      rect(g, 795, 650, 54, 280, detail, 8);
      path(g, 'M 760 670 L 895 670 L 875 600 L 780 600 Z', accent, detail, 5);
      for (let i = 0; i < 3; i++) ellipse(g, 820, 715 + i * 46, 8, 8, '#39281F');
      break;
    case 'bamboo_grove':
      rect(g, 0, 880, 1080, 1040, ground);
      for (let i = 0; i < 12; i++) {
        const x = 35 + i * 94;
        path(g, `M ${x} 1080 Q ${x + 18} 700 ${x - 8} 240`, 'none', i % 2 ? '#557A4E' : '#6B9257', 20);
        for (let j = 0; j < 5; j++) {
          const y = 350 + j * 120;
          path(g, `M ${x - 14} ${y} L ${x + 14} ${y + 6}`, 'none', '#C4B874', 5);
          path(g, `M ${x} ${y + 15} Q ${x - 100} ${y - 40} ${x - 135} ${y - 20}`, accent, '#36543B', 3);
          path(g, `M ${x} ${y + 24} Q ${x + 90} ${y - 35} ${x + 130} ${y - 8}`, '#83A967', '#36543B', 3);
        }
      }
      break;
    case 'cloud_cliff':
      path(g, 'M 0 1070 L 190 680 L 370 970 L 610 430 L 840 950 L 1000 630 L 1080 760 L 1080 1920 L 0 1920 Z', far);
      path(g, 'M 0 1220 L 300 1000 L 570 1190 L 820 930 L 1080 1150 L 1080 1920 L 0 1920 Z', ground);
      path(g, 'M 790 1040 L 900 900 L 1010 1040 Z', accent, detail, 6);
      for (let i = 0; i < 5; i++) path(g, `M ${80 + i * 220} 420 Q ${145 + i * 220} 340 ${210 + i * 220} 420`, 'none', '#E1E2DD', 16);
      break;
    case 'blacksmith_forge':
      rect(g, 0, 740, 1080, 1180, '#423633');
      rect(g, 90, 330, 250, 660, far, 20);
      path(g, 'M 80 650 L 350 650 L 310 420 L 120 420 Z', '#27252A');
      ellipse(g, 218, 665, 80, 66, '#D65D30');
      ellipse(g, 218, 665, 44, 38, '#F2B84A');
      path(g, 'M 430 990 L 690 990 L 740 1100 L 390 1100 Z', '#7A6253', detail, 8);
      path(g, 'M 515 960 L 620 960 L 655 1000 L 485 1000 Z', '#D1B084');
      for (let i = 0; i < 5; i++) rect(g, 820 + i * 34, 520 - i * 30, 20, 470 + i * 30, '#59473E');
      break;
    case 'sensory_garden':
      path(g, 'M 0 850 Q 280 670 540 850 T 1080 800 L 1080 1920 L 0 1920 Z', far);
      for (let i = 0; i < 5; i++) {
        const x = 80 + i * 205;
        path(g, `M ${x} 1090 Q ${x + 30} 850 ${x + 65} 1090`, 'none', '#76533B', 24);
        for (let j = 0; j < 4; j++) ellipse(g, x + 35 + j * 20, 850 - j * 28, 48, 36, j % 2 ? accent : '#7C9F61');
        for (let j = 0; j < 4; j++) {
          const fx = x - 25 + j * 22;
          ellipse(g, fx, 1170 + (j % 2) * 25, 16, 24, j % 2 ? '#E89D75' : detail);
        }
      }
      break;
    case 'palm_leaf_archive':
      rect(g, 0, 760, 1080, 1160, ground);
      for (let i = 0; i < 3; i++) {
        const x = 100 + i * 310;
        rect(g, x, 340, 250, 620, '#684A38', 12);
        for (let j = 0; j < 5; j++) {
          rect(g, x + 22, 385 + j * 108, 206, 12, detail);
          for (let k = 0; k < 3; k++) rect(g, x + 38 + k * 58, 350 + j * 108, 48, 28, j % 2 ? '#B88E5C' : '#D5B47A', 8);
        }
      }
      rect(g, 220, 1000, 640, 34, '#A77B4C', 10);
      for (let i = 0; i < 5; i++) {
        const x = 330 + i * 80;
        ellipse(g, x, 965, 54, 14, '#C7A46B');
        path(g, `M ${x - 42} 964 L ${x + 42} 964 M ${x - 25} 960 L ${x - 18} 970 M ${x + 9} 960 L ${x + 17} 970`, 'none', '#705139', 3);
      }
      break;
    case 'storm_watchtower':
      path(g, 'M 0 1110 L 210 880 L 430 970 L 690 750 L 1080 1030 L 1080 1920 L 0 1920 Z', far);
      rect(g, 590, 470, 260, 590, '#68605A', 8);
      path(g, 'M 560 480 L 720 350 L 880 480 Z', '#9B5E4E', detail, 8);
      rect(g, 560, 650, 320, 28, '#D0B277', 8);
      for (let i = 0; i < 4; i++) rect(g, 605 + i * 66, 715, 26, 48, '#263144', 4);
      path(g, 'M 0 1260 L 1080 1080 L 1080 1920 L 0 1920 Z', ground);
      break;
    case 'riverbank_rescue':
      path(g, 'M 0 900 Q 250 760 470 900 T 1080 820 L 1080 1920 L 0 1920 Z', far);
      path(g, 'M 0 1150 Q 270 1020 490 1170 T 1080 1050 L 1080 1490 Q 770 1610 500 1450 T 0 1550 Z', accent);
      path(g, 'M 0 1540 Q 250 1450 520 1570 T 1080 1490 L 1080 1920 L 0 1920 Z', ground);
      for (let i = 0; i < 9; i++) {
        const x = 30 + i * 126;
        path(g, `M ${x} 1120 Q ${x - 20} 960 ${x + 22} 900`, 'none', '#78915B', 12);
        ellipse(g, x + 12, 900, 26, 12, '#7F9B64');
      }
      S('ellipse', {cx: 770, cy: 1330, rx: 86, ry: 38, fill: '#6F6956', stroke: '#3B312B', 'stroke-width': 8}, g);
      S('circle', {cx: 830, cy: 1310, r: 12, fill: detail}, g);
      break;
    default:
      throw new Error(`Unknown chapter visual setting: ${V.setting}`);
  }
}

function effectShape(parent, kind, i, color) {
  if (kind === 'rain_splash' || kind === 'canal_rivulets' || kind === 'spillway_flow')
    return S('path', {d: kind === 'canal_rivulets' ? 'M -24 0 Q -12 -8 0 0 T 24 0'
      : kind === 'spillway_flow' ? 'M -8 -24 Q 8 -8 -4 0 T 7 24' : 'M 0 -18 L -5 16',
      fill: 'none', stroke: color, 'stroke-width': kind === 'spillway_flow' ? 7 : 4, 'stroke-linecap': 'round'}, parent);
  if (kind === 'pollen_orbs')
    return S('circle', {cx: 0, cy: 0, r: 7 + i % 5, fill: 'none', stroke: color, 'stroke-width': 3}, parent);
  if (kind === 'seed_motes' || kind === 'crossroad_dust')
    return S('circle', {cx: 0, cy: 0, r: 4 + i % 5, fill: color, opacity: .78}, parent);
  if (kind === 'heat_shimmer')
    return S('path', {d: 'M -34 0 Q -17 -11 0 0 T 34 0', fill: 'none', stroke: color, 'stroke-width': 5, opacity: .65}, parent);
  if (kind === 'storm_bolts' || kind === 'storm_lightning')
    return S('path', {d: kind === 'storm_bolts' ? 'M -8 -58 L -26 -24 L -4 -28 L -18 16 L 6 -20 L 26 -18 L 10 -58 Z'
      : 'M 4 -60 L -13 -18 L 2 -20 L -12 32 L 26 -21 L 10 -17 L 25 -60 Z',
      fill: kind === 'storm_bolts' ? color : '#F6E8AD', opacity: .76}, parent);
  if (kind === 'wind_seeds')
    return S('path', {d: 'M -18 3 Q -5 -12 18 -2 Q 4 14 -18 3 Z', fill: color, stroke: '#3D553B', 'stroke-width': 2}, parent);
  if (kind === 'banyan_leaves' || kind === 'bamboo_pollen')
    return S('path', {d: kind === 'banyan_leaves' ? 'M -14 0 Q 0 -15 18 0 Q 0 13 -14 0 Z'
      : 'M 0 -12 L 10 0 L 0 12 L -10 0 Z', fill: color, stroke: '#3D553B', 'stroke-width': 2}, parent);
  if (kind === 'tide_spray' || kind === 'cave_mist')
    return S('circle', {cx: 0, cy: 0, r: 7 + i % 8, fill: color, opacity: kind === 'cave_mist' ? .16 : .55}, parent);
  if (kind === 'marigold_petals')
    return S('path', {d: 'M 0 -17 Q 18 -4 0 18 Q -18 -4 0 -17 Z', fill: color}, parent);
  if (kind === 'cooking_steam')
    return S('path', {d: 'M -12 22 Q 7 0 -8 -20 Q -20 -38 4 -55', fill: 'none', stroke: color, 'stroke-width': 7, opacity: .55}, parent);
  if (kind === 'bamboo_pollen')
    return S('path', {d: 'M 0 -8 Q 10 -3 0 8 Q -10 -3 0 -8 Z', fill: color}, parent);
  if (kind === 'summit_glints')
    return S('path', {d: 'M 0 -16 L 5 -5 L 16 0 L 5 5 L 0 16 L -5 5 L -16 0 L -5 -5 Z', fill: color}, parent);
  if (kind === 'forge_sparks')
    return S('path', {d: 'M 0 15 L 0 -15 M -7 -6 L 7 6', fill: 'none', stroke: color, 'stroke-width': 4, 'stroke-linecap': 'round'}, parent);
  if (kind === 'ink_motes')
    return S('path', {d: 'M -10 0 Q -10 -12 0 -12 Q 12 -12 12 0 Q 12 10 0 10', fill: 'none', stroke: color, 'stroke-width': 3}, parent);
  if (kind === 'river_ripples')
    return S('ellipse', {cx: 0, cy: 0, rx: 12, ry: 4, fill: 'none', stroke: color, 'stroke-width': 3}, parent);
  throw new Error(`Unknown chapter visual effect: ${kind}`);
}

function makeEffect(parent, kind, color) {
  const g = S('g', {}, parent), nodes = [];
  for (let i = 0; i < 18; i++) {
    const x = 50 + (i * 173) % 980, y = 210 + (i * 137) % 850;
    const el = effectShape(g, kind, i, i % 2 ? color : PALETTE.detail);
    nodes.push({el, x, y, speed: 24 + (i % 7) * 11, phase: i * .73});
  }
  return {g, kind, nodes};
}

function animateEffect(effect, t, stage) {
  const falling = ['rain_splash', 'marigold_petals', 'banyan_leaves', 'tide_spray'];
  const rising = ['seed_motes', 'wind_seeds', 'cooking_steam', 'spillway_flow', 'summit_glints',
    'forge_sparks', 'pollen_orbs', 'ink_motes'];
  effect.nodes.forEach((n, i) => {
    const phase = t * n.speed + n.phase;
    let x = n.x + Math.sin(phase * .013) * 45;
    let y = n.y;
    if (falling.indexOf(effect.kind) >= 0) y = 120 + ((n.y + phase * 1.8) % 980);
    else if (rising.indexOf(effect.kind) >= 0) y = 1140 - ((n.y + phase * 1.4) % 1000);
    else if (effect.kind === 'storm_bolts' || effect.kind === 'storm_lightning') {
      y = 350 + (i % 5) * 120;
      x = 150 + (i * 181) % 800;
    } else if (effect.kind === 'river_ripples') {
      y = 1030 + (i % 6) * 85;
    } else if (effect.kind === 'heat_shimmer') {
      y = 780 + (i % 7) * 80 + Math.sin(phase * .025) * 18;
    } else if (effect.kind === 'crossroad_dust') {
      x += Math.sin(phase * .04) * 100;
      y = 850 + (i % 7) * 74 + Math.cos(phase * .03) * 26;
    } else if (effect.kind === 'cave_mist') {
      x += Math.sin(phase * .02) * 95;
      y = 650 + (i % 5) * 95 + Math.cos(phase * .015) * 25;
    } else if (effect.kind === 'bamboo_pollen') {
      x += Math.cos(phase * .025) * 80;
      y = 340 + (i % 8) * 82 + Math.sin(phase * .018) * 32;
    }
    const pulse = .38 + .42 * (0.5 + 0.5 * Math.sin(phase * .03));
    const scale = effect.kind === 'river_ripples' ? .65 + .7 * (0.5 + 0.5 * Math.sin(phase * .02)) : 1;
    op(n.el, effect.kind === 'storm_bolts' || effect.kind === 'storm_lightning'
      ? (stage > 0 && Math.sin(phase * .035) > .84 ? 1 : .12) : pulse);
    tf(n.el, x, y, scale, (phase * .55) % 360);
  });
}

const POSES = {
  stepwell: [{L: [-22, 12], R: [26, 4]}, {L: [-70, 15], R: [35, 18]}, {L: [-28, -42], R: [40, -20]}, {L: [-12, -16], R: [16, -12]}],
  paddy_seedbed: [{L: [-30, 8], R: [-15, 4]}, {L: [-42, 35], R: [50, 20]}, {L: [-62, -10], R: [25, 10]}, {L: [-12, -10], R: [14, -8]}],
  public_tap: [{L: [-18, 15], R: [30, 0]}, {L: [-52, 18], R: [55, 30]}, {L: [-24, -45], R: [50, -20]}, {L: [-18, -12], R: [14, -12]}],
  canal_plough: [{L: [-40, 4], R: [-24, 6]}, {L: [-70, 15], R: [18, 4]}, {L: [-48, 18], R: [60, -8]}, {L: [-14, -10], R: [20, -14]}],
  rooftop_tanks: [{L: [-16, 14], R: [12, 4]}, {L: [-48, 20], R: [58, -16]}, {L: [-62, -25], R: [38, -10]}, {L: [-14, -8], R: [22, -10]}],
  rocky_plateau: [{L: [-10, 5], R: [12, -2]}, {L: [-32, 18], R: [-24, 20]}, {L: [-45, -35], R: [15, 4]}, {L: [-15, -12], R: [12, -9]}],
  salt_coast: [{L: [-28, 8], R: [26, 12]}, {L: [-55, -12], R: [42, 6]}, {L: [-20, -15], R: [65, -12]}, {L: [-12, -12], R: [16, -7]}],
  temple_festival: [{L: [-16, 8], R: [-18, 10]}, {L: [-42, 22], R: [44, 8]}, {L: [-62, -8], R: [16, -16]}, {L: [-18, -12], R: [20, -12]}],
  community_kitchen: [{L: [-26, 12], R: [20, 8]}, {L: [-44, -15], R: [44, 30]}, {L: [-56, 20], R: [58, 18]}, {L: [-14, -10], R: [18, -12]}],
  reservoir_gate: [{L: [-20, 8], R: [22, 8]}, {L: [-52, 12], R: [62, 18]}, {L: [-24, -40], R: [62, -12]}, {L: [-12, -8], R: [18, -10]}],
  banyan_hermitage: [{L: [-10, 8], R: [12, 8]}, {L: [-24, 14], R: [24, 14]}, {L: [-38, 20], R: [38, 20]}, {L: [-6, -6], R: [6, -6]}],
  shell_cave: [{L: [-16, 8], R: [18, 6]}, {L: [-45, 28], R: [10, 5]}, {L: [-18, -10], R: [42, -20]}, {L: [-12, -8], R: [16, -8]}],
  crossroads_shrine: [{L: [-15, 8], R: [14, 8]}, {L: [-30, 10], R: [65, -8]}, {L: [-65, -18], R: [18, -4]}, {L: [-10, -8], R: [24, -10]}],
  bamboo_grove: [{L: [-10, 6], R: [10, 6]}, {L: [-45, 18], R: [44, 20]}, {L: [-30, -10], R: [50, -18]}, {L: [-10, -8], R: [12, -6]}],
  cloud_cliff: [{L: [-16, 10], R: [20, 10]}, {L: [-54, 18], R: [45, 20]}, {L: [-18, -32], R: [58, -24]}, {L: [-8, -8], R: [8, -8]}],
  blacksmith_forge: [{L: [-20, 14], R: [30, 18]}, {L: [-68, 38], R: [40, 10]}, {L: [-36, 20], R: [58, 28]}, {L: [-20, -12], R: [22, -10]}],
  sensory_garden: [{L: [-12, 8], R: [20, 6]}, {L: [-20, 15], R: [48, 15]}, {L: [-50, 30], R: [12, -22]}, {L: [-12, -8], R: [18, -10]}],
  palm_leaf_archive: [{L: [-18, 8], R: [18, 8]}, {L: [-40, 25], R: [32, 5]}, {L: [-12, -12], R: [52, 5]}, {L: [-10, -8], R: [10, -8]}],
  storm_watchtower: [{L: [-24, 12], R: [22, 12]}, {L: [-45, 25], R: [48, 20]}, {L: [-68, -8], R: [18, 12]}, {L: [-12, -10], R: [20, -8]}],
  riverbank_rescue: [{L: [-18, 10], R: [22, 10]}, {L: [-48, 18], R: [48, 26]}, {L: [-62, 20], R: [45, 8]}, {L: [-22, -15], R: [22, -15]}],
};

window.STORY = {
  sky: SKY,
  anchors: {},
  points: {sparkle: [540, 700]},

  build({world}) {
    const c = V.character;
    window.STORY.anchors.hero = [c.x, c.y - 470];
    window.STORY.points.sparkle = [c.x < 540 ? 760 : 330, 680];
    R.vignetteGroups = {};
    R.vignetteActors = {};
    R.vignetteEffects = {};
    SCENES.forEach((scene, i) => {
      const group = S('g', {}, world);
      drawPlace(group, i);
      R.vignetteEffects[scene.id] = makeEffect(group, V.effect, PALETTE.accent);
      const actor = makePerson(c.look, {appearance: c.appearance});
      tf(actor.g, c.x, c.y, c.scale);
      group.appendChild(actor.g);
      R.vignetteGroups[scene.id] = group;
      R.vignetteActors[scene.id] = actor;
    });
  },

  shots({scene, cue, add}) {
    const [x, y, zoom] = V.camera;
    add(-1, x, y, zoom);
    SCENES.slice(1).forEach((item, i) => {
      const sc = scene(item.id);
      if (sc) add(sc.start, x + (i % 2 ? 68 : -54), y + (i % 2 ? -28 : 34),
        zoom + (i % 2 ? -.04 : .06), .65);
    });
    const sparkle = cue('sparkle');
    if (sparkle) add(sparkle.t - .12, x, y - 70, zoom + .12, .45);
  },

  render({t, id}) {
    const first = SCENES[0].id;
    const active = id === 'hook' ? first : id;
    const idx = Math.max(0, SCENES.findIndex(s => s.id === active));
    for (const key in R.vignetteGroups) op(R.vignetteGroups[key], key === active ? 1 : 0);
    animateEffect(R.vignetteEffects[active], t, idx);
    const pose = POSES[V.setting][idx] || POSES[V.setting][3];
    setPerson(R.vignetteActors[active], {
      ...pose,
      mouth: idx === 0 ? 'worry' : (idx === 3 ? 'smile' : 'neutral'),
      brows: idx === 0 ? 'worry' : (idx === 3 ? 'up' : 'flat'),
      nod: idx === 3 ? Math.sin(t * 1.5) * 2 : 0,
    }, t);
  },
};
