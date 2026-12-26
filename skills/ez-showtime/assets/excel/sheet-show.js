const { ink, paper, grid, accent } = tone, all = [0, 0, VIEW.w, VIEW.h];
const HOT = LOOK.night ? '#0a62d0' : '#e0507a';
const sheetPicture = paint => picture(VIEW.w, VIEW.h, VIEW.scale, paint);
const LAYERS = {
  fills: sheetPicture(c => { CELLS.forEach(cell => fillCell(c, cell, cell.box)); CELLS.forEach(cell => barCell(c, cell, cell.box)); CELLS.forEach(cell => edgeCell(c, cell, cell.box)); }),
  plain: sheetPicture(c => CELLS.forEach(cell => cell.kind !== 'blank' && writeCell(c, cell, cell.box, cell.text, ink))),
  words: sheetPicture(c => CELLS.forEach(cell => cell.kind !== 'blank' && writeCell(c, cell, cell.box, cell.text))),
  formulas: sheetPicture(c => CELLS.forEach(({ box, formula }) => { if (!formula) return; c.strokeStyle = ink; c.strokeRect(box.x + .5, box.y + .5, box.w, box.h); label(c, formula, box.x + 3, box.y + box.h / 2, 11, ink, { font: MONO, fit: box.w - 6, weight: 400 }); })),
  charts: sheetPicture(c => charts.forEach(({ chart }) => drawChart(c, chart))),
};
const PLATES = [{ name: '格式', layer: LAYERS.fills }, { name: '內容', layer: LAYERS.plain }, formulaCells.length && { name: '公式', layer: LAYERS.formulas }, charts.length && { name: '圖表', layer: LAYERS.charts }].filter(Boolean);
const PRODUCT = sheetPicture(c => {
  rect(c, '#ffffff', ...all);
  if (SHEET.grid) { TABLE.X.filter(x => x <= VIEW.w).forEach(x => rect(c, '#e1e1e1', x, 0, 1, VIEW.h)); TABLE.Y.filter(y => y <= VIEW.h).forEach(y => rect(c, '#e1e1e1', 0, y, VIEW.w, 1)); }
  SHEET.merges.forEach(([r, c0]) => { const { x, y, w, h } = TABLE.box(r, c0); rect(c, '#ffffff', x + 1, y + 1, w - 1, h - 1); });
  [LAYERS.fills, LAYERS.words].forEach(layer => c.drawImage(layer(), ...all));
});
function pasteCell(v, layer, { x, y, w, h }) {
  const sharp = VIEW.scale * DENSITY;
  if (w > 0 && h > 0) v.drawImage(layer(), x * sharp, y * sharp, w * sharp, h * sharp, x, y, w, h);
}

// ---- Plain cells, as typed: numbers right, words left, no format yet.
const PLAIN_FONT = `Calibri, ${FONT}`;
function writePlain(v, { text = '', kind, hidden }, { x, y, w, h }, { color = ink, bold = false, loose = false } = {}) {
  if (w < 3) return;
  if (hidden) return mosaic(v, hidden, { x, y, w, h }, color);
  const right = kind === 'number' || kind === 'date', font = size => `${bold ? 700 : 400} ${size}px ${PLAIN_FONT}`;
  v.font = font(14.5);
  if (right && /^-?\d*\.\d+$/.test(text)) for (let digits = 9; digits > 1 && v.measureText(text).width > w - 6; digits--) text = String(+(+text).toPrecision(digits));
  const wide = v.measureText(text).width;
  // A word a little too wide is set smaller; one far too wide is cut off by its neighbour.
  if (wide > w - 6 && !loose) v.font = font(14.5 * Math.max((w - 6) / wide, right ? 0 : .72));
  v.save();
  if (!loose) { v.beginPath(); v.rect(x, y, w - 1, h); v.clip(); }
  v.textBaseline = 'middle';
  v.textAlign = right ? 'right' : 'left';
  v.fillStyle = color;
  v.fillText(text, right ? x + w - 3 : x + 4, y + h / 2 + 1);
  v.restore();
}
function writeItem(v, item, t, known, place) {
  const now = track => { if (!known.has(track)) known.set(track, trackAt(track, t)); return known.get(track); };
  const gone = goneAt(item), { x, w, dy = 0 } = now(item.col), { y: own, h } = now(item.row), y = own + dy;
  if (t < item.born || t > gone + .25 || place.y + y * place.s > AREA.y + AREA.h || place.y + (y + h) * place.s < AREA.y || w < 3) return;
  const say = sayAt(item, t), age = t - item.born, box = { x, y, w: item.typed ? w * between(age, 0, .3) : w, h }, turned = t - say.t < .35 && say.t > 0, fresh = item.result && age < .35;
  // While its figure slides into a total, the figure in the table stands back.
  const back = folds.reduce((most, { t0, t1, own }) => (own.has(item) ? Math.max(most, Math.min(between(t, t0, t0 + .12), 1 - between(t, t1, t1 + .25))) : most), 0);
  v.globalAlpha = (1 - back * .8) * (item.typed || item.born < 0 || item.result ? 1 : between(age, 0, .06)) * (t > gone ? 1 - between(t, gone, gone + .25) : 1);
  writePlain(v, say, box, { color: fresh || turned ? HOT : ink, bold: item.head, loose: item.loose && age > .3 });
  v.globalAlpha = 1;
}
const folds = marks.filter(({ kind }) => kind === 'fold').map(({ t0, t1, cells }) => ({ t0, t1, own: new Set(cells.map(({ item }) => item)) }));
SOURCES.forEach(source => {
  source.picture = picture(source.W, source.H, WORK.s, c => {
    source.X.forEach(x => rect(c, grid, x, 0, 1, source.H));
    source.Y.forEach(y => rect(c, grid, 0, y, source.W, 1));
    source.cells.forEach(cell => writePlain(c, cell, source.box(cell.r, cell.c), { bold: cell.r === source.head }));
  });
});

// ---- Marks over the sheet, in window units.
const glowing = (v, color, paint) => { v.save(); if (LOOK.night) { v.shadowColor = color; v.shadowBlur = 8 * DENSITY; } paint(); v.restore(); };
function drawLit(v, box, { tint, key }, u, t) {
  const color = tintOf(tint), part = { ...box, h: box.h * u };
  if (part.w < 1 || part.h < 1) return;
  if (!LOOK.night && !key) return LOOK.reads(v, box, tint, u, t);
  rect(v, color + (key ? '42' : '26'), part.x, part.y, part.w, part.h);
  if (key) return;
  glowing(v, color, () => { v.strokeStyle = shade(color, .75); v.lineWidth = 2; v.strokeRect(part.x, part.y, part.w, part.h); });
}
function drawThread(v, from, to, tint, u) {
  const color = shade(tintOf(tint), .8), bend = (to[0] - from[0]) * .45, path = () => { v.beginPath(); v.moveTo(...from); v.bezierCurveTo(from[0] + bend, from[1], to[0] - bend, to[1], ...to); };
  v.save();
  v.setLineDash([2000 * u, 4000]);
  path();
  glowing(v, color, () => { v.strokeStyle = color; v.lineWidth = 1.8; v.stroke(); });
  v.restore();
  if (u === 1) dot(v, to, 3, color);
}
// The range somebody has marked, in the colour of the pointer, as those who share a workbook see each other's.
function drawPick(v, { tint }, { x, y, w, h }) {
  const color = tintOf(tint), edge = shade(color, .72);
  rect(v, color + '30', x, y, w, h);
  v.strokeStyle = edge;
  v.lineWidth = 2;
  v.strokeRect(x, y, w, h);
  rect(v, '#ffffff', x + w - 4, y + h - 4, 8, 8);
  rect(v, edge, x + w - 3, y + h - 3, 6, 6);
}
// Arrows from what a formula reads to its cell, ranges framed, as the program traces them.
function drawArrow(v, { t0, t1, refs, to }, place, t) {
  const u = ease(between(t, t0, t1 - .4)), blue = '#2f6fd0', end = middle(onto(place, to));
  refs.forEach(ref => {
    const box = onto(place, ref), from = middle(box), tip = [lerp(from[0], end[0], u), lerp(from[1], end[1], u)], turn = Math.atan2(end[1] - from[1], end[0] - from[0]);
    v.strokeStyle = blue;
    v.lineWidth = 1.4;
    if (ref.w > to.w * 1.6 || ref.h > to.h * 1.6) v.strokeRect(box.x, box.y, box.w, box.h);
    v.lineWidth = 2;
    v.beginPath(); v.moveTo(...from); v.lineTo(...tip); v.stroke();
    dot(v, from, 3.4, blue);
    if (u < 1) return;
    v.save(); v.translate(...tip); v.rotate(turn); v.beginPath(); [[0, 0], [-10, -5], [-10, 5]].forEach(p => v.lineTo(...p)); v.fill(); v.restore();
  });
}
// A word or two on what somebody has found out.
function drawNote(v, { t0, t1, tint, words, at, of }, place, t) {
  if (t < t0 || t > t1) return;
  const [x, y] = at(t), own = onto(place, cropped(of(t), scrollAt(t)));
  v.font = `700 12px ${FONT}`;
  const w = v.measureText(words).width + 14, left = clamp(place.x + x * place.s - w / 2, AREA.x + 2, SIDE - w - 4), top = clamp(place.y + y * place.s - 10, AREA.y + 2, AREA.y + AREA.h - 22);
  v.globalAlpha = Math.min(between(t, t0, t0 + .12), between(t, t1, t1 - .15));
  // A line leads to the cell it speaks of.
  const end = [clamp(left + w / 2, own.x, own.x + own.w), clamp(top + 10, own.y, own.y + own.h)], start = [clamp(end[0], left, left + w), clamp(end[1], top, top + 20)];
  if (distance(start, end) > 14) { line(v, start, end, shade(tintOf(tint), .72), 1.4, .75); dot(v, end, 2.6, shade(tintOf(tint), .72)); }
  panel(v, left, top, w, 20, 4, '#ffffff', shade(tintOf(tint), .72), 1.6);
  label(v, words, left + 7, top + 10.5, 12, tone.ink);
  v.globalAlpha = 1;
}
const DRAWN = {
  pick: (v, mark, box) => drawPick(v, mark, box),
  band: (v, { tint }, { x, y, w, h }) => rect(v, tintOf(tint) + '24', x, y, w, h),
  lit: (v, mark, box, t) => drawLit(v, box, mark, mark.grow ? easeOut(between(t, mark.t0, mark.t0 + mark.grow)) : 1, t),
  row: (v, { tint }, box) => { v.globalAlpha *= .5; rect(v, tintOf(tint), box.x, box.y, box.w, box.h); },
  trace: (v, { tint }, { x, y, w, h }) => { v.setLineDash([5, 5]); v.strokeStyle = tintOf(tint); v.lineWidth = 1.4; v.globalAlpha *= .7; v.strokeRect(x, y, w, h); v.setLineDash([]); },
  cut: (v, { t0, t1, tint }, box, t) => LOOK.slash(v, box, between(t, t0, t1), tint, t),
  scan: (v, { tint }, box, t) => LOOK.scan(v, box, tint, t),
  beam: (v, { tint }, { x, y, h }, t) => LOOK.brush(v, [x, y + h / 2], h, tintOf(tint), t),
  brush: (v, mark, { x, y, w, h }, t) => LOOK.brush(v, [x + w, y + h / 2], h, '#ffffff', t),
};
function drawMark(v, mark, place, t) {
  if (t < mark.t0 || t > mark.t1) return;
  v.save();
  v.globalAlpha = Math.min(1, (mark.t1 - t) / .2);
  if (mark.kind === 'thread') { const at = ([x, y]) => [place.x + x * place.s, place.y + y * place.s]; drawThread(v, at(mark.from(t)), at(mark.to(t)), mark.tint, easeOut(between(t, mark.t0, mark.t0 + mark.grow))); }
  else if (mark.kind === 'fold') drawFold(v, mark, place, t);
  else if (mark.kind === 'arrow') drawArrow(v, mark, place, t);
  else DRAWN[mark.kind](v, mark, onto(place, mark.box(t)), t);
  v.restore();
}
// The figures of a column or a group slide together into their total.
function drawFold(v, { t0, t1, tint, cells, to }, place, t) {
  const u = ease(between(t, t0, t1));
  v.translate(place.x, place.y);
  v.scale(place.s, place.s);
  v.globalAlpha *= .85 * (1 - between(u, .75, 1));
  cells.forEach(cell => { const own = TABLE.box(cell.r, cell.c); if (cell.item && own.y < SEEN.h) writePlain(v, sayAt(cell.item, t), mix(own, to, u), { color: LOOK.night ? shade(tintOf(tint), .6) : HOT }); });
}

function drawWindowOf(v, { source, x, y, t0, gone }, t) {
  if (t < t0 || t > gone + .35) return;
  const { x: left, y: top, w, h } = onto(WORK, { x: x(t), y, w: source.W, h: source.H });
  v.save();
  v.globalAlpha = 1 - between(t, gone, gone + .35);
  drawSourceWindow(v, { name: source.name, note: `${source.total.data} 列` }, { x: left, y: top, w, h }, source.X.map(at => at * WORK.s));
  v.drawImage(source.picture(), left, top, w, h);
  v.restore();
}

// Lines and paper of the sheet; a sheet that is cut off ends where the picture does.
function drawPaper(v, { x, y, s, w }, place, t, done) {
  const right = done && TABLE.W > VIEW.w + 1 && place.x === AREA.x ? AREA.x + VIEW.w * s : AREA.x + w, bottom = done && TABLE.H > VIEW.h + 1 && place.y === AREA.y ? AREA.y + VIEW.h * s : AREA.y + AREA.h, stroke = done ? '#e1e1e1' : grid;
  rect(v, tone.head, AREA.x, AREA.y, w, AREA.h);
  v.beginPath();
  v.rect(AREA.x, AREA.y, Math.min(w, right - AREA.x), Math.min(AREA.h, bottom - AREA.y));
  v.clip();
  rect(v, done ? '#ffffff' : paper, AREA.x, AREA.y, w, AREA.h);
  if (done && !SHEET.grid) return;
  x.forEach(at => { const px = place.x + at * s; if (px <= AREA.x + w) rect(v, stroke, px, AREA.y, 1, AREA.h); });
  y.forEach(at => { const py = place.y + at * s; if (py <= AREA.y + AREA.h) rect(v, stroke, AREA.x, py, w, 1); });
}
const inSheet = (v, { x, y, s }, paint) => { v.save(); v.translate(x, y); v.scale(s, s); paint(); v.restore(); };
function drawChartsAt(v, t) {
  charts.forEach(({ chart, box, frame, open, ready, grow, grown }) => {
    if (t < open) return;
    if (t < ready) return LOOK.frame(v, frame(t), t);
    drawChart(v, chart, between(t, grow, grown));
  });
}
function drawSheet(v, t, now, blank) {
  const place = placeAt(t), known = new Map(), up = lifts.filter(({ t0, t1 }) => t >= t0 && t <= t1), held = item => up.some(({ holds }) => holds.has(item.col)), faded = between(t, PAINTED - .5, PAINTED);
  v.save();
  v.beginPath();
  v.rect(AREA.x, AREA.y, now.grid.w, AREA.h);
  v.clip();
  drawPaper(v, now.grid, place, t, blank || faded === 1);
  if (blank) return v.restore();
  if (faded < 1) inSheet(v, place, () => {
    items.forEach(item => { if (!held(item)) writeItem(v, item, t, known, place); });
    paints.forEach(one => { if (t > one.t0) pasteCell(v, PRODUCT, paintBox(one, t)); });
  });
  if (faded) inSheet(v, place, () => { v.globalAlpha = faded; pasteCell(v, PRODUCT, { x: 0, y: 0, w: VIEW.w, h: VIEW.h }); });
  inSheet(v, place, () => drawChartsAt(v, t));
  marks.forEach(mark => { if (!mark.key && !mark.over && !['thread', 'cut', 'scan'].includes(mark.kind)) drawMark(v, mark, place, t); });
  windows.forEach(one => drawWindowOf(v, one, t));
  marks.forEach(mark => { if (mark.key || mark.over || mark.kind === 'thread') drawMark(v, mark, place, t); });
  up.forEach(({ t0, t1, box, tint, holds }) => {
    const own = box(t), rise = Math.min(between(t, t0, t0 + .2), 1 - between(t, t1 - .2, t1));
    const paint = () => { rect(v, paper, ...Object.values(onto(place, own))); inSheet(v, place, () => items.forEach(item => { if (holds.has(item.col)) writeItem(v, item, t, known, place); })); };
    if (rise > .3) LOOK.carried(v, onto(place, own), tint, paint); else paint();
  });
  marks.forEach(mark => { if (['cut', 'scan'].includes(mark.kind)) drawMark(v, mark, place, t); });
  inSheet(v, place, () => steps.forEach(s => { if (s.unit && t >= s.a && t < s.t1) drawChosen(v, chosenOf(s, t), now.grid, t); }));
  v.restore();
}

// ---- What the window tells at a moment: the open tab, the chosen cells, the formula bar, the steps.
// The one in front is the one whose button was pressed last.
const stepAt = t => (t > WORKED + .1 ? null : presses.filter(({ t0 }) => t0 <= t).at(-1).step ?? null);
function firstText(t) {
  if (t >= PAINTED || paints.some(({ box, t0 }) => t > t0 && !box.x && !box.y)) { const cell = placed.get(key(0, 0)); return cell ? { ...cell, text: rawOf(cell) } : {}; }
  const own = items.find(item => { const x = trackAt(item.col, t), y = trackAt(item.row, t); return x.x < 1 && x.w > 9 && y.y < 1 && t >= item.born && t < goneAt(item); });
  return own ? sayAt(own, t) : {};
}
// The cells a formula step has reached, and how much of its formula is typed.
function chosenOf(s, t) {
  const first = frontCell(s, t), reached = s.kind === 'group' ? [first] : [first, ...s.unit.parts[0].cells.filter(({ value }) => value <= t)], rs = reached.map(({ r }) => r), cs = reached.map(({ c }) => c);
  return { r: Math.min(...rs), c: Math.min(...cs), r1: Math.max(...rs), c1: Math.max(...cs), first, typed: first === s.cell ? between(t, s.a, s.a + .7) : 1, own: first === s.cell };
}
function toldAt(t) {
  const { tab, icon, until, t0: from } = presses.filter(({ t0 }, i) => t >= t0 - (i && presses[i - 1].tab !== presses[i].tab ? .45 : 0)).at(-1), s = stepAt(t), facts = factsAt(t), { total } = SHEET;
  const now = { tab, icon: t >= from && t < until ? icon : null, name: 'A1', bar: '', hidden: 0, chosen: null, typed: 1, grid: gridAt(t), step: s, act: s && s.act, saved: SAVES.some(at => t >= at - .16 && t < at + .8), stat: STATS.find(one => t >= one.t0 && t < one.t1) ?? null, told: s ? s.title : t > WORKED ? '完成，和原本的檔案一模一樣' : '',
    counts: [['儲存格', facts.cells, total.cells], ['公式', facts.formulas, total.formulas], ['圖表', facts.charts, total.charts]] };
  const show = say => { now.hidden = say.hidden || 0; now.bar = say.hidden ? '' : (say.text || '').replace(/\s+/g, ' '); };
  if (s && s.unit) {
    const chosen = chosenOf(s, t), { first, typed } = chosen;
    Object.assign(now, { chosen, typed, first, name: lettersOf(first.c) + (first.r + 1), bar: first.formula.slice(0, Math.ceil(typed * first.formula.length)) });
  } else if (s && s.cell) {
    const area = s.cell;
    now.name = lettersOf(area.c) + (area.r + 1);
    now.chosen = { r: area.r, c: area.c, r1: Math.max(...ALL.filter(cell => cell.c === area.c && srcOf(cell)).map(({ r }) => r)), c1: area.c };
    show(area.item ? sayAt(area.item, t) : {});
  } else show(firstText(t));
  now.typing = now.typed < 1;
  return now;
}
// The green frame around the chosen cells, with the handle that fills them down, and the formula as it is typed into the cell.
function drawChosen(v, { r, c, r1, c1, first, typed, own }, { s }, t) {
  const a = TABLE.box(r, c), b = TABLE.box(r1, c1), box = { x: a.x, y: a.y, w: b.x + b.w - a.x, h: b.y + b.h - a.y }, thin = 1 / s, bar = first.formula.slice(0, Math.ceil(typed * first.formula.length));
  if (own && t < first.value) {
    v.font = `400 14px ${PLAIN_FONT}`;
    const wide = Math.max(a.w, v.measureText(bar).width + 10), x = Math.min(a.x, SEEN.w - wide);
    rect(v, paper, x, a.y, wide, Math.max(a.h, 20));
    label(v, bar, x + 3, a.y + Math.max(a.h, 20) / 2, 14, ink, { weight: 400, font: PLAIN_FONT });
    Object.assign(box, { x, w: wide, h: Math.max(a.h, 20) });
  }
  v.strokeStyle = accent;
  v.lineWidth = 2 * thin;
  v.strokeRect(box.x, box.y, box.w, box.h);
  rect(v, paper, box.x + box.w - 4 * thin, box.y + box.h - 4 * thin, 8 * thin, 8 * thin);
  rect(v, accent, box.x + box.w - 3 * thin, box.y + box.h - 3 * thin, 6 * thin, 6 * thin);
}

// What is held outside the cells: the edge of a column at its letter, the line of a step.
function drawGrip(v, { kind, tint, box, t0, t1 }, t) {
  if (t < t0 || t > t1 || kind !== 'edge') return;
  const { x, y, w } = box(t), color = shade(tintOf(tint), .72);
  rect(v, color, x + w / 2 - 1, y, 3, 20);
  v.setLineDash([5, 4]);
  line(v, [x + w / 2, y + 20], [x + w / 2, AREA.y + AREA.h], color, 1.4, .8);
  v.setLineDash([]);
}
function drawCrew(v, t) {
  if (t < OPEN || t > GROW + .4) return;
  notes.forEach(one => drawNote(v, one, placeAt(t), t));
  drawPointers(v, t, crewAt(t));
}

const { total } = SHEET, many = n => n.toLocaleString('en-US');
const BEGINNING = total.sources ? `${total.sources} 份資料　→　1 份報表` : [`${many(total.cells)} 格資料`, total.formulas && `${many(total.formulas)} 條公式`].filter(Boolean).join('　');
const ENDING = endingOf(
  [[total.cells, '資料格'], [total.formulas, '公式'], [total.charts, '圖表'], [total.rows, '列', `${many(total.rows)} 列`], [total.cols, '欄', `${total.cols} 欄`], [total.sources, '來源檔案', `資料來自 ${total.sources} 份檔案`]],
  [total.functions.length && `用到 ${total.functions.slice(0, 4).join('、')}`, total.hidden && `${total.hidden} 格個資已模糊`]);

let latest = 0;
const screen = makeScreen(document.getElementById('stage'));
function draw(t) {
  latest = t;
  const v = screen.begin(), now = toldAt(t), reveal = between(t, REVEAL, CLEAR), apart = reveal > 0 && reveal < 1;
  shine = t < OPEN || apart || t > FINISH ? 'lighter' : 'multiply';
  drawExcel(v, now, t);
  drawSheet(v, t, now, apart);
  if (now.grid.pane) drawPane(v, steps, now, t);
  if (apart) LOOK.reveal(v, reveal, onto(FULL, { x: 0, y: 0, w: VIEW.w, h: VIEW.h }), { whole: [PRODUCT, LAYERS.charts], plates: PLATES, pane: paper }, t);
  if (now.grid.pane) grips.forEach(one => drawGrip(v, one, t));
  drawCrew(v, t);
  if (t < OPEN) {
    const out = between(t, OPEN - .7, OPEN);
    v.globalAlpha = .8 * (1 - out);
    rect(v, LOOK.edge, 0, 0, 1280, 720);
    v.globalAlpha = 1;
    LOOK.opening(v, t, out, BEGINNING);
  }
  if (t > FINISH) LOOK.finale(v, t - FINISH, ENDING, 'sheet');
  LOOK.pigeon(v, t, { finish: FINISH, reveal: REVEAL, bird: [1242, HEAD.ribbon - 4, 1], boss: [1186, HEAD.ribbon - 4, 1.15] });
  const dark = Math.max(1 - between(t, 0, .4), between(t, TOTAL - .6, TOTAL));
  if (dark) { v.globalAlpha = dark; rect(v, LOOK.edge, 0, 0, 1280, 720); v.globalAlpha = 1; }
}
const seek = play(TOTAL, draw);
const seenItems = t => items.map((item, id) => ({ id, ...placeOf(item, t), on: t >= item.born && t < goneAt(item), text: sayAt(item, t).text, head: Boolean(item.head), at: item.cell ? [item.cell.r, item.cell.c] : null })).filter(({ on }) => on);
window.show = {
  total: TOTAL, seek, snapshot: () => screen.snapshot(() => draw(latest)), place: FULL, finished: CLEAR + 1, open: OPEN, worked: WORKED, painted: PAINTED, button: buttonOf, items: seenItems,
  steps: steps.map(({ kind, act, title, from, to, t0, a, t1, moves, table = HOME }) => ({ kind, act, title, from, to, t0, a, t1, moves, table: table && [table.top, table.left] })),
  crew: t => crewAt(t).filter(({ seen }) => seen > .5).map(({ seen, one, ...told }) => told), places: placesAt,
  state: t => ({ facts: factsAt(t), filled: finished.filter(one => one.t <= t).map(({ r, c }) => [r, c]), mice: CREW.map(one => { const { at: [x, y], pressed, seen } = whereIs(one, t); return { x, y, pressed, seen }; }), window: toldAt(t),
    held: [...paints.filter(({ t0, t1 }) => t >= t0 - .1 && t <= t1 + .1).map(({ box }) => onto(placeAt(t), box)), ...marks.filter(mark => mark.box && t >= mark.t0 - .1 && t <= mark.t1 + .1).map(mark => onto(placeAt(t), mark.box(t))), ...marks.filter(({ kind, t0, t1 }) => kind === 'fold' && t >= t0 && t <= t1).flatMap(({ t0, t1, cells, to }) => cells.map(({ r, c }) => onto(placeAt(t), mix(TABLE.box(r, c), to, ease(between(t, t0, t1)))))), ...lifts.filter(({ t0, t1 }) => t >= t0 && t <= t1).map(({ box }) => onto(placeAt(t), box(t))), ...windows.filter(({ t0, gone }) => t >= t0 && t <= gone + .1).map(one => sourceBox(one, t)), ...grips.filter(({ t0, t1 }) => t >= t0 && t <= t1).map(({ box }) => box(t)), ...charts.filter(s => t >= s.a && t <= s.t1).map(({ frame }) => onto(placeAt(t), frame(t))), ...(scrollAt(t).some(Boolean) ? Object.values(thumbs(gridAt(t))) : [])] }),
};
