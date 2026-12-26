// The big screen: the frames with their numbers, the network of tools and people, and in it the picture of the task, painted on a buffer of 616x196.
const screenBox = { w: 616, h: 196 };
const screenInk = { night: '#030a16', line: '#2f86b3', cyan: '#5fe3ff', ice: '#e4faff', paper: '#8fb0c2', print: '#1c4560', green: '#4dffa6', red: '#ff3d5c', amber: '#ffb454' };
const GLYPHS = '01アカサタナハ#$%&<>/▓▒░';
const screenHues = ['#5fe3ff', '#a98bff', '#4dffa6', '#ffb454', '#ff6f91', '#5b9dff'];

let screenSharp = 0;
const screenSprites = new Map();
function screenSprite(name, w, h, paint) {
  if (!screenSprites.has(name)) {
    const el = canvas(Math.ceil(w * screenSharp), Math.ceil(h * screenSharp)), c = el.getContext('2d');
    c.scale(screenSharp, screenSharp);
    if (paint) paint(c);
    screenSprites.set(name, el);
  }
  return screenSprites.get(name);
}
function screenShape(c, points, fill, stroke, wide = 1) {
  c.beginPath();
  points.forEach(p => c.lineTo(...p));
  c.closePath();
  if (fill) { c.fillStyle = fill; c.fill(); }
  if (stroke) { c.strokeStyle = stroke; c.lineWidth = wide; c.stroke(); }
}
function screenCurve(c, points, stroke, wide = 1) {
  c.beginPath();
  points.forEach(p => c.lineTo(...p));
  c.strokeStyle = stroke;
  c.lineWidth = wide;
  c.stroke();
}
function screenDisc(c, x, y, r, fill, stroke, wide = 1, from = 0, to = 7) {
  c.beginPath();
  c.arc(x, y, Math.max(0, r), from, to);
  if (fill) { c.fillStyle = fill; c.fill(); }
  if (stroke) { c.strokeStyle = stroke; c.lineWidth = wide; c.stroke(); }
}
const screenBar = (c, color, x, y, w, h) => { if (w > 0 && h > 0) { c.fillStyle = color; c.fillRect(x, y, w, h); } };
const screenEdge = (c, color, x, y, w, h, wide = 1) => { c.strokeStyle = color; c.lineWidth = wide; c.strokeRect(x, y, w, h); };
function screenFaint(c, alpha, paint) {
  if (alpha <= 0) return;
  const before = c.globalAlpha;
  c.globalAlpha = before * Math.min(1, alpha);
  paint();
  c.globalAlpha = before;
}
const screenGlow = (c, x, y, r, color, alpha) => glow(c, x, y, r, color, alpha * c.globalAlpha);
function screenGlass(c, w, h, tint, lit = 1) {
  const fade = c.createLinearGradient(0, 0, 0, h);
  fade.addColorStop(0, shade(tint, .26));
  fade.addColorStop(1, shade(tint, .08));
  screenFaint(c, lit, () => screenBar(c, fade, 0, 0, w, h));
  screenEdge(c, tint, 0, 0, w, h, 1.2);
}

// A view is a flat drawing plane set into space: where its corner lands, and where one step along each axis leads.
const screenTurned = (x, y, yaw, pitch, size = 1) => ({
  x, y, ex: [Math.cos(yaw) * size, Math.sin(yaw) * Math.sin(pitch) * size], ey: [0, Math.cos(pitch) * size], ez: [Math.sin(yaw) * size, -Math.cos(yaw) * Math.sin(pitch) * size],
});
const screenMixed = (a, b, u) => ({ x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), ...Object.fromEntries(['ex', 'ey', 'ez'].map(k => [k, a[k].map((n, i) => lerp(n, b[k][i], u))])) });
const screenAt = ({ x, y, ex, ey, ez }, px, py, pz = 0) => [x + ex[0] * px + ey[0] * py + ez[0] * pz, y + ex[1] * px + ey[1] * py + ez[1] * pz];
function screenOn(c, view, px, py, pz, paint) {
  c.save();
  c.transform(...view.ex, ...view.ey, ...screenAt(view, px, py, pz));
  paint();
  c.restore();
}
function screenBlock(c, view, [x, y, w, h], z, deep, sides, face) {
  const corners = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  corners.forEach((p, i) => { const q = corners[(i + 1) % 4]; screenShape(c, [screenAt(view, ...p, z), screenAt(view, ...q, z), screenAt(view, ...q, z + deep), screenAt(view, ...p, z + deep)], sides[i % 2]); });
  screenOn(c, view, x, y, z + deep, face);
}
function screenBounds(points) {
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]), x = Math.min(...xs), y = Math.min(...ys);
  return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y };
}
const screenStep = (share, count) => Math.min(count - 1, Math.floor(share * count));

const screenWave = (w, h, t, n = 18) => range(n + 1).map(i => [w * i / n, h * (.62 - .34 * i / n + .16 * Math.sin(i * .9 + t * 2.6) + .07 * Math.sin(i * 2.1 - t * 3.7))]);
function screenDonut(c, x, y, r, u, turn = 0) {
  [.42, .33, .25].reduce((from, part, i) => { screenDisc(c, x, y, r, null, screenHues[(i * 2) % 6], r * .42, turn + from * 6.283, turn + from * 6.283 + Math.max(0, part * u * 6.283 - .06)); return from + part; }, 0);
}
function screenArea(c, w, h, t, tint, u = 1) {
  const line = screenWave(w, h, t), shown = line.slice(0, Math.max(2, Math.ceil(line.length * u)));
  screenShape(c, [...shown, [shown.at(-1)[0], h], [0, h]], tint + '3a');
  screenCurve(c, shown, tint, 2);
  screenDisc(c, ...shown.at(-1), 2.6, '#ffffff');
}

const screenApp = [
  { at: [-135, -80, 270, 17], tint: screenHues[0], face(c, w, h) { ['#ff6f91', '#ffb454', '#4dffa6'].forEach((color, i) => screenDisc(c, 9 + i * 9, h / 2, 2.6, color)); range(4).forEach(i => screenBar(c, i ? '#5b8fae' : '#e4faff', 46 + i * 34, h / 2 - 1.5, 24, 3)); screenBar(c, '#123c58', w - 88, 4, 60, h - 8); screenDisc(c, w - 13, h / 2, 4.6, '#a98bff'); } },
  { at: [-135, -59, 45, 139], tint: screenHues[5], face(c, w, h, t) { range(7).forEach(i => { const on = i === Math.floor(t * .9) % 7; if (on) screenBar(c, '#2a62b8', 3, 9 + i * 18, w - 6, 14); screenBar(c, on ? '#ffffff' : screenHues[i % 6], 7, 13 + i * 18, 6, 6); screenBar(c, on ? '#ffffff' : '#6d9cc4', 17, 14.5 + i * 18, 14 + noise(i) * 8, 3); }); } },
  { at: [-86, -59, 150, 78], tint: screenHues[0], face(c, w, h, t) { range(4).forEach(i => screenBar(c, '#2f86b355', 6, 22 + i * 14, w - 12, 1)); screenBar(c, '#e4faff', 7, 7, 46, 4); screenBar(c, '#5b8fae', 58, 7.5, 24, 3); c.translate(6, 16); screenArea(c, w - 12, h - 20, t, screenHues[0]); } },
  { at: [68, -59, 67, 78], tint: screenHues[1], face(c, w, h, t) { screenBar(c, '#e4dcff', 7, 7, 28, 4); screenDonut(c, w / 2, 40, 15, 1, t * 1.2); range(3).forEach(i => screenBar(c, screenHues[i * 2], 9 + i * 18, h - 11, 13, 3)); } },
  { at: [-86, 23, 72, 57], tint: screenHues[2], face(c, w, h, t) { range(8).forEach(i => { const tall = 10 + 34 * Math.abs(Math.sin(i * .55 + .5 + t * 1.7)); screenBar(c, i % 2 ? '#2bb978' : '#4dffa6', 7 + i * 7.6, h - 5 - tall, 5, tall); }); } },
  { at: [-10, 23, 74, 57], tint: screenHues[3], face(c, w, h, t) { range(4).forEach(i => { const on = (i + Math.floor(t * 1.4)) % 2 === 0; screenDisc(c, 10, 11 + i * 12, 3.2, screenHues[(i + 3) % 6]); screenBar(c, '#d8c39c', 17, 9.5 + i * 12, 20 + noise(i + 4) * 10, 3); screenBar(c, on ? '#4dffa6' : '#5b4a2c', w - 21, 8 + i * 12, 14, 6); screenBar(c, '#ffffff', w - 21 + (on ? 8 : 0), 8 + i * 12, 6, 6); }); } },
  { at: [68, 23, 67, 34], tint: screenHues[4], face(c, w, h, t) { screenBar(c, '#ffd9e2', 6, 6, 22, 4); screenCurve(c, range(16).map(i => [6 + i * 3.7, 22 + 7 * Math.sin(i * 1.1 + t * 5) * Math.sin(i * .4)]), '#ff6f91', 1.8); } },
  { at: [68, 61, 67, 19], tint: screenHues[2], face(c, w, h, t) { screenBar(c, '#2bd98a', 3, 3, w - 6, h - 6); screenBar(c, '#ffffff', 12, h / 2 - 1.5, 28, 3); screenShape(c, [[48, 5], [57, h / 2], [48, h - 5]], '#ffffff'); screenEdge(c, '#4dffa6', 3 - Math.abs(Math.sin(t * 3)) * 3, 3, w - 6, h - 6); } },
  { at: [148, -66, 62, 132], tint: screenHues[0], face(c, w, h, t) { screenBar(c, '#0d3350', 4, 9, w - 8, h - 18); screenBar(c, '#5fe3ff', 22, 3, 18, 2.5); screenDisc(c, w / 2, 34, 15, '#5b9dff'); screenDisc(c, w / 2, 34, 15, null, '#e4faff', 2, t * 3, t * 3 + 4.4); range(3).forEach(i => { screenBar(c, '#174a70', 8, 58 + i * 16, w - 16, 12); screenBar(c, screenHues[i + 1], 11, 61.5 + i * 16, 5, 5); screenBar(c, '#bfe6f5', 20, 62.5 + i * 16, 16 + noise(i) * 12, 3); }); screenBar(c, '#4dffa6', 12, h - 20, w - 24, 7); } },
];
const screenAppView = u => screenTurned(374, lerp(103, 99, u), lerp(.42, 6.283, u), lerp(.3, 0, u), lerp(.98, 1.08, u));
const screenAppRise = (i, u) => (1 - ease(clamp(u * 1.5 - .5))) * (30 + i * 12);
const screenLines = range(96).map(i => ({ indent: [0, 1, 2, 2, 3, 3, 2, 1, 2, 2, 1, 0][i % 12], words: i % 12 === 11 ? [] : range(1 + Math.floor(noise(i * 3 + 1) * 4)).map(k => ({ wide: 9 + noise(i * 7 + k * 3) * 28, hue: screenHues[Math.floor(noise(i * 5 + k) * 6)] })) }));
function screenTyped(c, share, t) {
  const written = share * screenLines.length, first = Math.max(0, written - 16.5), row = 9.6;
  c.save();
  c.beginPath();
  c.rect(8, 22, 184, 168);
  c.clip();
  range(20).map(k => Math.floor(first) + k).filter(i => i < screenLines.length).forEach(i => {
    const y = 27 + (i - first) * row, done = clamp(written - i), { indent, words } = screenLines[i], all = words.reduce((sum, word) => sum + word.wide + 4, 0);
    screenBar(c, done ? '#2f86b3' : '#143a54', 13, y + 1, 5, 2);
    words.reduce((x, { wide, hue }) => {
      const cut = clamp((all * done - (x - 26 - indent * 11)) / wide) * wide;
      screenBar(c, '#123049', x, y, wide, 4);
      screenBar(c, hue, x, y, cut, 4);
      return x + wide + 4;
    }, 26 + indent * 11);
    if (done > 0 && done < 1) { screenBar(c, '#5fe3ff26', 8, y - 3, 184, 10); screenBar(c, '#ffffff', 28 + indent * 11 + all * done, y - 2, 4, 8); }
  });
  c.restore();
}
function screenPaintCode(c, t, share, alive) {
  const turn = alive ? ease(clamp((t - CURTAIN - .1) / 1.5)) : 0, view = screenAppView(turn), run = alive ? t - CURTAIN : 0;
  range(20).forEach(i => c.drawImage(screenSprite(`rain ${i % 4}`, 10, 90, g => range(9).forEach(k => { g.globalAlpha = (k + 2) / 16; label(g, GLYPHS[Math.floor(noise(i * 11 + k) * GLYPHS.length)], 1, 5 + k * 10, 9, k === 8 ? '#d6ffe9' : '#2bd98a', { font: MONO }); })), 206 + i * 21, (t * (22 + noise(i) * 30) + noise(i + 9) * 300) % 300 - 95, 10, 90));
  screenBar(c, '#041220f0', 8, 6, 184, 184);
  screenEdge(c, screenInk.line, 8, 6, 184, 184);
  screenBar(c, '#0d2e4a', 8, 6, 184, 13);
  range(3).forEach(i => screenDisc(c, 17 + i * 9, 12.5, 2.6, screenHues[4 - i]));
  screenBar(c, '#5fe3ff', 52, 11, 34, 3);
  screenTyped(c, share, t);
  if (!alive) range(3).forEach(i => screenShape(c, range(4).map(k => screenAt(view, [-1, 1, 1, -1][k] * (150 + i * 16) + 36, 96, [-1, -1, 1, 1][k] * (50 + i * 16) + 30)), null, ['#2f86b388', '#2f86b355', '#2f86b322'][i]));
  screenBlock(c, view, [-140, -85, 280, 170], -9, 8, ['#123c5c', '#0b2740'], () => { screenBar(c, '#051a2ef2', 0, 0, 280, 170); screenEdge(c, screenInk.cyan, 0, 0, 280, 170, 1.4); range(13).forEach(i => screenBar(c, '#2f86b330', (i + 1) * 20, 0, .8, 170)); range(8).forEach(i => screenBar(c, '#2f86b330', 0, (i + 1) * 19, 280, .8)); });
  screenApp.forEach(({ at: [x, y, w, h], tint, face }, i) => {
    const u = clamp(share * screenApp.length - i), z = screenAppRise(i, u), solid = clamp(u * 2.2 - .15), corners = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    if (u < 1) {
      screenFaint(c, .42 + u * .4, () => {
        screenShape(c, corners.map(p => screenAt(view, ...p)), null, tint);
        c.beginPath();
        corners.forEach(p => { c.moveTo(...screenAt(view, ...p)); c.lineTo(...screenAt(view, ...p, z)); });
        c.setLineDash([2, 3]);
        c.stroke();
        c.setLineDash([]);
        screenShape(c, corners.map(p => screenAt(view, ...p, z)), null, tint, u ? 1.6 : 1);
        screenShape(c, corners.map(p => screenAt(view, ...p, z + 5)), null, tint, u ? 1.6 : 1);
      });
    }
    if (solid) screenFaint(c, solid, () => screenBlock(c, view, [x, y, w, h], z, 5, [shade(tint, .5), shade(tint, .3)], () => { screenGlass(c, w, h, tint); face(c, w, h, run); }));
    const lock = bump(u - .86, .28);
    if (lock && u < 1) screenFaint(c, lock, () => screenShape(c, corners.map(p => screenAt(view, ...p, z + 5)), '#ffffff55', '#ffffff', 2.5));
  });
  if (alive) range(3).forEach(i => { const k = (run * .55 + i / 3) % 1, out = k * 34; screenFaint(c, (1 - k) * .8 * turn, () => screenShape(c, [[-140 - out, -85 - out], [212 + out, -85 - out], [212 + out, 85 + out], [-140 - out, 85 + out]].map(p => screenAt(view, ...p)), null, screenInk.green, 2)); });
  if (share > 0 && share < 1) {
    const to = screenCentre(screenPictures.code.part(share, share));
    range(7).forEach(i => { const k = (t * .8 + i / 7) % 1; screenGlow(c, lerp(192, to[0], k), lerp(130, to[1], k) - Math.sin(k * 3.14) * 34, 7, screenInk.cyan, .9 * Math.sin(k * 3.14)); });
  }
}

const screenShots = [
  { sky: ['#0b1238', '#5a2a78', '#ff8a4c'], body: '#ffd9a0', far: '#2c1c4e', near: '#0a0a1c', light: '#ffc46b' },
  { sky: ['#020814', '#0b3a5e', '#38c6d9'], body: '#d6f6ff', far: '#0d3148', near: '#030c16', light: '#7fe9ff' },
  { sky: ['#16040c', '#6e1428', '#ff5a3c'], body: '#ffb199', far: '#451022', near: '#14040a', light: '#ff9a5c' },
];
function screenSky(c, { sky, body }, shot) {
  const fade = c.createLinearGradient(0, 0, 0, 78);
  sky.forEach((color, i) => fade.addColorStop([0, .55, 1][i], color));
  screenBar(c, fade, 0, 0, 240, 100);
  range(46).forEach(i => screenBar(c, '#ffffff' + ['55', '99', 'dd'][i % 3], noise(i) * 240, noise(i + 5) * 38, .7, .7));
  const [x, y, r] = [[168, 42, 27], [70, 34, 23], [128, 47, 31]][shot];
  screenGlow(c, x, y, r * 2.4, body, .55);
  screenDisc(c, x, y, r, body);
  range(5).forEach(i => { c.globalAlpha = .12; screenDisc(c, x - r * .4 + noise(i + shot) * r, y - r * .5 + noise(i + 3) * r, r * (.1 + noise(i + 7) * .2), sky[1]); });
  c.globalAlpha = 1;
  if (shot === 1) { c.beginPath(); c.ellipse(x, y, r * 1.9, r * .4, -.35, 0, 7); c.strokeStyle = '#a9eaf8'; c.lineWidth = 1.6; c.stroke(); }
}
function screenTowers(c, color, windows, seed, low, high) {
  range(24).forEach(i => {
    const x = i * 10, wide = 7 + noise(i + seed) * 5, tall = low + noise(i * 3 + seed) * (high - low);
    screenBar(c, color, x, 80 - tall, Math.min(wide, 240 - x), tall + 2);
    if (i % 4 === 1) screenBar(c, color, x + wide / 2, 80 - tall - 7, .8, 8);
    range(Math.floor(tall / 4)).forEach(k => range(2).forEach(n => { if (noise(i * 31 + k * 7 + n + seed) > .5) screenBar(c, windows, x + 1.6 + n * 3, 82 - tall + k * 4, 1.4, 1.7); }));
  });
}
function screenScene(c, x, y, w, h, t, shot, wire) {
  const size = Math.max(w / 240, h / 100), big = w > 320 ? 'big' : 'small', look = screenShots[shot], fine = w > 320 ? 2.57 : 1.17;
  const layer = (name, paint) => screenSprite(`${name} ${big} ${shot}`, 240 * fine, 100 * fine, g => { g.scale(fine, fine); paint(g); });
  c.save();
  c.beginPath();
  c.rect(x, y, w, h);
  c.clip();
  c.translate(x + (w - 240 * size) / 2, y + (h - 100 * size) * .94);
  c.scale(size, size);
  if (wire) {
    screenBar(c, '#04182b', 0, 0, 240, 100);
    range(13).forEach(i => { screenBar(c, '#2f86b34d', i * 20, 0, .5, 100); screenBar(c, '#2f86b34d', 0, i * 10, 240, .5); });
  } else c.drawImage(layer('sky', g => screenSky(g, look, shot)), 0, 0, 240, 100);
  const roll = (name, speed, paint) => { const left = -(t * speed) % 240, art = layer(name, paint); [0, 240].forEach(k => c.drawImage(art, left + k, 0, 240, 100)); };
  if (wire) {
    screenDisc(c, 168, 42, 27, '#0a2c48', screenInk.cyan, .8);
    screenCurve(c, [[136, 42], [200, 42]], '#5fe3ff88', .5);
    screenCurve(c, [[168, 10], [168, 74]], '#5fe3ff88', .5);
    range(24).forEach(i => { const tall = 14 + noise(i * 3 + 2) * 32, wide = 7 + noise(i + 2) * 5; screenBar(c, '#07233c', i * 10, 80 - tall, wide, tall); screenEdge(c, '#5fe3ffbb', i * 10, 80 - tall, wide, tall, .6); range(Math.floor(tall / 8)).forEach(k => screenBar(c, '#5fe3ff66', i * 10 + 1.5, 83 - tall + k * 8, wide - 3, .5)); });
    range(9).forEach(i => screenCurve(c, [[120, 80], [i * 60 - 120, 100]], '#5fe3ff88', .5));
    screenBar(c, screenInk.cyan, 0, 80, 240, .8);
    screenShape(c, [[70, 88], [71, 83], [84, 80.5], [93, 75], [113, 75], [123, 81], [137, 84], [139, 89]], '#0a2c48', '#e4faff', .9);
    [83, 125].forEach(x => screenDisc(c, x, 89, 4.6, '#07233c', '#e4faff', .9));
    c.restore();
    return;
  }
  roll('far', 5, g => screenTowers(g, look.far, look.light + '88', 2, 14, 46));
  roll('near', 13, g => screenTowers(g, look.near, look.light + 'cc', 40, 4, 25));
  screenBar(c, look.near, 0, 80, 240, 20);
  range(9).forEach(i => screenBar(c, look.light + '99', (i * 30 - t * 90 % 30), 91, 14, .9));
  screenBar(c, look.light + '66', 0, 81, 240, .7);
  if (shot === 0) {
    const cx = 104 + Math.sin(t * .8) * 10;
    screenGlow(c, cx + 66, 88, 34, '#ffe9b8', .55);
    const beam = c.createLinearGradient(cx + 33, 0, cx + 100, 0);
    beam.addColorStop(0, '#ffe9b888');
    beam.addColorStop(1, '#ffe9b800');
    screenShape(c, [[cx + 33, 85.5], [cx + 100, 79], [cx + 100, 97]], beam);
    screenShape(c, [[cx - 34, 88], [cx - 33, 83], [cx - 20, 80.5], [cx - 11, 75], [cx + 9, 75], [cx + 19, 81], [cx + 33, 84], [cx + 35, 89]], '#05060d', look.light, .8);
    screenShape(c, [[cx - 9, 76.5], [cx + 7, 76.5], [cx + 14, 81], [cx - 15, 81]], look.light + '88');
    [-21, 21].forEach(k => { screenDisc(c, cx + k, 89, 4.6, '#05060d', '#9aa7bb', 1); screenDisc(c, cx + k, 89, 1.6, '#e8f4ff'); });
    range(3).forEach(i => screenBar(c, '#ff3d5c' + ['ee', '88', '44'][i], cx - 36 - i * 17, 84.5, 17, 1.4));
  } else if (shot === 1) {
    range(3).forEach(i => { const sx = 60 + i * 42 + (t * 16) % 70, sy = 52 - i * 13 + Math.sin(t + i) * 2, k = 1.4 - i * .4; screenGlow(c, sx - 14 * k, sy, 13 * k, '#7fe9ff', .9); screenShape(c, [[sx - 13 * k, sy - 4 * k], [sx + 16 * k, sy], [sx - 13 * k, sy + 4 * k], [sx - 8 * k, sy]], '#050d18', '#d6f6ff', .7); });
  } else {
    screenShape(c, [[78, 100], [84, 84], [156, 84], [164, 100]], '#070206');
    screenShape(c, [[117, 84], [115, 66], [116, 55], [119, 53], [118, 48], [121, 45], [124, 48], [123, 53], [126, 55], [127, 66], [131 + Math.sin(t * 3) * 3, 81], [125, 78], [124, 84]], '#070206', look.light, .6);
    range(5).forEach(i => screenBar(c, '#ffd0a0', (noise(i) * 240 + t * (9 + i * 3)) % 240, 30 + noise(i + 4) * 50, 1, 1));
  }
  c.restore();
}
const screenCuts = [.09, .13, .08, .15, .1, .14, .09, .12, .1].reduce((all, wide) => [...all, { from: all.length ? all.at(-1).to : 0, to: (all.length ? all.at(-1).to : 0) + wide }], []);
function screenPaintVideo(c, t, share, alive) {
  const [mx, my, mw, mh] = [168, 6, 280, 117], end = 8 + 600 * share, lit = k => screenFaint.bind(null, c, .22 + .78 * clamp(share * 5 - k));
  screenBar(c, '#061524', 8, 6, 152, 117);
  screenEdge(c, screenInk.line, 8, 6, 152, 117);
  range(5).forEach(i => screenBar(c, '#2f86b340', 12, 24 + i * 10, 144, .8));
  screenHues.slice(2, 5).forEach((hue, k) => lit(k)(() => {
    c.beginPath();
    range(22).forEach(i => { const tall = (8 + 34 * Math.abs(Math.sin(i * .3 + k * 1.3 + Math.floor(share * 40) * .4)) * (.5 + noise(i + k * 30) * .5)); c.rect(14 + k * 48 + i * 2.05, 66 - tall, 1.3, tall); });
    c.fillStyle = ['#4dffa6', '#5b9dff', '#ff6f91'][k];
    c.fill();
  }));
  lit(1)(() => {
    screenDisc(c, 48, 96, 21, '#04101c', screenInk.line);
    screenCurve(c, range(60).map(i => { const a = i * .9, r = 17 * noise(i + Math.floor(share * 30)); return [48 + Math.cos(a) * r, 96 + Math.sin(a) * r * .7]; }), '#4dffa688', .8);
    range(4).forEach(i => { screenBar(c, '#123c58', 80, 80 + i * 11, 72, 4); screenBar(c, screenHues[i], 80, 80 + i * 11, 72 * (.25 + .6 * noise(i + 3)) * clamp(share * 4 - i * .5), 4); });
  });
  screenBar(c, '#061524', 456, 6, 152, 117);
  screenEdge(c, screenInk.line, 456, 6, 152, 117);
  range(3).forEach(i => lit(i)(() => {
    const x = 482 + i * 50, a = 1 + i * 2 + share * 3;
    c.drawImage(screenSprite('wheel', 44, 44, g => { const ring = g.createConicGradient(0, 22, 22); ['#ff5a5a', '#ffd24a', '#4dffa6', '#5fe3ff', '#7a6bff', '#ff5fd0', '#ff5a5a'].forEach((color, k) => ring.addColorStop(k / 6, color)); screenDisc(g, 22, 22, 18, '#0a2036', ring, 5); }), x - 22, 14, 44, 44);
    screenCurve(c, [[x, 36], [x + Math.cos(a) * 10, 36 + Math.sin(a) * 10]], '#ffffff', 1.2);
    screenDisc(c, x + Math.cos(a) * 10, 36 + Math.sin(a) * 10, 3, '#ffffff');
  }));
  range(4).forEach(i => lit(i)(() => { const at = 466 + 120 * (.2 + .6 * noise(i + 11) * clamp(share * 3)); screenBar(c, '#123c58', 466, 72 + i * 13, 132, 3); screenBar(c, screenHues[i], 466, 72 + i * 13, at - 466, 3); screenBar(c, '#ffffff', at, 69 + i * 13, 4, 9); }));
  const graded = mw * share, shot = Math.floor(t / 4) % 3;
  if (share < 1) screenScene(c, mx, my, mw, mh, t, 0, true);
  if (graded > 1) { c.save(); c.beginPath(); c.rect(mx, my, graded, mh); c.clip(); screenScene(c, mx, my, mw, mh, t, shot); c.restore(); }
  if (share > 0 && share < 1) { screenBar(c, '#ffffff', mx + graded - 1, my, 2, mh); screenGlow(c, mx + graded, my + mh / 2, 40, screenInk.cyan, .5); }
  screenEdge(c, screenInk.ice, mx, my, mw, mh, 1.6);
  screenBar(c, '#051120', 8, 129, 600, 63);
  range(61).forEach(i => screenBar(c, i % 5 ? '#2f86b3' : '#5fe3ff', 8 + i * 10, 129, 1, i % 5 ? 3 : 6));
  [[137, 25], [164, 9], [175, 16]].forEach(([y, h]) => { screenBar(c, '#0a2238', 8, y, 600, h); });
  screenCuts.forEach(({ from, to }, i) => {
    const x = 9 + from * 600, full = (to - from) * 600 - 2, wide = Math.min(full, end - x);
    screenFaint(c, .5, () => { screenEdge(c, screenInk.line, x, 137, full, 25); screenEdge(c, screenInk.line, x, 175, full, 16); });
    if (wide <= 0) return;
    c.save();
    c.beginPath();
    c.rect(x, 129, wide, 63);
    c.clip();
    const still = screenSprite(`still ${i % 3}`, 56, 25, g => screenScene(g, 0, 0, 56, 25, 3 + i, i % 3));
    range(Math.ceil(full / 56)).forEach(k => c.drawImage(still, x + k * 56, 137, 56, 25));
    if (i % 3 !== 1) { screenBar(c, screenHues[1], x + 6, 164, full - 14, 9); screenBar(c, '#efe8ff', x + 12, 167.5, full * .3, 2); }
    screenBar(c, '#0f5a41', x, 175, full, 16);
    c.beginPath();
    range(Math.floor(full / 2.5)).forEach(k => { const tall = 2 + 12 * noise(k + i * 50) * (.35 + .65 * Math.abs(Math.sin(k * .14 + i))); c.rect(x + 1 + k * 2.5, 183 - tall / 2, 1.4, tall); });
    c.fillStyle = '#6dffbd';
    c.fill();
    screenEdge(c, '#ffffffaa', x + .5, 137.5, full - 1, 24);
    c.restore();
  });
  if (share > 0) {
    const head = 9 + (t * 46) % Math.max(24, 598 * share);
    screenBar(c, '#ffffff', head - .7, 129, 1.6, 63);
    screenShape(c, [[head - 5, 127], [head + 5, 127], [head, 135]], '#ff6f91');
    if (share < 1) { screenGlow(c, end, 160, 34, screenInk.cyan, .4); screenBar(c, screenInk.ice, end - 1, 133, 2, 59); }
  }
  if (!alive) return;
  const u = t - CURTAIN, over = ease(clamp((u - .15) / .7));
  if (over) screenScene(c, lerp(mx, 0, over), lerp(my, 0, over), lerp(mw, 616, over), lerp(mh, 196, over), t, Math.floor(u / 2.7) % 3);
  if (over === 1) [0, 184].forEach(y => screenBar(c, '#000000', 0, y, 616, 12));
}

const screenPages = 8, screenFile = { x: 392, y: 78, ex: [1.12, .36], ey: [-1.12, .36], ez: [0, -1] }, screenDesk = { x: 24, y: 6, ex: [1, 0], ey: [0, 1], ez: [0, -1] };
function screenEmblem(c, x, y, r, color, wide = 2) {
  screenShape(c, [[x - r, y - r * .8], [x, y - r * 1.1], [x + r, y - r * .8], [x + r * .86, y + r * .3], [x, y + r * 1.15], [x - r * .86, y + r * .3]], null, color, wide);
  screenShape(c, [[x - r * .5, y - r * .1], [x - r * .1, y + r * .42], [x + r * .58, y - r * .46], [x + r * .36, y - r * .62], [x - r * .12, y + r * .06], [x - r * .32, y - r * .26]], color);
}
function screenPage(c, i, u, plain) {
  const w = 130, h = 184, down = h * u;
  screenBar(c, '#06182af0', 0, 0, w, h);
  const paper = c.createLinearGradient(0, 0, w, h);
  paper.addColorStop(0, '#a8c5d4');
  paper.addColorStop(1, '#5f879f');
  screenBar(c, paper, 0, 0, w, down);
  screenEdge(c, u ? '#e4faff' : screenInk.line, 0, 0, w, h, 1.2);
  if (plain) return;
  const put = (x, y, wide, tall, color) => { const on = clamp((down - y) / 7) * wide; screenBar(c, '#2f86b34d', x, y, wide, tall); screenBar(c, color, x, y, on, tall); };
  put(12, 13, 58, 8, screenInk.print);
  put(12, 26, 36, 3, '#c8562f');
  if (down > 22) screenEmblem(c, 109, 20, 9, '#c8562f', 1.6);
  const picture = i % 3;
  range(15).forEach(r => {
    const y = 38 + r * 9, beside = picture === 0 ? r > 3 && r < 9 : picture === 1 ? r > 8 : r < 5;
    put(12, y, (beside ? 48 : 106) * (r % 5 === 4 ? .6 : .86 + noise(i * 20 + r) * .14), r % 7 === 5 ? 5 : 3, r % 7 === 5 ? '#0d1c2a' : '#2c5268');
  });
  const top = [74, 119, 36][picture], shown = clamp((down - top) / 42);
  screenEdge(c, '#2f86b3', 68, top, 50, 42);
  if (shown) { screenBar(c, '#10314a', 68, top, 50, 42 * shown); if (picture === 1) range(5).forEach(k => screenBar(c, screenHues[k], 73 + k * 8.6, top + 38 - 30 * shown * (.4 + .6 * noise(k + i)), 6, 30 * shown * (.4 + .6 * noise(k + i)))); else if (picture === 0) screenDonut(c, 93, top + 21, 11, shown); else screenCurve(c, screenWave(44, 36, i, 9).slice(0, 2 + Math.floor(shown * 8)).map(([x, y]) => [x + 71, y + top + 3]), '#ffb454', 2); }
  if (u > 0 && u < 1) { screenBar(c, '#ffffff', -6, down - 1, w + 12, 2); screenGlow(c, w / 2, down, 62, screenInk.cyan, .75); }
}
function screenCover(c, w, h, glint) {
  const steel = c.createLinearGradient(0, 0, w, h);
  [[0, '#29405c'], [.5, '#13233a'], [1, '#1d3450']].forEach(([at, color]) => steel.addColorStop(at, color));
  screenBar(c, steel, 0, 0, w, h);
  screenEdge(c, screenInk.amber, 3, 3, w - 6, h - 6, 1.4);
  screenBar(c, '#0b1626', w * .1, h * .1, w * .5, 7);
  screenBar(c, screenInk.amber, w * .1, h * .1 + 2, w * .32, 3);
  range(3).forEach(i => screenBar(c, '#5f7f9f', w * .1, h * .2 + i * 7, w * (.42 - i * .08), 2.5));
  screenBar(c, '#0b1626', 0, h * .62, w, 15);
  screenBar(c, '#ffb45466', 0, h * .62 + 2, w, 1.5);
  screenDisc(c, w / 2, h * .62 + 7, 22, '#0b1626', screenInk.amber, 2);
  if (glint) { screenGlow(c, w / 2, h * .62 + 7, 50, screenInk.amber, glint * .7); screenEmblem(c, w / 2, h * .62 + 6, 12, '#ffe0a8'); }
}
const screenPageView = (i, u) => { const to = { ...screenFile, x: screenFile.x + screenFile.ex[0] * 10 + screenFile.ey[0] * -4, y: screenFile.y + screenFile.ex[1] * 10 - screenFile.ey[1] * 4 - 4 - i * 5 }; return u < .8 ? screenDesk : screenMixed(screenDesk, { ...to, ex: to.ex.map(n => n * .86), ey: to.ey.map(n => n * .82) }, ease((u - .8) / .2)); };
function screenPaintDocument(c, t, share, alive) {
  const now = share * (screenPages + 1), i = Math.min(screenPages - 1, Math.floor(now)), u = clamp(now - i), writing = clamp(u / .78), closing = clamp(now - screenPages);
  range(2).forEach(k => screenFaint(c, .5 - k * .22, () => screenEdge(c, screenInk.cyan, 31 + k * 8, 3 - k * 3, 130, 184)));
  screenOn(c, screenDesk, 0, 0, 0, () => screenPage(c, i, writing));
  range(3).forEach(k => screenOn(c, screenFile, -14 - k * 9, -14 - k * 9, -8 - k * 3, () => screenEdge(c, ['#2f86b3aa', '#2f86b366', '#2f86b333'][k], 0, 0, 160 + k * 18, 190 + k * 18)));
  screenBlock(c, screenFile, [0, -14, 132, 176], -8, 6, ['#ffb45488', '#20344c'], () => { screenBar(c, '#14263c', 0, 0, 132, 176); screenEdge(c, screenInk.amber, 0, 0, 132, 176, 1.6); });
  range(screenPages).forEach(k => {
    const done = clamp(now - k), view = screenPageView(k, 1);
    if (done === 1) screenBlock(c, view, [0, 0, 130, 184], 0, 3, ['#6f93a8', '#4b6c80'], () => screenPage(c, k, 1, k < screenPages - 1 && now > k + 2));
    else screenFaint(c, .3, () => screenOn(c, view, 0, 0, 0, () => screenEdge(c, screenInk.cyan, 0, 0, 130, 184)));
  });
  if (u > .8 && u < 1 && now < screenPages) screenOn(c, screenPageView(i, u), 0, 0, 0, () => screenPage(c, i, 1));
  if (closing) screenFaint(c, closing * 3, () => screenBlock(c, screenFile, [0, -14, 132, 176], lerp(100, 40, ease(clamp(closing * 1.3))), 6, ['#ffb454', '#20344c'], () => screenCover(c, 132, 176, clamp(closing * 5 - 4))));
  range(screenPages).forEach(k => { const x = 556 + k % 2 * 25, y = 14 + Math.floor(k / 2) * 44, full = clamp(now - k); screenBar(c, '#0a2238', x, y, 20, 30); screenBar(c, screenInk.paper, x, y, 20, 30 * full); range(4).forEach(n => screenBar(c, screenInk.print, x + 3, y + 5 + n * 6, 30 * full > 8 + n * 6 ? 14 - n % 2 * 4 : 0, 2)); screenEdge(c, full ? '#e4faff' : screenInk.line, x, y, 20, 30); if (full === 1) screenBar(c, screenInk.green, x, y + 33, 20, 3); });
  range(8).forEach(k => { const rise = (t * .22 + k / 8) % 1; screenGlow(c, 300 + noise(k) * 200, 190 - rise * 170, 5, k % 2 ? screenInk.amber : screenInk.cyan, .8 * Math.sin(rise * 3.14)); });
  if (!alive) return;
  const v = t - CURTAIN, come = ease(clamp(v / .7)), open = ease(clamp((v - 1.7) / .8)), stamp = clamp((v - .9) / .22), top = { x: lerp(242, 308, open), y: 6, ex: [1, 0], ey: [0, 1], ez: [0, -1] };
  screenFaint(c, come * .86, () => screenBar(c, '#020812', 0, 0, 616, 196));
  [-1, 1].forEach(side => range(4).forEach(k => { const at = 3 - k, out = ease(clamp((v - 1.7 - at * .12) / .7)); if (out) screenFaint(c, out, () => screenOn(c, { x: 308 + side * (118 + at * 44 * out) + (side < 0 ? -78 : 0), y: 12 + at * 5, ex: [.6, side * .1], ey: [0, .9 - at * .04], ez: [0, -1] }, 0, side < 0 ? 9 : 0, 0, () => { screenPage(c, at + (side > 0 ? 4 : 0), 1); screenBar(c, '#02081255', 0, 0, 130, 184); })); }));
  if (open) screenOn(c, top, 0, 0, 0, () => screenPage(c, 1 + Math.floor(Math.max(0, v - 3.2) / 1.7) * 2 % 8, 1));
  const swing = Math.cos(open * Math.PI), flip = v > 3.2 ? clamp((v - 3.2) % 1.7 / .6) : 0;
  const board = screenMixed({ ...screenFile, y: screenFile.y - 46 }, { ...top, ex: [swing, Math.sin(open * Math.PI) * -.12] }, come);
  screenOn(c, board, 0, 0, 0, () => { if (open < .5) { screenCover(c, 132, 184, 1); if (stamp) screenFaint(c, stamp, () => { c.translate(66, 58); c.rotate(-.16); c.scale(3 - stamp * 2, 3 - stamp * 2); screenDisc(c, 0, 0, 30, null, screenInk.green, 3.5); screenDisc(c, 0, 0, 24, null, screenInk.green, 1.2); screenEmblem(c, 0, 0, 14, screenInk.green); }); } else { c.translate(130, 0); c.scale(-1, 1); screenPage(c, 2, 1); } });
  if (flip && flip < 1) screenOn(c, { ...top, ex: [Math.cos(flip * Math.PI), Math.sin(flip * Math.PI) * -.12] }, 0, 0, 0, () => screenPage(c, 3, 1, true));
  const ring = clamp((v - 1.08) / .6);
  if (ring && ring < 1) screenFaint(c, 1 - ring, () => screenDisc(c, 308, 70, 30 + ring * 190, null, screenInk.green, 5 * (1 - ring) + 1));
}

const screenDeck = 9, screenBench = { x: 14, y: 14, w: 284, h: 160 };
const screenSlideFaces = [
  (c, w, h, u) => { const r = Math.min(w, h); screenGlow(c, w * .74, h * .6, r * .6, '#ffb454', .7 * u); screenDisc(c, w * .74, h * .6, r * .27 * u, '#ffb454'); c.beginPath(); c.ellipse(w * .74, h * .6, r * .42 * u, r * .09 * u, -.3, 0, 7); c.strokeStyle = '#ffe9c4'; c.lineWidth = r * .02; c.stroke(); range(3).forEach(i => screenBar(c, i ? '#9ec4dd' : '#ffffff', w * .07, h * (.42 + i * .14), w * (.4 - i * .08) * u, h * (i ? .05 : .09))); },
  (c, w, h, u) => { screenBar(c, '#ffffff66', w * .07, h * .9, w * .86, 1); range(7).forEach(i => { const tall = h * (.16 + i * .062 + noise(i) * .08) * clamp(u * 2 - i * .14); screenBar(c, screenHues[i % 6], w * (.09 + i * .122), h * .9 - tall, w * .08, tall); }); },
  (c, w, h, u) => { c.save(); c.beginPath(); c.rect(w * .07, h * .3, w * .5 * u, h * .62); c.clip(); screenBar(c, '#ff8a4c', w * .07, h * .3, w * .5, h * .62); screenBar(c, '#8a3a78', w * .07, h * .3, w * .5, h * .22); screenDisc(c, w * .4, h * .56, h * .1, '#ffe9b8'); screenShape(c, [[w * .05, h * .95], [w * .2, h * .52], [w * .3, h * .74], [w * .42, h * .6], [w * .6, h * .95]], '#1d1638'); c.restore(); range(4).forEach(i => screenBar(c, i ? '#9ec4dd' : '#ffffff', w * .63, h * (.36 + i * .14), w * (.29 - i % 2 * .06) * u, h * .05)); },
  (c, w, h, u) => { screenDonut(c, w * .28, h * .62, h * .21, u); range(3).forEach(i => { screenBar(c, screenHues[i * 2], w * .56, h * (.42 + i * .18), h * .08 * u, h * .08); screenBar(c, '#cfe8f5', w * .64, h * (.44 + i * .18), w * (.28 - i * .05) * u, h * .045); }); },
  (c, w, h, u) => range(3).forEach(i => { const on = clamp(u * 2 - i * .4), x = w * (.07 + i * .3); screenBar(c, screenHues[i + 1] + '44', x, h * .32, w * .26, h * .58 * on); if (on < .6) return; screenDisc(c, x + w * .13, h * .49, h * .09, screenHues[i + 1]); range(3).forEach(k => screenBar(c, '#ffffff', x + w * .04, h * (.65 + k * .08), w * (.18 - k * .04), h * .03)); }),
  (c, w, h, u) => { c.save(); c.translate(w * .07, h * .28); range(4).forEach(i => screenBar(c, '#ffffff2a', 0, h * .15 * i, w * .86, 1)); screenArea(c, w * .86, h * .62, 1, '#4dffa6', u); c.restore(); },
  (c, w, h, u) => range(4).forEach(i => { const on = clamp(u * 2.5 - i * .5), x = w * (.06 + i * .22); if (on) screenFaint(c, on, () => { screenShape(c, [[x, h * .44], [x + w * .16, h * .44], [x + w * .215, h * .6], [x + w * .16, h * .76], [x, h * .76], [x + w * .05, h * .6]], screenHues[i + 1]); screenBar(c, '#ffffff', x + w * .07, h * .585, w * .08, h * .035); }); }),
  (c, w, h, u) => { const r = h * .29, at = (k, n) => [w * .3 + Math.cos(k * 1.257 - 1.57) * r * n, h * .62 + Math.sin(k * 1.257 - 1.57) * r * n]; [1, .66, .33].forEach(n => screenShape(c, range(5).map(k => at(k, n)), null, '#ffffff66')); screenShape(c, range(5).map(k => at(k, (.55 + noise(k + 3) * .4) * u)), '#a98bff88', '#d9ccff', 2); range(4).forEach(i => screenBar(c, i % 2 ? '#a98bff' : '#cfe8f5', w * .6, h * (.38 + i * .15), w * (.32 - noise(i) * .1) * u, h * .05)); },
  (c, w, h, u) => { range(14).forEach(i => { const a = i * .449, r = Math.min(w, h); screenCurve(c, [[w / 2 + Math.cos(a) * r * .3, h * .56 + Math.sin(a) * r * .3], [w / 2 + Math.cos(a) * r * (.3 + .3 * u), h * .56 + Math.sin(a) * r * (.3 + .3 * u)]], '#ffb45488', 2); }); screenGlow(c, w / 2, h * .56, h * .5, '#ffb454', .5 * u); screenEmblem(c, w / 2, h * .55, h * .2 * u, '#ffe0a8', 3); },
];
function screenSlide(c, w, h, i, u) {
  const tint = screenHues[[3, 0, 4, 1, 2, 0, 5, 1, 3][i]];
  screenGlass(c, w, h, tint, clamp(u * 6));
  if (w > 400) { range(21).forEach(k => screenBar(c, '#ffffff0c', w * k / 21, 0, 1, h)); range(7).forEach(k => screenBar(c, '#ffffff0c', 0, h * k / 7, w, 1)); range(screenDeck).forEach(k => screenBar(c, k === i ? '#ffffff' : tint + '55', w * .78 + k * 14, h * .12, 10, 4)); }
  if (u < 1 && w > 200) screenFaint(c, .13, () => screenSlideFaces[i](c, w, h, 1));
  if (u > .08) { screenBar(c, tint, 0, 0, w * .018, h * clamp(u * 3)); screenBar(c, '#ffffff', w * .07, h * .1, w * .46 * clamp(u * 4 - .3), h * .075); screenBar(c, tint, w * .07, h * .205, w * .24 * clamp(u * 4 - .7), h * .025); }
  if (u > .16) screenSlideFaces[i](c, w, h, ease(clamp((u - .16) / .84)));
}
const screenSlot = i => {
  const col = i % 3, up = Math.floor(i / 3) - 1, size = [1, .87, .76][col], w = 112 * size, h = 58 * size, x = [308, 427, 531][col];
  return { x, y: 95 + up * 65 * size - h / 2 - 1, w: col === 2 ? 80 : w, h, lean: -up * 7 * size };
};
function screenSlidePlace(i, u) {
  const k = ease(clamp((u - .78) / .22)), to = screenSlot(i);
  return { ...Object.fromEntries(['x', 'y', 'w', 'h'].map(key => [key, lerp(screenBench[key], to[key], k)])), lean: to.lean * k };
}
function screenSlideAt(c, { x, y, w, h, lean }, paint) {
  c.save();
  c.transform(1, lean / w, 0, 1, x, y);
  paint(w, h);
  c.restore();
}
function screenPaintSlides(c, t, share, alive) {
  const now = share * screenDeck, i = Math.min(screenDeck - 1, Math.floor(now)), u = clamp(now - i);
  screenShape(c, [[302, 0], [616, 26], [616, 168], [302, 196]], '#08203a88', '#2f86b355');
  range(screenDeck).forEach(k => screenSlideAt(c, screenSlot(k), (w, h) => {
    if (now >= k + 1) return screenSlide(c, w, h, k, 1);
    screenBar(c, '#06182acc', 0, 0, w, h);
    screenFaint(c, .6, () => { screenEdge(c, screenInk.line, 0, 0, w, h); screenBar(c, screenInk.line, w * .07, h * .1, w * .4, h * .07); screenEdge(c, screenInk.line, w * .07, h * .32, w * .86, h * .56, .6); });
  }));
  range(2).forEach(k => screenFaint(c, .6 - k * .25, () => screenEdge(c, screenInk.line, screenBench.x + 7 + k * 7, screenBench.y - 6 - k * 5, screenBench.w, screenBench.h)));
  screenBar(c, '#041424', screenBench.x, screenBench.y, screenBench.w, screenBench.h);
  screenFaint(c, .7, () => { screenEdge(c, screenInk.cyan, screenBench.x, screenBench.y, screenBench.w, screenBench.h); range(9).forEach(k => screenBar(c, '#2f86b333', screenBench.x + (k + 1) * 28, screenBench.y, .8, screenBench.h)); range(5).forEach(k => screenBar(c, '#2f86b333', screenBench.x, screenBench.y + (k + 1) * 27, screenBench.w, .8)); screenEdge(c, screenInk.line, 34, 30, 130, 12); screenEdge(c, screenInk.line, 34, 62, 244, 96); });
  range(screenDeck).forEach(k => screenBar(c, now >= k + 1 ? screenInk.cyan : now > k ? '#ffffff' : '#1b4a6b', 14 + k * 31.8, 183, 27, 4));
  if (u) {
    const place = screenSlidePlace(i, share < 1 ? u : 0);
    screenSlideAt(c, place, (w, h) => screenSlide(c, w, h, i, share < 1 ? clamp(u / .76) : 1));
    if (u < .76) { const down = place.y + place.h * clamp(u / .76); screenBar(c, '#ffffffcc', place.x - 5, down, place.w + 10, 1.5); screenGlow(c, place.x + place.w / 2, down, 90, screenInk.cyan, .5); }
  }
  if (!alive) return;
  const v = t - CURTAIN, over = ease(clamp((v - .1) / .7)), turn = Math.max(0, v - 2.1), next = Math.floor(turn / 1.5), slip = v > 2.1 ? ease(clamp(turn % 1.5 / .4)) : 1;
  const [x, y, w, h] = [lerp(screenBench.x, 0, over), lerp(screenBench.y, 0, over), lerp(screenBench.w, 616, over), lerp(screenBench.h, 196, over)], order = n => [0, 5, 2, 1, 7, 3][n % 6];
  const lay = (n, dx, paintIn) => { c.save(); c.translate(x + dx, y); screenBar(c, screenInk.night, 0, 0, w, h); screenSlide(c, w, h, order(n), paintIn); c.restore(); };
  if (!over) return;
  if (v <= 2.1) return lay(0, 0, 1);
  if (slip < 1) lay(next, -slip * w, 1);
  lay(next + 1, (1 - slip) * w, clamp(.3 + turn % 1.5));
}

const screenChart = { x: 122, y: 90, ex: [.98, .36], ey: [-.98, .36], ez: [0, -1] };
const screenStacks = range(24).map(i => ({ col: i % 6, row: Math.floor(i / 6) })).sort((a, b) => a.col + a.row - b.col - b.row || a.col - b.col).map((bar, i) => ({ ...bar, tall: 22 + bar.col * 8 + noise(i * 3) * 32, tint: screenHues[[5, 0, 2, 1][bar.row]] }));
const screenNodes = range(30).map(i => { const y = 1 - (i + .5) / 15, r = Math.sqrt(1 - y * y); return [Math.cos(i * 2.4) * r, y, Math.sin(i * 2.4) * r]; });
const screenLinks = screenNodes.flatMap((a, i) => range(i).map(k => [k, i, Math.hypot(...a.map((n, axis) => n - screenNodes[k][axis]))]).sort((p, q) => p[2] - q[2]).slice(0, 3));
const screenBlips = range(16).map(i => ({ angle: noise(i + 2) * 6.283, far: .25 + noise(i + 30) * .68 }));
function screenPaintData(c, t, share, alive) {
  const beat = alive ? clamp((t - CURTAIN) / .4) : 0, now = share * screenStacks.length;
  range(4).forEach(k => screenShape(c, [[0, 0], [150 + k * 8, 0], [150 + k * 8, 102 + k * 8], [0, 102 + k * 8]].map(([x, y]) => screenAt(screenChart, x - k * 4 - 3, y - k * 4 - 3, -k * 2)), k ? null : '#06203a', ['#5fe3ff', '#2f86b388', '#2f86b355', '#2f86b322'][k]));
  screenStacks.forEach(({ col, row, tall, tint }, i) => {
    const u = clamp(now - i), at = [col * 25, row * 25, 17, 17], high = tall * ease(u) * (1 + beat * .28 * Math.sin(t * 4.5 - col * .8 - row * .5));
    screenOn(c, screenChart, at[0], at[1], 0, () => screenEdge(c, u ? tint : '#2f86b3aa', 0, 0, 17, 17));
    if (u < 1) screenFaint(c, .34, () => { screenOn(c, screenChart, at[0], at[1], tall, () => screenEdge(c, tint, 0, 0, 17, 17)); [[17, 0], [17, 17], [0, 17]].forEach(([x, y]) => screenCurve(c, [screenAt(screenChart, at[0] + x, at[1] + y), screenAt(screenChart, at[0] + x, at[1] + y, tall)], tint)); });
    if (!u) return;
    screenBlock(c, screenChart, at, 0, high, [shade(tint, .72), shade(tint, .4)], () => { screenBar(c, tint, 0, 0, 17, 17); screenEdge(c, '#ffffffcc', 0, 0, 17, 17); });
    screenCurve(c, [screenAt(screenChart, at[0] + 17, at[1] + 17), screenAt(screenChart, at[0] + 17, at[1] + 17, high)], tint, 1.2);
    if (u < 1) range(6).forEach(k => { const fall = (t * 1.1 + k / 6) % 1, [x, y] = screenAt(screenChart, at[0] + 8, at[1] + 8, high); screenGlow(c, x + (noise(k) - .5) * 60 * (1 - fall), lerp(-6, y, fall), 7, '#ffffff', .9 * fall); });
  });
  if (beat) {
    const path = range(25).map(i => [14 + i * 9.4, 128 - 100 * (i / 24) ** 1.6 - 9 * Math.sin(i * .9 + t * 1.4) * (1 - i / 24)]).slice(0, 2 + Math.floor(clamp((t - CURTAIN) / .9) * 23)), [x, y] = path.at(-1);
    screenCurve(c, path, '#4dffa655', 9);
    screenCurve(c, path, '#eafff4', 2.6);
    screenShape(c, [[x + 13, y - 12], [x - 5, y - 9], [x + 8, y + 7]], '#eafff4');
    screenGlow(c, x, y, 34, screenInk.green, .9);
  }
  const [gx, gy, r] = [356, 98, 76], yaw = t * .4, spun = screenNodes.map(([x, y, z]) => [gx + (x * Math.cos(yaw) + z * Math.sin(yaw)) * r, gy + (y * .95 - (z * Math.cos(yaw) - x * Math.sin(yaw)) * .25) * r, z * Math.cos(yaw) - x * Math.sin(yaw)]), seen = share * screenNodes.length;
  screenGlow(c, gx, gy, 120, '#5b6dff', .25 + share * .2 + beat * .2);
  range(3).forEach(i => { c.beginPath(); c.ellipse(gx, gy, r * 1.06, r * [.24, 1.02, .55][i], [0, 0, 1.1][i], 0, 7); c.strokeStyle = '#2f86b377'; c.lineWidth = 1; c.stroke(); });
  [false, true].forEach(front => {
    c.beginPath();
    screenLinks.forEach(([a, b]) => { const u = clamp(seen - b); if (u && (spun[a][2] + spun[b][2] > 0) === front) { c.moveTo(spun[a][0], spun[a][1]); c.lineTo(lerp(spun[a][0], spun[b][0], u), lerp(spun[a][1], spun[b][1], u)); } });
    c.strokeStyle = front ? '#b9c4ffdd' : '#5b6dff88';
    c.lineWidth = front ? 1.4 : 1;
    c.stroke();
    if (!front && seen < 30) { c.beginPath(); screenLinks.forEach(([a, b]) => { c.moveTo(spun[a][0], spun[a][1]); c.lineTo(spun[b][0], spun[b][1]); }); c.strokeStyle = '#2f86b340'; c.stroke(); }
    spun.forEach(([x, y, z], i) => { if (z > 0 !== front) return; const u = clamp(seen - i), hue = screenHues[i % 6]; if (!u) return screenDisc(c, x, y, 1.6, '#2f86b3'); if (front) screenGlow(c, x, y, 11 + beat * 5 * Math.sin(t * 5 + i), hue, .8 * u); screenDisc(c, x, y, (front ? 3.6 : 2.2) * u, front ? '#ffffff' : hue); });
  });
  range(9).forEach(i => { const [a, b] = screenLinks[(i * 9 + Math.floor(t * .9 + i / 9)) % screenLinks.length], k = (t * .9 + i / 9) % 1; if (b < seen - 1) screenGlow(c, lerp(spun[a][0], spun[b][0], k), lerp(spun[a][1], spun[b][1], k), 6, '#ffffff', 1); });
  const [rx, ry, far] = [528, 98, 78], sweep = t * 1.5;
  screenDisc(c, rx, ry, far, '#04201c', '#4dffa6', 1.6);
  [.33, .66].forEach(k => screenDisc(c, rx, ry, far * k, null, '#4dffa655'));
  screenCurve(c, [[rx - far, ry], [rx + far, ry]], '#4dffa644');
  screenCurve(c, [[rx, ry - far], [rx, ry + far]], '#4dffa644');
  c.beginPath();
  range(48).forEach(i => { const a = i * .1309, k = i % 4 ? 3 : 7; c.moveTo(rx + Math.cos(a) * far, ry + Math.sin(a) * far); c.lineTo(rx + Math.cos(a) * (far + k), ry + Math.sin(a) * (far + k)); });
  c.strokeStyle = '#4dffa6aa';
  c.stroke();
  c.save();
  c.translate(rx, ry);
  c.rotate(sweep % 6.283);
  c.drawImage(screenSprite('sweep', 160, 160, g => { const cone = g.createConicGradient(0, 80, 80); cone.addColorStop(0, '#4dffa600'); cone.addColorStop(.68, '#4dffa600'); cone.addColorStop(1, '#4dffa6bb'); screenDisc(g, 80, 80, 78, cone); }), -80, -80, 160, 160);
  c.restore();
  screenBlips.forEach(({ angle, far: out }, i) => { const u = clamp(share * screenBlips.length - i); if (!u) return; const age = ((sweep - angle) % 6.283 + 6.283) % 6.283 / 6.283, x = rx + Math.cos(angle) * out * far, y = ry + Math.sin(angle) * out * far; screenGlow(c, x, y, 13, i % 5 === 2 ? screenInk.amber : '#4dffa6', u * (1 - age * .8)); screenDisc(c, x, y, 2.4 * u, '#eafff4'); if (age < .3) screenFaint(c, 1 - age / .3, () => screenDisc(c, x, y, 3 + age * 30, null, '#eafff4')); });
  if (beat) range(3).forEach(i => { const k = ((t - CURTAIN) * .7 + i / 3) % 1; screenFaint(c, (1 - k) * .7 * beat, () => { screenDisc(c, gx, gy, r * (.9 + k * .5), null, screenHues[1], 2.5); screenDisc(c, rx, ry, far * k, null, '#eafff4', 2); }); });
}

// `part` is where the piece made at one share stands once the whole has got as far as another.
const screenPictures = {
  code: { paint: screenPaintCode, part(from, now) { const i = screenStep(from, screenApp.length), [x, y, w, h] = screenApp[i].at, view = screenAppView(0), z = screenAppRise(i, clamp(now * screenApp.length - i)); return screenBounds([[x, y], [x + w, y], [x + w, y + h], [x, y + h]].map(p => screenAt(view, ...p, z))); } },
  video: { paint: screenPaintVideo, part: from => ({ x: from * 600 - 22, y: 126, w: 60, h: 68 }) },
  document: { paint: screenPaintDocument, part(from, now) { const steps = screenPages + 1, i = screenStep(from, steps); if (i === screenPages) return { x: 236, y: 30, w: 300, h: 120 }; const view = screenPageView(i, clamp(now * steps - i)); return screenBounds([[0, 0], [130, 0], [130, 184], [0, 184]].map(p => screenAt(view, ...p))); } },
  slides: { paint: screenPaintSlides, part: (from, now) => { const i = screenStep(from, screenDeck); return screenSlidePlace(i, clamp(now * screenDeck - i)); } },
  data: { paint: screenPaintData, part(from) { const { col, row, tall } = screenStacks[screenStep(from, screenStacks.length)], [x, y] = screenAt(screenChart, col * 25 + 8, row * 25 + 8, tall / 2); return { x: x - 12, y: y - tall / 2, w: 24, h: tall }; } },
};
const screenCentre = ({ x, y, w, h }) => [x + w / 2, y + h / 2];

const screenShards = (() => {
  const rim = [[0, 0], [.3, 0], [.7, 0], [1, 0], [1, .45], [1, 1], [.64, 1], [.26, 1], [0, 1], [0, .55]], heart = [.47, .52];
  const ring = rim.map((p, i) => p.map((n, axis) => lerp(heart[axis], n, .36 + noise(i + 3) * .3)));
  return rim.flatMap((p, i) => { const k = (i + 1) % rim.length; return [[heart, ring[i], ring[k]], [ring[i], p, rim[k], ring[k]]]; });
})();
function screenShatter(v, buffer, part, broken) {
  const [px, py] = screenCentre(part), w = clamp(part.w, 150, 300), h = clamp(part.h, 104, 184), x = clamp(px - w / 2, 4, screenBox.w - w - 4), y = clamp(py - h / 2, 4, screenBox.h - h - 4);
  const back = ease(clamp(broken.healed / .4)), apart = ease(clamp(broken.since / .3)) * (1 - back), sharp = buffer.width / screenBox.w;
  if (apart) {
    screenBar(v, '#140309', x, y, w, h);
    screenGlow(v, x + w / 2, y + h / 2, w * .6, screenInk.red, .6 * apart);
    screenShards.forEach((shard, i) => {
      const points = shard.map(([a, b]) => [x + a * w, y + b * h]), cx = points.reduce((sum, p) => sum + p[0], 0) / points.length, cy = points.reduce((sum, p) => sum + p[1], 0) / points.length;
      const push = apart * (.16 + noise(i + 5) * .16);
      v.save();
      v.translate(cx + (cx - x - w / 2) * push, cy + (cy - y - h / 2) * push + apart * noise(i) * 5);
      v.rotate(apart * (noise(i + 9) - .5) * .5);
      v.translate(-cx, -cy);
      screenShape(v, points, '#0a0f1c');
      v.save();
      v.clip();
      v.drawImage(buffer, x * sharp, y * sharp, w * sharp, h * sharp, x, y, w, h);
      screenFaint(v, .3 * apart, () => screenBar(v, screenInk.red, x, y, w, h));
      v.restore();
      screenShape(v, points, null, back ? screenInk.green : screenInk.red, 2);
      v.restore();
    });
  }
  const hit = 1 - clamp(broken.since / .25), locked = clamp((broken.healed - .32) / .38);
  if (hit) screenFaint(v, hit * .6, () => screenBar(v, '#ffd0d8', x, y, w, h));
  if (locked && locked < 1) {
    screenFaint(v, 1 - locked, () => { screenShards.forEach(shard => screenShape(v, shard.map(([a, b]) => [x + a * w, y + b * h]), '#b8ffdc66', '#eafff4', 2.2)); screenDisc(v, x + w / 2, y + h / 2, 20 + locked * 170, null, screenInk.green, 7 * (1 - locked) + 1); screenDisc(v, x + w / 2, y + h / 2, 10 + locked * 110, null, '#ffffff', 2); });
    screenGlow(v, x + w / 2, y + h / 2, w, screenInk.green, .8 * (1 - locked));
  }
}
function screenGlassOver(c) {
  range(49).forEach(i => screenBar(c, '#9fe8ff0b', 0, i * 4, 616, 1));
  const shine = c.createLinearGradient(0, 0, 330, 196);
  [[0, '#ffffff1c'], [.32, '#ffffff0a'], [.33, '#ffffff00'], [1, '#ffffff00']].forEach(([at, color]) => shine.addColorStop(at, color));
  screenBar(c, shine, 0, 0, 616, 196);
}
const screenNames = { code: '程式', video: '影片', document: '文件', slides: '簡報', data: '資料' };
const pictureTint = (share, broken) => (broken && broken.healed < 0 ? screenInk.red : broken || share === 1 ? screenInk.green : screenInk.cyan);
function drawPicture(v, t, { x, y, w }) {
  const sharp = v.canvas.width / 640 * w / screenBox.w, share = shareAt(t), alive = t > CURTAIN && share === 1, broken = t < CURTAIN ? brokenAt(t) : undefined, picture = screenPictures[SHOW.work];
  if (sharp !== screenSharp) { screenSprites.clear(); screenSharp = sharp; }
  const { w: wide, h: high } = screenBox, buffer = screenSprite('buffer', wide, high), c = buffer.getContext('2d'), small = screenSprite('small', 154 / sharp, 49 / sharp), s = small.getContext('2d');
  c.lineJoin = v.lineJoin = 'round';
  c.clearRect(0, 0, wide, high);
  c.drawImage(screenSprite('back', wide, high, g => { const fade = g.createRadialGradient(330, 90, 20, 308, 100, 380); fade.addColorStop(0, '#0b2a48'); fade.addColorStop(.6, '#061529'); fade.addColorStop(1, '#020812'); screenBar(g, fade, 0, 0, wide, high); }), 0, 0, wide, high);
  c.globalAlpha = 1;
  c.save();
  c.beginPath();
  c.rect(0, 0, wide, high);
  c.clip();
  picture.paint(c, t, share, alive);
  c.restore();
  v.save();
  v.translate(x, y);
  v.scale(w / wide, w / wide);
  v.beginPath();
  v.rect(0, 0, wide, high);
  v.clip();
  v.drawImage(buffer, 0, 0, wide, high);
  s.setTransform(1, 0, 0, 1, 0, 0);
  s.globalCompositeOperation = 'copy';
  s.drawImage(buffer, 0, 0, buffer.width, buffer.height, 0, 0, small.width, small.height);
  v.globalCompositeOperation = 'lighter';
  v.globalAlpha = .42;
  v.drawImage(small, 0, 0, wide, high);
  v.globalAlpha = 1;
  v.globalCompositeOperation = 'source-over';
  if (broken) screenShatter(v, buffer, picture.part(broken.share, share), broken);
  v.drawImage(screenSprite('glass', wide, high, screenGlassOver), 0, 0, wide, high);
  v.restore();
}

const FRAMES = { ops: [20, 88], feed: [112, 95], core: [211, 332], time: [547, 73] }, HUB = [273, 71], PICTURE = { x: 336, y: 28, w: 202, h: 64.3 };
const toolNode = kind => [HUB[0] + (kind < 4 ? -42 : 42), 35 + kind % 4 * 24.5];
// The commander is the middle of the globe, the others go round them; a crowd fills the globe evenly.
const personNode = (i, t) => {
  if (!i) return HUB;
  const u = (i - .5) / TEAM.length, many = TEAM.length > 14, angle = (many ? i * 2.4 : u * Math.PI * 2 - Math.PI / 2) + t * .04, far = many ? Math.sqrt(lerp(120, 900, u)) : 26;
  return [HUB[0] + Math.cos(angle) * far, HUB[1] + Math.sin(angle) * far];
};

// What the finished work is called when a failure was never put right.
const LEFT_OPEN = CALLS.some(c => c.failed && !CALLS.some(later => repairs(c, later))), ENDING = LEFT_OPEN ? `完成　失敗 ${CALLS.filter(c => c.failed).length} 次` : '完成';
function drawFrame(v, x, w) {
  rect(v, '#03101cb8', x, 10, w, 118);
  v.strokeStyle = '#1d5f80';
  v.lineWidth = .5;
  v.strokeRect(x, 10, w, 118);
  [[x, 10, 1, 1], [x + w, 10, -1, 1], [x, 128, 1, -1], [x + w, 128, -1, -1]].forEach(([cx, cy, dx, dy]) => {
    line(v, [cx, cy], [cx + 6 * dx, cy], CYAN, 1);
    line(v, [cx, cy], [cx, cy + 6 * dy], CYAN, 1);
  });
}
function drawOperations(v, now) {
  code(v, '工作統計', 26, 17, 6.4, CYAN);
  const most = Math.max(8, ...now.counts);
  now.counts.forEach((n, kind) => {
    const y = 27 + kind * 8.7;
    if (now.heat[kind] > 0) { v.globalAlpha = now.heat[kind] * .3; screenBar(v, COLORS[kind], 22, y - 4.1, 84, 8.2); v.globalAlpha = 1; }
    label(v, TOOLS[kind].name, 26, y, 5.4, '#b9dcec', { weight: 600 });
    code(v, String(n), 104, y, 6, '#fff', 'right');
    screenBar(v, '#0d2c40', 61, y - 1.2, 27, 2.4);
    screenBar(v, COLORS[kind], 61, y - 1.2, 27 * n / most, 2.4);
  });
  label(v, '處理 TOKEN', 26, 99.5, 4.8, '#7fb6cc', { weight: 600 });
  label(v, number(now.tokens), 104, 107.5, 10.5, AMBER, { align: 'right', font: MONO, fit: 80 });
  label(v, '寫入行數', 26, 116, 4.8, '#7fb6cc', { weight: 600 });
  label(v, number(now.lines), 104, 121.5, 9, GREEN, { align: 'right', font: MONO, fit: 80 });
}
// Every line says when it was told, by the clock above it.
const TOLD_AT_SECOND = new Map(EVENTS.map(e => [e.id, tally(e.t).second])), HOURS = SHOW.realSeconds >= 3600;
function drawFeed(v, now) {
  const [x, w] = FRAMES.feed, at = HOURS ? { who: 27, deed: 39, told: 72 } : { who: 21, deed: 34, told: 69 };
  code(v, '即時動態', x + 6, 17, 6.4, CYAN);
  code(v, `T+${clock(now.second)}`, x + w - 5, 17, 6.4, AMBER, 'right');
  const recent = now.past.slice(-14);
  recent.forEach((e, i) => {
    const y = 26 + (i + 14 - recent.length) * 7, newest = i === recent.length - 1, actor = ACTORS[e.who];
    if (newest || e.failed) screenBar(v, e.failed ? '#ff5c7a26' : '#5fe3ff1c', x + 2, y - 3.4, w - 4, 6.8);
    code(v, clock(TOLD_AT_SECOND.get(e.id)).slice(HOURS ? 0 : 3), x + 4, y, 4.6, '#5a9c8a');
    code(v, actor.short, x + at.who, y, 4.6, actor.look.main);
    label(v, e.deed, x + at.deed, y, 5.1, e.failed ? ALARM : COLORS[e.kind], { fit: at.told - at.deed - 2 });
    label(v, TOLD[e.id], x + at.told, y, 4.7, e.failed ? ALARM : newest ? '#fff' : '#7fbfae', { font: MONO, fit: w - at.told - 3 });
  });
}
function drawPhases(v, t) {
  const current = phaseAt(t), [x, w] = FRAMES.core, step = 76;
  SHOW.phases.forEach((phase, i) => {
    const at = x + w / 2 + (i - 1.5) * step, lit = phase === current;
    if (i) line(v, [at - step + 22, 17], [at - 22, 17], CYAN, .6, .5);
    if (lit) panel(v, at - 19, 12.5, 38, 9, 1.5, '#0b3a2a', GREEN, .8);
    label(v, phase, at, 17.2, 6, lit ? '#fff' : '#4f7f94', { align: 'center' });
  });
}
// What just broke or was repaired cuts in for two seconds, then in a crowd whoever just came in; otherwise the latest actions are summed up.
function drawRecent(v, now, t) {
  const [x, w] = FRAMES.core, middle = x + w / 2, news = t < CURTAIN && NEWS.filter(n => t >= n.t && t < n.until).at(-1);
  if (news) {
    const color = !news.job.failed ? GREEN : ALARM;
    panel(v, x + 5, 120.8, w - 10, 7, 1.2, !news.job.failed ? '#0b3a2a' : '#3d0a17', color, .7);
    return label(v, `${ACTORS[news.job.who].name}　${news.job.deed}　${!news.job.failed ? '這次成功了！' : '失敗了！'}`, middle, 124.5, 6, '#fff', { align: 'center', fit: w - 16 });
  }
  const newest = PLATED && t < CURTAIN && TEAM.filter(a => t >= a.start && t < a.start + 1.8).at(-1);
  if (newest) return label(v, `${newest.name} 報到${DUTIES[newest.i] ? `　主要負責：${DUTIES[newest.i]}` : ''}`, middle, 124.6, 5.8, GREEN, { align: 'center', fit: w - 10 });
  const last = now.past.slice(-12), failures = deed => last.filter(e => e.deed === deed && e.failed).length;
  if (!last.length) return;
  const order = ranked(last.map(e => e.deed)), rest = order.slice(4).map(([deed]) => deed);
  const told = (name, n, failed) => `${name} ${n}${failed ? `（失敗 ${failed}）` : ''}`, sum = numbers => numbers.reduce((a, b) => a + b, 0);
  const deeds = order.slice(0, 4).map(([deed, n]) => told(deed, n, failures(deed)));
  if (rest.length) deeds.push(told('其他', sum(order.slice(4).map(([, n]) => n)), sum(rest.map(failures))));
  label(v, `最近 ${last.length} 個動作：${deeds.join('　')}`, middle, 124.6, 5.8, last.some(e => e.failed) ? '#ffb3bf' : '#d6ffe9', { align: 'center', fit: w - 10 });
}
function drawTimeline(v, now, t) {
  const [x, w] = FRAMES.time, left = x + 32, wide = x + w - 5 - left;
  code(v, '時間軸', x + 5, 17, 6.4, CYAN);
  code(v, String(now.past.length), x + w - 4, 17, 6.4, AMBER, 'right');
  const started = TEAM.filter(a => a.start <= t).length, first = clamp(started - 14, 0, Math.max(0, TEAM.length - 14)), at = time => left + clamp((time - INTRO) / (WORK_END - INTRO)) * wide;
  [ACTORS[0], ...TEAM.slice(first, first + 14)].forEach((a, row) => {
    const y = 31 + row * 6.5, begin = a.start || INTRO;
    v.globalAlpha = t >= begin ? 1 : .3;
    label(v, a.name, x + 4, y, 4.7, a.look.main, { weight: 600, fit: 27 });
    screenBar(v, '#0d2c40', left, y - 1.8, wide, 3.6);
    if (t > begin) screenBar(v, shade(a.look.main, .4), at(begin), y - 1.8, at(Math.min(t, WORK_END)) - at(begin), 3.6);
    JOBS.filter(job => job.who === a.i && job.t0 < t).forEach(job => screenBar(v, a.look.main, at(job.t0), y - 1.8, Math.max(.8, at(Math.min(t, job.t1)) - at(job.t0) - .3), 3.6));
    JOBS.filter(job => job.who === a.i && job.failed && job.t1 <= t).forEach(job => screenBar(v, ALARM, at(job.t1) - .9, y - 2.8, 1.8, 5.6));
    v.globalAlpha = 1;
  });
  line(v, [at(t), 27], [at(t), 126], AMBER, .7, .9);
}
function drawGlobe(v, t, [x, y], rx, ry, alpha) {
  range(7).forEach(i => ellipse(v, [x, y], Math.abs(Math.sin(t * .4 + i * .449)) * rx, ry, '#2bd98a', .5, alpha));
  range(7).forEach(i => { const up = (i - 3) * .29; ellipse(v, [x, y + up * ry], Math.sqrt(1 - up * up) * rx, ry * .08, '#2bd98a', .5, alpha); });
}
function drawNode(v, [x, y], kind, heat) {
  const wide = 28, high = 10;
  v.shadowColor = COLORS[kind];
  v.shadowBlur = 6 + heat * 22;
  panel(v, x - wide / 2, y - high / 2, wide, high, 1.5, heat > .05 ? shade(COLORS[kind], .35) : '#061320', COLORS[kind], .9);
  v.shadowBlur = 0;
  label(v, TOOLS[kind].name, x, y + .3, 5.4, heat > .05 ? '#fff' : COLORS[kind], { align: 'center' });
}
function drawCore(v, now, t, people) {
  const share = shareAt(t), broken = t < CURTAIN ? brokenAt(t) : undefined, tint = pictureTint(share, broken), coming = arrival(t), present = people.filter(p => p.actor.i).map(p => p.actor);
  drawGlobe(v, t, HUB, 31, 31, .34);
  present.forEach(a => line(v, personNode(0, t), personNode(a.i, t), a.look.main, .6, .45));
  drawPicture(v, t, PICTURE);
  v.shadowColor = tint;
  v.shadowBlur = 8;
  screenEdge(v, tint + 'cc', PICTURE.x - 1, PICTURE.y - 1, PICTURE.w + 2, PICTURE.h + 2, .7);
  v.shadowBlur = 0;
  // Light runs from the tool to whoever uses it, and on into the part being made.
  const aim = screenCentre(screenPictures[SHOW.work].part(share, share)), onto = [PICTURE.x + clamp(aim[0], 20, 596) * PICTURE.w / 616, PICTURE.y + clamp(aim[1], 20, 176) * PICTURE.w / 616];
  const calm = 1 / (1 + now.busy.size * .13);
  v.save();
  v.globalCompositeOperation = 'lighter';
  now.busy.forEach((job, who) => {
    const from = toolNode(job.kind), bead = personNode(who, t), fade = clamp((t - job.t0) * 3) * clamp((job.t1 - t) * 3 + .2), stops = isPiece(job) ? [from, bead, onto] : [from, bead];
    stops.slice(1).forEach((to, i) => line(v, stops[i], to, COLORS[job.kind], .9, fade * (i ? .4 : .75) * calm));
    range(5).forEach(k => {
      const u = ((t - job.t0) * .7 + k / 5) % 1 * (stops.length - 1), leg = Math.min(stops.length - 2, Math.floor(u)), [a, b] = [stops[leg], stops[leg + 1]], at = [lerp(a[0], b[0], u - leg), lerp(a[1], b[1], u - leg)];
      glow(v, ...at, 5, COLORS[job.kind], fade * Math.min(.9, calm * 2));
      dot(v, at, .5 + .4 * calm, '#ffffff');
    });
    if (isPiece(job)) glow(v, ...onto, 9, COLORS[job.kind], fade * calm * calm);
  });
  v.restore();
  KINDS.forEach((_, kind) => drawNode(v, toolNode(kind), kind, now.work[kind]));
  const size = TEAM.length > 14 ? 2.45 : 3.3;
  present.forEach(a => {
    const node = personNode(a.i, t), at = now.busy.has(a.i), hurt = people.some(p => p.actor === a && p.pose === 'shock');
    dot(v, node, size * (at ? 1.15 : .9), hurt ? ALARM : a.look.main, at ? 14 : 4);
    if (at) screenDisc(v, ...node, size * 1.15 + .8, null, '#ffffff', .6);
    label(v, String(a.i), node[0], node[1] + .3, size * 1.18, a.role === 'tool' ? INK : '#fff', { align: 'center', weight: 800 });
  });
  const lead = personNode(0, t), big = 7;
  dot(v, lead, big + coming * 1.5, '#fff3dc', 14 + coming * 26);
  label(v, '主管', lead[0], lead[1] + .4, big * .78, '#5a3200', { align: 'center', weight: 800 });
  const word = broken ? (broken.healed < 0 ? '受損' : '修復') : share === 1 ? ENDING : share ? '建構中' : '待命';
  const top = PICTURE.y + PICTURE.h + 5.5, said = `${screenNames[SHOW.work]} ${word}`, from = said.length > 9 ? 92 : 46, cells = Math.round((PICTURE.w - from - 28) / 3.2);
  label(v, said, PICTURE.x, top + 5.5, 7.6, '#ffffff', { weight: 800, fit: from - 4 });
  range(cells).forEach(i => { screenBar(v, '#12324a', PICTURE.x + from + i * 3.2, top + 2, 2.4, 7); screenBar(v, tint, PICTURE.x + from + i * 3.2, top + 2, 2.4 * clamp(share * cells - i), 7); });
  code(v, `${Math.floor(share * 100)}%`, PICTURE.x + PICTURE.w, top + 5.8, 9.6, tint, 'right');
}
function drawScreen(v, now, t, people) {
  v.save();
  v.beginPath();
  v.rect(18, 8, 604, 122);
  v.clip();
  range(31).forEach(i => line(v, [18 + i * 20, 8], [18 + i * 20, 130], '#123a55', .4));
  range(6).forEach(i => line(v, [18, 18 + i * 20], [622, 18 + i * 20], '#123a55', .3));
  Object.values(FRAMES).forEach(([x, w]) => drawFrame(v, x, w));
  drawOperations(v, now);
  drawFeed(v, now);
  drawCore(v, now, t, people);
  drawPhases(v, t);
  drawRecent(v, now, t);
  drawTimeline(v, now, t);
  v.restore();
}
