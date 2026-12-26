// The people, the cats and the small things they carry in the cosy styles.
const INK = '#5a3530';

const SPRITES = new Map();
// Painted flat once, then given a one-pixel outline and kept.
function sprite(key, width, height, paint) {
  if (SPRITES.has(key)) return SPRITES.get(key);
  const el = canvas(width, height), g = el.getContext('2d', { willReadFrequently: true });
  paint(g);
  const pixels = g.getImageData(0, 0, width, height).data;
  const solid = (x, y) => x >= 0 && y >= 0 && x < width && y < height && pixels[(y * width + x) * 4 + 3] > 200;
  range(width * height).forEach(n => {
    const x = n % width, y = Math.floor(n / width);
    if (!solid(x, y) && (solid(x + 1, y) || solid(x - 1, y) || solid(x, y + 1) || solid(x, y - 1))) rect(g, INK, x, y, 1, 1);
  });
  SPRITES.set(key, el);
  return el;
}
function put(c, el, x, y, flip = false) {
  c.imageSmoothingEnabled = false;
  if (!flip) return c.drawImage(el, Math.round(x), Math.round(y));
  c.save();
  c.translate(Math.round(x) + el.width, Math.round(y));
  c.scale(-1, 1);
  c.drawImage(el, 0, 0);
  c.restore();
}
function blob(c, color, x, y, rx, ry) {
  for (let row = -ry; row <= ry; row++) {
    const half = Math.round(rx * Math.sqrt(1 - (row / (ry + .5)) ** 2));
    rect(c, color, x - half, y + row, half * 2 + 1, 1);
  }
}
function heart(c, color, x, y) {
  [[-3, -2, 3, 3], [1, -2, 3, 3], [-2, 0, 5, 2], [-1, 2, 3, 1], [0, 3, 1, 1]].forEach(([dx, dy, w, h]) => rect(c, color, x + dx, y + dy, w, h));
}
function box(c, color, x, y, w, h) {
  rect(c, INK, x - 1, y - 1, w + 2, h + 2);
  rect(c, color, x, y, w, h);
  rect(c, shade(color, 1.12), x, y, w, 2);
  rect(c, shade(color, .85), x, y + h - 1, w, 1);
}

const COATS = {
  ginger: { base: '#f6a75c', dark: '#d97f35', belly: '#fff3df' }, tuxedo: { base: '#4d4450', dark: '#352e3a', belly: '#ffffff', eye: '#ffd84d' },
  grey: { base: '#b3b8c6', dark: '#8b91a5', belly: '#f7f8fc' },
};
function catFace(g, coat, mood) {
  const eye = coat.eye || '#3a2320';
  range(3).forEach(r => [1, 8 + r].forEach(dx => rect(g, coat.base, 9 + dx, 8 - r, 3 - r, 1)));
  [2, 9].forEach(dx => rect(g, '#ff9db0', 9 + dx, 8, 1, 1));
  rect(g, coat.base, 10, 9, 10, 9);
  rect(g, coat.base, 9, 10, 12, 7);
  [[5, 0, 2, 2], [3, 0, 1, 1], [8, 0, 1, 1], [0, 4, 1, 1], [11, 4, 1, 1]].forEach(([dx, dy, w, h]) => rect(g, coat.dark, 9 + dx, 9 + dy, w, h));
  rect(g, coat.belly, 13, 15, 4, 3);
  [2, 8].forEach(dx => {
    if (mood === 'happy') return rect(g, eye, 9 + dx, 13, 2, 1);
    rect(g, eye, 9 + dx, mood === 'sad' ? 14 : 12, 2, mood === 'sad' ? 1 : 3);
    rect(g, mood === 'sad' ? '#7cc6ff' : '#fff', 9 + dx, mood === 'sad' ? 15 : 12, 1, mood === 'sad' ? 2 : 1);
  });
  rect(g, '#ff8fa3', 14, 15, 2, 1);
}
// x and y are the feet, here and below.
function cat(c, x, y, coat, t, mood) {
  const beat = Math.floor(t * 3 + x) % 2, up = mood === 'happy';
  put(c, sprite(`cat ${coat} ${beat} ${mood}`, 30, 30, g => {
    const { base, belly } = COATS[coat];
    rect(g, base, 21, 20, 3, 2);
    rect(g, base, 23, 15 + beat, 2, 6);
    rect(g, base, 10, 18, 11, 10);
    rect(g, base, 9, 22, 13, 5);
    rect(g, belly, 13, 20, 5, 7);
    [10, 18].forEach((dx, k) => {
      rect(g, base, up ? 7 + k * 15 : dx, up ? 14 - (beat + k) % 2 : 20, up ? 2 : 3, up ? 7 : 5);
      rect(g, belly, up ? 7 + k * 15 : dx, up ? 13 - (beat + k) % 2 : 26, up ? 2 : 4, 2);
    });
    rect(g, '#ffd24a', 10, 18, 11, 2);
    catFace(g, COATS[coat], mood);
  }), x - 15, y - 28 - (up ? Math.abs(Math.sin(t * 6 + x)) * 4 : 0));
}
function bossCat(c, x, y, { t, mood, pose, facing }) {
  const walks = pose === 'walk', beat = Math.floor(t * (walks ? 9 : 3)) % 2;
  const hop = mood === 'happy' ? Math.abs(Math.sin(t * 6)) * 5 : walks ? beat * 2 : 0;
  rect(c, '#5a353030', x - 16, y - 2, 32, 4);
  put(c, sprite(`boss ${beat} ${mood} ${walks}`, 50, 50, g => {
    const { base, dark, belly } = COATS.ginger;
    blob(g, base, 38, 40 - beat, 7, 3);
    blob(g, dark, 43, 37 - beat, 2, 2);
    blob(g, base, 24, 37, 14, 9);
    blob(g, belly, 24, 40, 8, 6);
    [14, 34].forEach(dx => [32, 36].forEach(dy => rect(g, dark, dx - 1, dy, 3, 2)));
    [17, 27].forEach((dx, k) => {
      const lift = (beat + k) % 2 * (walks ? 3 : 1);
      rect(g, base, dx, 38 - lift, 5, 7);
      rect(g, belly, dx, 43 - lift, 5, 3);
    });
    range(6).forEach(r => [11, 30 + r].forEach(dx => rect(g, base, dx, 14 - r, 8 - r, 1)));
    [13, 34].forEach(dx => rect(g, '#ff9db0', dx, 12, 3, 3));
    blob(g, base, 24, 21, 14, 9);
    [20, 24, 28].forEach(dx => rect(g, dark, dx - 1, 12, 2, 4));
    [10, 35].forEach(dx => rect(g, dark, dx, 21, 4, 1));
    blob(g, belly, 24, 26, 6, 4);
    [16, 29].forEach(dx => {
      if (mood === 'happy') return [[0, 20, 4], [-1, 21, 1], [4, 21, 1]].forEach(([shift, dy, w]) => rect(g, '#3a2320', dx + shift, dy, w, 1));
      rect(g, '#3a2320', dx, 19, 4, 5);
      rect(g, '#fff', dx, 19, 2, 2);
      if (mood === 'sad') rect(g, '#7cc6ff', dx + 1, 24, 2, 3);
    });
    rect(g, '#ff8fa3', 23, 23, 3, 2);
    rect(g, '#3a2320', 24, 25, 1, 2);
    [12, 34].forEach(dx => rect(g, '#ffb3b3', dx, 24, 3, 2));
    rect(g, '#f0705c', 15, 30, 19, 3);
    rect(g, '#ffd24a', 23, 31, 4, 4);
    rect(g, '#ffd24a', 19, 6, 11, 5);
    [19, 24, 28].forEach(dx => rect(g, '#ffd24a', dx, 3, 2, 3));
    rect(g, '#f0705c', 24, 8, 2, 2);
  }), x - 25, y - 46 - hop, facing < 0);
}

const SKIN = ['#ffe0c7', '#f7cba4', '#ffe9d6', '#d99a6c', '#fbd5b5'];
const HAIR = ['#6b4034', '#3d2c3a', '#c9773f', '#f0c27a', '#8a4a5e', '#4b3a62', '#a9604a'];
const SKIRTS = ['#fff1dd', '#8f6f86', '#f6d7a8', '#6f86a8', '#c98f7a'];
const HAIRDO = ['ribbon', 'long', 'buns', 'ponytail', 'short'];

function limbs(g, { pose, beat, skin, sleeve }) {
  [11, 16].forEach((x, k) => {
    const up = pose === 'walk' && beat === 1 + k * 2 ? 2 : 0;
    rect(g, skin, x, 31, 3, 5 - up);
    rect(g, '#a45a4a', x, 35 - up, 3, 2);
  });
  [8, 20].forEach((x, k) => {
    if (pose === 'cheer' || pose === 'use') {
      const y = pose === 'cheer' ? 14 : 17;
      rect(g, sleeve, x, y + 1, 2, 7);
      rect(g, skin, x, y - beat % 2, 2, 2);
    } else if (pose === 'carry') {
      rect(g, sleeve, x, 21, 2, 4);
      rect(g, skin, x + 1 - k * 3, 24, 3, 2);
    } else {
      const swing = pose === 'walk' ? (beat < 2 ? 1 : -1) * (k ? -1 : 1) : (beat + k) % 2;
      rect(g, sleeve, x, 21 + swing, 2, 5);
      rect(g, skin, x, 26 + swing, 2, 2);
    }
  });
}
function hairAndFace(g, { hairdo, hair, skin, tint, back, mood }) {
  const light = shade(hair, 1.3), dark = '#4a2b2a', side = hairdo === 'short' ? 4 : 9;
  rect(g, skin, 8, 9, 14, 11);
  rect(g, skin, 9, 8, 12, 13);
  rect(g, hair, 8, 5, 14, back ? 14 : 5);
  rect(g, hair, 7, 7, 16, back ? 11 : 4);
  rect(g, light, 11, back ? 7 : 6, 6, 1);
  if (hairdo === 'buns') [6, 19].forEach(x => { rect(g, hair, x, 2, 5, 5); rect(g, light, x + 1, 3, 2, 1); });
  if (hairdo === 'ribbon') [18, 22].forEach(x => { rect(g, tint, x, 4, 2, 3); rect(g, shade(tint, .7), 20, 5, 2, 1); });
  if (back) return;
  [7, 21].forEach(x => rect(g, hair, x, 9, 2, side));
  rect(g, hair, 10, 10, 4, 1);
  rect(g, hair, 17, 10, 3, 1);
  [10, 17].forEach((x, k) => {
    if (mood === 'happy') return [[0, 13, 3], [0, 14, 1], [2, 14, 1]].forEach(([dx, y, w]) => rect(g, dark, x + dx, y, w, 1));
    rect(g, dark, x + 1 - k, 12, 2, 3);
    rect(g, '#fff', x + 1 - k, 12, 1, 1);
    if (mood === 'sad') rect(g, '#7cc6ff', x + 1 - k, 15, 1, 2);
  });
  [9, 19].forEach(x => rect(g, '#ffa9a0', x, 16, 2, 1));
  rect(g, '#c9574f', 14, 17, mood === 'happy' ? 3 : 2, 1);
}
function mate(c, x, y, i, tint, { pose, t, facing, back, mood, apron, carry, model }) {
  const phase = t + noise(i) * 7, beat = Math.floor(phase * (pose === 'type' ? 6 : 11)) % (pose === 'type' ? 2 : 4);
  const hop = pose === 'cheer' ? Math.abs(Math.sin(phase * 6)) * 5 : pose === 'walk' ? beat % 2 : 0;
  const shown = pose === 'walk' && carry ? 'carry' : pose;
  const gear = model === 'codex' || model === 'gpt' ? model : '';
  rect(c, '#5a353030', x - 7, y - 1, 14, 2);
  put(c, sprite(`mate ${i % 35} ${tint} ${gear} ${shown} ${beat} ${back} ${mood} ${apron}`, 30, 40, g => {
    const style = { pose: shown, beat, tint, back, mood, skin: SKIN[i % 5], hair: HAIR[(i * 3 + 1) % 7], hairdo: HAIRDO[i % 5] };
    const skirt = SKIRTS[(i + 2) % 5];
    if (style.hairdo === 'long') rect(g, style.hair, 7, 14, 16, 13);
    if (style.hairdo === 'ponytail') rect(g, style.hair, 21, 10, 5, 12);
    limbs(g, { ...style, sleeve: apron ? '#f1e2cc' : shade(tint, .9) });
    rect(g, skirt, 10, 27, 10, 3);
    rect(g, skirt, 9, 29, 12, 3);
    rect(g, apron ? '#fff8ec' : tint, 10, 20, 10, 8);
    if (!back) {
      rect(g, apron ? tint : '#fff8ec', apron ? 11 : 14, apron ? 23 : 20, apron ? 8 : 2, 8);
      if (apron) rect(g, shade(tint, 1.25), 13, 25, 4, 2);
    }
    hairAndFace(g, style);
    if (gear === 'codex' && !back) {
      rect(g, '#204b49', 9, 11, 13, 4);
      rect(g, '#cbfff0', 11, 12, 9, 1);
    } else if (gear === 'gpt') {
      rect(g, tint, 11, 3, 8, 2);
      rect(g, tint, 7, 7, 3, 8);
      rect(g, tint, 20, 7, 3, 8);
    }
  }), x - 15, y - 37 - hop, facing < 0);
}

// One small thing per kind of work; r is the colour of its kind.
const ICONS = {
  read: ['.rrr.rrr.', 'rwwwrwwwr', 'rwgwrwgwr', 'rwwwrwwwr', 'rwgwrwgwr', 'rwwwrwwwr', '.rrrrrrr.'],
  write: ['.......ss', '......ss.', '.rr.rrs..', 'rrrrsrr..', 'rrrsrrr..', '.rsrrr...', '.srrr....', 's..r.....'],
  run: ['...pp....', '..pwpp...', '.ppppwp..', 'pwpppppp.', 'ppppppwp.', '.bybyby..', '.bybyby..', '..bybb...'],
  web: ['........w', '......www', '....wwwd.', '..wwwwdw.', 'wwwwwdww.', '..wwdwww.', '...ddwww.', '...d..ww.'],
  agent: ['..o...o..', '.ooo.ooo.', '.ooooooo.', '.okoooko.', 'bbbbbbbbb', 'bybbbbbyb', 'bbbbbbbbb', 'bbbbbbbbb'],
  skill: ['....y....', '...yyy...', 'yyyywyyyy', '.yywyyyy.', '..yyyyy..', '.yyy.yyy.', '.y..n..y.', '....n....'],
  mcp: ['.rrrrrrr.', 'rrr...rrr', 'rr.rrr.rr', '...rrr...', '..rrwrr..', '.rrwgwrr.', '.rrrwrrr.', '.rrrrrrr.'],
  other: ['..g..g...', '...g..g..', 'wwwwwww..', 'wpppppwww', 'wwwwwww.w', 'wwwwwwwww', '.wwwww...', 'ddddddd..'],
};
const HUES = {
  w: '#fffdf6', g: '#c9b8a8', s: '#9aa6b8', p: '#ff9db8', b: '#c98f5f', y: '#ffd24a', d: '#a9c9dd', o: '#f6a75c', k: '#3a2320', n: '#c98f5f',
};
function icon(kind, burnt) {
  return sprite(`icon ${kind} ${Boolean(burnt)}`, 11, 11, g => ICONS[KINDS[kind]].forEach((line, y) => [...line].forEach((key, x) => {
    if (key === '.') return;
    rect(g, burnt ? ((x + y) % 3 ? '#5b5458' : '#3f3a40') : key === 'r' ? COLORS[kind] : HUES[key], x + 1, y + 1, 1, 1);
  })));
}
