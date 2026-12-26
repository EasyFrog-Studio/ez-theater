// A warm office at home, cut open so that everyone at work can be seen at once.
const FLOORS = [TOP, MIDDLE, GROUND], WALLS = { x: 132, w: 504 };
const SIDE = { read: 1, skill: 1, web: -1, run: 1, mcp: 1, other: -1, agent: 1 };
const sideOf = seat => (seat.y === MIDDLE ? (seat.x < 384 ? 1 : -1) : 0);

function wallpaper(b, x, y, w, h, base, mark, pattern) {
  rect(b, base, x, y, w, h);
  if (pattern === 'stripes') range(Math.floor((w - 4) / 10)).forEach(i => rect(b, mark, x + 4 + i * 10, y, 4, h));
  if (pattern === 'dots') range(Math.floor(h / 9)).forEach(r => range(Math.floor(w / 12)).forEach(i => rect(b, mark, x + r % 2 * 6 + 3 + i * 12, y + r * 9 + 4, 2, 2)));
  if (pattern === 'checks') range(Math.ceil(h / 8)).forEach(r => range(Math.ceil(w / 8)).forEach(i =>
    (r + i) % 2 && rect(b, mark, x + i * 8, y + r * 8, Math.min(8, w - i * 8), Math.min(8, h - r * 8))));
  rect(b, '#e2c3a0', x, y + h - 6, w, 1);
  rect(b, '#fff6e6', x, y + h - 5, w, 5);
}
function paneAt(b, x, y, w, h) {
  box(b, PAPER, x, y, w, h);
  sky(b, x + 2, y + 2, w - 4, h - 4);
  cloud(b, x + w * .55, y + h * .4, .6);
  rect(b, PAPER, x + w / 2 - 1, y, 2, h);
  rect(b, PAPER, x, y + h / 2, w, 1);
  [x - 3, x + w - 2].forEach(left => { rect(b, '#ff9db8', left, y - 2, 5, h + 3); rect(b, '#ffc6d4', left + 1, y - 2, 1, h + 3); });
}
function plant(b, x, y) {
  range(13).forEach(i => rect(b, ['#6fb37a', '#4f9a63', '#93cd8f'][i % 3], x + (noise(i + x) - .5) * 17 - 1, y - 8 - noise(i * 3 + x) * 15, 4, 3));
  box(b, '#f0a37c', x - 4, y - 8, 9, 8);
}
function paintOffice(b) {
  sky(b, 0, 0, 640, 330);
  sunOrMoon(b, 116, 26, 12);
  [[40, 316, 120, 60], [600, 320, 120, 56]].forEach(([x, y, rx, ry], i) => blob(b, light.hills[i], x, y, rx, ry));
  rect(b, light.grass, 0, 324, 640, 40);
  range(90).forEach(i => rect(b, i % 4 ? shade(light.grass, .85) : ['#ffd24a', '#ff9db8', '#fff'][i % 3], noise(i) * 640, 326 + noise(i + 4) * 34, 2, 2));
  range(32).forEach(r => {
    const x = 166 - r * 1.3, w = 436 + r * 2.6;
    rect(b, INK, x - 1, 4 + r, w + 2, 1);
    if (r) rect(b, r % 8 < 6 ? '#f0917c' : '#d46f5c', x, 4 + r, w, 1);
  });
  rect(b, INK, WALLS.x - 2, 36, WALLS.w + 4, 290);
  [[36, 72, '#fff0d8', '#ffe6c0', 'stripes'], [114, 116, '#ffe9e2', '#ffdcd2', 'dots'], [236, 82, '#f1ebff', '#e6dcfb', 'stripes']].forEach(([y, h, ...paper]) => wallpaper(b, WALLS.x, y, WALLS.w, h, ...paper));
  FLOORS.forEach(y => { rect(b, '#e2b184', WALLS.x, y, WALLS.w, 6); rect(b, '#f7d3a8', WALLS.x, y, WALLS.w, 1); rect(b, '#b57f55', WALLS.x, y + 5, WALLS.w, 1); });
  LIFTS.forEach(x => { rect(b, '#ffffff77', x - 11, 44, 22, GROUND - 44); [x - 12, x + 10].forEach(left => rect(b, '#d9b8e8', left, 44, 2, GROUND - 44)); });
  range(4).forEach(i => {
    box(b, '#f7c98f', 164 + i * 30, 62, 27, 46);
    range(3).forEach(r => { rect(b, '#e0a868', 166 + i * 30, 64 + r * 15, 23, 13); rect(b, '#fff6ea', 173 + i * 30, 67 + r * 15, 9, 4); rect(b, INK, 175 + i * 30, 74 + r * 15, 5, 1); });
  });
  box(b, '#e6d6ff', 316, 54, 108, 44);
  range(7).forEach(i => [0, 1].forEach(r => { box(b, ['#ffd24a', '#ff9db8', '#8fd0a0', '#8ecbe8', '#c9b0ff'][(i + r * 2) % 5], 322 + i * 15, 60 + r * 20, 8, 9); rect(b, '#b87a4b', 325 + i * 15, 69 + r * 20, 2, 5); }));
  range(3).forEach(i => paneAt(b, 450 + i * 52, 48, 44, 50));
  plant(b, 438, TOP);
  range(4).forEach(i => paneAt(b, i < 2 ? 166 + i * 44 : 516 + (i - 2) * 44, 126, 32, 32));
  box(b, '#fffdf8', 390, 244, 70, 42);
  range(3).forEach(i => { heart(b, CODE[i], 398, 254 + i * 11); rect(b, '#d9c8bb', 405, 253 + i * 11, 26 + i * 5, 2); });
  range(3).forEach(i => rect(b, PASTELS[i], 443, 250 + i * 11, 10, 8));
  if (!CROWD) {
    box(b, '#ffc6d4', 306, 296, 52, 18);
    [302, 354].forEach(x => box(b, '#ffb0c4', x, 290, 8, 28));
    blob(b, '#c9b8f5', 330, 296, 7, 5);
  }
  box(b, '#e8bd8b', 553, 298, 24, 20);
  box(b, '#fffdf4', 555, 284, 11, 14);
  rect(b, INK, 557, 288, 7, 4);
  box(b, '#ff9db8', 569, 291, 6, 7);
  plant(b, 370, GROUND);
}
const office = backdrop(paintOffice);
const usedSeats = Object.values(JOBS.reduce((all, j) => ({ ...all, [`${j.seat.x} ${j.seat.y}`]: { ...j.seat, name: j.name } }), {}));
function drawFurniture(c, t) {
  (CROWD ? usedSeats.filter((s, i, all) => all.findIndex(o => o.y === s.y && o.name === s.name && Math.abs(o.x - s.x) < 14) === i) : usedSeats).forEach(({ x, y, name }) => {
    const side = sideOf({ x, y }) || SIDE[name], job = JOBS.find(j => j.seat.x === x && j.seat.y === y && t >= j.t0 && t < j.t1);
    if (name === 'write') {
      box(c, '#ffc6d4', x - side * 7 - 4, y - 24, 6, 15);
      rect(c, '#b57f55', x - 6, y - 8, 13, 2);
      rect(c, '#b57f55', x - 1, y - 6, 3, 6);
      box(c, '#f7d3a8', x + side * 22 - 11, y - 13, 22, 3);
      [x + side * 22 - 9, x + side * 22 + 7].forEach(leg => rect(c, '#b57f55', leg, y - 9, 2, 9));
      [[29, 0], [18, 1]].forEach(([dx, k]) => {
        box(c, '#fffdf8', x + side * dx - 6, y - 28 - k * 2, 12, 11);
        rect(c, job ? '#5a4478' : '#d8cbe8', x + side * dx - 5, y - 27 - k * 2, 10, 9);
        if (job) codeLines(c, x + side * dx - 4, y - 26 - k * 2, 8, 4, t * 14 + k * 9, 2);
      });
    }
    if (name === 'run') {
      box(c, '#fff6ea', x + side * 25 - 13, y - 26, 26, 26);
      rect(c, '#cfe8c6', x + side * 25 - 11, y - 18, 22, 11);
      rect(c, '#f0705c', x + side * 14, y - (job ? 20 : 33), 2, 9);
      blob(c, '#ff8f7a', x + side * 14 + 1, y - (job ? 20 : 35), 2, 2);
    }
    if (name === 'mcp') {
      rect(c, '#8a73a8', x - 6, y - 8, 12, 2);
      box(c, '#d6ddff', x + side * 24 - 11, y - 24, 22, 24);
      range(6).forEach(i => rect(c, (t * 4 + i | 0) % 3 ? '#6b7fe6' : '#ffd24a', x + side * 24 - 8 + i % 3 * 6, y - 18 + (i > 2) * 6, 3, 3));
    }
  });
}
function drawLifts(c, t, people) {
  people.filter(p => p.pose === 'lift').forEach(p => {
    aura(c, p.x, p.y - 14, 24, '#ffd0f0', .5);
    rect(c, '#c9a3e8', p.x - 10, p.y, 20, 3);
    rect(c, '#fff', p.x - 9, p.y, 18, 1);
    range(4).forEach(i => rect(c, PASTELS[i], p.x - 7 + i * 4, p.y + 5 + (t * 30 + i * 5) % 14, 2, 3));
  });
}

function moodOf(p, t) {
  if (p.pose === 'cheer') return 'happy';
  if (p.pose === 'shock') return 'sad';
  return FIXES.some(f => f.fixed && t > f.fixed.t1 && t < f.fixed.t1 + 1.2) ? 'happy' : 'calm';
}
function drawPerson(c, p, t) {
  const beat = Math.floor((t + p.actor.i * .37) * (p.pose === 'work' ? 9 : p.pose === 'walk' ? 8 : 3)) % 2, mood = moodOf(p, t);
  // The last tenth of a job shows how it ended, which nobody knows of a call without an answer.
  const kind = p.pose === 'work' ? p.job.name : null, u = kind ? Math.min(partOf(p.job, t), p.job.ok || p.job.failed ? 1 : .85) : 0, s = kind ? t - p.job.t0 : 0, seat = p.job ? p.job.seat : null;
  const hop = p.pose === 'cheer' ? Math.abs(Math.sin(t * 6 + p.actor.i)) * 8 : kind === 'skill' ? 4 + Math.sin(s * 4) * 3 : p.pose === 'shock' ? Math.max(0, 8 - (t - p.job.t1) * 24) : 0;
  const side = seat ? sideOf(seat) || SIDE[p.job.name] : p.last && p.last.seat ? sideOf(p.last.seat) || SIDE[p.last.name] : p.facing;
  const facing = p.pose === 'walk' ? p.facing : p.gathered || p.pose === 'cheer' || p.pose === 'rest' ? (p.x < 384 ? 1 : -1) : side;
  if (kind) ACTS[kind](c, Math.round(p.x), p.y - (p.actor.i ? 0 : 4), u, s, side, p.job.failed);
  rect(c, '#5a353030', p.x - 9, p.y - 1, 18, 2);
  if (!p.actor.i) return drawBoss(c, p, t, { mood, hop, facing });
  const act = kind || (p.ready || p.pose === 'lift' ? 'wait' : p.pose);
  worker(c, Math.round(p.x), Math.round(p.y - hop), p.actor, { act, frame: kind === 'run' ? Number(u > .15 && !(u < .3)) : beat, facing, mood });
  if (kind === 'skill') range(4).forEach(i => spark(c, '#ffd24a', p.x - 12 + i * 8, p.y - 4 - (t * 30 + i * 11) % 40, i % 2));
}
function drawBoss(c, p, t, { mood, hop, facing }) {
  const calm = mood === 'sad' ? 'calm' : mood, x = Math.round(p.x);
  bossCat(c, x, p.y - (mood === 'happy' ? 0 : hop), { t, mood: p.pose === 'pat' ? 'sad' : calm, pose: p.pose === 'walk' ? 'walk' : 'stand', facing });
  if (p.pose === 'work' && p.job.name === 'agent') { strut(c, COATS.ginger.base, [x + 12, p.y - 16], [x + 20, p.y - 26], 0, 1); strut(c, '#a45a4a', [x + 20, p.y - 26], [x + 30, p.y - 42], 0, 1); rect(c, '#ffd24a', x + 30, p.y - 45, 4, 4); }
  if (p.pose === 'pat') {
    const pat = Math.floor(t * 6) % 2 * 3;
    const side = p.visit.broken.seat.x < p.x ? -1 : 1;
    strut(c, COATS.ginger.base, [x + side * 14, p.y - 17], [x + side * 24, p.y - 36 + pat], 0, 1);
    range(3).forEach(i => heart(c, ['#ff7f9d', '#ffb0c4', '#c9b0ff'][i], x + side * 20 - 9 + i * 9, p.y - 48 - (t * 16 + i * 8) % 22));
  }
  if (p.hurry) range(3).forEach(i => rect(c, '#ffffff', x - p.facing * (24 + i * 6), p.y - 12 - i * 7, 8, 1));
}
function drawReactions(c, t, people) {
  FIXES.forEach(({ broken, fixed, party }) => {
    const s = t - broken.t1;
    if (s >= 0 && s < 1) people.filter(p => p.actor.i !== broken.who && p.pose !== 'walk').slice(0, 9).forEach(p => { rect(c, INK, p.x - 2, headOf(p) - 15, 5, 11); rect(c, '#ff7a5a', p.x - 1, headOf(p) - 14, 3, 5); rect(c, '#ff7a5a', p.x - 1, headOf(p) - 7, 3, 2); });
    const joy = fixed ? t - fixed.t1 : -1;
    if (joy < 0 || joy > 1.2) return;
    range(26).forEach(i => rect(c, [...PASTELS, '#fff'][i % 5], fixed.seat.x + Math.cos(i * 2.4) * joy * 46, fixed.seat.y - 44 + Math.sin(i * 2.4) * joy * 30 + joy * joy * 26, 3, 2));
    if (!party) return;
    const hands = [(fixed.seat.x + party.seat.x) / 2, fixed.seat.y - 43];
    range(10).forEach(i => { const a = i * .628, r = 5 + joy * 14; spark(c, i % 2 ? '#ffd24a' : '#ff7fa8', hands[0] + Math.cos(a) * r, hands[1] + Math.sin(a) * r, true); });
  });
}
function drawFinish(c, t) {
  const rise = ease(clamp((t - GATHERED + 1.4) * 1.5)), pressed = t > CURTAIN - .12;
  if (!rise) return;
  const y = MIDDLE + 14 - rise * 14;
  c.save();
  c.beginPath();
  c.rect(350, 150, 70, MIDDLE - 150);
  c.clip();
  box(c, '#fff6ea', 392, y - 16, 24, 16);
  blob(c, '#d9553f', 404, y - 17, 9, 2);
  blob(c, '#ff7f6a', 404, y - (pressed ? 18 : 21), 8, 3);
  c.restore();
  aura(c, 404, y - 20, 22 + Math.sin(t * 8) * 4, '#ff9d8a', .6 * rise);
}
function drawRays(c, t) {
  const u = t - CURTAIN;
  if (u < 0) return;
  const { x, y, w, h } = SCREEN, cx = x + w / 2, cy = y + h / 2;
  c.save();
  range(12).forEach(i => {
    const a = i / 12 * Math.PI * 2 + u * .12;
    c.globalAlpha = .4 * clamp(u * 2);
    c.fillStyle = i % 2 ? '#ffd98a' : '#ffb9a0';
    c.beginPath();
    c.moveTo(cx, cy);
    c.lineTo(cx + Math.cos(a) * 420, cy + Math.sin(a) * 420);
    c.lineTo(cx + Math.cos(a + .2) * 420, cy + Math.sin(a + .2) * 420);
    c.fill();
  });
  c.restore();
  aura(c, cx, cy, 260, '#ffe9a8', bump(u, 1.6));
}
function drawHouse(c, t, people) {
  c.drawImage(office(), 0, 0);
  const open = TEAM.some(a => Math.abs(t - a.start - .3) < .7);
  box(c, '#8fd0a0', 580, 272, 24, 46);
  rect(c, open ? '#fff3c4' : '#6fb37a', 583, 276, 18, 38);
  lightTheRoom(c, [[230, 74, 70], [370, 74, 60], [520, 74, 70], [384, 160, 150, .25], [200, 190, 60], [570, 190, 60], [230, 280, 70], [430, 270, 60], [520, 280, 60]]);
  drawRays(c, t);
  drawScreen(c, t);
  [[178, 62, 'grey'], [262, 62, 'tuxedo']].forEach(([x, y, coat]) => cat(c, x, y, coat, t, t > CURTAIN ? 'happy' : 'calm'));
  CUSHIONS.slice(0, 12).forEach((x, k) => blob(c, PASTELS[k % 4], x, MIDDLE - 2, 6, 2));
  drawFurniture(c, t);
  drawLifts(c, t, people);
  drawFinish(c, t);
  FIXES.forEach(({ broken }) => {
    const s = t - broken.t1;
    if (s >= 0 && s < 3) failing(c, broken.seat.x + (sideOf(broken.seat) || SIDE[broken.name]) * 25, broken.seat.y, s);
  });
  [...people].sort((a, b) => a.y - b.y || !a.actor.i - !b.actor.i || (a.pose === 'work') - (b.pose === 'work')).forEach(p => drawPerson(c, p, t));
  drawStreams(c, t);
  drawReactions(c, t, people);
  drawPigeon(c, t);
}

function drawSide(v, t, now) {
  card(v, 6, 12, 118, 58, '#c9b8f5');
  SHOW.phases.forEach((phase, i) => {
    const lit = phase === phaseAt(t), y = 24 + i * 12;
    if (lit) panel(v, 11, y - 5.6, 108, 11.2, 5, PASTELS[i], INK, .8);
    dot(v, [19, y], 2, lit ? INK : '#d9c3b0');
    cute(v, phase, 26, y, 8, lit ? DARK : '#80604f', { align: 'left', weight: lit ? 800 : 600 });
  });
  card(v, 6, 82, 118, 112, '#ffc6cf');
  countRows(v, now, { x: 13, y: 93, w: 104, step: 13, size: 8 });
  card(v, 6, 206, 118, 64, '#a9dbb0');
  totalRows(v, now, { x: 13, y: 218, w: 104, step: 13.6, size: 8.4 });
  if (HOUSE_MIXED) {
    card(v, 6, 282, 118, 20, '#ffe5a8');
    cute(v, ACTORS[0].name, 65, 292, 8.4, DARK, { fit: 106 });
  }
}
const CARD_AT = CURTAIN + 2.6;
function numbersCard(v, t, now) {
  const u = t - CARD_AT;
  if (u <= 0) return;
  const shown = ease(clamp(u * 2)), ending = teamEnding(now), high = endingHigh(ending);
  v.save();
  v.globalAlpha = shown;
  v.translate(300, 706 - high + (1 - shown) * 60);
  card(v, 0, 0, 940, high, '#ffc6cf');
  endingCard(v, ending, { x: 470, w: 860, u });
  v.restore();
}
const stage = makeStage(document.getElementById('stage'));
const NO_WRITING = [{ x: 0, y: 0, w: 128, h: 360 }, SCREEN, { x: 180, y: 326, w: 420, h: 34 }];
// Bubbles step aside from the gauge, the globe or the star their person is holding up.
function labelsAt(t, people) {
  const shown = people.map(p => ({
    ...p, nudge: p.job && ['run', 'mcp', 'skill'].includes(p.job.name) ? -SIDE[p.job.name] * (CROWD ? 8 : 22) : 0,
    job: p.job ? { ...p.job, t: p.job.t0, failed: p.pose === 'shock' } : null,
  }));
  return placeLabels({ people: shown, t, signs: [], welcome: { x: 200, y: 14, w: 210, h: 14 }, keepOut: NO_WRITING });
}
let latest = 0;
function draw(t) {
  latest = t;
  const { c, v } = stage, now = tally(t), people = peopleAt(t);
  v.lineJoin = 'round';
  drawHouse(c, t, people);
  const view = stage.show(320, 180, 1);
  view.inWorld();
  if (t <= CURTAIN) drawSide(v, t, now);
  drawLabels(v, labelsAt(t, people), now, t);
  view.onScreen();
  if (t <= CURTAIN) drawLine(v, t);
  if (t > CURTAIN) petals(v, t - CURTAIN);
  numbersCard(v, t, now);
  v.globalAlpha = Math.max(clamp(1 - (t - CURTAIN) / .3) * (t > CURTAIN), clamp((t - TOTAL + .8) / .8));
  rect(v, CREAM, 0, 0, 1280, 720);
  v.globalAlpha = 1;
  drawOpening(v, t, document.title);
}
// A failure or a repair cuts in at once. Otherwise the large line names somebody who is at it right now.
const LINES = [];
range(Math.ceil(WORK_END * 10) + 12).map(i => i / 10).forEach(t => {
  const last = LINES.at(-1), going = job => t >= job.t0 && t < job.t1 + .5;
  if (last && going(last.job) && t - last.t < 2.2) return;
  const job = JOBS.filter(going).sort((a, b) => a.t0 - b.t0).at(-1);
  if (job && !(last && last.job === job)) LINES.push({ t, job });
});
function drawLine(v, t) {
  const news = NEWS.filter(n => t >= n.t && t < n.until).at(-1), said = LINES.filter(l => l.t <= t).at(-1), job = news ? news.job : said && t < said.job.t1 + .5 ? said.job : null;
  if (!job) return;
  const over = t >= job.t1, bad = job.failed && over, repaired = news && !bad, [x, y, w, h] = [380, 656, 800, 58];
  panel(v, x, y, w, h, h / 2, bad ? '#ffe3e3' : PAPER, bad ? OOPS : COLORS[job.kind], 4);
  pixelIcon(v, job.kind, x + h * .3, y + h * .14, h * .72, bad);
  const lines = over && job.lines ? `　+${job.lines} 行` : '';
  cute(v, `${ACTORS[job.who].name}　${job.deed}${bad ? '　失敗了！' : repaired ? '　這次成功了！' : lines}`, x + w / 2 + h * .3, y + h / 2 + 1, h * .58, bad ? OOPS : TOOLS[job.kind].deep, { fit: w - h * 1.7 });
}
document.body.style.background = CREAM;
const seek = play(TOTAL, draw);
lightSwitch(() => draw(latest));
window.show = {
  total: TOTAL, floors: FLOORS, lifts: LIFTS, seek, snapshot: stage.snapshot,
  state: t => ({
    people: peopleAt(t).map(({ actor, x, y, pose, job }) => ({ name: actor.name, duty: DUTIES[actor.i], x, y, pose, doing: pose === 'work' ? job.deed : null, failing: pose === 'shock' })),
    pigeon: t > CURTAIN ? null : pigeonAt(t), phase: phaseAt(t), made: shareAt(t), cracked: t < CURTAIN && Boolean(brokenAt(t)),
    labels: Object.values(labelsAt(t, peopleAt(t))).flat().map(({ x, y, w, h }) => ({ x, y, w, h })),
  }),
};
