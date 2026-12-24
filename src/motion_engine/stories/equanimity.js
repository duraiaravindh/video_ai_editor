/* Story module: Kural 4 — a player accepts a close loss and returns to practice calmly. */
'use strict';

function court(parent) {
  S('rect', {x: 0, y: 0, width: 1080, height: 1920, fill: '#A7C9D0'}, parent);
  S('rect', {x: 0, y: 820, width: 1080, height: 1100, fill: '#4B8064'}, parent);
  S('rect', {x: 90, y: 720, width: 900, height: 470, rx: 20, fill: '#C77B42', stroke: '#F3D28B', 'stroke-width': 12}, parent);
  S('line', {x1: 540, y1: 730, x2: 540, y2: 1180, stroke: '#F5E5C5', 'stroke-width': 8}, parent);
  S('circle', {cx: 540, cy: 950, r: 130, fill: 'none', stroke: '#F5E5C5', 'stroke-width': 8}, parent);
  S('rect', {x: 414, y: 260, width: 252, height: 150, rx: 16, fill: '#213547', stroke: '#E5B85C', 'stroke-width': 10}, parent);
  S('text', {x: 540, y: 358, 'text-anchor': 'middle', 'font-size': 66, fill: '#FFE7A3', 'font-family': 'Georgia'}, parent).textContent = '16 : 17';
}

window.STORY = {
  sky: {hook: 'day', match: 'day', result: 'day', calm: 'day', practice: 'morning'},
  anchors: {arun: [365, 550], meera: [760, 550], thatha: [540, 540]},
  points: {sparkle: [540, 345]},

  build({world}) {
    const match = S('g', {}, world); court(match);
    R.arunMatch = makePerson('arun'); tf(R.arunMatch.g, 350, 690, .72); match.appendChild(R.arunMatch.g);
    R.meeraMatch = makePerson('meera'); tf(R.meeraMatch.g, 760, 690, .72); match.appendChild(R.meeraMatch.g);
    R.groups = {match};

    const result = S('g', {}, world); court(result);
    S('path', {d: 'M 445 640 L 540 545 L 635 640', stroke: '#FFD54F', 'stroke-width': 18, fill: 'none'}, result);
    R.arunResult = makePerson('arun'); tf(R.arunResult.g, 350, 690, .72); result.appendChild(R.arunResult.g);
    R.thathaRef = makePerson('thatha'); tf(R.thathaRef.g, 540, 680, .7); result.appendChild(R.thathaRef.g);
    R.meeraResult = makePerson('meera'); tf(R.meeraResult.g, 760, 690, .72); result.appendChild(R.meeraResult.g);
    R.groups.result = result;

    const calm = S('g', {}, world); court(calm);
    S('circle', {cx: 540, cy: 616, r: 74, fill: '#E7B956'}, calm);
    S('path', {d: 'M 498 616 L 528 646 L 585 584', stroke: '#2F6B4E', 'stroke-width': 14, fill: 'none'}, calm);
    R.arunCalm = makePerson('arun'); tf(R.arunCalm.g, 430, 690, .72); calm.appendChild(R.arunCalm.g);
    R.groups.calm = calm;

    const practice = S('g', {}, world); court(practice);
    for (let i = 0; i < 3; i++) S('path', {d: `M ${250 + i * 280} 1210 L ${300 + i * 280} 1140 L ${350 + i * 280} 1210 Z`,
      fill: '#F3D28B'}, practice);
    R.arunPractice = makePerson('arun'); tf(R.arunPractice.g, 520, 690, .72); practice.appendChild(R.arunPractice.g);
    R.groups.practice = practice;
  },

  shots({scene, cue, add}) {
    add(-1, 540, 850, 1.05);
    const sp = cue('sparkle'); if (sp) add(sp.t - .15, 540, 340, 1.3, .4);
    const result = scene('result'); if (result) add(result.start, 540, 680, 1.18, .45);
    const calm = scene('calm'); if (calm) add(calm.start, 460, 750, 1.12, .5);
    const practice = scene('practice'); if (practice) add(practice.start, 540, 800, 1.02, .5);
  },

  render({t, id}) {
    const group = id === 'hook' ? 'match' : id;
    for (const key in R.groups) op(R.groups[key], key === group ? 1 : 0);
    if (group === 'match') {
      setPerson(R.arunMatch, {L: [-22, 16], R: [24, -10], mouth: 'open', brows: 'up', tilt: 4 + Math.sin(t * 4) * 2}, t);
      setPerson(R.meeraMatch, {L: [18, -8], R: [-24, 16], mouth: 'smile', brows: 'flat', tilt: -2}, t);
    }
    if (group === 'result') {
      setPerson(R.arunResult, {L: [52, 18], R: [-20, 10], mouth: 'worry', brows: 'angry', tilt: 5}, t);
      setPerson(R.thathaRef, {L: [-52, -18], R: [52, 18], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 2) * 2}, t);
      setPerson(R.meeraResult, {L: [20, 8], R: [-20, -8], mouth: 'smile', brows: 'flat'}, t);
    }
    if (group === 'calm') setPerson(R.arunCalm, {L: [18, -10], R: [-12, 10], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 1.4) * 2}, t);
    if (group === 'practice') setPerson(R.arunPractice, {L: [-82, -14], R: [12, 8], mouth: 'smile', brows: 'flat', nod: Math.sin(t * 2) * 2}, t);
  },
};
