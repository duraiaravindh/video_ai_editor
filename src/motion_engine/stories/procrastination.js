/* Story module: Kural 605 (மடியின்மை) — Arun keeps putting off Friday's presentation; Meera
   does a little every day. Scenes: hook/day/forget (sofa), night (bed), storm (desk), meera.
   Calendar on the wall counts down to Friday. */
'use strict';
const GROUP_OF = {hook: 'sofa', day: 'sofa', forget: 'sofa', night: 'bed', storm: 'desk', meera: 'meera'};
const DAYS_LEFT = {hook: 'இன்னும் 4 நாள்', day: 'இன்னும் 4 நாள்', night: 'இன்னும் 3 நாள்', forget: 'இன்னும் 2 நாள்',
                   storm: 'நாளைக்கே!', meera: 'இன்னைக்கு!'};

window.STORY = {
  sky: {hook: 'day', day: 'day', forget: 'day', night: 'night', storm: 'storm', meera: 'morning'},
  anchors: {arun: [600, 560], bed: [470, 870], desk: [600, 590]},
  points: {sparkle: [905, 418], question: [540, 560]},

  build({world, room, kit, html}) {
    // calendar: Friday circled, countdown badge
    const cal = S('g', {transform: 'translate(700,350)'}, room);
    S('rect', {x: 6, y: 10, width: 270, height: 262, rx: 12, fill: '#000', opacity: .25}, cal);
    S('rect', {x: 0, y: 0, width: 270, height: 262, rx: 12, fill: '#F4E6CC'}, cal);
    S('rect', {x: 0, y: 0, width: 270, height: 62, rx: 12, fill: C.terra}, cal);
    S('rect', {x: 0, y: 40, width: 270, height: 22, fill: C.terra}, cal);
    S('text', {x: 135, y: 42, 'text-anchor': 'middle', 'font-size': 30, fill: C.cream, class: 'ta'}, cal).textContent = 'இந்த வாரம்';
    S('text', {x: 135, y: 158, 'text-anchor': 'middle', 'font-size': 60, fill: '#4A2716', class: 'ta'}, cal).textContent = 'வெள்ளி';
    S('ellipse', {cx: 135, cy: 138, rx: 108, ry: 46, fill: 'none', stroke: '#D23B1F', 'stroke-width': 6, transform: 'rotate(-4 135 138)'}, cal);
    S('rect', {x: 12, y: 196, width: 246, height: 50, rx: 10, fill: '#D23B1F'}, cal);
    R.calDays = S('text', {x: 135, y: 230, 'text-anchor': 'middle', 'font-size': 26, fill: '#FFF4E0', class: 'ta'}, cal);
    S('circle', {cx: 135, cy: -6, r: 9, fill: '#C8912E'}, cal);
    R.calPoint = [700 + 135, 350 + 138];

    // ---- sofa (hook / day / forget)
    const sofa = S('g', {}, world);
    S('rect', {x: 220, y: 880, width: 640, height: 190, rx: 46, fill: '#8C3B1F'}, sofa);
    S('rect', {x: 250, y: 900, width: 280, height: 140, rx: 30, fill: '#9E4626'}, sofa);
    S('rect', {x: 550, y: 900, width: 280, height: 140, rx: 30, fill: '#9E4626'}, sofa);
    R.arun = makePerson('arun', {legs: false});
    tf(R.arun.g, 540, 790, 0.95); sofa.appendChild(R.arun.g);
    R.phone = phone(R.arun.armR.hand);
    tf(R.phone.g, 0, -4, 1, 160);
    S('rect', {x: 200, y: 1000, width: 680, height: 96, rx: 30, fill: '#7A3219'}, sofa);
    S('rect', {x: 180, y: 940, width: 84, height: 156, rx: 36, fill: '#8C3B1F'}, sofa);
    S('rect', {x: 816, y: 940, width: 84, height: 156, rx: 36, fill: '#8C3B1F'}, sofa);
    const table = S('g', {}, sofa);
    S('rect', {x: 340, y: 1040, width: 400, height: 26, rx: 10, fill: '#6A3A1C'}, table);
    S('rect', {x: 362, y: 1066, width: 18, height: 48, fill: '#4A2716'}, table);
    S('rect', {x: 700, y: 1066, width: 18, height: 48, fill: '#4A2716'}, table);
    S('rect', {x: 400, y: 1016, width: 120, height: 26, rx: 4, fill: '#F1E2C2', transform: 'rotate(-4 460 1030)'}, table);
    S('path', {d: 'M 610 996 L 646 996 L 640 1040 L 616 1040 Z', fill: '#D8D8D8'}, table);
    R.phoneGlow = S('circle', {r: 90, fill: 'url(#laptopGlow)', opacity: .5}, sofa);
    R.groups = {sofa};

    // ---- bed (night): compact so one shot holds the sleeper AND the clock
    const bed = S('g', {}, world);
    S('rect', {x: 230, y: 800, width: 52, height: 310, rx: 16, fill: C.wood}, bed);
    S('rect', {x: 260, y: 960, width: 520, height: 110, rx: 20, fill: '#EFE3CC'}, bed);
    S('rect', {x: 260, y: 1040, width: 520, height: 40, rx: 10, fill: '#5A3A22'}, bed);
    S('rect', {x: 286, y: 906, width: 170, height: 74, rx: 34, fill: '#FBF5EA'}, bed);
    R.sleeper = makeHead(LOOKS.arun, bed);
    S('path', {d: 'M 440 930 C 490 900 560 908 620 930 C 690 940 750 930 780 950 L 780 1060 L 430 1060 Z', fill: '#C96A2B'}, bed);
    for (let i = 0; i < 3; i++) S('path', {d: `M ${490 + i * 100} 925 L ${510 + i * 100} 1060`, stroke: '#E8A93B', 'stroke-width': 8, opacity: .55}, bed);
    const side = S('g', {transform: 'translate(860,960)'}, bed);
    S('rect', {x: -70, y: 0, width: 140, height: 150, rx: 10, fill: '#6A3A1C'}, side);
    R.clock = S('g', {}, side);
    S('circle', {cx: 0, cy: -52, r: 46, fill: '#E3B35A'}, R.clock);
    S('circle', {cx: 0, cy: -52, r: 36, fill: '#FFF7E4'}, R.clock);
    S('path', {d: 'M 0 -52 L 0 -76 M 0 -52 L 16 -44', stroke: '#3B2114', 'stroke-width': 5, 'stroke-linecap': 'round'}, R.clock);
    for (const sx of [-1, 1]) S('circle', {cx: 34 * sx, cy: -96, r: 15, fill: '#C8912E'}, R.clock);
    R.alarm = alertRings(bed, '#FFB34D');
    R.zzz = [0, 1, 2].map(i => {
      const z = S('text', {'font-size': 54 - i * 8, fill: '#CFE0FF', 'font-family': 'Georgia', 'font-weight': 700}, bed);
      z.textContent = 'Z';
      return z;
    });
    R.groups.bed = bed;

    // ---- desk (storm)
    const desk = S('g', {}, world);
    R.arunDesk = makePerson('arun', {legs: false});
    tf(R.arunDesk.g, 540, 800, 0.95); desk.appendChild(R.arunDesk.g);
    R.faceLight = S('circle', {cx: 540, cy: 960, r: 210, fill: 'url(#laptopGlow)', opacity: .4}, desk);
    S('rect', {x: 392, y: 852, width: 296, height: 170, rx: 14, fill: '#3A3640'}, desk);
    S('rect', {x: 392, y: 852, width: 296, height: 170, rx: 14, fill: 'none', stroke: '#5A5560', 'stroke-width': 4}, desk);
    S('circle', {cx: 540, cy: 935, r: 16, fill: '#C9C2CF', opacity: .6}, desk);
    S('rect', {x: 150, y: 1012, width: 780, height: 30, rx: 8, fill: '#7A4A26'}, desk);
    S('rect', {x: 170, y: 1042, width: 740, height: 70, fill: '#5C3418'}, desk);
    S('rect', {x: 200, y: 960, width: 70, height: 52, rx: 8, fill: '#D9D2C4'}, desk);
    R.groups.desk = desk;

    // ---- meera (morning)
    const mg = S('g', {}, world);
    R.meera = makePerson('meera');
    tf(R.meera.g, 380, 770, 0.86); mg.appendChild(R.meera.g);
    const folder = S('g', {transform: 'translate(0,6) rotate(-10)'}, R.meera.armL.hand);
    S('rect', {x: -40, y: -10, width: 80, height: 100, rx: 8, fill: C.terra}, folder);
    S('rect', {x: -32, y: 0, width: 64, height: 80, rx: 4, fill: '#F4E6CC'}, folder);
    R.arunStand = makePerson('arun');
    tf(R.arunStand.g, 815, 800, 0.76); mg.appendChild(R.arunStand.g);
    R.groups.meera = mg;

    // ---- callouts: lens on the calendar, battery alert, checklist
    R.lens = S('g', {}, kit);
    R.tether = S('line', {stroke: C.gold, 'stroke-width': 4, 'stroke-dasharray': '12 10'}, R.lens);
    R.tetherDot = S('circle', {r: 10, fill: C.gold}, R.lens);
    R.lensBody = S('g', {}, R.lens);
    S('circle', {r: 150, fill: '#F6E7C8', stroke: C.gold, 'stroke-width': 8}, R.lensBody);
    const lc = S('g', {'clip-path': 'url(#lensClip)'}, R.lensBody);
    S('rect', {x: -150, y: -150, width: 300, height: 70, fill: C.terra}, lc);
    S('text', {x: 0, y: -98, 'text-anchor': 'middle', 'font-size': 34, fill: C.cream, class: 'ta'}, lc).textContent = 'இந்த வாரம்';
    S('text', {x: 0, y: 6, 'text-anchor': 'middle', 'font-size': 64, fill: '#4A2716', class: 'ta'}, lc).textContent = 'வெள்ளி';
    S('text', {x: 0, y: 70, 'text-anchor': 'middle', 'font-size': 30, fill: '#D23B1F', class: 'ta'}, lc).textContent = 'பிரசன்டேஷன்!';
    S('line', {x1: -150, y1: 0, x2: -112, y2: 0, stroke: C.gold, 'stroke-width': 3}, R.lensBody);
    S('line', {x1: 112, y1: 0, x2: 150, y2: 0, stroke: C.gold, 'stroke-width': 3}, R.lensBody);
    S('line', {x1: 0, y1: -150, x2: 0, y2: -128, stroke: C.gold, 'stroke-width': 3}, R.lensBody);
    S('rect', {x: -18, y: 150, width: 36, height: 70, rx: 12, fill: '#8A5530', transform: 'rotate(-28)'}, R.lensBody);
    R.lensRings = rings(kit, 176);
    R.batAlert = alertRings(kit, '#FF5A3C');
    R.battery = D('div', 'battery', html,
      '<svg width="120" height="60" viewBox="0 0 120 60"><rect x="3" y="6" width="100" height="48" rx="10" fill="none" stroke="#FFE7D6" stroke-width="6"/>' +
      '<rect x="105" y="20" width="10" height="20" rx="3" fill="#FFE7D6"/><rect x="12" y="15" width="16" height="30" rx="4" fill="#FF5A3C"/></svg><b>10%</b>');
    R.checks = D('div', 'checks', html, ['திங்கள்', 'செவ்வாய்', 'புதன்', 'வியாழன்'].map(d =>
      `<div class="ck">${iconSVG('check', 44)}<span>${d}</span></div>`).join(''));
    R.ready = D('div', 'ready', html, 'ரெடி! ' + iconSVG('check', 50));
  },

  shots({scene, cue, add}) {
    add(-1, 470, 760, 1.85);                                    // hook: close on Arun, phone in hand
    const sp = cue('sparkle'); if (sp) add(sp.t - 0.15, 640, 650, 1.28, 0.8);   // pull out to the circled Friday
    const day = scene('day'); if (day) add(day.start, 565, 700, 1.22);
    const bub = cue('bubble', 'arun'); if (bub) add(bub.t - 0.3, 560, 760, 1.72);   // cut: close-up
    const night = scene('night'); if (night) add(night.start, 555, 925, 1.38);
    const al = cue('alarm'); if (al) add(al.t - 0.1, 560, 945, 1.44, 0.6);      // push in on the alarm
    const fg = scene('forget'); if (fg) add(fg.start, 640, 690, 1.3);
    const storm = scene('storm'); if (storm) add(storm.start, 600, 800, 1.2);
    const ay = cue('bubble', 'desk'); if (ay) add(ay.t - 0.12, 540, 790, 1.78);   // punch-in on "ஐயோ!"
    const mr = scene('meera'); if (mr) add(mr.start, 600, 770, 1.1);
  },

  render({t, id, sc, cam}) {
    const vis = {sofa: 0, bed: 0, desk: 0, meera: 0};
    vis[GROUP_OF[id]] = 1;
    for (const k in R.groups) op(R.groups[k], vis[k]);
    if (R.calDays.textContent !== DAYS_LEFT[id]) R.calDays.textContent = DAYS_LEFT[id];

    if (vis.sofa) {                                             // Arun on the sofa
      let st = {R: [-14, 152], L: [12, -8], mouth: 'smile', brows: 'flat', look: 0.6, tilt: -3 + Math.sin(t * 1.3) * 2, nod: Math.sin(t * 2.6) * 1.5};
      const bub = cueOf('bubble', 'arun');
      if (id === 'day' && bub && t > bub.t - 0.2) {
        const k = E.out(P(t, bub.t - 0.2, 0.3));
        st = {R: lerpArr([-14, 152], [-52, 70], k), L: lerpArr([12, -8], [52, -70], k), mouth: 'grin', brows: 'up', look: 0,
          tilt: 4 * Math.sin(t * 3), talk: t < bub.t + 1.3};
      }
      if (id === 'forget') {
        const q = cueOf('question');
        const k = E.out(P(t, sc.start, 0.35)), jolt = q && t >= q.t ? Math.max(0, 1 - P(t, q.t, 0.35)) : 0;
        st = {R: lerpArr([-14, 152], [-150, -70], k), L: [12, -8], mouth: 'o', brows: 'worry', look: -0.5, tilt: 6,
          wide: q && t >= q.t - 0.05, nod: -14 * jolt};
      }
      setPerson(R.arun, st, t);
      setPhone(R.phone, t);
      op(R.phone.g, id === 'forget' ? 0 : 1); op(R.phoneGlow, id === 'forget' ? 0 : 0.45 + 0.1 * Math.sin(t * 5));
      tf(R.phoneGlow, 520, 790);
    }
    if (vis.bed) {
      tf(R.sleeper.g, 380, 1010, 0.92, -80);
      const al = cueOf('alarm');
      const ringing = al && t >= al.t && t < al.t + al.dur;
      const mum = cueOf('bubble', 'bed');
      setHead(R.sleeper, {eyesClosed: true, mouth: ringing ? 'worry' : 'sleep', brows: ringing ? 'angry' : 'flat',
        talk: mum && t >= mum.t && t < mum.t + 1.4 ? 'mumble' : false, nod: Math.sin(t * 1.6) * 2}, t, 3);
      tf(R.clock, 0, ringing ? Math.abs(Math.sin(t * 30)) * -6 : 0, 1, ringing ? Math.sin(t * 60) * 9 : 0);
      setAlert(R.alarm, t, 860, 908, ringing ? 1 : 0, 46);
      R.zzz.forEach((z, i) => {
        const k = ((t * 0.55) + i / 3) % 1;
        z.setAttribute('x', (410 + k * 120 + i * 10).toFixed(1));
        z.setAttribute('y', (860 - k * 220).toFixed(1));
        z.setAttribute('opacity', (Math.sin(k * Math.PI) * (ringing ? 0.2 : 0.95)).toFixed(3));
      });
    }
    if (vis.desk) {
      const bub = cueOf('bubble', 'desk');
      const panic = bub && t >= bub.t - 0.1;
      setPerson(R.arunDesk, {L: panic ? [-40, -110] : [-24, -38], R: panic ? [40, 110] : [24, 38], mouth: panic ? 'open' : 'worry',
        brows: 'worry', sweat: true, wide: panic, talk: panic && t < bub.t + 0.6,
        tilt: panic ? Math.sin(t * 18) * 2 : Math.sin(t * 1.2) * 1.5}, t);
      R.faceLight.setAttribute('opacity', (0.36 + 0.08 * Math.sin(t * 7)).toFixed(3));
    }
    if (vis.meera) {
      setPerson(R.meera, {R: [-148, -24 + 14 * Math.sin(t * 6)], L: [24, -64], mouth: 'grin', brows: 'up', tilt: 3}, t);
      setPerson(R.arunStand, {L: [150, 70], R: [-10, 6], mouth: 'smile', brows: 'worry', look: -0.8, tilt: -5 + Math.sin(t * 1.5) * 2}, t);
    }

    // lens on the calendar
    const calS = toScreen(cam, R.calPoint[0], R.calPoint[1]);
    const ln = cueOf('lens');
    const lnA = ln && id === ln.scene ? win(t, ln.t, ln.t + ln.dur, 0.3, 0.3) : 0;
    const LX = 300, LY = 600;
    op(R.lens, lnA); setRings(R.lensRings, t, LX, LY, 0.9 + 0.1 * E.back(P(t, ln ? ln.t : 0, 0.4)), lnA);
    if (lnA) {
      tf(R.lensBody, LX, LY, 0.4 + 0.6 * E.back(P(t, ln.t, 0.4)), -4);
      const k = E.out(P(t, ln.t, 0.35));
      R.tether.setAttribute('x1', calS[0].toFixed(1)); R.tether.setAttribute('y1', calS[1].toFixed(1));
      R.tether.setAttribute('x2', lerp(calS[0], LX + 140, k).toFixed(1)); R.tether.setAttribute('y2', lerp(calS[1], LY - 50, k).toFixed(1));
      R.tether.setAttribute('stroke-dashoffset', (-t * 40).toFixed(1));
      tf(R.tetherDot, calS[0], calS[1]);
    }
    // battery alert
    const bt = cueOf('battery');
    const btA = bt && id === bt.scene ? win(t, bt.t, bt.t + bt.dur + 2.0, 0.2, 0.3) : 0;
    op(R.battery, btA); setAlert(R.batAlert, t, 850, 757, btA, 60);
    if (btA) css(R.battery, 0, 0, 0.7 + 0.3 * E.back(P(t, bt.t, 0.35)));
    // Meera's checklist, then "ரெடி!"
    const ck = cueOf('checks');
    const ckA = ck && id === ck.scene ? win(t, ck.t - 0.2, sc.end + 0.5, 0.25, 0.2) : 0;
    op(R.checks, ckA);
    if (ckA) [...R.checks.children].forEach((row, i) => {
      const k = E.back(P(t, ck.t + i * 0.32, 0.3));
      row.style.opacity = clamp(k).toFixed(3); row.style.transform = `translateX(${((1 - k) * -40).toFixed(1)}px) scale(${(0.8 + 0.2 * k).toFixed(3)})`;
    });
    const rdK = ck ? E.back(P(t, ck.t + 1.45, 0.35)) : 0;
    op(R.ready, ckA ? clamp(rdK) : 0); css(R.ready, 0, 0, 0.6 + 0.4 * rdK, -6);
  },
};
