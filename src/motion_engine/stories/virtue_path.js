/* Story module: Kural 8 — climbers use a rope bridge to help one another across a ridge. */
'use strict';

function mountain(parent, dawn) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: dawn ? '#F0B977' : '#93AEB6'}, parent);
  S('path', {d: 'M 0 1060 L 240 510 L 515 1060 Z', fill: '#58686A'}, parent);
  S('path', {d: 'M 390 1060 L 720 380 L 1080 1060 Z', fill: '#394E51'}, parent);
  S('path', {d: 'M 0 1100 Q 280 1010 510 1100 T 1080 1060 L 1080 1920 L 0 1920 Z', fill: '#547762'}, parent);
  S('path', {d: 'M 230 830 L 390 720 L 510 830', stroke: '#D7C6A0', 'stroke-width': 22, fill: 'none'}, parent);
  S('path', {d: 'M 610 880 L 730 760 L 850 880', stroke: '#D7C6A0', 'stroke-width': 22, fill: 'none'}, parent);
  S('path', {d: 'M 390 735 Q 540 850 730 775', stroke: '#8E5E35', 'stroke-width': 18, fill: 'none'}, parent);
  for (let i = 0; i < 7; i++) S('line', {x1: 425 + i * 44, y1: 770 + i * 8, x2: 425 + i * 44, y2: 850 + i * 2, stroke: '#B27A43', 'stroke-width': 8}, parent);
}

window.STORY = {
  sky: {hook: 'day', ridge: 'day', stuck: 'day', bridge: 'day', cross: 'morning'},
  anchors: {arun: [410, 560], thatha: [690, 540]},
  points: {sparkle: [540, 760]},

  build({world}) {
    const ridge = S('g', {}, world); mountain(ridge, false);
    R.arunRidge = makePerson('arun'); tf(R.arunRidge.g, 420, 755, .58); ridge.appendChild(R.arunRidge.g);
    R.thathaRidge = makePerson('thatha'); tf(R.thathaRidge.g, 705, 765, .55); ridge.appendChild(R.thathaRidge.g);
    R.groups = {ridge};

    const stuck = S('g', {}, world); mountain(stuck, false);
    S('path', {d: 'M 420 710 Q 530 835 650 782', stroke: '#E7B75B', 'stroke-width': 24, fill: 'none', opacity: .75}, stuck);
    R.arunStuck = makePerson('arun'); tf(R.arunStuck.g, 420, 755, .58); stuck.appendChild(R.arunStuck.g);
    R.thathaStuck = makePerson('thatha'); tf(R.thathaStuck.g, 705, 765, .55); stuck.appendChild(R.thathaStuck.g);
    R.groups.stuck = stuck;

    const bridge = S('g', {}, world); mountain(bridge, false);
    S('path', {d: 'M 420 710 Q 530 835 650 782', stroke: '#F0D98D', 'stroke-width': 28, fill: 'none'}, bridge);
    R.arunBridge = makePerson('arun'); tf(R.arunBridge.g, 420, 755, .58); bridge.appendChild(R.arunBridge.g);
    R.thathaBridge = makePerson('thatha'); tf(R.thathaBridge.g, 705, 765, .55); bridge.appendChild(R.thathaBridge.g);
    R.groups.bridge = bridge;

    const cross = S('g', {}, world); mountain(cross, true);
    S('circle', {cx: 540, cy: 788, r: 170, fill: '#F5D17A', opacity: .14}, cross);
    R.arunCross = makePerson('arun'); tf(R.arunCross.g, 510, 750, .57); cross.appendChild(R.arunCross.g);
    R.thathaCross = makePerson('thatha'); tf(R.thathaCross.g, 665, 750, .55); cross.appendChild(R.thathaCross.g);
    R.groups.cross = cross;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 840, 1.08);
    const sp = cue('sparkle'); if (sp) add(sp.t - .14, 540, 760, 1.2, .4);
    const stuck = scene('stuck'); if (stuck) add(stuck.start, 540, 810, 1.13, .5);
    const bridge = scene('bridge'); if (bridge) add(bridge.start, 540, 770, 1.15, .5);
    const cross = scene('cross'); if (cross) add(cross.start, 570, 760, 1.05, .55);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'ridge' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    if (group === 'ridge') {
      setPerson(R.arunRidge, {L: [-28, 12], R: [16, -14], mouth: 'neutral', brows: 'up', tilt: 4}, t);
      setPerson(R.thathaRidge, {L: [14, -8], R: [-18, 8], mouth: 'smile', brows: 'flat'}, t);
    }
    if (group === 'stuck') {
      setPerson(R.arunStuck, {L: [-70, 32], R: [55, -34], mouth: 'worry', brows: 'worry', sweat: true, tilt: 8}, t);
      setPerson(R.thathaStuck, {L: [-14, 8], R: [18, -8], mouth: 'neutral', brows: 'up'}, t);
    }
    if (group === 'bridge') {
      setPerson(R.arunBridge, {L: [-32, 24], R: [-64, -35], mouth: 'smile', brows: 'up', tilt: -2}, t);
      setPerson(R.thathaBridge, {L: [58, -28], R: [-24, 10], mouth: 'smile', brows: 'flat', tilt: 2}, t);
    }
    if (group === 'cross') {
      setPerson(R.arunCross, {L: [-22, 8], R: [18, -8], mouth: 'smile', brows: 'flat'}, t);
      setPerson(R.thathaCross, {L: [18, -8], R: [-22, 8], mouth: 'smile', brows: 'flat', nod: Math.sin(t) * 2}, t);
    }
  },
};
