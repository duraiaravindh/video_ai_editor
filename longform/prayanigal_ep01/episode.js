'use strict';

const W = 1920, H = 1080;
const C = {
  ink: '#24140E', deep: '#3B2114', earth: '#8C4B28', rust: '#B4471F',
  saffron: '#E8A93B', cream: '#FFF4E0', gold: '#FFD54F',
  teal: '#326C68', field: '#82934A', sky: '#F3BE72', dusk: '#3A3150',
};
let timeline = {duration: 1, cues: []};
const clamp = (n, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, n));
const lerp = (a, b, t) => a + (b - a) * t;
const esc = value => String(value).replace(/[&<>"']/g, ch =>
  ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));

function defs(scene, t) {
  return `<defs>
    <linearGradient id="sky" x2="0" y2="1">
      <stop stop-color="${scene === 4 ? '#F08C58' : scene === 5 ? '#3A3150' : '#F6D38A'}"/>
      <stop offset="1" stop-color="${scene === 4 ? '#D95635' : scene === 5 ? '#876080' : '#EBA66B'}"/>
    </linearGradient>
    <linearGradient id="road" x2="0" y2="1">
      <stop stop-color="#B8864D"/><stop offset="1" stop-color="#704128"/>
    </linearGradient>
    <linearGradient id="robe" x2="1" y2="1">
      <stop stop-color="#F4B642"/><stop offset="1" stop-color="#B95B24"/>
    </linearGradient>
    <linearGradient id="wall" x2="0" y2="1">
      <stop stop-color="#B38363"/><stop offset="1" stop-color="#60413E"/>
    </linearGradient>
    <radialGradient id="sun">
      <stop stop-color="#FFF1B2" stop-opacity=".9"/><stop offset="1" stop-color="#FFF1B2" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft-shadow" x="-30%" y="-30%" width="160%" height="170%">
      <feGaussianBlur stdDeviation="11"/>
    </filter>
  </defs>`;
}

function cloud(x, y, s, opacity = .6) {
  return `<g transform="translate(${x} ${y}) scale(${s})" fill="#FFF2D1" opacity="${opacity}">
    <ellipse cx="0" cy="0" rx="88" ry="22"/><circle cx="-38" cy="-13" r="28"/>
    <circle cx="0" cy="-27" r="38"/><circle cx="38" cy="-12" r="27"/>
  </g>`;
}

function tree(x, ground, scale = 1, tint = '#516044') {
  return `<g transform="translate(${x} ${ground}) scale(${scale})">
    <path d="M-18 0 Q-8-120 -25-255 L20-255 Q4-115 30 0Z" fill="#67402A"/>
    <path d="M0-202 Q-90-280 -120-350 M8-216 Q100-280 132-355 M0-240 Q-45-340-40-390"
      fill="none" stroke="#67402A" stroke-width="20" stroke-linecap="round"/>
    <g fill="${tint}" stroke="#3F4A35" stroke-width="5">
      <ellipse cx="-93" cy="-345" rx="86" ry="54"/><ellipse cx="-20" cy="-394" rx="91" ry="60"/>
      <ellipse cx="72" cy="-363" rx="98" ry="58"/><ellipse cx="6" cy="-326" rx="110" ry="60"/>
    </g>
  </g>`;
}

function bush(x, y, s, color = '#56633A') {
  return `<g transform="translate(${x} ${y}) scale(${s})" fill="${color}" stroke="#3C4B33" stroke-width="4">
    <circle cx="-45" cy="0" r="42"/><circle cx="0" cy="-23" r="55"/><circle cx="48" cy="2" r="40"/>
    <path d="M-65 25 Q0 5 70 27 L70 55 L-65 55Z" stroke="none"/>
  </g>`;
}

function petals(x, y, seed, color = '#F9E8D0') {
  let out = '';
  for (let i = 0; i < 7; i++) {
    const px = x + Math.sin(seed + i * 2.2) * 55;
    const py = y + ((seed * 21 + i * 47) % 70);
    out += `<ellipse cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" rx="7" ry="13"
      fill="${color}" opacity=".8" transform="rotate(${i * 34} ${px.toFixed(1)} ${py.toFixed(1)})"/>`;
  }
  return out;
}

function person(x, y, scale, kind, pose, t, salt = 0) {
  const young = kind === 'paranjothi';
  const resting = pose === 'rest';
  const skin = young ? '#B97A4F' : '#A86F45';
  const shirt = young ? '#E6C894' : 'url(#robe)';
  const trim = young ? '#A84B32' : '#F5CF69';
  const hair = young ? '#211713' : '#38241A';
  const bob = Math.sin(t * 1.8 + salt) * 3;
  const arm = pose === 'point' ? -44 : pose === 'raise' || pose === 'startled' ? -72 :
    pose === 'walk' ? Math.sin(t * 4 + salt) * 20 : 6;
  const face = pose === 'startled' ? 'M-14-356 Q0-370 14-356' : 'M-13-355 Q0-343 13-355';
  const eyes = resting
    ? `<path d="M-26-392 Q-15-384-5-392 M8-392 Q18-384 28-392" fill="none" stroke="#24140E" stroke-width="6" stroke-linecap="round"/>`
    : `<circle cx="-14" cy="-391" r="${pose === 'startled' ? 7 : 5}" fill="#24140E"/>
       <circle cx="18" cy="-391" r="${pose === 'startled' ? 7 : 5}" fill="#24140E"/>`;
  const spear = young
    ? `<g transform="translate(88 -70) rotate(${pose === 'walk' ? -12 : -3})">
        <path d="M0 0 L3-390" stroke="#6B4327" stroke-width="11" stroke-linecap="round"/>
        <path d="M3-390 L-15-354 L3-365 L20-353Z" fill="#D6D1C2" stroke="#53483D" stroke-width="4"/>
      </g>` : '';
  const robeDetail = young
    ? `<path d="M-53-250 Q0-214 55-250 M-50-177 L50-177" fill="none" stroke="${trim}" stroke-width="11"/>`
    : `<path d="M-58-280 Q0-230 63-267 L48-159 Q0-131-52-161Z" fill="${trim}" opacity=".65"/>
       <path d="M-58-278 Q-7-239 56-274" fill="none" stroke="#8F461F" stroke-width="8"/>`;

  const transform = resting
    ? `translate(${x} ${y + bob}) rotate(88) scale(${scale})`
    : `translate(${x} ${y + bob}) scale(${scale})`;
  return `<g transform="${transform}">
    <ellipse cx="0" cy="-4" rx="96" ry="20" fill="#24140E" opacity=".22" filter="url(#soft-shadow)"/>
    <g fill="${young ? '#4C3829' : '#5D3827'}">
      <path d="M-47-145 L-44-35 L-7-35 L-8-151Z"/><path d="M8-151 L8-35 L47-35 L48-145Z"/>
    </g>
    <path d="M-54-43 Q-75-22-87-10 Q-68 5-28-3 L-20-32Z M22-32 L28-3 Q68 5 87-10 Q75-22 54-43Z"
      fill="${young ? '#EEE0C4' : '#D8CBB3'}"/>
    <path d="M-62-327 Q-82-307-78-255 L-68-143 Q0-120 68-143 L78-255 Q82-307 62-327Z"
      fill="${shirt}" stroke="#54311F" stroke-width="9" stroke-linejoin="round"/>
    ${robeDetail}
    <path d="M-67-296 Q-111-274-112-221 L-96-192 L-64-223 M67-296 Q111-274 112-221 L96-192 L64-223"
      fill="${shirt}" stroke="#54311F" stroke-width="9" stroke-linejoin="round"/>
    <g transform="translate(0 ${arm})">
      <path d="M-106-228 Q-126-177-111-124" fill="none" stroke="${skin}" stroke-width="25" stroke-linecap="round"/>
      <circle cx="-111" cy="-120" r="17" fill="${skin}"/>
    </g>
    <g transform="translate(0 ${pose === 'point' ? -42 : pose === 'raise' ? -73 : 0})">
      <path d="M106-228 Q128-178 111-124" fill="none" stroke="${skin}" stroke-width="25" stroke-linecap="round"/>
      <circle cx="111" cy="-120" r="17" fill="${skin}"/>
    </g>
    ${spear}
    <path d="M-46-407 Q-52-379-43-350 Q-33-329 0-327 Q33-329 43-350 Q52-379 46-407 Q34-449 0-447 Q-34-449-46-407Z"
      fill="${skin}" stroke="#54311F" stroke-width="7"/>
    ${young
      ? `<path d="M-48-413 Q-49-469 0-468 Q42-469 48-424 L36-406 Q26-432 2-429 Q-23-436-40-407Z"
          fill="${hair}" stroke="#24140E" stroke-width="5"/>
         <path d="M-30-475 Q5-499 32-473" fill="none" stroke="#8C4B28" stroke-width="15" stroke-linecap="round"/>`
      : `<path d="M-43-422 Q-45-466 0-468 Q46-465 43-422" fill="${hair}" stroke="#24140E" stroke-width="5"/>
         <path d="M-18-473 Q0-487 18-473" fill="none" stroke="#E8A93B" stroke-width="8"/>`}
    <path d="M-25-397 Q-12-404-2-396 M6-396 Q18-404 29-397" fill="none" stroke="#24140E" stroke-width="7" stroke-linecap="round"/>
    ${eyes}
    <path d="M0-384 L-5-365 L4-363" fill="none" stroke="#7A4A2C" stroke-width="5" stroke-linecap="round"/>
    <path d="${face}" fill="none" stroke="#5B2C20" stroke-width="6" stroke-linecap="round"/>
    <path d="M-38-336 Q0-320 38-336" fill="none" stroke="${trim}" stroke-width="7" opacity=".8"/>
  </g>`;
}

function cobra(x, y, scale = 1, t = 0, raised = false) {
  const wiggle = Math.sin(t * 2.3) * 12;
  return `<g transform="translate(${x} ${y}) scale(${scale})">
    <path d="${raised
      ? `M0 0 Q${-24 + wiggle}-45 0-85 Q34-125 2-160`
      : `M-95 0 Q-48 ${-26 + wiggle} 0 2 Q40 28 90-8`}"
      fill="none" stroke="#42543B" stroke-width="24" stroke-linecap="round"/>
    <path d="${raised ? 'M-18-161 Q0-190 24-164 Q10-143 0-143Z' : 'M70-20 Q103-43 119-16 Q106 4 87 5Z'}"
      fill="#60734B" stroke="#273A2B" stroke-width="6"/>
    <circle cx="${raised ? 8 : 108}" cy="${raised ? -165 : -18}" r="5" fill="#24140E"/>
  </g>`;
}

function roadBackground(t, scene) {
  const sunX = scene === 4 ? 1510 : 1510;
  return `<rect width="${W}" height="${H}" fill="url(#sky)"/>
    ${cloud(330 + Math.sin(t * .03) * 20, 190, 1.1, .52)}
    ${cloud(1040 - Math.sin(t * .02) * 18, 245, .8, .42)}
    <circle cx="${sunX}" cy="${scene === 4 ? 540 : 260}" r="180" fill="url(#sun)"/>
    <circle cx="${sunX}" cy="${scene === 4 ? 540 : 260}" r="${scene === 4 ? 76 : 55}" fill="${scene === 4 ? '#F6BD69' : '#FFF0BA'}"/>
    <path d="M0 570 Q290 480 530 557 T1010 542 T1500 558 T1920 520 L1920 1080 L0 1080Z" fill="#64704B"/>
    <path d="M0 676 Q260 624 480 663 T910 649 T1430 675 T1920 640 L1920 1080 L0 1080Z" fill="#45563D"/>
    ${tree(170, 755, 1.18, '#49563B')}${tree(500, 720, .78, '#586545')}
    ${tree(1745, 720, 1.02, '#4D5C40')}${bush(890, 760, 1.1)}${bush(1330, 750, .8, '#5C6C42')}
    <path d="M620 654 Q950 700 1180 633 Q1510 575 1920 608 L1920 1080 L530 1080Z" fill="url(#road)"/>
    <path d="M0 836 Q360 760 690 840 L580 1080 L0 1080Z" fill="#657346"/>
    <path d="M0 1044 Q510 972 930 1049 T1920 1018" fill="none" stroke="#D09B58" stroke-width="8" opacity=".48"/>`;
}

function paddyBackground(t) {
  let stalks = '';
  for (let i = 0; i < 34; i++) {
    const x = i * 65 - 40;
    const sway = Math.sin(t * 1.2 + i) * 9;
    stalks += `<g transform="translate(${x} 710) rotate(${sway})">
      <path d="M0 330 Q14 120 0 0" fill="none" stroke="#576B37" stroke-width="8"/>
      <path d="M0 26 Q-35 2 -33-35 M0 40 Q38 8 40-28 M0 9 Q8-28-2-58"
        fill="none" stroke="#D4AE50" stroke-width="11" stroke-linecap="round"/>
    </g>`;
  }
  return `<rect width="${W}" height="${H}" fill="url(#sky)"/>
    ${cloud(370 + Math.sin(t * .025) * 18, 190, 1.1, .52)}
    <path d="M0 470 Q270 400 520 470 T1030 446 T1540 462 T1920 430 L1920 760 L0 760Z" fill="#879760"/>
    <rect y="510" width="${W}" height="570" fill="#B6944E"/>
    <path d="M0 770 Q360 735 720 790 T1440 760 T1920 790 L1920 1080 L0 1080Z" fill="#765137"/>
    <path d="M0 600 Q450 570 820 620 T1500 590 T1920 620" fill="none" stroke="#D2AA55" stroke-width="12"/>
    ${stalks}
    ${flowerGarden(1280, 720, t)}
    ${cart(350 + Math.sin(t * .25) * 18, 800, .72)}${cart(760, 830, .55)}
    <path d="M0 850 Q260 790 470 850 L430 1080 L0 1080Z" fill="#5D6A3F"/>
    <path d="M1100 870 Q1440 800 1920 870 L1920 1080 L1020 1080Z" fill="#49603F"/>`;
}

function flowerGarden(x, y, t) {
  let out = `<path d="M${x - 130} ${y} Q${x} ${y - 85} ${x + 250} ${y + 10} L${x + 260} 1080 L${x - 160} 1080Z"
    fill="#466344"/>`;
  for (let i = 0; i < 20; i++) {
    const px = x - 100 + i * 18;
    const py = y + (i % 5) * 38 + Math.sin(t + i) * 4;
    const color = i % 3 === 0 ? '#F6E8D5' : i % 3 === 1 ? '#E8A93B' : '#F3C1BA';
    out += `<g transform="translate(${px} ${py})">
      <path d="M0 4 Q${(i % 2 ? 10 : -10)}-44 0-80" stroke="#6F8745" stroke-width="5" fill="none"/>
      <circle cy="-82" r="11" fill="${color}"/><circle cx="-10" cy="-82" r="8" fill="${color}"/>
      <circle cx="10" cy="-82" r="8" fill="${color}"/><circle cy="-92" r="8" fill="${color}"/>
      <circle cy="-72" r="8" fill="${color}"/><circle cy="-82" r="4" fill="#B96A34"/>
    </g>`;
  }
  return out;
}

function cart(x, y, scale) {
  return `<g transform="translate(${x} ${y}) scale(${scale})">
    <path d="M-110-80 L95-80 L135-20 L-70-20Z" fill="#9A6436" stroke="#4E3322" stroke-width="10"/>
    <path d="M-96-90 Q-70-145-26-96 Q16-151 50-92 Q90-138 108-87Z" fill="#C5A66A" stroke="#705136" stroke-width="8"/>
    <path d="M-75-20 L-125 15 M80-20 L125 15" stroke="#5B3D25" stroke-width="10"/>
    <circle cx="-55" cy="28" r="29" fill="#D1A258" stroke="#52361F" stroke-width="9"/>
    <circle cx="86" cy="28" r="29" fill="#D1A258" stroke="#52361F" stroke-width="9"/>
    <path d="M-55 0V56 M-83 28H-27 M86 0V56 M58 28H114" stroke="#654423" stroke-width="5"/>
  </g>`;
}

function gateBackground(t) {
  let stones = '';
  for (let row = 0; row < 5; row++) {
    const y = 410 + row * 95;
    for (let col = 0; col < 12; col++) {
      const x = col * 170 - (row % 2) * 65;
      stones += `<rect x="${x}" y="${y}" width="158" height="82" rx="7" fill="${row % 2 ? '#9D755D' : '#B58A6D'}"
        stroke="#705246" stroke-width="5"/>`;
    }
  }
  return `<rect width="${W}" height="${H}" fill="url(#sky)"/>
    <circle cx="1530" cy="270" r="115" fill="url(#sun)"/>
    <path d="M0 700 Q360 590 720 670 T1440 650 T1920 680 L1920 1080 L0 1080Z" fill="#302C3A"/>
    <path d="M110 550 L110 350 L300 200 L490 350 L490 550Z" fill="url(#wall)" stroke="#4D3734" stroke-width="12"/>
    <path d="M1430 550 L1430 350 L1620 200 L1810 350 L1810 550Z" fill="url(#wall)" stroke="#4D3734" stroke-width="12"/>
    <path d="M0 530 L1920 530 L1920 1080 L0 1080Z" fill="url(#wall)" stroke="#4D3734" stroke-width="14"/>
    ${stones}
    <path d="M720 1080 L720 782 Q720 690 815 690 L1105 690 Q1200 690 1200 782 L1200 1080Z"
      fill="#2B1D1D" stroke="#E0B477" stroke-width="18"/>
    <path d="M820 1080 L820 855 Q820 810 865 810 L1055 810 Q1100 810 1100 855 L1100 1080Z"
      fill="#6A4538" stroke="#D09A58" stroke-width="12"/>
    <path d="M960 816 L960 1080" stroke="#3B261F" stroke-width="10"/>
    <circle cx="930" cy="940" r="8" fill="#F4C86A"/><circle cx="990" cy="940" r="8" fill="#F4C86A"/>
    <path d="M0 1000 Q600 960 1920 1000 L1920 1080 L0 1080Z" fill="#4B3A35"/>`;
}

function sceneArt(scene, t, shot) {
  let out = '';
  if (scene === 3) {
    out = paddyBackground(t);
  } else if (scene === 5) {
    out = gateBackground(t);
  } else {
    out = roadBackground(t, scene);
  }

  if (scene === 1) {
    const startled = shot >= 2;
    out += `<path d="M0 770 Q280 692 560 760" fill="none" stroke="#2B241D" stroke-width="80" opacity=".16"/>`;
    out += person(startled ? 880 : 760, 930, .86, 'paranjothi', startled ? 'startled' : 'rest', t, 1);
    out += person(1330 - Math.min(shot, 2) * 40, 930, .98, 'naganandi', shot >= 2 ? 'raise' : 'walk', t, 2);
    if (shot >= 1) out += cobra(1430, 595 + Math.sin(t * 1.8) * 8, .85, t, true);
    out += `<path d="M1280 600 Q1490 470 1600 595" fill="none" stroke="#24140E" stroke-width="9" opacity="${shot >= 1 ? .35 : 0}"/>`;
  } else if (scene === 2) {
    out += person(770 - shot * 18, 930, .9, 'paranjothi', shot < 2 ? 'point' : 'walk', t, 3);
    out += person(1150 + shot * 12, 930, 1.0, 'naganandi', shot < 2 ? 'raise' : 'walk', t, 4);
    out += cobra(1050 + Math.sin(t * 1.6) * 40, 860, .55, t, shot < 2);
    out += `<path d="M${810 + shot * 22} 955 Q900 870 1010 930" fill="none" stroke="#F2D18A" stroke-width="8" stroke-dasharray="14 22" opacity=".68"/>`;
  } else if (scene === 3) {
    out += cart(440 + Math.sin(t * .22) * 30, 850, .68);
    out += person(810, 930, .78, 'paranjothi', shot < 2 ? 'point' : 'startled', t, 5);
    out += person(1090, 930, .82, 'naganandi', shot < 2 ? 'walk' : 'point', t, 6);
    const snakeX = 1290 + (shot >= 2 ? Math.sin(t * 3) * 115 : 0);
    out += cobra(snakeX, 935, .88, t, false);
    out += petals(1400, 700, t, '#FFF0D7');
  } else if (scene === 4) {
    out += `<path d="M0 845 Q440 760 880 858 T1920 820 L1920 1080 L0 1080Z" fill="#9E3F37" opacity="${shot >= 4 ? .8 : .24}"/>`;
    out += `<path d="M0 914 Q420 840 860 910 T1920 875" fill="none" stroke="#E99057" stroke-width="22" opacity="${shot >= 4 ? .9 : .28}"/>`;
    out += person(760, 930, .88, 'paranjothi', shot < 2 ? 'walk' : 'point', t, 7);
    out += person(1170, 930, .98, 'naganandi', shot >= 4 ? 'raise' : 'point', t, 8);
    if (shot >= 4) out += `<path d="M1340 340 L1420 555 L1520 420 L1600 615" fill="none" stroke="#B4471F" stroke-width="15" opacity=".55"/>`;
  } else if (scene === 5) {
    out += `<g transform="translate(540 965) scale(.67)">
      <path d="M0-440 Q-54-410-50-330 Q-44-270 0-252 Q48-270 52-330 Q56-410 0-440Z"
        fill="#A87958" stroke="#49352F" stroke-width="10"/>
      <path d="M-48-360 Q0-395 48-360 L74-110 L-70-110Z" fill="#E5D7BF" stroke="#59433B" stroke-width="10"/>
      <path d="M-80-110 L80-110 L100 0 L-100 0Z" fill="#D4C0A2"/>
    </g>`;
    out += person(840, 940, .67, 'paranjothi', 'walk', t, 9);
    out += person(1060, 940, .75, 'naganandi', 'walk', t, 10);
    out += `<path d="M820 840 Q980 742 1180 840" fill="none" stroke="#F1C06A" stroke-width="10"
      stroke-dasharray="22 14" opacity="${shot > 0 ? .8 : .3}"/>`;
    out += `<circle cx="890" cy="742" r="18" fill="#F8B84D" opacity=".8"/>
      <circle cx="1030" cy="700" r="16" fill="#F8B84D" opacity=".68"/>`;
  }

  const cameraX = (shot % 3 - 1) * 36;
  const zoom = 1 + (shot % 2) * .018 + Math.sin(t * .17) * .004;
  return `<g transform="translate(${(1 - zoom) * W / 2 + cameraX} ${(1 - zoom) * H / 2}) scale(${zoom})">${out}</g>
    <g opacity=".18">${petals(230 + (t * 13) % 1400, 180 + (t * 9) % 550, t, '#FFF4E0')}</g>`;
}

function cueAt(t) {
  return timeline.cues.find(cue => t >= cue.start && t < cue.end) || null;
}

window.init = data => {
  timeline = data || timeline;
  window.__ready = true;
};

window.renderAt = t => {
  const cue = cueAt(t);
  let previous = null;
  for (const candidate of timeline.cues) {
    if (candidate.start > t) break;
    previous = candidate;
  }
  const current = cue || previous || timeline.cues[0] || {scene: 1, shot: 0};
  const scene = Number(current.scene || 1);
  const art = document.getElementById('art');
  art.innerHTML = defs(scene, t) + sceneArt(scene, t, Number(current.shot || 0));
  const caption = document.getElementById('caption');
  caption.textContent = cue && cue.english ? cue.english : '';
  caption.style.display = cue && cue.english ? 'flex' : 'none';
  const fade = document.getElementById('fade');
  const edge = Math.min(t, Math.max(0, timeline.duration - t));
  fade.style.opacity = String(1 - clamp(edge / 1.4));
};
