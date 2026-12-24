/* Story module: Kural 1 (அகர முதல) — Arun wins Best Employee and thinks it's all him;
   Velu Thatha asks who helped him get his first job; a sepia flashback shows the rejections
   and Mani sir giving him his first chance; that night Arun calls to say thank you.
   Thatha's old slate with "அ" hangs on the wall: every letter starts with அ. */
'use strict';
const FH_GROUP = {hook: 'award', award: 'award', thatha: 'thatha', flashback: 'flash', call: 'call'};

function fhSofa(parent, x0) {                              // a small two-seat sofa, left edge at x0
  S('rect', {x: x0 + 20, y: 880, width: 460, height: 190, rx: 46, fill: '#8C3B1F'}, parent);
  S('rect', {x: x0 + 46, y: 900, width: 200, height: 140, rx: 30, fill: '#9E4626'}, parent);
  S('rect', {x: x0 + 254, y: 900, width: 200, height: 140, rx: 30, fill: '#9E4626'}, parent);
}
function fhSofaFront(parent, x0) {
  S('rect', {x: x0, y: 1000, width: 500, height: 96, rx: 30, fill: '#7A3219'}, parent);
  S('rect', {x: x0 - 20, y: 940, width: 84, height: 156, rx: 36, fill: '#8C3B1F'}, parent);
  S('rect', {x: x0 + 436, y: 940, width: 84, height: 156, rx: 36, fill: '#8C3B1F'}, parent);
}
function holdUpright(item, arm, st) {                      // keep a held prop upright whatever the arm does
  tf(item, 0, 0, item.__s || 1, -(st[0] + st[1]));
}

window.STORY = {
  sky: {hook: 'morning', award: 'morning', thatha: 'morning', flashback: 'sepia', call: 'night'},
  anchors: {arun: [620, 470], thatha: [420, 640], mani: [900, 470]},
  points: {sparkle: [350, 400], question: [540, 520]},

  build({world, room}) {
    // Thatha's old slate on the wall: "அ", the first letter
    const sl = S('g', {transform: 'translate(690,250)'}, room);
    S('path', {d: 'M 130 -18 L 40 0 M 130 -18 L 220 0', stroke: '#C8912E', 'stroke-width': 3}, sl);
    S('circle', {cx: 130, cy: -18, r: 8, fill: '#C8912E'}, sl);
    S('rect', {x: 6, y: 10, width: 260, height: 210, rx: 14, fill: '#000', opacity: .25}, sl);
    S('rect', {x: 0, y: 0, width: 260, height: 210, rx: 14, fill: '#8A5530'}, sl);
    S('rect', {x: 16, y: 16, width: 228, height: 178, rx: 8, fill: '#2B302C'}, sl);
    S('text', {x: 130, y: 150, 'text-anchor': 'middle', 'font-size': 124, fill: '#F1EEE4', class: 'ta', opacity: .93}, sl).textContent = 'அ';
    S('path', {d: 'M 62 172 Q 130 162 198 170', stroke: '#F1EEE4', 'stroke-width': 4, opacity: .45, fill: 'none', 'stroke-linecap': 'round'}, sl);

    // ---- award (hook + award): Arun stands, trophy held high, confetti
    const aw = S('g', {}, world);
    R.confetti = S('g', {}, aw);
    const cols = ['#FFD54F', '#E8604A', '#5FB3E8', '#8FD17A', '#F2A1C8', '#FFF4E0'];
    R.bits = [];
    for (let i = 0; i < 70; i++) R.bits.push(S('rect', {x: -7, y: -4, width: 14, height: 8, rx: 2, fill: cols[i % cols.length]}, R.confetti));
    R.arunA = makePerson('arun');
    tf(R.arunA.g, 540, 650, 0.95); aw.appendChild(R.arunA.g);
    R.cupA = trophy(R.arunA.armL.hand, 0.62); R.cupA.__s = 0.62;
    R.groups = {award: aw};

    // ---- thatha: Velu Thatha on the sofa, Arun standing with the trophy
    const th = S('g', {}, world);
    fhSofa(th, 90);
    R.thatha = makePerson('thatha', {legs: false});
    tf(R.thatha.g, 340, 800, 0.92); th.appendChild(R.thatha.g);
    fhSofaFront(th, 70);
    R.arunT = makePerson('arun');
    tf(R.arunT.g, 800, 660, 0.88); th.appendChild(R.arunT.g);
    R.cupT = trophy(R.arunT.armR.hand, 0.5); R.cupT.__s = 0.5;
    R.groups.thatha = th;

    // ---- flashback: young Arun at the laptop, then Mani sir walks in
    const fb = S('g', {}, world);
    R.arunF = makePerson('arun', {legs: false});
    tf(R.arunF.g, 430, 800, 0.95); fb.appendChild(R.arunF.g);
    R.fbGlow = S('circle', {cx: 430, cy: 960, r: 200, fill: 'url(#laptopGlow)', opacity: .35}, fb);
    S('rect', {x: 282, y: 852, width: 296, height: 170, rx: 14, fill: '#3A3640'}, fb);
    S('circle', {cx: 430, cy: 935, r: 16, fill: '#C9C2CF', opacity: .6}, fb);
    S('rect', {x: 120, y: 1012, width: 640, height: 30, rx: 8, fill: '#7A4A26'}, fb);
    S('rect', {x: 140, y: 1042, width: 600, height: 70, fill: '#5C3418'}, fb);
    const papers = S('g', {transform: 'translate(640,990) rotate(-6)'}, fb);
    S('rect', {x: 0, y: 0, width: 90, height: 22, rx: 3, fill: '#F1E2C2'}, papers);
    S('rect', {x: 6, y: -12, width: 90, height: 22, rx: 3, fill: '#E9D6B0'}, papers);
    R.mani = makePerson('mani');
    fb.appendChild(R.mani.g);
    R.groups.flash = fb;

    // ---- call: that night, Arun phones Mani sir; Thatha smiles from the sofa
    const cl = S('g', {}, world);
    fhSofa(cl, 60);
    R.thathaC = makePerson('thatha', {legs: false});
    tf(R.thathaC.g, 300, 800, 0.86); cl.appendChild(R.thathaC.g);
    fhSofaFront(cl, 40);
    R.arunC = makePerson('arun');
    tf(R.arunC.g, 690, 660, 0.92); cl.appendChild(R.arunC.g);
    R.phoneC = phone(R.arunC.armR.hand);
    R.hearts = [0, 1, 2, 3, 4].map(() => {
      const g = S('g', {}, cl);
      S('path', {d: 'M 0 18 C -16 6 -20 -6 -14 -12 C -8 -18 0 -14 0 -6 C 0 -14 8 -18 14 -12 C 20 -6 16 6 0 18 Z', fill: '#FF6B6B'}, g);
      return g;
    });
    R.groups.call = cl;

    // ---- callouts: the rejection list + stamp
    R.rejects = D('div', 'checks rejects', R.html, [1, 2, 3].map(n =>
      `<div class="ck">${iconSVG('cross', 44)}<span>இன்டர்வியூ ${n}</span></div>`).join(''));
    R.stamp = D('div', 'stamp', R.html, 'ரிஜெக்ட்!');
  },

  shots({scene, cue, add}) {
    add(-1, 500, 560, 1.55);                                    // hook: close on proud Arun + trophy
    const sp = cue('sparkle'); if (sp) add(sp.t - 0.2, 560, 700, 1.12, 0.8);   // pull out: the whole swagger
    const aw = scene('award'); if (aw) add(aw.start, 560, 720, 1.12);
    const b = cue('bubble', 'arun'); if (b && aw && b.t < (scene('thatha') || {start: 1e9}).start) add(b.t - 0.3, 520, 600, 1.6);
    const th = scene('thatha'); if (th) add(th.start, 575, 745, 1.1);
    const q = cue('question'); if (q) add(q.t - 0.15, 760, 640, 1.42, 0.5);     // push in on Arun's face
    const fb = scene('flashback'); if (fb) add(fb.start, 520, 800, 1.3);
    const en = cue('enter'); if (en) add(en.t - 0.1, 650, 760, 1.08);           // cut wide: Mani walks in
    const cl = scene('call'); if (cl) add(cl.start, 560, 730, 1.12);
    const ty = TL.cues.find(c => c.type === 'bubble' && c.who === 'arun' && c.scene === 'call');
    if (ty) add(ty.t - 0.2, 650, 610, 1.45, 0.5);
  },

  render({t, id, sc}) {
    const g = FH_GROUP[id];
    for (const k in R.groups) op(R.groups[k], k === g ? 1 : 0);
    const A = this.anchors;

    if (g === 'award') {                                        // proud Arun, trophy up
      const b = TL.cues.find(c => c.type === 'bubble' && c.who === 'arun' && c.scene === 'award');
      const L = [155 + 6 * Math.sin(t * 2.2), -18], Rr = [-38, 92];
      setPerson(R.arunA, {L, R: Rr, mouth: 'grin', brows: 'up', tilt: -6 + Math.sin(t * 1.4) * 2,
        nod: Math.sin(t * 2.6) * 1.5, talk: b && t >= b.t && t < b.t + 1.4}, t);
      holdUpright(R.cupA, R.arunA.armL, L);
      A.arun = [620, 470];
      const cf = TL.cues.find(c => c.type === 'confetti');
      const on = cf && id === 'award' ? win(t, cf.t - 0.1, cf.t + cf.dur, 0.1, 0.6) : 0;
      op(R.confetti, on);
      if (on) R.bits.forEach((e, i) => {
        const k = t - cf.t, vy = 260 + rnd(i + 5) * 260;
        const x = 60 + rnd(i) * 960 + Math.sin(t * (2 + rnd(i + 3) * 2) + i) * 30;
        const y = 160 - rnd(i + 9) * 260 + k * vy;
        tf(e, x, y, 1, (t * (200 + rnd(i + 11) * 300) + i * 40) % 360);
      });
    }
    if (g === 'thatha') {                                       // Thatha asks; Arun is caught out
      const tk = TL.cues.find(c => c.type === 'talk' && c.who === 'thatha');
      setPerson(R.thatha, {L: [14, -30], R: tk && t >= tk.t ? [-58, -60] : [-14, -20], mouth: 'smile', brows: 'flat',
        tilt: -4 + Math.sin(t * 1.1) * 2, nod: Math.sin(t * 2) * 1.5, talk: tk && t >= tk.t && t < tk.t + tk.dur, look: 0.8}, t);
      const q = cueOf('question');
      const hit = q && t >= q.t - 0.05;
      const Rr = [-6, 4];
      setPerson(R.arunT, {L: hit ? [-150, -70] : [10, -6], R: Rr, mouth: hit ? 'o' : 'grin', brows: hit ? 'worry' : 'up',
        wide: hit, look: -0.8, tilt: hit ? 6 : -4 + Math.sin(t * 1.3) * 2}, t);
      holdUpright(R.cupT, R.arunT.armR, Rr);
      A.arun = [905, 540]; A.thatha = [420, 640];
    }
    if (g === 'flash') {                                        // rejections, then Mani sir
      const en = cueOf('enter');
      const inK = en ? E.out(P(t, en.t, en.dur || 0.8)) : 0;
      const hope = en && t >= en.t + 0.3;
      setPerson(R.arunF, {L: hope ? [-10, -20] : [-24, -38], R: hope ? [10, 20] : [24, 38], mouth: hope ? 'smile' : 'worry',
        brows: hope ? 'up' : 'sad', look: hope ? 0.9 : -0.2, wide: hope && t < en.t + 1.2,
        tilt: hope ? -3 : 4 + Math.sin(t * 1.2) * 1.5, nod: hope ? 0 : 3}, t);
      R.fbGlow.setAttribute('opacity', (0.3 + 0.06 * Math.sin(t * 6)).toFixed(3));
      const mb = TL.cues.find(c => c.type === 'bubble' && c.who === 'mani');
      const offer = mb && t >= mb.t - 0.3 ? E.out(P(t, mb.t - 0.3, 0.4)) : 0;
      tf(R.mani.g, lerp(1260, 850, inK), 650 + Math.abs(Math.sin(inK * Math.PI * 3)) * -10 * (1 - inK), 0.9);
      setPerson(R.mani, {L: lerpArr([8, -4], [62, -22], offer), R: [-10, 6], mouth: 'smile', brows: 'up', look: -0.9,
        tilt: 3, talk: mb && t >= mb.t && t < mb.t + 1.1}, t);
      A.arun = [520, 600]; A.mani = [930, 470];
      // rejection list, gone when Mani arrives
      const rj = cueOf('rejects');
      const rA = rj && id === rj.scene ? win(t, rj.t - 0.2, en ? en.t + 0.1 : sc.end, 0.2, 0.25) : 0;
      op(R.rejects, rA);
      if (rA) [...R.rejects.children].forEach((row, i) => {
        const k = E.back(P(t, rj.t + i * 0.35, 0.3));
        row.style.opacity = clamp(k).toFixed(3); row.style.transform = `translateX(${((1 - k) * 40).toFixed(1)}px) scale(${(0.8 + 0.2 * k).toFixed(3)})`;
      });
      const sk = rj ? E.back(P(t, rj.t + 1.15, 0.3)) : 0;
      op(R.stamp, rA ? clamp(sk * 1.3) : 0); css(R.stamp, 0, 0, 1.6 - 0.6 * clamp(sk), -10);
    } else { op(R.rejects, 0); op(R.stamp, 0); }
    if (g === 'call') {                                         // "தேங்க்ஸ் சார்!"
      const Rr = [-120, -121];
      const b = TL.cues.find(c => c.type === 'bubble' && c.who === 'arun' && c.scene === 'call');
      setPerson(R.arunC, {L: [12, -10], R: Rr, mouth: 'smile', brows: 'up', look: 0.3, tilt: -5 + Math.sin(t * 1.5) * 2,
        talk: b && t >= b.t && t < b.t + 1.2}, t);
      holdUpright(R.phoneC.g, R.arunC.armR, Rr);
      setPerson(R.thathaC, {L: [14, -30], R: [-14, -20], mouth: 'grin', brows: 'up', look: 0.9, nod: Math.sin(t * 2.4) * 3, tilt: -4}, t);
      A.arun = [880, 560];   // beside the phone, clear of the அ slate
      const ht = cueOf('hearts');
      R.hearts.forEach((h, i) => {
        const k = ht ? (t - ht.t - i * 0.3) / 1.6 : -1;
        const on = k > 0 && k < 1;
        op(h, on ? Math.sin(k * Math.PI) : 0);
        if (on) tf(h, 780 + Math.sin(k * 6 + i) * 30 + i * 18, 560 - k * 260, 0.8 + 0.6 * k);
      });
    }
  },
};
