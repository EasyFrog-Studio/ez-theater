// The house's people: eight ways of working, each with its own outline, tool and glass window.
const PEACH = '#ffb9a0', LAVENDER = '#c9b3ff', GLASS = ['#ffd9c7', '#fff0cf', '#e4d9ff', '#ffd6e6', '#d6f0ff'];
const CODE = ['#ff8f7a', '#9b7bf0', '#ffb93d', '#56b98a', '#f078b0', '#4fa8e0'];

// Coloured light for a bright room: laid over the scene, where added light would only turn white.
const auras = new Map();
function aura(c, x, y, radius, color, alpha) {
  if (alpha <= 0) return;
  if (!auras.has(color)) {
    const el = canvas(64, 64), g = el.getContext('2d'), fade = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    [[0, 'e0'], [.5, '70'], [1, '00']].forEach(([at, strength]) => fade.addColorStop(at, color + strength));
    g.fillStyle = fade;
    g.fillRect(0, 0, 64, 64);
    auras.set(color, el);
  }
  const before = c.globalAlpha;
  c.globalAlpha = Math.min(1, alpha);
  c.drawImage(auras.get(color), x - radius, y - radius, radius * 2, radius * 2);
  c.globalAlpha = before;
}
// The shared names and icons belong to a home with a sewing corner and a kitchen; this one is an office.
Object.entries({ write: '編輯', run: '測試員', web: '查詢員', other: '總務' }).forEach(([kind, name]) => { TOOLBOX[kind].name = name; });
ACTORS.filter(actor => actor.role === 'tool').forEach(actor => { actor.name = TOOLS[actor.kind].name; });
const HOUSE_MIXED = TEAM.some(actor => actor.model === 'codex' || actor.model === 'gpt');
if (HOUSE_MIXED) ACTORS[0].name = `${SHOW.leader} 店長`;
Object.assign(ICONS, {
  write: ['.......rr', '......yrr', '.....yyy.', '....yyy..', '...yyy...', '..yyy....', '.nyy.....', '.nn......'],
  run: ['rrrrrrrrr', 'rkkkkkkkr', 'rkykkkkkr', 'rkkykkkkr', 'rkykkkkkr', 'rkkkkyykr', 'rkkkkkkkr', 'rrrrrrrrr'],
});
function strut(g, color, [x0, y0], [x1, y1], from, to) {
  const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), 1);
  range(n + 1).filter(k => k / n >= from && k / n <= to).forEach(k => rect(g, color, x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, 3, 3));
}
// Hands are measured from the middle of the chest, forward being right.
const HANDS = {
  read: [[[9, -2], [9, 1]], [[9, -2], [6, -7]]], write: [[[13, 1], [11, -2]], [[11, -1], [13, 2]]], run: [[[-7, 5], [13, -15]], [[-7, 5], [14, -2]]],
  web: [[[-16, -10], [16, -7]], [[-15, -5], [17, -12]]], skill: [[[-12, 2], [3, -25]], [[-13, -1], [3, -26]]], mcp: [[[-6, -9], [13, 0]], [[-6, -9], [12, -3]]],
  other: [[[6, 1], [9, -1]], [[6, 1], [10, 2]]], agent: [[[-6, 5], [15, -10]], [[-6, 5], [15, -14]]], wait: [[[4, 3], [6, -5]], [[4, 3], [6, -4]]],
  rest: [[[4, 4], [8, 2]], [[4, 4], [7, -1]]], cheer: [[[-11, -17], [12, -19]], [[-13, -14], [13, -16]]], shock: [[[-7, -6], [7, -6]], [[-8, -5], [8, -7]]], walk: [[[-7, 5], [7, 3]], [[7, 3], [-7, 5]]],
};
const SITS = new Set(['write', 'mcp', 'rest']);
function worker(c, x, y, { i, tint, model }, { act, frame, facing, mood }) {
  const gear = model === 'codex' || model === 'gpt' ? model : '';
  const sits = SITS.has(act), low = sits ? 4 : 0;
  put(c, sprite(`worker ${i % 35} ${tint} ${gear} ${act} ${frame} ${mood}`, 60, 68, g => {
    const skin = SKIN[i % 5], hair = HAIR[(i * 3 + 1) % 7], hairdo = HAIRDO[i % 5], skirt = SKIRTS[(i + 2) % 5], sleeve = shade(tint, .88), turned = act === 'cheer' || act === 'web' ? 0 : 2;
    g.save();
    g.translate(15, 27 + low);
    if (hairdo === 'long') rect(g, hair, 6, 14, 15 - turned, 13);
    if (hairdo === 'ponytail') rect(g, hair, 3 - frame, 10, 5, 13);
    if (sits) {
      [27, 29].forEach((top, k) => { rect(g, skin, 12, top, 11 - k * 2, 3); rect(g, skin, 20 - k * 2, top + 1, 3, 5); rect(g, '#a45a4a', 20 - k * 2, 32, 5, 2); });
    } else {
      const spread = act === 'web' || act === 'skill' || act === 'run' ? 3 : 0, stride = act === 'walk' ? frame * 6 - 3 : 0;
      [[11 - spread - stride, 0], [16 + spread + stride, 1]].forEach(([left, k]) => { strut(g, skin, [11 + k * 5, 29], [left, 33], 0, 1); rect(g, '#a45a4a', left, 35, 4, 2); });
    }
    const [back, front] = HANDS[act][frame].map(([dx, dy]) => [14 + dx, 22 + dy]);
    strut(g, sleeve, [9, 21], back, 0, .62);
    strut(g, skin, [9, 21], back, .62, 1);
    rect(g, skirt, 9, 27, 12, 4);
    rect(g, tint, 10, 20, 10, 8);
    rect(g, '#fff8ec', 14 + turned, 20, 2, 8);
    hairAndFace(g, { hairdo, hair, skin, tint, back: false, mood });
    if (turned) {
      rect(g, skin, 9, 11, 12, 7);
      rect(g, hair, 7, 9, 5, 9);
      [13, 19].forEach(left => {
        if (mood === 'happy') return rect(g, '#4a2b2a', left, 13, 3, 1);
        rect(g, '#4a2b2a', left, 12, 2, 3);
        rect(g, '#fff', left, 12, 1, 1);
      });
      rect(g, '#ffa9a0', 14, 16, 2, 1);
      rect(g, '#c9574f', 17, 17, 2, act === 'shock' ? 2 : 1);
    }
    if (gear === 'codex') {
      rect(g, '#204b49', 10, 11, 12, 5);
      rect(g, '#cbfff0', 12, 12, 8, 2);
      rect(g, tint, 8, 11, 2, 6);
    } else if (gear === 'gpt') {
      rect(g, tint, 11, 3, 8, 2);
      rect(g, tint, 8, 6, 3, 9);
      rect(g, tint, 19, 6, 3, 9);
      rect(g, '#e4e7ff', 20, 8, 2, 5);
    }
    strut(g, sleeve, [18, 21], front, 0, .62);
    strut(g, skin, [18, 21], front, .62, 1);
    if (act === 'mcp') { rect(g, '#6b7fe6', 7, 3, 16, 2); rect(g, '#6b7fe6', 5, 9, 4, 7); rect(g, '#6b7fe6', 10, 17, 6, 1); rect(g, '#ffd24a', 15, 17, 2, 2); }
    g.restore();
  }), x - (facing < 0 ? 31 : 29), y - 64, facing < 0);
}

function pane(c, x, y, w, h, tone, alpha = 1) {
  if (w < 4 || h < 4) return;
  const before = c.globalAlpha;
  c.globalAlpha = before * alpha * .84;
  rect(c, GLASS[tone % 5], x + 1, y, w - 2, h);
  rect(c, GLASS[tone % 5], x, y + 1, w, h - 2);
  c.globalAlpha = before * alpha;
  rect(c, '#ffffff', x + 1, y, w - 2, 1);
  rect(c, '#ffffff', x, y + 1, 1, h - 2);
  rect(c, [PEACH, '#ffd27a', LAVENDER, '#ff9dc4', '#8ecbe8'][tone % 5], x + 1, y + 1, w - 2, 3);
  range(3).forEach(i => rect(c, '#fff', x + 3 + i * 3, y + 2, 1, 1));
  c.globalAlpha = before;
}
function codeLines(c, x, y, w, rows, scroll, step = 3) {
  range(rows).forEach(r => {
    const n = r + Math.floor(scroll), indent = noise(n * 3) * 3 | 0, first = 3 + noise(n) * w * .4;
    rect(c, CODE[n % 6], x + indent * 2, y + r * step, Math.min(w, first), 1);
    if (noise(n + 9) > .3) rect(c, CODE[(n * 5 + 2) % 6], x + indent * 2 + first + 2, y + r * step, Math.max(1, Math.min(noise(n + 5) * w * .5, w - first - indent * 2 - 2)), 1);
  });
}
function ringOf(c, x, y, r, u, color, dots = 28) {
  range(dots).forEach(i => { const a = i / dots * Math.PI * 2 - Math.PI / 2; rect(c, i / dots <= u ? color : '#ffffff', x + Math.cos(a) * r, y + Math.sin(a) * r, i / dots <= u ? 2 : 1, i / dots <= u ? 2 : 1); });
}

// Panes float above and behind the writer, so the big screen stays in sight.
const PANES = CROWD ? [[-20, 66, 34, 24, 0]] : [[-34, 92, 54, 40, 0], [-68, 80, 32, 26, 2], [-58, 52, 24, 17, 1]];
const INSIDE = [136, 632], RING = CROWD ? 12 : 19, GLOBE = CROWD ? 11 : 16;
// u runs from 0 to 1 over the job, s is seconds since it began, side is where the person faces.
const ACTS = {
  read: (c, x, y, u, s, side) => {
    box(c, '#ffd977', x + side * 8 - 8, y - 20, 17, 9);
    rect(c, '#fffdf4', x + side * 8 - 6, y - 19, 13, 6);
    codeLines(c, x + side * 8 - 5, y - 18, 10, 2, s * 14);
    range(9).forEach(i => {
      const a = i / 9 * Math.PI * 2 + s * 2.6, reach = 25 * Math.min(1, s * 3), px = x + Math.cos(a) * reach, py = y - 30 + Math.sin(a) * reach * .62;
      rect(c, INK, px - 4, py - 5, 9, 11);
      rect(c, i % 3 ? '#fffdf4' : '#ffe9b8', px - 3, py - 4, 7, 9);
      range(3).forEach(r => rect(c, CODE[(i + r) % 6], px - 2, py - 2 + r * 2, 5 - r, 1));
    });
  },
  write: (c, x, y, u, s, side) => {
    const open = Math.min(1, s * 4);
    aura(c, x - side * 12, y - 60, CROWD ? 24 : 46, '#ffd0b8', .5);
    PANES.forEach(([dx, up, w, h, tone], k) => {
      const wide = Math.round(w * open), left = clamp(x + side * (dx + w / 2) - wide / 2, INSIDE[0], INSIDE[1] - wide), top = y - up + Math.round(Math.sin(s * 2 + k));
      pane(c, left, top, wide, h, tone);
      if (open === 1) codeLines(c, left + 3, top + 6, w - 7, Math.floor((h - 7) / 3), s * 16 + k * 20);
    });
    range(4).forEach(i => { const k = (s * 2.6 + i / 4) % 1; spark(c, CODE[i], x + side * (17 + i * 2), y - 20 - k * 16, i % 2); });
  },
  run: (c, x, y, u, s, side, failed) => {
    const cx = x + side * 25, done = u > .86 && !failed;
    aura(c, cx, y - 29 - RING, RING + 12 + u * 12, done ? '#8ff0b0' : '#ffd977', .3 + u * .45);
    ringOf(c, cx, y - 29 - RING, RING, failed ? u * .8 : u, done ? '#4cae6c' : failed && u > .7 ? '#e8503f' : '#ffab3d');
    ringOf(c, cx, y - 29 - RING, RING - 5, (s * .9) % 1, '#ff9dc4', 16);
    range(5).forEach(i => rect(c, u * (failed ? .7 : 1) > (i + .6) / 5.4 ? '#58c97b' : '#fff1dc', cx - 9 + i * 4, y - 23, 3, 3));
    rect(c, '#d9f7e2', cx - 11, y - 16 + Math.floor(s * 18) % 9, 22, 1);
    if (done) { strut(c, '#2f8f52', [cx - 7, y - 30 - RING], [cx - 2, y - 25 - RING], 0, 1); strut(c, '#2f8f52', [cx - 2, y - 25 - RING], [cx + 7, y - 35 - RING], 0, 1); }
    else range(3).forEach(i => rect(c, '#e8743f', cx - 5 + i * 4, y - 27 - RING - Math.abs(Math.sin(s * 9 + i)) * 5, 2, 2 + Math.abs(Math.sin(s * 9 + i)) * 5));
  },
  web: (c, x, y, u, s) => range(CROWD ? 3 : 5).map(i => (CROWD ? i * 2 : i)).forEach(i => {
    const arrive = ease(clamp(s * 2.4 - i * .28)), a = Math.PI * (1.02 + i * .24), px = clamp(lerp(x + 60 - i * 30, x + Math.cos(a) * 36, arrive), INSIDE[0] + 11, INSIDE[1] - 12), py = lerp(y - 110, y - 26 + Math.sin(a) * 30, arrive) + Math.sin(s * 3 + i);
    if (!arrive) return;
    pane(c, px - 11, py - 8, 23, 17, i + 1);
    if (i % 2) { blob(c, CODE[i], Math.round(px) - 4, Math.round(py) + 2, 3, 2); rect(c, '#fff', px + 2, py, 6, 1); rect(c, '#fff', px + 2, py + 3, 4, 1); } else codeLines(c, px - 8, py - 1, 16, 3, i * 7 + Math.floor(s * 6));
  }),
  skill: (c, x, y, u, s) => {
    const top = y - 62;
    aura(c, x + 4, top, 26 + Math.sin(s * 8) * 4, '#ffd24a', .75);
    range(12).forEach(i => { const a = i * .524 + s * 1.5, r = 11 + (i % 2) * 5; rect(c, i % 2 ? '#ffe28a' : '#ff9dc4', x + 4 + Math.cos(a) * r, top + Math.sin(a) * r, 2, 2); });
    put(c, icon(KINDS.indexOf('skill')), x - 1, top - 6);
    range(3).forEach(k => { const r = ((s * .9 + k / 3) % 1) * 24; range(20).forEach(i => { const a = i / 20 * Math.PI * 2; rect(c, ['#ffd24a', '#ff9dc4', LAVENDER][k], x + Math.cos(a) * r, y - 2 + Math.sin(a) * r * .28, 2, 1); }); });
  },
  mcp: (c, x, y, u, s, side) => {
    const gx = x + side * 25, gy = y - 28 - GLOBE;
    aura(c, gx, gy, GLOBE + 18, '#a9b4ff', .55);
    blob(c, '#dfe4ff', gx, gy, GLOBE, GLOBE);
    range(3).forEach(k => range(18).forEach(i => { const a = i / 18 * Math.PI * 2, tilt = Math.sin(s * 1.8 + k * 1.05); rect(c, '#6b7fe6', gx + Math.cos(a) * GLOBE * tilt, gy + Math.sin(a) * GLOBE, 1, 1); }));
    range(GLOBE * 2 + 1).forEach(i => rect(c, '#6b7fe6', gx - GLOBE + i, gy, 1, 1));
    range(5).forEach(i => { const a = i * 1.26 + s, px = gx + Math.cos(a) * (GLOBE + 8), py = gy + Math.sin(a) * GLOBE, k = (s * 1.7 + i / 5) % 1; rect(c, '#ffd24a', px - 1, py - 1, 3, 3); rect(c, '#fff', lerp(px, gx, k), lerp(py, gy, k), 2, 2); });
  },
  other: (c, x, y, u, s, side) => {
    box(c, '#fffdf4', x + side * 9 - 5, y - 27, 12, 14);
    range(4).forEach(i => { rect(c, '#c9b8a8', x + side * 9 - 1, y - 25 + i * 3, 6, 1); if (u > (i + 1) / 5) rect(c, '#4cae6c', x + side * 9 - 4, y - 26 + i * 3, 2, 2); });
  },
  agent: (c, x, y, u, s) => {
    const drop = ease(clamp(s * 2));
    pane(c, x + 24, y - 78 + (1 - drop) * 12, 27, 30, 0);
    ringOf(c, x + 37, y - 61, 11, clamp(u * 1.4), '#ffab3d', 20);
    blob(c, LAVENDER, x + 37, y - 64, 4, 4);
    rect(c, LAVENDER, x + 32, y - 58, 11, 5);
    range(10).forEach(i => rect(c, PASTELS[i % 4], x + 37 + Math.cos(i * 2.4) * u * 26, y - 62 + Math.sin(i * 2.4) * u * 20, 2, 2));
  },
};
function failing(c, x, y, s) {
  const fade = clamp((3 - s) / 1.2), shake = Math.sin(s * 44) * 2 * clamp(1 - s), size = CROWD ? .7 : 1;
  aura(c, x, y - 40, 52 * size, '#ff5a5a', .85 * fade);
  range(12).forEach(i => {
    const rise = (s * .5 + i / 12) % 1;
    puff(c, i % 2 ? '#a8969c' : '#7c7078', x + (noise(i) - .5) * 34 * size + shake, y - 26 - rise * 46 * size, (4 + rise * 6) * size, clamp(s * 5) * fade * (1 - rise * .6));
  });
  range(14).forEach(i => rect(c, i % 2 ? '#ff6a4d' : '#ffd24a', x + Math.cos(i * 1.2) * s * 40, y - 38 - Math.sin(i * 1.2) * s * 28 + s * s * 30, 2, 2));
}
