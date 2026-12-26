// The screen everyone fills: a picture of the kind of task, as complete as the share of its writes already done.
function sunnyScene(c, x, y, w, h, t) {
  rect(c, '#bfe6f5', x, y, w, h);
  rect(c, '#fff0cf', x, y + h * .4, w, h * .3);
  c.save();
  c.beginPath();
  c.rect(x, y, w, h);
  c.clip();
  blob(c, '#fff7cf', x + w * .8, y + h * .24, Math.round(h * .11), Math.round(h * .11));
  range(3).forEach(i => blob(c, '#ffffff', Math.round(x + (t * 5 + i * w * .4) % (w * 1.2) - w * .1), Math.round(y + h * (.18 + i * .09)), Math.round(h * .13), Math.round(h * .05)));
  range(4).forEach(i => blob(c, i % 2 ? '#a5d39a' : '#b9dfa8', Math.round(x + w * (i * .33)), Math.round(y + h * 1.02), Math.round(w * .24), Math.round(h * .34)));
  const step = (t * w * .1) % (w * 1.2) - w * .1;
  if (h > 34) cat(c, Math.round(x + step), y + h - 3, 'ginger', t, t > CURTAIN ? 'happy' : 'calm');
  range(12).forEach(i => rect(c, PASTELS[i % 4], x + (i * w / 11 + Math.sin(t + i) * 6), y + (noise(i) * h + t * 7) % h, 2, 2));
  c.restore();
}
const PAGE_PARTS = [
  (c, x, y, w, h, u) => { rect(c, '#fff', x, y, w * u, 9); if (u > .5) { heart(c, '#f0705c', x + 6, y + 4); range(3).forEach(i => rect(c, '#e8a9a0', x + w - 50 + i * 16, y + 4, 11, 2)); } },
  (c, x, y, w, h, u, t) => { const tall = Math.round((h * .5) * u); if (tall > 2) sunnyScene(c, x, y + 10, w, tall, t); },
  (c, x, y, w, h, u) => { rect(c, '#ffffff', x + 6, y + 15, 48 * u, 5); rect(c, '#ffffff', x + 6, y + 23, 36 * u, 3); },
  (c, x, y, w, h, u) => { if (u > .3) { box(c, '#f0705c', x + 6, y + 30, 26, 8); rect(c, '#fff', x + 11, y + 33, 16 * u, 2); } },
  ...range(4).map(i => (c, x, y, w, h, u, t) => {
    const wide = (w - 15) / 4, left = x + 3 + i * (wide + 3), tall = Math.round((h * .5 - 15) * u), top = y + h - 3 - tall;
    if (tall < 3) return;
    rect(c, '#fff', left, top, wide, tall);
    if (u < .8) return;
    if (i === 0) range(5).forEach(k => rect(c, CODE[k], left + 3 + k * 5, y + h - 5 - (6 + noise(k + Math.floor(t)) * 9), 3, 6 + noise(k + Math.floor(t)) * 9));
    else if (i === 1) { blob(c, '#ffd9c7', left + 9, y + h - 13, 6, 6); heart(c, '#f0705c', left + 9, y + h - 13); range(3).forEach(k => rect(c, '#d9b8e8', left + 18, y + h - 17 + k * 4, wide - 21, 2)); }
    else if (i === 2) range(12).forEach(k => rect(c, k % 5 ? '#e4d9ff' : '#9b7bf0', left + 3 + k % 4 * 7, y + h - 19 + Math.floor(k / 4) * 5, 5, 4));
    else { range(3).forEach(k => rect(c, GLASS[k], left + 3, y + h - 19 + k * 5, wide - 6, 4)); rect(c, '#56b98a', left + 3, y + h - 19, (wide - 6) * (.4 + .3 * Math.sin(t)), 4); }
  }),
];
function codeScreen(c, { x, y, w, h }, share, t, broken) {
  const cut = Math.round(w * .3);
  rect(c, '#4a3560', x, y, cut, h);
  range(3).forEach(i => rect(c, ['#ff8f7a', '#ffd24a', '#8fd0a0'][i], x + 4 + i * 5, y + 3, 3, 3));
  c.save();
  c.beginPath();
  c.rect(x, y + 8, cut, h - 8);
  c.clip();
  const written = share * 90, rows = Math.floor((h - 12) / 3);
  codeLines(c, x + 5, y + 10, cut - 10, Math.min(rows, Math.floor(written)), Math.max(0, Math.floor(written) - rows));
  if (share < 1 && Math.floor(t * 3) % 2) rect(c, '#fff', x + 5, y + 10 + Math.min(rows - 1, Math.floor(written)) * 3, 4, 2);
  c.restore();
  const left = x + cut + 1, wide = w - cut - 1, each = PAGE_PARTS.length;
  rect(c, '#fff3ea', left, y, wide, h);
  range(Math.ceil(wide / 12)).forEach(i => rect(c, '#ffe4d6', left + i * 12, y, 1, h));
  range(Math.ceil(h / 12)).forEach(i => rect(c, '#ffe4d6', left, y + i * 12, wide, 1));
  PAGE_PARTS.forEach((part, i) => { const u = clamp(share * each - i); if (u) part(c, left, y, wide, h, u, t); });
  if (t > CURTAIN) {
    const u = t - CURTAIN, px = left + wide - 20 - ease(clamp(u * .9)) * (wide - 46), py = y + 60 - ease(clamp(u * .9)) * 26;
    range(6).forEach(i => rect(c, INK, px, py + i, 7 - i, 1));
    range(5).forEach(i => u > 1.1 && heart(c, CODE[i % 6], left + 20 + i * 24, y + 36 - ((u * 14 + i * 9) % 34)));
  }
  return broken && (broken.share < .55 ? { x: left + wide * .3, y: y + 11, w: wide * .5, h: 34 } : { x: left + 3 + (wide - 12) / 4 * Math.floor((broken.share - .5) * 7), y: y + 39, w: (wide - 15) / 4, h: 33 });
}
const CLIPS = range(24).map(i => ({ row: i % 3, k: Math.floor(i / 3) }));
function videoScreen(c, { x, y, w, h }, share, t, broken) {
  const over = ease(clamp((t - CURTAIN - .3) * 1.6));
  rect(c, '#4a3560', x, y, w, h);
  const pw = 74, ph = 40, px = x + 6, py = y + 3;
  sunnyScene(c, px, py, pw, Math.max(8, Math.round(ph * Math.min(1, .25 + share))), t);
  range(3).forEach(i => {
    const left = x + 88 + i * 50;
    rect(c, '#5f4878', left, py, 44, ph);
    if (share > i * .3) { sunnyScene(c, left + 3, py + 3, 38, 20, i * 9 + 2); range(3).forEach(k => { rect(c, '#8a73a8', left + 4, py + 27 + k * 4, 36, 1); rect(c, CODE[(i + k) % 6], left + 4 + noise(i * 3 + k + Math.floor(share * 20)) * 30, py + 26 + k * 4, 4, 3); }); }
  });
  const ty = y + 46, step = (w - 14) / 8;
  range(3).forEach(row => rect(c, '#5f4878', x + 6, ty + row * 9, w - 12, 8));
  CLIPS.forEach(({ row, k }, i) => {
    const u = clamp(share * CLIPS.length - i), wide = Math.round((step - 1) * u), left = Math.round(x + 7 + k * step), top = ty + row * 9;
    if (!wide) return;
    rect(c, ['#ffb9a0', '#c9b3ff', '#8fd8b0'][row], left, top, wide, 8);
    if (row === 0) range(Math.floor(wide / 7)).forEach(n => { rect(c, '#bfe6f5', left + 1 + n * 7, top + 1, 5, 6); rect(c, '#a5d39a', left + 1 + n * 7, top + 5, 5, 2); });
    if (row === 1) range(Math.floor(wide / 6)).forEach(n => rect(c, '#fff', left + 2 + n * 6, top + 3, 4, 2));
    if (row === 2) range(Math.floor(wide / 2)).forEach(n => { const tall = 1 + noise(n + k * 20) * 6 | 0; rect(c, '#3f8f63', left + n * 2, top + 4 - (tall >> 1), 1, tall); });
  });
  const head = x + 7 + (t * 17) % (Math.max(.06, share) * (w - 16));
  rect(c, '#fff', head, ty - 2, 1, 29);
  rect(c, '#ff5f7a', head - 2, ty - 4, 5, 3);
  if (over) {
    const big = { x: lerp(px, x, over), y: lerp(py, y, over), w: lerp(pw, w, over), h: lerp(ph, h, over) };
    sunnyScene(c, Math.round(big.x), Math.round(big.y), Math.round(big.w), Math.round(big.h), t);
    if (over === 1) { rect(c, '#ffffffaa', x + 8, y + h - 7, w - 16, 3); rect(c, '#f0705c', x + 8, y + h - 7, (w - 16) * clamp((t - CURTAIN) / 7), 3); }
  }
  return broken && { x: x + 7 + Math.max(0, broken.share * 8 - 2.5) * step, y: ty - 2, w: step * 2.4, h: 28 };
}
function paperLines(c, x, y, w, rows, u, seed) {
  range(rows).forEach(r => {
    const wide = (r % 5 === 4 ? .55 : .8 + noise(seed + r) * .2) * w * clamp(u * rows - r);
    if (wide >= 1) rect(c, r ? '#c9b3c4' : CODE[seed % 6], x, y + r * 4, wide, r ? 1 : 3);
  });
}
function documentScreen(c, { x, y, w, h }, share, t, broken) {
  const wide = 33, step = 38, left = x + 8;
  rect(c, '#f3e6fb', x, y, w, h);
  range(20).forEach(i => rect(c, '#e8d6f3', x + i * 12, y, 1, h));
  range(6).forEach(i => {
    const u = clamp(share * 6 - i), top = y + 7;
    rect(c, '#d8c3e4', left + i * step + 2, top + 2, wide, h - 14);
    rect(c, u ? '#fffdf8' : '#f9f0fc', left + i * step, top, wide, h - 14);
    if (!u) return;
    paperLines(c, left + i * step + 3, top + 4, wide - 6, 13, u, i);
    if (i % 2 && u > .7) { rect(c, GLASS[i % 5], left + i * step + 3, top + 28, wide - 6, 14); heart(c, CODE[i], left + i * step + 16, top + 34); }
  });
  const over = ease(clamp((t - CURTAIN - .3) * 1.6));
  if (over) {
    const half = Math.round(56 * over), mx = x + w / 2, turn = Math.cos((t - CURTAIN) * 2.2);
    rect(c, '#f3e6fb', x, y, w, h);
    rect(c, '#f0705c', mx - half - 3, y + 5, half * 2 + 6, h - 9);
    [-1, 1].forEach(side => { rect(c, '#fffdf8', side < 0 ? mx - half : mx + 1, y + 7, half - 1, h - 14); paperLines(c, side < 0 ? mx - half + 5 : mx + 6, y + 12, half - 11, 13, 1, side + 3); });
    rect(c, '#fff1dc', turn < 0 ? mx + half * turn : mx, y + 7, Math.abs(half * turn), h - 14);
    range(6).forEach(i => heart(c, CODE[i], x + 18 + i % 3 * 14 + (i > 2 ? 160 : 0), y + 58 - (t * 12 + i * 11) % 50));
  }
  return broken && { x: left + Math.min(5, Math.floor(broken.share * 6)) * step, y: y + 7, w: wide, h: h - 14 };
}
function slide(c, x, y, w, h, i, u) {
  rect(c, GLASS[i % 5], x, y, w, h);
  rect(c, CODE[i % 6], x + w * .08, y + h * .12, w * .5 * clamp(u * 2), Math.max(2, h * .09));
  if (u < .5) return;
  const grow = clamp(u * 2 - 1);
  if (i % 3 === 0) range(5).forEach(k => { const tall = Math.round(h * (.2 + noise(i + k) * .35) * grow); rect(c, CODE[k], x + w * (.12 + k * .16), y + h * .9 - tall, Math.max(2, w * .1), tall); });
  if (i % 3 === 1) { blob(c, '#ffffff', Math.round(x + w * .3), Math.round(y + h * .62), Math.round(h * .22 * grow), Math.round(h * .22 * grow)); heart(c, '#f0705c', Math.round(x + w * .3), Math.round(y + h * .62)); range(3).forEach(k => rect(c, '#fff', x + w * .56, y + h * (.45 + k * .16), w * .34 * grow, Math.max(1, h * .06))); }
  if (i % 3 === 2) range(3).forEach(k => rect(c, '#ffffff', x + w * (.08 + k * .3), y + h * .4, w * .24, h * .48 * grow));
}
function slidesScreen(c, { x, y, w, h }, share, t, broken) {
  const wide = 52, tall = 30, at = i => [x + 7 + i % 4 * 58, y + 5 + Math.floor(i / 4) * 35];
  rect(c, '#5f4878', x, y, w, h);
  range(8).forEach(i => { const u = clamp(share * 8 - i); rect(c, '#73598f', ...at(i), wide, tall); if (u) slide(c, ...at(i), wide, tall, i, u); });
  if (t > CURTAIN + .3) {
    const over = ease(clamp((t - CURTAIN - .3) * 1.6)), shown = Math.floor((t - CURTAIN) / 1.4) % 8, [px, py] = at(0);
    slide(c, Math.round(lerp(px, x, over)), Math.round(lerp(py, y, over)), Math.round(lerp(wide, w, over)), Math.round(lerp(tall, h, over)), shown, 1);
  }
  const [bx, by] = at(broken ? Math.min(7, Math.floor(broken.share * 8)) : 0);
  return broken && { x: bx, y: by, w: wide, h: tall };
}
function dataScreen(c, { x, y, w, h }, share, t, broken) {
  const base = y + h - 8, live = t > CURTAIN ? 1 : 0, cx = x + 184, cy = y + h / 2;
  rect(c, '#fff8ee', x, y, w, h);
  range(6).forEach(i => rect(c, '#f3e2d3', x + 6, base - i * 11, 118, 1));
  range(10).forEach(i => {
    const u = clamp(share * 10 - i), tall = Math.round((14 + noise(i * 3) * 40 + live * Math.sin(t * 5 + i) * 5) * u);
    if (tall > 0) { rect(c, CODE[i % 6], x + 9 + i * 12, base - tall, 8, tall); rect(c, '#ffffff', x + 9 + i * 12, base - tall, 8, 1); }
  });
  const node = i => { const a = i * 1.05 + .3, r = i % 2 ? 28 : 19; return [Math.round(cx + Math.cos(a) * r * 1.6), Math.round(cy + Math.sin(a) * r)]; };
  range(6).forEach(i => { const u = clamp(share * 7 - i - 1); if (u) { strut(c, '#e4d2f0', [cx, Math.round(cy)], node(i), 0, u); if (i && u > .5) strut(c, '#f3dccb', node(i - 1), node(i), 0, u * 2 - 1); } });
  if (share > .05) { blob(c, '#ffb93d', cx, Math.round(cy), 7 + live * Math.round(Math.sin(t * 6)), 7); heart(c, '#ffffff', cx, Math.round(cy)); }
  range(6).forEach(i => { if (share * 7 - i - 1 >= 1) { const [px, py] = node(i); blob(c, CODE[i], px, py, 5, 5); rect(c, '#fff', px - 2, py - 2, 2, 2); } });
  return broken && { x: x + 9 + clamp(Math.floor(broken.share * 10) - 2, 0, 7) * 12, y: y + 6, w: 34, h: h - 14 };
}
const PICTURES = { code: codeScreen, video: videoScreen, document: documentScreen, slides: slidesScreen, data: dataScreen };

function drawScreen(c, t) {
  const { x, y, w, h } = SCREEN, share = shareAt(t), broken = t < CURTAIN && brokenAt(t), glowing = t > CURTAIN ? 1 : .3 + share * .3;
  box(c, '#fff6ea', x - 5, y - 4, w + 10, h + 9);
  rect(c, broken && broken.healed < 0 ? '#ff8f8f' : '#ffc9b8', x - 2, y - 2, w + 4, h + 4);
  const at = PICTURES[SHOW.work](c, SCREEN, share, t, broken);
  if (at) {
    const back = broken.healed > 0 ? ease(clamp(broken.healed * 3)) : 0, slip = (1 - back) * Math.min(5, broken.since * 14);
    c.globalAlpha = 1 - clamp(broken.healed * 3 - 1);
    const middle = r => at.x + at.w / 2 + [0, 3, 6, 2, -3, -6, -2, 3][Math.floor(r / 3) % 8], tone = back > .8 ? '#bff5cf' : '#ffb3b3', gap = (1 - back) * 3;
    range(Math.floor(at.h)).forEach(r => {
      rect(c, tone, at.x - gap, at.y + r - slip * .4, Math.round(middle(r) - at.x), 1);
      rect(c, tone, middle(r) + gap, at.y + r + slip, Math.round(at.x + at.w - middle(r)), 1);
      if (back < .8) [[middle(r) - gap - 1, -slip * .4], [middle(r) + gap, slip]].forEach(([left, drop]) => rect(c, '#a3203a', left, at.y + r + drop, 2, 1));
    });
    if (back < .8) [[.35, -9, -5], [.6, 10, 4], [.75, -8, 5]].forEach(([k, dx, dy]) => { const r = k * at.h | 0; strut(c, '#a3203a', [middle(r) | 0, at.y + r | 0], [middle(r) + dx | 0, at.y + r + dy | 0], 0, 1); });
    else range(6).forEach(i => rect(c, '#2f8f52', at.x + at.w / 2 - 3 + i, at.y + at.h / 2 + 3 - i, 2, 3));
    c.globalAlpha = 1;
    if (broken.healed > 0) range(14).forEach(i => spark(c, PASTELS[i % 4], at.x + at.w / 2 + Math.cos(i * .45) * broken.healed * 60, at.y + at.h / 2 + Math.sin(i * .45) * broken.healed * 36, i % 2));
  }
  aura(c, x + w / 2, y + h / 2, 150, '#ffe0b8', glowing * .16);
}
function drawStreams(c, t) {
  JOBS.filter(j => j.ok && t > j.t0 + .4 && t < j.t1 + 1).forEach(job => {
    const from = spot(job.seat.x, job.seat.y - 46), share = shareAt(t), to = spot(SCREEN.x + 20 + noise(job.id) * (SCREEN.w - 40), SCREEN.y + 14 + noise(job.id + 7) * 40);
    const path = k => [lerp(from.x, to.x, k), lerp(from.y, to.y, k) - Math.sin(k * Math.PI) * (from.y > 280 ? -8 : 14)];
    if (isPiece(job)) range(9).forEach(i => {
      const k = ((t - job.t0) * .9 + i / 9) % 1;
      if (t - job.t0 > k && t < job.t1 + (1 - k) * .6) rect(c, CODE[(i + job.id) % 6], ...path(ease(k)), 3, 2);
    });
    const u = (t - job.t1) / .8;
    if (u < 0 || u > 1 || job.name === 'agent') return;
    range(5).forEach(i => { const k = ease(clamp(u - i * .05)), [px, py] = path(k); blob(c, i ? shade(COLORS[job.kind], 1.25) : '#ffffff', Math.round(px), Math.round(py), 3 - (i >> 1), 3 - (i >> 1)); });
    aura(c, ...path(ease(u)), 16, COLORS[job.kind], .8);
  });
}
