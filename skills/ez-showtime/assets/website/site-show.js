// What the picture shows at a moment: the window with everything in it, the crew over it, then the page on a computer and a phone.
const factsAt = t => {
  const done = steps.filter(({ hit }) => t >= hit), sum = (name, there) => PARTS.reduce((all, part, k) => all + (there(k) ? part.count[name] : 0), 0), begun = k => done.some(step => step.k === k);
  return { elements: sum('elements', begun), letters: sum('letters', begun), pictures: sum('pictures', k => (steps.some(step => step.k === k && step.stage === 'pictures') ? done.some(step => step.k === k && step.stage === 'pictures') : begun(k))) };
};

// A rectangle of the page, taken from its stacked pictures.
function crop(v, set, { x, y, w, h }, to) {
  const sx = to.w / w, sy = to.h / h;
  set.images.forEach((image, i) => {
    const top = Math.max(y, i * set.tall), end = Math.min(y + h, (i + 1) * set.tall, set.h);
    if (end - top > .01) v.drawImage(image, x, top - i * set.tall, w, end - top, to.x, to.y + (top - y) * sy, w * sx, (end - top) * sy + .3);
  });
}
// The page in one of its states: every state is the one before with what the browser drew differently.
function drawState(v, n, top, tall) {
  rect(v, STATES[n].ground, 0, top - 2, PAGE.w, tall + 4);
  STATES.slice(0, n + 1).forEach(state => drawChange(v, state, top, tall));
}
const drawChange = (v, { patches }, top, tall) => patches.forEach(({ x, y, w, h, image }) => { if (y < top + tall && y + h > top) v.drawImage(image, x, y, w, h); });
// A landed step is there at once; pictures come one by one as they are let go.
function drawPreview(v, t, top, tall) {
  const n = stateAt(t), come = n ? between(t, steps[n - 1].hit, steps[n - 1].hit + .12) : 1, next = steps[n];
  drawState(v, come < 1 ? n - 1 : n, top, tall);
  if (come < 1) { v.globalAlpha = come; drawChange(v, STATES[n], top, tall); v.globalAlpha = 1; }
  PICTURES.filter(({ step, hit }) => step === next && t >= hit).forEach(({ shot, step }) => {
    v.save();
    v.beginPath();
    v.rect(shot.x, shot.y, shot.w, shot.h);
    v.clip();
    drawChange(v, STATES[step.state], top, tall);
    v.restore();
  });
}
function inside(v, box, scale, top, paint) {
  v.save();
  v.beginPath();
  v.rect(box.x, box.y, box.w, box.h);
  v.clip();
  v.translate(box.x, box.y - top * scale);
  v.scale(scale, scale);
  paint();
  v.restore();
}

const SMALL_PAGES = STATES.map((_, n) => picture(MAP.w, MAP.h, 1, c => { c.scale(SMALLER, SMALLER); c.beginPath(); c.rect(0, 0, PAGE.w, STATES[n].h); c.clip(); drawState(c, n, 0, HIGHEST); }));
function drawMap(v, t) {
  const { editor: tone } = LOOK, seen = frameOnMap(t);
  rect(v, '#ffffff', MAP.x, MAP.y, MAP.w, MAP.h);
  v.drawImage(SMALL_PAGES[stateAt(t)](), MAP.x, MAP.y, MAP.w, MAP.h);
  panel(v, MAP.x - 1, MAP.y - 1, MAP.w + 2, MAP.h + 2, 1, '#00000000', tone.soft, 1);
  if (t < BUILT) panel(v, seen.x - 2, seen.y, seen.w + 4, seen.h, 2, tone.accent + '22', tone.accent, 2);
}

function drawFiles(v, t) {
  const { editor: tone } = LOOK;
  VIEWS.forEach((view, i) => {
    const now = viewAt(i, t);
    if (!now) return;
    const { step, w0, w1 } = now.writing, own = CREW.find(({ tasks }) => tasks.some(one => one.t0 === w0 && one.t1 === w1 && one.thing === `${view.kind} ${step.k}`));
    now.seen.forEach((row, n) => {
      if (row.of.pieces.some(({ writing }) => writing === now.writing)) { v.globalAlpha = .13; rect(v, tintOf(own.tint), CODE.x, view.y + n * ROW, 345, ROW); v.globalAlpha = 1; rect(v, tintOf(own.tint), CODE.x, view.y + n * ROW, 2.5, ROW); }
      drawRow(v, row, CODE.x, view.y + (n + .5) * ROW);
    });
    if (t < w1 + .3) rect(v, tone.ink, now.caret[0] + 1, now.caret[1] - 7, 1.6, 14);
  });
}
function drawTray(v, t) {
  const { editor: tone } = LOOK;
  SWATCHES.forEach(({ colour, t: come }, i) => t >= come && drawSwatch(v, swatchAt(i), colour));
  PICTURES.forEach(({ shot, hit, i }) => {
    const slot = shelfAt(i), before = PICTURES[i - SHELF.most], own = CREW.flatMap(({ tasks }) => tasks).find(one => one.picture === shot);
    if (before && t < before.hit) return;
    if (t >= own.t0) { if (!PICTURES[i + SHELF.most]) { v.setLineDash([3, 3]); panel(v, slot.x, slot.y, slot.w, slot.h, 4, '#00000000', tone.soft, 1); v.setLineDash([]); if (t >= hit) label(v, '✓', ...middle(slot), 14, tone.accent, { align: 'center' }); } return; }
    drawShot(v, shot, slot);
  });
}
// A real picture of the page, as large as it fits into a place.
const fitted = ({ w, h }, slot) => { const s = Math.min(slot.w / w, slot.h / h), [x, y] = middle(slot); return { x: x - w * s / 2, y: y - h * s / 2, w: w * s, h: h * s }; };
const placeOf = shot => { const { step } = PICTURES.find(one => one.shot === shot), [lastX, lastY] = STATES.at(-1).boxes[step.k]; return { ...shot, x: shot.x - step.box[0] + lastX, y: shot.y - step.box[1] + lastY }; };
const drawShot = (v, shot, slot) => crop(v, FULL, placeOf(shot), fitted(shot, slot));

// ---- What the crew's work shows on the page: frames, true sizes, true edges.
const TONES = { part: '#4a90d9', padding: '#4f9e4f', gap: '#9a5cf0' };
function note(v, words, x, y, color) {
  v.font = `700 12px ${MONO}`;
  const wide = v.measureText(words).width + 14, left = clamp(x, WINDOW.x + 2, WINDOW.x + WINDOW.w - wide - 2), top = clamp(y, WINDOW.y + 2, WINDOW.y + WINDOW.h - 22);
  panel(v, left, top, wide, 19, 3, '#ffffff', color, 1.2);
  label(v, words, left + 7, top + 10, 12, '#2c3646', { font: MONO });
}
const outline = (v, { x, y, w, h }, color, wide) => { v.strokeStyle = color; v.lineWidth = wide; v.strokeRect(x + wide / 2, y + wide / 2, Math.max(1, w - wide), Math.max(1, h - wide)); };
function drawMark(v, { tint }, task, t) {
  const { t0, t1, at, frame, size, area, a, b, edge, part, thing } = task, u = between(t, t0, t1), late = 1 - between(t, t1 + .15, t1 + .55), [x, y] = at(t);
  if (!late) return;
  v.globalAlpha = late;
  if (frame && t < t1) {
    const { x: left, y: up, w, h } = onScreen(frame, t), right = frame.across === 1 ? x : left + w, down = frame.down === 1 ? y : up + h;
    v.setLineDash([6, 4]);
    v.globalAlpha = .07;
    rect(v, tintOf(tint), left, up, Math.max(2, right - left), Math.max(2, down - up));
    v.globalAlpha = 1;
    outline(v, { x: left, y: up, w: Math.max(2, right - left), h: Math.max(2, down - up) }, tintOf(tint), 2);
    v.setLineDash([]);
  }
  if (size) {
    const color = TONES[size.kind], [from, to] = [a, b].map(([left, up]) => { const { x: sx, y: sy } = onScreen({ x: left, y: up, w: 0, h: 0 }, t); return [sx, sy]; }), now = [lerp(from[0], to[0], ease(u)), lerp(from[1], to[1], ease(u))], flat = from[1] === to[1];
    if (area) { const box = onScreen(area, t); v.globalAlpha = .34 * late; rect(v, color, box.x, box.y, flat ? box.w * ease(u) : box.w, flat ? box.h : box.h * ease(u)); v.globalAlpha = late; }
    line(v, from, now, color, 2.5, late);
    [from, now].forEach(([sx, sy]) => (flat ? line(v, [sx, sy - 6], [sx, sy + 6], color, 2.5, late) : line(v, [sx - 6, sy], [sx + 6, sy], color, 2.5, late)));
    v.globalAlpha = late;
    if (u > .7) note(v, `${size.px} px`, (from[0] + to[0]) / 2 + (flat ? -24 : 10), (from[1] + to[1]) / 2 + (flat ? 9 : -10), color);
  }
  if (edge) {
    const spot = onScreen({ x: edge.x ?? 0, y: edge.y ?? 0, w: 0, h: 0 }, t), color = '#ff4d8d';
    v.setLineDash([5, 4]);
    if (edge.x === undefined) line(v, [WINDOW.x, u < 1 ? y : spot.y], [WINDOW.x + WINDOW.w, u < 1 ? y : spot.y], color, 1.6, late); else line(v, [u < 1 ? x : spot.x, WINDOW.y], [u < 1 ? x : spot.x, WINDOW.y + WINDOW.h], color, 1.6, late);
    v.setLineDash([]);
    v.globalAlpha = late;
    if (u === 1) note(v, edge.x === undefined ? `y ${edge.y}` : `x ${edge.x}`, edge.x === undefined ? WINDOW.x + WINDOW.w - 76 : spot.x + 5, edge.x === undefined ? spot.y + 4 : WINDOW.y + WINDOW.h - 24, color);
  }
  if (part !== undefined) {
    const own = boxAt(part, t), box = onScreen(boxed(own), t), { name, many } = PARTS[part];
    outline(v, box, TONES.part, 2);
    note(v, `${name}${many > 1 ? ` × ${many}` : ''}  ${own[2]} × ${own[3]}`, thing.endsWith(' ') ? WINDOW.x + WINDOW.w : box.x + 4, thing.endsWith(' ') ? box.y + box.h - 21 : box.y - 21, TONES.part);
  }
  v.globalAlpha = 1;
}
// What a layout keeps free is seen for a moment when it lands, and so is the frame of every part that has just changed.
function drawLanding(v, t) {
  steps.filter(({ hit }) => t >= hit && t < hit + .7).forEach(({ box, stage, state, hit, n }) => {
    const gone = 1 - between(t, hit + .1, hit + .7);
    if (stage === 'layout') STATES[state].room.forEach(([kind, ...spot]) => { const { x, y, w, h } = onScreen(boxed(spot), t); v.globalAlpha = .42 * gone; rect(v, TONES[kind], x, y, w, h); });
    v.globalAlpha = gone;
    outline(v, onScreen(boxed(box), t), tintOf(n), 3);
    v.globalAlpha = 1;
  });
}
function drawMarks(v, t) {
  v.save();
  v.beginPath();
  v.rect(WINDOW.x, WINDOW.y, WINDOW.w, WINDOW.h);
  v.clip();
  if (t < BUILT) { drawLanding(v, t); CREW.forEach(one => one.tasks.filter(({ t0, t1 }) => t >= t0 && t < Math.min(t1 + .55, BUILT)).forEach(task => drawMark(v, one, task, t))); }
  v.restore();
  CREW.forEach(({ tint, tasks }) => tasks.filter(({ t0, t1, line, small }) => (line || small) && t >= t0 && t < t1 + .2).forEach(({ line, small, t0, at }) => {
    v.globalAlpha = .3;
    if (line) rect(v, tintOf(tint), CODE.x + GUTTER, VIEWS[line.view].y + line.row * ROW, at(t)[0] - CODE.x - GUTTER, ROW);
    v.globalAlpha = 1;
    if (small) outline(v, { x: MAP.x + small.x * SMALLER, y: MAP.y + small.y * SMALLER, w: small.w * SMALLER, h: small.h * SMALLER }, tintOf(tint), 2);
  }));
}

// ---- The crew itself: what is carried, the pointers, their name tags on top.
function drawCrew(v, t) {
  const seen = crewAt(t);
  seen.filter(({ pressed, carries }) => pressed && carries).forEach(({ x, y, carries, one, task }) => {
    if (!task.picture) { const card = { x: x - 10, y: y - 10, w: 62, h: 19 }; return LOOK.carried(v, card, one.tint, () => drawSwatch(v, card, carries.colour)); }
    const u = ease(between(t, task.t0, task.t1)), there = onScreen(task.picture, t), slot = fitted(task.picture, { x: 0, y: 0, w: 60, h: 45 }), w = lerp(slot.w, there.w, u), h = lerp(slot.h, there.h, u), card = { x: x - w / 2, y: y - h * .55, w, h };
    LOOK.carried(v, card, one.tint, () => crop(v, FULL, placeOf(task.picture), card));
  });
  drawPointers(v, t, seen);
}

// ---- The preview: at full width while the page is written, then dragged narrow until the phone's own layout answers.
function drawPane(v, t) {
  const { editor: tone } = LOOK, box = previewAt(t), top = topAt(t), tall = box.h / box.scale;
  if (box.wide === PAGE.w) {
    inside(v, WINDOW, SCALE, top, () => drawPreview(v, t, top, SEEN));
    const bar = barAt(t);
    if (bar.h < WINDOW.h) panel(v, bar.x, bar.y, bar.w, bar.h, 3, tone.soft, '#00000000', 0);
    return;
  }
  rect(v, tone.field, WINDOW.x, WINDOW.y, WINDOW.w, WINDOW.h);
  rect(v, STATES.at(-1).ground, box.x, box.y, box.w, box.h);
  const between = NARROWER.findLast(({ w }) => w >= box.wide), whole = { x: 0, y: 0, w: box.wide, h: Math.min(tall, box.wide === PHONE.w ? PHONE.h : PAGE.h) };
  inside(v, box, box.scale, 0, () => {
    if (box.wide === PHONE.w) crop(v, PHONE, whole, whole);
    else if (between) v.drawImage(between.image, 0, 0);
    else crop(v, FULL, whole, whole);
  });
  [box.x, box.x + box.w].forEach(x => panel(v, x - 3, box.y + box.h / 2 - 28, 6, 56, 3, tone.accent, '#ffffff', 1));
}

function drawWindow(v, box, scale, top) {
  LOOK.browser(v, box);
  rect(v, '#ffffff', box.x, box.y, box.w, box.h);
  const seen = { x: 0, y: top, w: PAGE.w, h: box.h / scale };
  inside(v, box, scale, top, () => crop(v, FULL, seen, seen));
}
// At the end the window makes room for the phone, and both run down the whole page.
const OPEN = { x: 195, y: 100, w: 890, h: Math.min(596, PAGE.h * 890 / PAGE.w) }, LAST = { x: 92, y: 134, w: 790, h: 474 }, POCKET = { x: 968, y: 112, w: 236, h: 511 };
const runAt = t => ease(between(t, SHOWN, SHOWN + LIVE));
function drawDesk(v, t, now) {
  const come = easeOut(between(t, 2, 3.2)), out = between(t, ...LEFT);
  if (!come || out === 1) return;
  // The desk fades as one picture, so it is put together on a sheet of its own first.
  const desk = out ? canvas(v.canvas.width, v.canvas.height).getContext('2d') : v;
  desk.save();
  desk.setTransform(v.getTransform());
  desk.translate(0, (1 - come) * 720);
  drawEditor(desk, now);
  drawFiles(desk, t);
  drawTray(desk, t);
  drawPane(desk, t);
  drawMap(desk, t);
  drawSteps(desk, LISTED, TICKED, t);
  desk.restore();
  if (!out) return;
  v.globalAlpha = 1 - out;
  v.drawImage(desk.canvas, 0, 0, 1280, 720);
  v.globalAlpha = 1;
}
function drawBrowser(v, t) {
  if (t < REVEAL) return;
  const away = ease(between(t, CLEAR, SHOWN)), box = mix({ ...OPEN, h: 596 }, LAST, away), scale = box.w / PAGE.w, reveal = between(t, REVEAL, CLEAR);
  if (reveal < 1) return LOOK.reveal(v, reveal, OPEN, { whole: [WHOLE_PAGE], plates: PLATES }, t);
  drawWindow(v, box, scale, runAt(t) * Math.max(0, PAGE.h - box.h / scale));
  if (away) {
    const phone = { ...POCKET, y: POCKET.y + (1 - easeOut(between(t, CLEAR + .1, SHOWN))) * 660 }, s = phone.w / PHONE.w, tall = phone.h / s, seen = { x: 0, y: runAt(t) * Math.max(0, PHONE.h - tall), w: PHONE.w, h: Math.min(tall, PHONE.h) };
    LOOK.phone(v, phone);
    rect(v, '#ffffff', phone.x, phone.y, phone.w, phone.h);
    inside(v, phone, s, seen.y, () => crop(v, PHONE, seen, seen));
    v.globalAlpha = between(away, .85, 1);
    label(v, '電腦', LAST.x + LAST.w / 2, 632, 16, LOOK.plain.ruler, { align: 'center' });
    label(v, '手機', POCKET.x + POCKET.w / 2, 638, 16, LOOK.plain.ruler, { align: 'center' });
    v.globalAlpha = 1;
  }
}
// The page taken apart into the stages of the part that fills its first window.
const layer = paint => picture(PAGE.w, OPEN.h * PAGE.w / OPEN.w, OPEN.w / PAGE.w, paint), HIGH = OPEN.h * PAGE.w / OPEN.w;
const WHOLE_PAGE = layer(c => crop(c, FULL, { x: 0, y: 0, w: PAGE.w, h: HIGH }, { x: 0, y: 0, w: PAGE.w, h: HIGH }));
const inFirst = k => { const [, y, , h] = STATES.at(-1).boxes[k] ?? [0, 0, 0, 0]; return Math.max(0, Math.min(HIGH, y + h) - y); };
const MAIN = [...PARTS.keys()].sort((a, b) => inFirst(b) - inFirst(a))[0];
const PLATES = steps.filter(({ k }) => k === MAIN).map(({ stage, state }) => ({ name: STAGES[stage], layer: layer(c => drawState(c, state, 0, HIGH)) }));

const size = bytes => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024)).toLocaleString()} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);
const whose = PAGE.cut ? '前段' : '';
const BEGINNING = `${PAGE.cut ? '前段 ' : ''}${WHOLE.sections} 個區塊　${PAGE.lines.toLocaleString()} 行程式碼`;
const ENDING = endingOf(
  [[WHOLE.sections, `${whose}區塊`], [PAGE.lines, '行程式碼'], [WHOLE.elements, `${whose}元素`], [WHOLE.letters, '字', `${WHOLE.letters.toLocaleString()} 個字`], [WHOLE.pictures, '圖片', `${WHOLE.pictures} 張圖`], [WHOLE.links, '連結', `${WHOLE.links} 個連結`], [size(PAGE.bytes), '檔案大小', size(PAGE.bytes)]],
  [PAGE.cut && '網頁很長，區塊到連結只算前段', WHOLE.hidden && `${WHOLE.hidden} 處個資已模糊`, WHOLE.rules && `${WHOLE.rules.toLocaleString()} 條樣式規則`, `主要用色 ${SITE.colours.length} 種`]);

// What the editor tells at a moment.
function toldAt(t) {
  const facts = factsAt(t), landed = stateAt(t);
  return { counts: [['元素', facts.elements], ['字', facts.letters], ['圖片', facts.pictures]], live: t >= ONLINE, wide: previewAt(t).wide, unsaved: unsavedAt(t).map(kind => kind.toUpperCase()), share: landed / steps.length, told: t >= ONLINE ? '蓋好了，這就是原本的網頁' : t >= BUILT ? LISTED.at(-1).title : steps[landed - 1]?.title ?? '' };
}

let latest = 0;
const screen = makeScreen(document.getElementById('stage'));
function draw(t) {
  latest = t;
  const v = screen.begin();
  // At some sizes the last row of points is covered only in part, and the frame before would shine through.
  rect(v, LOOK.edge, 0, 0, 1280, 721);
  if (t < 3.2 || t > LEFT[0]) LOOK.backdrop(v, t);
  drawDesk(v, t, toldAt(t));
  drawBrowser(v, t);
  if (t > 3 && t < LEFT[1]) { drawMarks(v, t); drawCrew(v, t); }
  if (t < 2.6) LOOK.opening(v, t, between(t, 1.9, 2.6), BEGINNING);
  if (t > FINISH) LOOK.finale(v, t - FINISH, ENDING, 'site');
  const u = ease(between(t, ...LEFT)), drop = (1 - easeOut(between(t, 2, 3.2))) * 720;
  LOOK.pigeon(v, t, { finish: FINISH, reveal: REVEAL, bird: [1256, lerp(TOP + HEAD + drop, 96, u), 1], boss: [lerp(TRAY.x + 68, 42, u), lerp(BELOW + drop, 62, u), 1.15] });
  const dark = Math.max(1 - between(t, 0, .4), between(t, TOTAL - .6, TOTAL));
  if (dark) { v.globalAlpha = dark; rect(v, LOOK.edge, 0, 0, 1280, 720); v.globalAlpha = 1; }
}
const seek = play(TOTAL, draw);
window.show = {
  total: TOTAL, seek, snapshot: () => screen.snapshot(() => draw(latest)), finished: SHOWN, desktop: LAST, phone: POCKET, began: START, built: BUILT, online: ONLINE, window: WINDOW, map: MAP, places: PLACES,
  views: VIEWS.map(({ kind, y, rows }) => ({ kind, x: CODE.x, y, w: CODE.w, h: rows * ROW })), steps: steps.map(({ k, stage, title, hit }) => ({ k, stage, title, hit })), narrow: { t0: DRAG.t0, t1: ONLINE - .2 },
  crew: t => crewAt(t).filter(({ seen }) => seen > .5).map(({ seen, one, task, ...told }) => told),
  state: t => ({ facts: factsAt(t), editor: toldAt(t), page: stateAt(t), scrolled: topAt(t), preview: previewAt(t), top: runAt(t) * Math.max(0, PAGE.h - LAST.h / LAST.w * PAGE.w), down: runAt(t) * Math.max(0, PHONE.h - POCKET.h / POCKET.w * PHONE.w), goLive: GO_LIVE }),
};
