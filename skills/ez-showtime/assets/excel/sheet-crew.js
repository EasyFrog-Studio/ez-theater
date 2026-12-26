// What the crew does beside the steps, all of it true: figures of finished ranges, what a formula reads, whether a joined value is that of its source.
const START = steps[0].t0 + .5, TILL = WORKED - .3, SIDE = AREA.x + SHEET_W;
units.forEach(unit => unit.cells.forEach(cell => { cell.of = unit; }));
const visibleAt = ({ x, y, w, h }) => x >= 0 && y >= 0 && x + w <= SEEN.w + 2 && y + 12 < SEEN.h && w > 24;
const said = n => n.toLocaleString('en-US', { maximumFractionDigits: Math.abs(n) < 1 ? 4 : 2 });

// Whole columns and rows of figures that can be marked, none of them private; a total row belongs to none. A line of a source and the row it becomes are one row.
const rowOf = item => { const own = goneRows.get(item.row); return own ? own.r ?? item.row : item.cell ? item.cell.r : item.row; };
const isBody = item => !item.head && !item.over && !(item.cell && isTotal(item.cell)), onAt = (list, t) => list.filter(item => item.born <= t && goneAt(item) > t), wordsAt = (item, t) => sayAt(item, t).text;
const RANGES = [], bodies = new Map(TABLES.map(table => [table, items.filter(item => isBody(item) && (item.cell && !item.slot ? tableAt(item.cell) === table : table === HOME))]));
function rangeOf(name, table, all, head, flat = false) {
  if (all.length > 2 && !all.some(({ says }) => says.some(say => say.hidden))) RANGES.push({ name, table, all, head, flat });
}
slots.forEach((slot, n) => {
  const tracks = new Set([slot.track, ...slot.below, ...slot.to.slice(0, 1).flatMap(({ c }) => carriers.get(c))]);
  rangeOf(`column ${n}`, HOME, bodies.get(HOME).filter(item => tracks.has(item.col) || !item.slot && item.cell.c === slot.to[0]?.c), items.find(item => item.head && item.slot === slot));
});
TABLES.forEach((table, n) => {
  const free = bodies.get(table).filter(item => !item.slot), taken = new Set(slots.flatMap(({ to }) => (table === HOME ? to.map(({ c }) => c) : []))), by = at => new Map([...new Set(free.map(({ cell }) => cell[at]))].map(i => [i, free.filter(({ cell }) => cell[at] === i)]));
  by('c').forEach((all, c) => { if (!taken.has(c)) rangeOf(`column ${n} ${c}`, table, all, table.heads.get(c)?.item); });
  if (table !== HOME) by('r').forEach((all, r) => { const numbers = all.filter(({ cell }) => cell.kind === 'number').sort((a, b) => a.cell.c - b.cell.c); if (numbers.length && numbers.length === numbers.at(-1).cell.c - numbers[0].cell.c + 1) rangeOf(`row ${n} ${r}`, table, numbers, null, true); });
});
// While the sheet is scrolled nobody works on it.
const inSight = (box, t, till) => { const run = steps[0].scroll; return visibleAt(box) && !(run && t < run.t1 && till > run.t0); };
// A figure is told of cells that stand and stay as they are until it is gone.
const steady = (list, t, till) => list.every(item => goneAt(item) > till && sayAt(item, t) === sayAt(item, till));
// What can be marked of a range: its cells in sight, from the first that is filled to the last.
function seenOf({ all, flat }, t, till) {
  const list = onAt(all, t).filter(item => wordsAt(item, t) && inSight(placeOf(item, t), t, till) && placeOf(item, t).y + placeOf(item, t).h < SEEN.h + 1), at = item => placeOf(item, t)[flat ? 'x' : 'y'];
  // Where the rows change places a range does not stay what was marked.
  const shift = item => placeOf(item, till).y - placeOf(item, t).y;
  return list.length > 2 && steady(list, t, till) && list.every(item => Math.abs(shift(item) - shift(list[0])) < .5) ? list.sort((a, b) => at(a) - at(b)) : null;
}
// A column is spoken of as a whole only if the page holds all its rows and none of its values is still to come.
const isHeld = table => (table !== HOME || givers.every(i => rowsOf.filter(one => one.i === i).length === SOURCES[i].total.data)) && !beyond(table)[0] && !unseenIn(SHEET.rows, table.top, table.bottom, 1);
const HELD = new Set(TABLES.filter(isHeld)), rowsAt = new Map();
function rowsOn(table, t) {
  const at = `${TABLES.indexOf(table)} ${t}`;
  if (!rowsAt.has(at)) rowsAt.set(at, new Set(onAt(bodies.get(table), t).map(rowOf)));
  return rowsAt.get(at);
}
function wholeOf({ table, all }, t, till) {
  const rows = HELD.has(table) && rowsOn(table, t), list = rows && onAt(all, t);
  if (!list || rows.size !== rowsOn(table, till).size || !steady(list, t, till) || all.some(item => item.born > t && rows.has(rowOf(item)))) return null;
  const filled = list.filter(item => wordsAt(item, t));
  return filled.length > 2 && new Set(filled.map(rowOf)).size === filled.length ? { filled, blanks: rows.size - filled.length } : null;
}
const spanOf = list => t => around(list.map(item => placeOf(item, t)));
const spotsOf = list => list.map(({ cell, origin }) => (cell ? { at: [cell.r, cell.c] } : { from: origin }));
const kindsOf = (list, t) => new Set(list.map(item => sayAt(item, t).kind)), numbersIn = (list, t) => list.map(item => sayAt(item, t)).filter(({ kind }) => kind === 'number').map(({ text }) => +text);
const alongOf = (box, flat) => (flat ? [onBox(box, .01, .6), onBox(box, 1, .8)] : [onBox(box, .35, .01), onBox(box, .7, 1)]);

// Nobody takes up a task that would lead along beside somebody else.
function besides({ from, to }, t, t1) {
  const at = u => curve(from(u), to(u), between(u, t, t1), 0), ticks = spread(0, Math.floor((t1 - t) * 10)).map(i => t + i / 10), own = ticks.map(at);
  return CREW.some(one => { const there = ticks.map(u => whereIs(one, u)); let run = 0; return own.some((here, i) => {
    if (!i || there[i].seen < .5 || distance(here, there[i].at) > 66) { run = 0; return false; }
    const go = [0, 1].map(k => here[k] - own[i - 1][k]), theirs = [0, 1].map(k => there[i].at[k] - there[i - 1].at[k]);
    run = distance(go, theirs) < .42 * Math.hypot(...go) ? run + 1 : 0;
    return run > 2;
  }); });
}
const look = (job, from, till, long, rest, offers) => busy(job, from, till, long, rest, (t, t1) => offers(t, t1).map(one => ({ loose: true, ...one })).filter(one => !besides(one, t, t1)));

// The program counts what is filled and reckons with the numbers; a single error, and there is no average and no sum.
look('stat', START + .1, TILL - .6, .6, .34, (t, t1) => RANGES.flatMap(one => {
  const list = seenOf(one, t, t1 + .75), kinds = list && kindsOf(list, t);
  if (!list || kinds.has('date')) return [];
  const numbers = kinds.has('error') ? [] : numbersIn(list, t), box = spanOf(list), [from, to] = alongOf(box, one.flat), sum = numbers.reduce((a, b) => a + b, 0);
  return [{ thing: one.name, from, to, box, flat: one.flat, worth: numbers.length ? 40 : 0, told: { kind: 'stat', cells: spotsOf(list), words: [numbers.length && `平均值: ${said(sum / numbers.length)}`, `項目個數: ${list.length}`, numbers.length && `加總: ${said(sum)}`].filter(Boolean).join('　') } }];
}));
[.0, .5].forEach(late => look('profile', START + .3 + late, TILL - .5, .62, .32, (t, t1) => RANGES.flatMap(one => {
  const head = u => placeOf(one.head, u), whole = one.head && one.head.born <= t && inSight(head(t), t, t1 + .75) && wholeOf(one, t, t1 + .75);
  if (!whole) return [];
  const { filled, blanks } = whole, numbers = numbersIn(filled, t), left = noise(t) > .5;
  // The two of them keep to different ends of the table.
  const mate = CREW.filter(({ job }) => job === 'profile').map(other => whereIs(other, (t + t1) / 2)).find(({ seen }) => seen), apart = mate ? distance(mate.at, onBox(head, .5, .5)(t)) : 300, far = Math.min(0, apart - 300);
  if (apart < 90) return [];
  return [{ worth: far, thing: one.name, from: onBox(head, left ? .06 : .94, .4), to: onBox(head, left ? .94 : .06, .75), box: spanOf(filled), headed: head, told: { kind: 'profile', cells: spotsOf(filled), words: [`${filled.length + blanks} 筆`, ...(numbers.length === filled.length ? [`最小 ${said(Math.min(...numbers))}`, `最大 ${said(Math.max(...numbers))}`] : [`${new Set(filled.map(item => wordsAt(item, t))).size} 種`]), `空白 ${blanks}`].join('　') } }];
})));

// Before anything is worked out somebody makes sure what kind of value a column holds.
look('kind', START, based.t1 - .3, .56, .3, (t, t1) => RANGES.filter(({ flat }) => !flat).flatMap((one, n) => {
  const list = seenOf(one, t, t1 + .55), kinds = list && [...kindsOf(list, t)], item = list && list[Math.floor(noise(t * 3 + n) * Math.min(18, list.length))], own = u => placeOf(item, u);
  return !list || kinds.length > 1 ? [] : [{ thing: one.name, from: onBox(own, .08, .4), to: onBox(own, .94, .7), item, told: { kind: 'kind', ...spotsOf([item])[0], words: KINDS[kinds[0]] } }];
}));

// Formulas that can be looked at: a few of every unit, spread over it.
const LOOKED = units.flatMap(({ cells }) => { const open = cells.filter(cell => !cell.hidden && cell.kind === 'number' && refsOf(cell).length && visibleAt(TABLE.box(cell.r, cell.c)) && refsOf(cell).every(ref => visibleAt(areaOf(ref)) && spread(ref[0], ref[2]).every(r => spread(ref[1], ref[3]).every(c => !placed.get(key(r, c))?.hidden)))); return [...new Set(range(6).map(i => open[Math.floor((i + .5) / 6 * open.length)]))].filter(Boolean); });
const nameOf = ({ r, c }) => `${lettersOf(c)}${r + 1}`;
// The formula with the values it reads put in, or as it stands where it reads anything but single filled numbers of this sheet.
function workedOut({ formula, raw, text }) {
  const filled = formula.replace(/\$?\b([A-Z]{1,3})\$?(\d+)\b/g, (name, col, row) => { const cell = placed.get(key(row - 1, letters(col))), value = cell?.kind === 'number' ? cell.raw || cell.text : name; return value < 0 ? `(${value})` : value; });
  return `${/^[-=+*/^%().\d\s]+$/.test(filled) ? filled : formula} → ${+(+(raw || text)).toFixed(4)}`;
}
look('trace', START + .6, TILL - .5, .58, .34, t => LOOKED.filter(({ value }) => value + .1 < t).map(cell => ({ thing: nameOf(cell), from: onBox(() => areaOf(refsOf(cell)[0]), .5, .5), to: onBox(() => TABLE.box(cell.r, cell.c), .5, .5), cell, told: { kind: 'trace', at: [cell.r, cell.c], refs: refsOf(cell) } })));
look('check', START + .8, TILL - .5, .6, .32, t => LOOKED.filter(({ value, formula }) => value + .1 < t && formula.length < 34).map(cell => ({ thing: nameOf(cell), from: onBox(() => TABLE.box(cell.r, cell.c), .08, .35), to: onBox(() => TABLE.box(cell.r, cell.c), .92, .75), cell, told: { kind: 'check', at: [cell.r, cell.c], words: workedOut(cell) } })));
look('compare', START + .5, TILL - .5, .6, .3, (t, t1) => joinedCells.filter(({ from, shown, item, own }, n) => from < t && visibleAt(own) && visibleAt(placeOf(item, t)) && shown.gone > t1 + .4 && sayAt(item, t1 + .4) === item.says[0] && item.cell.text === item.says[0].text && n % 5 === 0).map(({ item, own }) => ({ thing: nameOf(item.cell), from: onBox(() => own, .06, .4), to: onBox(() => own, .94, .7), joined: { item, own }, told: { kind: 'compare', at: [item.cell.r, item.cell.c], from: item.origin, words: item.says[0].text } })));

// The formula in the bar is read along, again and again, while its step is the one in front.
const RULER = canvas(8, 8).getContext('2d');
steps.filter(({ unit }) => unit).forEach(s => {
  const until = Math.min(s.t1, presses.find(({ t0 }) => t0 > s.a)?.t0 ?? Infinity) - .1;
  RULER.font = BAR_FONT;
  for (let t = s.after(.75), n = 0; t + .4 < until; n++) {
    const text = (frontCell(s, t).formula), wide = clamp(RULER.measureText(text).width, 60, 900), long = clamp(wide / 260, .4, .9), t1 = Math.min(until, t + long);
    drag('proof', { thing: `bar ${nameOf(frontCell(s, t))}`, t0: t, t1, from: () => [190, HEAD.ribbon + 16], to: () => [186 + wide, HEAD.ribbon + 16], spare: true });
    t = t1 + .3;
  }
});
// One goes along with the step that is ticked off next, as far as it has come.
[...steps].sort((a, b) => a.t1 - b.t1).reduce((free, s) => {
  const t1 = s.t1, t0 = Math.min(Math.max(free, s.t0 + .1), t1 - .16), { tint } = hire('tick', { thing: `step ${s.n}`, step: s, t0, t1, at: t => { const { x, y, w, h } = lineAt(steps, s.n, t); return [x + 10 + (w - 44) * between(t, s.t0, s.t1), y + h - 3]; } });
  grips.push({ kind: 'line', t0, t1, tint, box: t => lineAt(steps, s.n, t) });
  return t1 + .24;
}, START);
// The file is saved when something has come into it since the last time.
const SAVES = [];
for (let t = START + 1.4; t < TILL; t += 2.1 + noise(t) * .5) {
  SAVES.push(t + .16);
  hire('save', { thing: 'file', t0: t, t1: t + .16, at: u => [133 + (u - t) * 20, 13] });
}

// ---- Everybody's way, once all tasks are given out.
// Nobody flies: where a gap is too short for its way, another pointer of the same job comes instead.
const paceOf = (one, from, till) => { let most = 0; for (let t = from; t < till; t += 1 / 60) most = Math.max(most, distance(whereIs(one, t).at, whereIs(one, t + 1 / 60).at)); return most; };
for (let i = 0; i < CREW.length; i++) CREW[i].tasks.forEach((task, n, all) => {
  if (n && CREW[i].tasks === all && task.t0 - all[n - 1].t1 <= AWAY && paceOf(CREW[i], all[n - 1].t1, task.t0) > 100) { CREW.push({ ...CREW[i], i: CREW.length, tasks: all.slice(n) }); CREW[i].tasks = all.slice(0, n); }
});
loosen(START, WORKED);
// Whoever still goes along with somebody or stands in a row with two takes another way; where none is free the task is left out.
function clashAt(t) {
  const [a, b] = [t, t + .1].map(at => CREW.map(one => whereIs(one, at))), on = CREW.map((_, i) => i).filter(i => a[i].seen > .5 && b[i].seen > .5), near = (p, q, r) => distance(a[p].at, a[q].at) < 426 && [a, b].every(now => distance(now[r].at, [0, 1].map(k => (now[p].at[k] + now[q].at[k]) / 2)) < 7);
  for (const p of on) for (const q of on) if (q < p) {
    const r = on.find(one => one !== p && one !== q && near(p, q, one));
    if (r !== undefined) return [p, q, r];
    if (distance(b[p].at, b[q].at) < 62 && spread(0, 4).every(i => { const [p0, p1, q0, q1] = [p, q].flatMap(one => [i, i + 1].map(k => whereIs(CREW[one], t + k / 10))), go = [0, 1].map(k => p1.at[k] - p0.at[k]), theirs = [0, 1].map(k => q1.at[k] - q0.at[k]); return Math.min(p0.seen, p1.seen, q0.seen, q1.seen) > .5 && distance(p1.at, q1.at) < 62 && Math.hypot(...go) > 1.3 && distance(go, theirs) < .38 * Math.max(Math.hypot(...go), Math.hypot(...theirs)); })) return [p, q];
  }
  return null;
}
for (let t = START; t < WORKED; t += .05) {
  const clash = clashAt(t);
  if (!clash) continue;
  const around = () => spread(-12, 12).some(i => clashAt(t + i * .05)), ways = clash.flatMap(i => { const { tasks } = CREW[i], next = tasks.find(({ t1 }) => t1 > t); return !next ? [] : t >= next.t0 ? (next.loose ? [.1, -.1, .17, -.17].map(share => [next, 'bend', share * 100 / Math.max(100, distance(next.at(next.t0), next.at(next.t1)))]) : []) : [-1, 2, -2, 3, -3].map(bow => [next, 'bow', bow]); });
  if (ways.some(([task, name, value]) => { const kept = task[name]; task[name] = value; if (!around()) return true; task[name] = kept; return false; })) continue;
  const left = clash.map(i => CREW[i]).find(({ tasks }) => { const next = tasks.find(({ t1 }) => t1 > t); return next?.loose || next?.spare; });
  if (left) left.tasks.splice(left.tasks.findIndex(({ t1 }) => t1 > t), 1);
}

// ---- What these jobs leave on the sheet while they last.
const STATS = [], tasksOf = job => CREW.filter(one => one.job === job).flatMap(({ tint, tasks }) => tasks.map((task, n) => ({ ...task, tint, next: tasks[n + 1]?.t0 ?? Infinity })));
tasksOf('stat').forEach(({ t0, t1, next, tint, box: boxAt, flat, told }) => {
  const till = Math.min(t1 + .6, next);
  marks.push({ kind: 'pick', tint, t0, t1: till, box: t => { const box = boxAt(t), u = ease(between(t, t0, t1)); return flat ? { ...box, w: box.w * u } : { ...box, h: box.h * u }; } });
  STATS.push({ t0: t1 - .03, t1: till, ...told });
});
tasksOf('profile').forEach(({ t0, t1, tint, box, headed, told }) => {
  marks.push({ kind: 'lit', key: true, grow: 0, tint, t0, t1: t1 + .3, box: headed }, { kind: 'band', tint, t0, t1: t1 + .6, box });
  notes.push({ t0: t0 + .25, t1: t1 + .6, tint, words: told.words, of: box });
});
tasksOf('kind').forEach(({ t0, t1, tint, item, told }) => {
  marks.push({ kind: 'pick', tint, t0, t1: t1 + .35, box: t => placeOf(item, t) });
  notes.push({ t0: t0 + .15, t1: t1 + .35, tint, words: told.words, of: t => placeOf(item, t) });
});
tasksOf('trace').forEach(({ t0, t1, tint, cell }) => marks.push({ kind: 'arrow', tint, t0, t1: t1 + .4, box: () => around([...refsOf(cell).map(areaOf), TABLE.box(cell.r, cell.c)]), refs: refsOf(cell).map(areaOf), to: TABLE.box(cell.r, cell.c) }));
tasksOf('check').forEach(({ t0, t1, tint, cell, told }) => {
  const own = TABLE.box(cell.r, cell.c);
  marks.push({ kind: 'pick', tint, t0, t1: t1 + .5, box: () => own });
  notes.push({ t0: t0 + .15, t1: t1 + .5, tint, words: told.words, of: () => own });
});
tasksOf('compare').forEach(({ t0, t1, tint, joined: { item, own }, told }) => {
  marks.push({ kind: 'pick', over: true, tint, t0, t1: t1 + .35, box: () => own }, { kind: 'pick', tint, t0: t0 + .2, t1: t1 + .35, box: t => placeOf(item, t) });
  marks.push({ kind: 'thread', tint, t0, t1: t1 + .35, grow: .35, from: () => [own.x, own.y + own.h / 2], to: t => { const { x, y, w, h } = placeOf(item, t); return [x + w, y + h / 2]; } });
  notes.push({ t0: t0 + .25, t1: t1 + .35, tint, words: `${told.words} ✓`, of: () => own });
});

// ---- Where everybody is. The window falls into places; the first that holds a point is where it is.
const MAIN_TABLE = HOME ?? based.table, others = TABLES.filter(one => one !== MAIN_TABLE), sums = units.filter(({ kind, table }) => kind === 'total' && table === MAIN_TABLE);
function placesAt(t) {
  const sheet = box => { const { x, y, w, h } = onto(WORK, cropped(box)); return { x, y, w, h }; }, whole = areaOf([MAIN_TABLE.top, MAIN_TABLE.left, MAIN_TABLE.bottom, MAIN_TABLE.right]), top = firstHead ? placeOf({ col: [{ x: 0, w: 0 }], row: firstHead }, t) : { y: 0, h: whole.y };
  return [
    { name: 'title', x: 0, y: 0, w: 1280, h: HEAD.title }, { name: 'ribbon', x: 0, y: HEAD.title, w: 1280, h: HEAD.ribbon - HEAD.title }, { name: 'bar', x: 0, y: HEAD.ribbon, w: 1280, h: HEAD.bar - HEAD.ribbon },
    { name: 'steps', x: SIDE + 12, y: HEAD.bar, w: 1280 - SIDE - 12, h: AREA.y + AREA.h - HEAD.bar }, { name: 'letters', x: 0, y: HEAD.bar, w: SIDE + 12, h: AREA.y - HEAD.bar },
    ...windows.filter(({ t0, gone }) => t >= t0 && t <= gone).map(one => ({ name: 'source', ...sourceBox(one, t) })),
    ...charts.filter(({ open }) => t >= open).map(({ box }) => ({ name: 'chart', ...sheet(box) })),
    ...others.map(one => ({ name: 'summary', ...sheet(areaOf([Math.max(0, one.top - 1), one.left, one.bottom, one.right])) })),
    ...sums.filter(({ step: s }) => t >= s.a).map(({ rows }) => ({ name: 'total', ...sheet(areaOf([rows[0], MAIN_TABLE.left, rows[0], MAIN_TABLE.right])) })),
    { name: 'heads', ...sheet({ x: 0, y: 0, w: Math.max(whole.x + whole.w, rawWide), h: top.y + top.h }) },
    { name: 'table', ...sheet({ x: whole.x, y: top.y + top.h, w: Math.max(whole.w, rawWide), h: Math.max(whole.h, mainOf ? mainOf.H : 0) }) },
  ];
}
// A name tag hangs below its pointer, clear of the buttons, the formula bar and the edge; in the list of steps it keeps to the lower half of a line, where no title is.
const TAG = 16;
function tagOf(job, [x, y], pressed, step, t) {
  const w = JOBS[job].length * 11 + 12, low = y + 24, over = HEAD.ribbon - TAG - 1, bar = HEAD.bar + 1, left = x + 17 + w > 1276 ? x - w - 6 : x + 17;
  if (step) { const own = lineAt(steps, step.n, t); return { x: Math.min(Math.max(x + 17, own.x + 24 + (step.to ? shapeWide(step) : 0)), 1276 - w), y: own.y + own.h - TAG + 1, w, h: TAG }; }
  const hits = pressed && left < pressed.x + pressed.w && left + w > pressed.x && low < pressed.y + pressed.h && low + TAG > pressed.y;
  return { x: left, y: hits ? over : low > over && low < bar ? (y < HEAD.ribbon - 10 ? over : bar) : Math.min(low, FOOT - TAG - 6), w, h: TAG };
}
const pressedAt = t => { const { tab, icon, until } = presses.filter(({ t0 }) => t0 <= t).at(-1); return icon && t < until ? buttonOf(tab, icon) : null; };
const crewAt = t => CREW.flatMap(one => {
  const { at: [x, y], task, pressed, seen } = whereIs(one, t);
  return seen > 0 ? [{ who: one.i, job: JOBS[one.job], thing: task.thing, x, y, pressed, seen, told: task.told ?? null, tag: tagOf(one.job, [x, y], pressedAt(t), task.step, t), one }] : [];
});

// ---- Where the notes stand: near their cell, where nothing is filled, no window lies and nobody comes by.
const DOT = 6, [WIDE, HIGH] = [SHEET_W, AREA.h].map(size => Math.floor(size / DOT)), noteWide = words => { RULER.font = `700 12px ${FONT}`; return RULER.measureText(words).width + 14; };
const fillDots = (dots, { x, y, w, h }, weight) => { for (let row = Math.max(0, Math.floor((y - AREA.y) / DOT)); row < Math.min(HIGH, (y + h - AREA.y) / DOT); row++) for (let col = Math.max(0, Math.floor((x - AREA.x) / DOT)); col < Math.min(WIDE, (x + w - AREA.x) / DOT); col++) dots[row * WIDE + col] += weight; };
const crowds = new Map();
function crowdAt(tick) {
  if (!crowds.has(tick)) {
    const t = tick / 10, dots = new Float32Array(WIDE * HIGH);
    items.forEach(item => { if (item.born <= t && goneAt(item) > t) { const say = sayAt(item, t), box = placeOf(item, t); if ((say.text || say.hidden) && box.y < SEEN.h) fillDots(dots, onto(WORK, item.cell?.box.w > box.w + 1 ? item.cell.box : box), 1); } });
    windows.forEach(one => { if (t >= one.t0 && t <= one.gone) fillDots(dots, sourceBox(one, t), 1); });
    charts.forEach(({ box, open }) => { if (t >= open) fillDots(dots, onto(WORK, box), 1); });
    crewAt(t).forEach(({ x, y, tag }) => { fillDots(dots, grown(tag, 4), 4); fillDots(dots, { x: x - 2, y: y - 2, w: 24, h: 32 }, 1.5); });
    crowds.set(tick, dots);
  }
  return crowds.get(tick);
}
notes.sort((a, b) => a.t0 - b.t0).forEach(note => {
  const ticks = spread(Math.floor(note.t0 * 10), Math.ceil(note.t1 * 10)), sum = new Float64Array((WIDE + 1) * (HIGH + 1)), w = noteWide(note.words), [cols, rows] = [Math.ceil(w / DOT) + 1, 4], own = onto(WORK, cropped(note.of((note.t0 + note.t1) / 2)));
  range(HIGH).forEach(row => { let line = 0; range(WIDE).forEach(col => { line += ticks.reduce((all, tick) => all + crowdAt(tick)[row * WIDE + col], 0); sum[(row + 1) * (WIDE + 1) + col + 1] = sum[row * (WIDE + 1) + col + 1] + line; }); });
  let best = null;
  range(HIGH - rows).forEach(row => range(Math.max(1, WIDE - cols)).forEach(col => {
    const [x, y] = [AREA.x + col * DOT + 2, AREA.y + row * DOT + 2], far = Math.hypot(Math.max(0, own.x - x - w, x - own.x - own.w), Math.max(0, own.y - y - 20, y - own.y - own.h)), at = (r, c) => sum[(row + r) * (WIDE + 1) + col + c], full = (at(rows, cols) - at(0, cols) - at(rows, 0) + at(0, 0)) / (rows * cols * ticks.length), score = far + full * 900;
    if (far < 460 && (!best || score < best.score)) best = { x, y, w, h: 20, score };
  }));
  Object.assign(note, { box: best, at: () => [(best.x + w / 2 - AREA.x) / WORK.s, (best.y + 10 - AREA.y) / WORK.s] });
  ticks.forEach(tick => fillDots(crowdAt(tick), grown(best, 3), 5));
});
