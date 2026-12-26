// What is done to the data and when, the same for every look. Every step follows from the file; the pace and the pointers are acted.
const ALL = SHEET.cells.map(cell => ({ ...cell, box: visible(TABLE.box(cell.r, cell.c)) }));
const CELLS = ALL.filter(({ box }) => box.w > 0 && box.h > 0);
const placed = new Map(ALL.map(cell => [key(cell.r, cell.c), cell]));
const constant = ALL.filter(cell => cell.kind !== 'blank' && !cell.formula), formulaCells = ALL.filter(cell => cell.formula);
const FULL = { x: AREA.x, y: AREA.y, s: VIEW.scale };
const onto = (place, { x, y, w, h }) => ({ x: place.x + x * place.s, y: place.y + y * place.s, w: w * place.s, h: h * place.s });
const wordOf = cell => (cell.hidden ? '•'.repeat(Math.min(6, cell.hidden)) : cell.text.replace(/\s+/g, ''));
const rawOf = cell => (cell.hidden ? '' : cell.raw || cell.text);
const listed = (names, most = 3) => names.slice(0, most).join('、') + (names.length > most ? `等 ${names.length} 欄` : '');
const spread = (from, to) => range(to - from + 1).map(i => from + i);

// The tables of the sheet, with the rows and columns that are filled so far.
const TABLES = SHEET.tables.map(one => ({ ...one, heads: new Map(one.heads.map(([c, r, at]) => [c, placed.get(key(r, at))]).filter(([, cell]) => cell)), rowsIn: new Set(), colsIn: new Set() }));
const tableAt = ({ r, c }) => TABLES.find(one => r >= one.top && r <= one.bottom && c >= one.left && c <= one.right);
const inBody = (table, cell) => tableAt(cell) === table && cell.kind !== 'blank';
const columnName = (table, c) => (table && table.heads.has(c) ? wordOf(table.heads.get(c)) : `${lettersOf(c)} 欄`);
const beyond = table => [Math.max(0, table.bottom - SHEET.rows.length + 1), Math.max(0, table.right - SHEET.cols.length + 1)];
// Hidden rows and columns stand in the file but not among the cells: they belong to the table's size, and a column goes on across them.
const unseenIn = (sizes, from, to, there) => (there ? spread(from, Math.min(to, sizes.length - 1)).filter(i => !sizes[i]).length : 0);
// A table made from sources counts what is seen of it: `base` is what the sources give, the rest has come with the steps.
const sizeOf = table => (table.base ? table.base.map((n, i) => n + (i ? table.colsIn : table.rowsIn).size) : [table.rowsIn.size + beyond(table)[0] + unseenIn(SHEET.rows, table.top, table.bottom, table.rowsIn.size), table.colsIn.size + beyond(table)[1] + unseenIn(SHEET.cols, table.left, table.right, table.colsIn.size)]);
const seenBefore = (sizes, i) => { do i--; while (sizes[i] === 0); return i; };

// ---- Formulas: neighbours with the same reckoning make a column or row; plain numbers in it aside.
const letters = text => [...text].reduce((n, letter) => n * 26 + letter.charCodeAt(0) - 64, 0) - 1;
const pattern = ({ r, c, formula }) => formula.replace(/(^|[^A-Za-z$\d.])\d+(\.\d+)?/g, '$1#').replace(/(\$?)\b([A-Z]{1,3})(\$?)(\d+)\b/g, (_, fixC, col, fixR, row) => `${fixR ? 'R' + row : 'r' + (row - 1 - r)}${fixC ? 'C' + col : 'c' + (letters(col) - c)}`);
const refsOf = cell => cell.refs || [], within = ({ r, c }, [r0, c0, r1, c1]) => r >= r0 && r <= r1 && c >= c0 && c <= c1;
// A row that sums up its own columns.
const totalRows = new Set(formulaCells.filter(cell => refsOf(cell).some(([r0, c0, r1, c1]) => r1 > r0 && cell.c >= c0 && cell.c <= c1)).map(cell => `${TABLES.indexOf(tableAt(cell))} ${cell.r}`));
const isTotal = cell => totalRows.has(`${TABLES.indexOf(tableAt(cell))} ${cell.r}`);
const units = (() => {
  const groups = [], reaches = new Map();
  formulaCells.forEach(cell => {
    const same = pattern(cell), near = [[seenBefore(SHEET.rows, cell.r), cell.c], [cell.r, seenBefore(SHEET.cols, cell.c)]].map(at => placed.get(key(...at))).find(one => one && one.group && one.group.same === same && tableAt(one) === tableAt(cell) && isTotal(one) === isTotal(cell));
    cell.group = near ? near.group : { same, cells: [], id: groups.length };
    if (!near) groups.push(cell.group);
    cell.group.cells.push(cell);
  });
  const reads = (a, b) => a.cells.some(cell => refsOf(cell).some(area => b.cells.some(one => within(one, area))));
  groups.forEach(group => { group.needs = groups.filter(other => other !== group && reads(group, other)); });
  const reach = group => { if (!reaches.has(group)) { const seen = new Set(), walk = one => one.needs.forEach(next => { if (!seen.has(next)) { seen.add(next); walk(next); } }); walk(group); reaches.set(group, seen); } return reaches.get(group); };
  const oneTotal = (a, b) => isTotal(a.cells[0]) && isTotal(b.cells[0]) && a.cells[0].r === b.cells[0].r && tableAt(a.cells[0]) === tableAt(b.cells[0]);
  const joinedUp = [];
  groups.forEach(group => { const mate = joinedUp.find(unit => unit.some(one => oneTotal(one, group) || (reach(one).has(group) && reach(group).has(one)))); if (mate) mate.push(group); else joinedUp.push([group]); });
  const sorted = [];
  while (sorted.length < joinedUp.length) {
    const left = joinedUp.filter(unit => !sorted.includes(unit)), waits = unit => left.some(other => other !== unit && unit.some(group => group.needs.some(one => other.includes(one))));
    sorted.push(left.find(unit => !waits(unit)) || left[0]);
  }
  const shown = sorted.length > 8 ? [...sorted.slice(0, 7), sorted.slice(7).flat()] : sorted;
  return shown.map((parts, i) => ({ parts, cells: parts.flatMap(({ cells }) => cells), table: tableAt(parts[0].cells[0]), rest: sorted.length > 8 && i === 7 }));
})();
// The rows a conditional sum counts: those where the label it names stands.
function countedBy(cell) {
  if (!/(SUM|COUNT|AVERAGE)IFS?\(/.test(cell.formula)) return null;
  const areas = refsOf(cell).filter(([r0, , r1]) => r1 > r0), labels = refsOf(cell).filter(([r0, c0, r1, c1]) => r0 === r1 && c0 === c1).map(([r, c]) => placed.get(key(r, c))).filter(one => one && one.kind === 'text' && !one.hidden && !one.formula);
  if (labels.length !== 1 || !areas.length) return null;
  const by = areas.find(([r0, c0, r1]) => spread(r0, r1).some(r => (placed.get(key(r, c0)) || {}).text === labels[0].text)), rows = by && spread(by[0], by[2]).filter(r => (placed.get(key(r, by[1])) || {}).text === labels[0].text);
  return rows && { rows, label: labels[0], by: by[1], of: (areas.find(area => area[1] !== by[1]) || by)[1] };
}
units.forEach(unit => {
  const { cells, table } = unit, rows = [...new Set(cells.map(({ r }) => r))], cols = [...new Set(cells.map(({ c }) => c))], counted = cells.length <= 8 && cols.length === 1 && !isTotal(cells[0]) ? cells.map(countedBy) : [null];
  unit.kind = isTotal(cells[0]) ? 'total' : counted.every(Boolean) ? 'group' : 'calc';
  unit.flat = rows.length === 1 && cols.length > 1;
  Object.assign(unit, { rows, cols, counted });
  // Labels and headers that only serve these results come with them; what others read is there before.
  const comes = cell => { if (cell && !cell.formula && !cell.unit && !units.some(other => other !== unit && other.cells.some(one => refsOf(one).some(area => within(cell, area))))) cell.unit = unit; };
  if (unit.kind === 'group') counted.forEach(({ label }) => comes(label));
  if (unit.kind === 'total' || unit.flat) rows.forEach(r => { const typed = constant.filter(cell => cell.r === r && inBody(table, cell)); if (typed.every(cell => cell.kind === 'text' && !cell.src)) typed.forEach(comes); });
  if (table) spread(table.left, table.right).forEach(c => { const body = ALL.filter(cell => cell.c === c && inBody(table, cell) && cell.kind !== 'blank'); if (body.some(cell => cell.unit === unit || cell.group && unit.parts.includes(cell.group)) && body.every(cell => cell.formula || cell.unit)) comes(table.heads.get(c)); });
});

// ---- Where the rows and columns come from.
const KINDS = { text: '文字', number: '數字', date: '日期', bool: '是非', error: '錯誤值' };
const srcOf = (cell, table = tableAt(cell)) => (cell.src && table && cell.r >= table.top ? cell.src : null);
// The main source gives the table its rows: each of its rows is used once, while a row that is looked up serves many.
const readsAs = (i, r) => (r < SOURCES[i].rows.length ? SOURCES[i].cols.map((_, k) => { const cell = SOURCES[i].cell(r, k); return cell ? cell.hidden || cell.text : ''; }).join('|') : `${r}`);
const twins = SOURCES.map((source, i) => { const lines = new Map(); spread(source.head + 1, source.rows.length - 1).forEach(r => lines.set(readsAs(i, r), [...(lines.get(readsAs(i, r)) ?? []), r])); return lines; });
const weight = SOURCES.map((_, i) => { const mine = ALL.filter(cell => srcOf(cell) && cell.src[0] === i), rows = [...new Map(mine.map(({ r, src }) => [r, readsAs(i, src[1])])).values()], own = [...new Set(rows)].reduce((sum, line) => sum + Math.min(rows.filter(one => one === line).length, twins[i].get(line)?.length ?? 1), 0); return mine.length + (own > .8 * rows.length ? 1e6 : 0); }), MAIN = weight.indexOf(Math.max(...weight));
const HOME = SOURCES.length ? [...TABLES].sort((a, b) => ALL.filter(cell => srcOf(cell) && tableAt(cell) === b).length - ALL.filter(cell => srcOf(cell) && tableAt(cell) === a).length)[0] : null;
const sourcesAt = new Map();
ALL.forEach(cell => { const src = srcOf(cell); if (src && tableAt(cell) === HOME) sourcesAt.set(cell.r, { ...sourcesAt.get(cell.r), [src[0]]: src[1] }); });
const sideBySide = i => [...sourcesAt.values()].some(rows => MAIN in rows && i in rows);
const OTHERS = SOURCES.map((_, i) => i).filter(i => i !== MAIN), JOINS = OTHERS.filter(sideBySide), APPENDS = OTHERS.filter(i => !sideBySide(i)), givers = [MAIN, ...APPENDS];
const headerAt = (i, k) => { const cell = SOURCES[i].cell(SOURCES[i].head, k); return cell ? wordOf(cell) : ''; };
const targetsOf = i => SHEET.moves.filter(move => move.from[0] === i).map(move => ({ k: move.from[1], c: move.to, names: move.names, matched: move.matched }));

// ---- Who does what: a name tag and a colour for every job. A pointer that would have to wait longer than AWAY goes.
const JOBS = { read: '讀資料', scroll: '捲動', bring: '拉來源', key: '對鍵值', carry: '搬欄位', block: '搬列', sort: '排序列', remove: '刪欄位', width: '調欄寬', rename: '改欄名', insert: '插入列', convert: '轉型別', formula: '寫公式', fill: '填滿', sum: '加總', group: '分組加總', dress: '套外觀', format: '設格式', chart: '放圖表', pick: '選資料',
  stat: '看統計', profile: '查品質', kind: '認型別', trace: '追參照', check: '驗算', compare: '對來源', proof: '讀公式', tick: '勾進度', save: '存檔' };
const DRESS = { read: 0, scroll: 0, bring: 1, key: 3, carry: 1, block: 1, sort: 3, remove: 5, width: 4, rename: 2, insert: 5, convert: 3, formula: 0, fill: 1, sum: 5, group: 1, dress: 4, format: 0, chart: 5, pick: 2, stat: 3, profile: 4, kind: 5, trace: 3, check: 2, compare: 0, proof: 4, tick: 2, save: 1 };
const FIELD = { x: 4, y: 6, w: 1268, h: 660 }, AWAY = .48;

// Everything written on the plain sheet: it stands on a column and a row, which move; `says` is what it reads from when on.
const items = [], lifts = [], marks = [], notes = [], grips = [], windows = [], steps = [];
const trackAt = (track, t) => track.reduce((now, next) => {
  if (t <= next.t0) return now;
  const u = ease(between(t, next.t0, next.t1)), here = Object.fromEntries(Object.keys(now).map(name => [name, lerp(now[name], next[name], u)]));
  if (next.arc && u < 1) here.dy += Math.sin(Math.PI * u) * next.arc;
  return here;
});
const glide = (track, t0, t1, to) => track.push({ ...track.at(-1), arc: 0, t0, t1, ...to });
const running = sizes => edges(sizes).slice(0, -1);
const write = item => { items.push(item); if (item.cell) item.cell.item = item; return item; };
const sayAt = ({ says }, t) => says.filter(one => one.t <= t).at(-1) || says[0];
const placeOf = ({ col, row }, t) => { const { x, w, dy = 0 } = trackAt(col, t), { y, h } = trackAt(row, t); return { x, y: y + dy, w, h }; };
const ownColumn = c => [{ x: TABLE.X[c], w: SHEET.cols[c] }], ownRow = r => [{ y: TABLE.Y[r], h: SHEET.rows[r] }];
const standing = (cell, born, say = { text: rawOf(cell), kind: cell.kind }, more = {}) => write({ cell, col: ownColumn(cell.c), row: ownRow(cell.r), born, says: [{ t: -1, hidden: cell.hidden, ...say }], loose: !(placed.get(key(cell.r, cell.c + 1)) || {}).kind, head: SOURCES.length > 0 && TABLES.some(({ heads }) => heads.get(cell.c) === cell), ...more });

const SHEET_W = AREA.w - PANE, mainOf = SOURCES[MAIN];
const slots = SOURCES.length ? [...mainOf.cols.map((w, k) => ({ i: MAIN, k, w, to: targetsOf(MAIN).filter(one => one.k === k) })), ...JOINS.flatMap(i => targetsOf(i).map(one => ({ i, k: one.k, w: SOURCES[i].cols[one.k], to: [one] })))] : [];
running(slots.map(({ w }) => w)).forEach((x, n) => { slots[n].x = x; slots[n].track = [{ x, w: slots[n].w, dy: 0 }]; slots[n].below = []; });
const rawWide = slots.reduce((sum, { w }) => sum + w, 0);
const WORK = { x: AREA.x, y: AREA.y, s: Math.min(VIEW.scale, SHEET_W / VIEW.w, rawWide ? Math.max(.4, SHEET_W / rawWide) : 9) };
const SEEN = { w: SHEET_W / WORK.s, h: AREA.h / WORK.s };
const cropped = ({ x, y, w, h }, [right, down] = [0, 0]) => { const l = clamp(x, right, right + SEEN.w), t = clamp(y, down, down + SEEN.h); return { x: l, y: t, w: Math.max(0, Math.min(x + w, right + SEEN.w) - l), h: Math.max(0, Math.min(y + h, down + SEEN.h) - t) }; };

// ---- What the pointers hold and leave on the sheet.
const scrollAt = t => { const run = steps[0].scroll, u = run && t > run.t0 && t < run.t1 ? Math.sin(Math.PI * ease(between(t, run.t0, run.t1))) : 0; return u ? [run.far * u, run.low * u] : [0, 0]; };
const onBox = (boxAt, across, down) => t => { const scroll = scrollAt(t), { x, y, w, h } = onto({ x: AREA.x - scroll[0] * WORK.s, y: AREA.y - scroll[1] * WORK.s, s: WORK.s }, cropped(boxAt(t), scroll)); return [x + w * across, y + h * down]; };
// A way through stops, each at its own time; on a leg that ends in a hop the pointer has let go.
function walk(job, thing, stops, one) {
  // A long hop takes some of the time of the legs beside it.
  stops.forEach((stop, n) => { const before = stops[n - 1], lack = stop.hop && n ? distance(before.at(before.t), stop.at(stop.t)) / 3600 - (stop.t - before.t) : 0; if (lack > 0) { if (n > 1) before.t -= Math.min(lack / 2, (before.t - stops[n - 2].t) * .5); if (stops[n + 1]) stop.t += Math.min(lack / 2, (stops[n + 1].t - stop.t) * .5); } });
  const legOf = t => clamp(stops.findLastIndex(stop => stop.t <= t), 0, stops.length - 2);
  return hire(job, { thing, t0: stops[0].t, t1: stops.at(-1).t, lifted: t => Boolean(stops[legOf(t) + 1].hop), at: t => { const n = legOf(t), [a, b] = [stops[n], stops[n + 1]]; return curve(a.at(t), b.at(t), between(t, a.t, b.t), b.hop ? (n % 4 < 2 ? .14 : -.14) : 0); } }, one);
}
const lit = (box, t0, t1, tint, more = {}) => marks.push({ kind: 'lit', box, t0, t1, tint, grow: .3, ...more });
const drawnOut = (boxAt, t0, t1) => t => { const box = boxAt(t), u = ease(between(t, t0, t1)); return { ...box, w: box.w * u, h: box.h * u }; };

// ---- The steps, in the order they begin. `needs` tells which part of a step may run before another one is ticked off, `lead` who presses its button; `play` moves things once the time is known.
const step = (act, kind, seconds, title, more) => { const one = { act, kind, seconds, title, tab: '常用', needs: [], moves: [], ...more }; one.needs = one.needs.filter(([, other]) => other); steps.push(one); return one; };
const areaOf = ([r0, c0, r1, c1]) => { const a = TABLE.box(r0, c0), b = TABLE.box(r1, c1); return { x: a.x, y: a.y, w: b.x + b.w - a.x, h: b.y + b.h - a.y }; };
const hull = cells => areaOf([Math.min(...cells.map(({ r }) => r)), Math.min(...cells.map(({ c }) => c)), Math.max(...cells.map(({ r }) => r)), Math.max(...cells.map(({ c }) => c))]);
const around = boxes => { const x = Math.min(...boxes.map(one => one.x)), y = Math.min(...boxes.map(one => one.y)); return { x, y, w: Math.max(...boxes.map(one => one.x + one.w)) - x, h: Math.max(...boxes.map(one => one.y + one.h)) - y }; };

const rowsOf = [], carriers = new Map(), joinedCells = [];
const carry = (c, track) => carriers.set(c, [...(carriers.get(c) || []), track]);
const wholeBox = (list, rows) => t => around(list.flatMap(col => rows.map(row => placeOf({ col, row }, t))));
let typed = constant.filter(cell => !cell.unit), xEdges = [], yEdges = [], firstHead = null, moved = null, based = null;
// The edge of a column is held where its letter stands, as one drags it wider.
function pullWidths(t0, t1) {
  const edgeAt = (c, t) => { const { x, w } = trackAt(carriers.get(c)[0], t); return AREA.x + (x + w) * WORK.s; };
  const wide = [...carriers.keys()].map(c => ({ c, far: Math.abs(edgeAt(c, t1) - edgeAt(c, t0)), x: edgeAt(c, t1) })).filter(({ far, x }) => far > 14 && x < AREA.x + SHEET_W).sort((a, b) => b.far - a.far), chosen = wide.slice(0, 1);
  chosen.push(...wide.filter(({ x }) => chosen[0] && Math.abs(x - chosen[0].x) > 220).slice(0, 1));
  chosen.forEach(({ c }) => { const one = hire('width', { thing: `width ${c}`, t0, t1, at: t => [edgeAt(c, t), AREA.y - 9] }); grips.push({ kind: 'edge', t0, t1, tint: one.tint, box: t => ({ x: edgeAt(c, t) - 5, y: AREA.y - 20, w: 10, h: 20 }) }); });
}

if (SOURCES.length) {
  const { heads } = HOME, line = mainOf.head, headY = mainOf.Y[Math.max(0, line)], stands = new Map();
  let rows = mainOf.total.data, cols = mainOf.total.cols, settle = null, last = null;
  // Which row of the finished sheet each source row became.
  const wanted = [...sourcesAt].sort((a, b) => a[0] - b[0]);
  const claimed = new Map();
  // Lines that read the same are partners in the order of the source if all rows can keep it, else first come, first served.
  givers.forEach(i => {
    const mine = wanted.filter(([, from]) => givers.find(one => one in from) === i).map(([r, from]) => ({ r, row: from[i], same: twins[i].get(readsAs(i, from[i])) ?? [from[i]] })), sure = new Set(mine.map(({ row }) => row)).size === mine.length && SOURCES[i].cells.some(cell => cell.hidden);
    const kept = sure ? mine.map(({ row }) => row) : mine.reduce((rows, { same }) => { const next = rows && same.find(row => row > (rows.at(-1) ?? -1)); return next === undefined || !rows ? null : [...rows, next]; }, []);
    mine.forEach(({ r, row, same }, n) => claimed.set(`${i} ${kept ? kept[n] : same.find(one => !claimed.has(`${i} ${one}`)) ?? row}`, r));
  });
  const addRow = (i, row, y) => { const track = [{ y, h: SOURCES[i].rows[row] || 20.57 }], one = { i, row, track, r: claimed.get(`${i} ${row}`) }; rowsOf.push(one); if (one.r !== undefined) stands.set(one.r, track); return one; };
  const cellSays = cell => [{ t: -1, text: cell.text, kind: cell.kind, hidden: cell.hidden }];
  mainOf.cells.forEach(cell => { if (cell.r > line && !rowsOf.some(one => one.i === MAIN && one.row === cell.r)) addRow(MAIN, cell.r, mainOf.Y[cell.r]); });
  slots.forEach(slot => slot.to.forEach(({ c }) => carry(c, slot.track)));
  const topOf = i => Math.max(0, SOURCES[i].head);
  firstHead = [{ y: headY, h: mainOf.rows[topOf(MAIN)] }];
  const seenRows = () => [firstHead, ...rowsOf.filter(one => one.track[0].y < SEEN.h * 1.5 || one.i !== MAIN).map(one => one.track)], bodyBox = list => { const all = seenRows(); return wholeBox(list, all); };
  const mainTracks = () => slots.filter(({ i }) => i === MAIN).map(({ track }) => track);
  const productCell = (r, c) => placed.get(key(r, c));
  mainOf.cells.forEach(cell => {
    const slot = slots[cell.c], to = slot.to[0], own = rowsOf.find(one => one.i === MAIN && one.row === cell.r), head = cell.r === line;
    const target = to && (head ? heads.get(to.c) : own && own.r !== undefined ? productCell(own.r, to.c) : null);
    write({ col: slot.track, row: own ? own.track : cell.r === line ? firstHead : [{ y: mainOf.Y[cell.r], h: mainOf.rows[cell.r] }], born: -1, says: cellSays(cell), slot, head, origin: [MAIN, cell.r, cell.c], cell: target && (head || target.src) ? target : null, over: !own && !head });
  });
  // A further source comes in from the right as a table of its own, drawn by its title.
  const enter = (s, i, x, t0, t1, one) => {
    const shown = { i, source: SOURCES[i], y: headY + 58, x: t => lerp(SEEN.w, x, easeOut(between(t, t0, t1))), t0, gone: Infinity };
    windows.push(shown);
    hire('bring', { thing: `source ${i}`, t0, t1, at: t => { const own = onto(WORK, { x: shown.x(t), y: shown.y, w: 0, h: 0 }); return [Math.min(own.x + 74, AREA.x + SHEET_W - 4), own.y - 26]; } }, one);
    return shown;
  };

  last = step('讀入', 'read', 1.9, `讀入「${mainOf.name}」`, { tab: '資料', icon: 'data', lead: 'read', most: 1.15, to: [rows, cols], play: s => {
    const box = bodyBox(mainTracks()), [t0, t1] = [s.after(.5), s.after(1.8)], { tint } = walk('read', 'table', [{ t: t0, at: onBox(box, 0, 0) }, { t: t1, at: onBox(box, 1, 1) }], s.hand);
    marks.push({ kind: 'pick', box: drawnOut(box, t0, t1), t0, t1: s.t1 + .3, tint });
  } });

  APPENDS.forEach(i => {
    const source = SOURCES[i], from = [rows, cols], tint = 1 + i, own = targetsOf(i).filter(one => carriers.has(one.c)).map(({ k, c }) => ({ k, c, goal: carriers.get(c)[0] }));
    // A column that is dropped later still comes along, under the one with its name.
    slots.forEach(slot => { const k = slot.to.length || slot.i !== MAIN ? -1 : source.cols.findIndex((_, n) => !own.some(one => one.k === n) && headerAt(i, n) && headerAt(i, n) === headerAt(MAIN, slot.k)); if (k >= 0) own.push({ k, slot, goal: slot.track }); });
    own.sort((a, b) => a.k - b.k);
    rows += source.total.data;
    last = step('合併', 'append', 3.4, `接上「${source.name}」的列`, { tab: '資料', icon: 'merge', lead: 'bring', needs: [[.5, last]], from, to: [rows, cols], play: s => {
      const x = Math.min(SEEN.w - source.W - 8, mainOf.W + 90), shown = enter(s, i, x, s.after(.5), s.after(1.2), s.hand), before = trackAt(rowsOf.at(-1).track, s.t0), first = before.y + before.h;
      const added = [], tracks = [];
      shown.gone = s.at(.52);
      s.moves.push([s.at(.52), s.at(.88)]);
      source.cells.forEach(cell => { if (cell.r > source.head && !added.some(one => one.row === cell.r)) { const one = addRow(i, cell.r, shown.y + source.Y[cell.r]); added.push(one); glide(one.track, s.at(.52), s.at(.88), { y: first + added.slice(0, -1).reduce((sum, { track }) => sum + track[0].h, 0), h: one.track[0].h }); } });
      own.forEach(({ k, c, slot, goal: under }, n) => {
        const goal = trackAt(under, s.t0), track = [{ x: x + source.X[k], w: source.cols[k], dy: 0 }];
        glide(track, s.at(.52), s.at(.88), goal);
        if (slot) slot.below.push(track); else carry(c, track);
        tracks.push(track);
        added.forEach(one => { const cell = source.cell(one.row, k), target = one.r === undefined || slot ? null : productCell(one.r, c); if (cell) write({ col: track, row: one.track, slot, born: s.at(.5), says: cellSays(cell), origin: [i, one.row, k], cell: target && target.src ? target : null }); });
        lit(t => ({ x: goal.x, y: headY, w: goal.w, h: first - headY }), s.at(.3), s.at(.5), n);
        lit(t => ({ x: x + source.X[k], y: shown.y, w: source.cols[k], h: source.H }), s.at(.3), s.at(.5), n, { over: true });
      });
      const block = wholeBox(tracks, added.map(one => one.track));
      lifts.push({ t0: s.at(.5), t1: s.at(.9), tint, box: block, holds: new Set(tracks) });
      hire('block', { thing: `rows ${i}`, t0: s.at(.5), t1: s.at(.9), at: onBox(block, 1, .4) });
    } });
  });

  const matched = givers.reduce((sum, i) => sum + Math.max(...targetsOf(i).map(one => one.matched)), 0), kept = beyond(HOME)[0] ? matched - unseenIn(SHEET.rows, HOME.top, HOME.bottom, 1) : sourcesAt.size, order = givers.flatMap(i => [...claimed].filter(([at]) => at.startsWith(`${i} `)).sort((a, b) => a[0].split(' ')[1] - b[0].split(' ')[1]).map(([, r]) => r));
  const mixed = order.some((r, n) => n && r < order[n - 1]);
  if (kept < rows || mixed) {
    const from = [rows, cols];
    rows = Math.min(rows, kept);
    last = step('整理', 'rows', 2.2, mixed ? kept < from[0] ? '篩選並排序列' : '重新排序列' : '只留下需要的列', { icon: 'sort', lead: 'sort', needs: [[.3, last]], from, to: [rows, cols], play: s => {
      const box = bodyBox(mainTracks()), stay = rowsOf.filter(({ r }) => r !== undefined).sort((a, b) => a.r - b.r), [t0, t1] = [s.after(.5), s.at(.95)];
      rowsOf.forEach(one => { if (one.r === undefined) one.gone = s.at(.35); });
      stay.reduce((y, { track }) => { glide(track, s.at(.3), s.at(.85), { y, h: track[0].h }); return y + track[0].h; }, headY + firstHead[0].h);
      s.moves.push([s.at(.3), s.at(.85)]);
      lit(box, s.a, t1, 3);
      hire('sort', { thing: 'rows', t0, t1, at: t => onBox(box, .9, ease(between(t, t0, t1)))(t) }, s.hand);
    } });
  }

  JOINS.forEach(i => {
    const source = SOURCES[i], from = [rows, cols], docked = slots.filter(slot => slot.i === i), found = givers.flatMap(j => SHEET.keys.filter(([a, , b]) => a === j && b === i))[0], apart = Math.min(.55, 2.2 / docked.length), seconds = 3.55 + (docked.length - 1) * apart;
    cols += docked.length;
    last = step('合併', 'join', seconds, found ? `依 ${headerAt(i, found[3]) || `${lettersOf(found[3])} 欄`} 併入「${source.name}」` : `併入「${source.name}」的欄`, { tab: '資料', icon: 'merge', lead: 'bring', most: 1.08, i, needs: [[2.4 / seconds, last]], from, to: [rows, cols], play: s => {
      const x = Math.max(SEEN.w - source.W - 8, 0), shown = enter(s, i, x, s.after(.5), s.after(1.35), s.hand);
      const keyed = found && found[0] === MAIN ? slots.find(slot => slot.i === MAIN && slot.k === found[1]) : null, keySide = keyed ? trackAt(keyed.track, s.t0) : { x: docked[0].x - 40, w: 40 }, keyAt = { x: x + (found ? source.X[found[3]] : 0), w: found ? source.cols[found[3]] : 40 };
      const pairs = [...sourcesAt].filter(([, rows]) => i in rows).map(([r, rows]) => ({ r, row: rows[i], home: stands.get(r) ?? ownRow(r) })), near = pairs.map(pair => ({ ...pair, ...trackAt(pair.home, s.t0) })).filter(({ y }) => y < SEEN.h).sort((a, b) => a.y - b.y), [k0, k1] = [s.after(1.45), s.after(2.4)];
      const rowIn = row => ({ y: shown.y + (source.Y[row] ?? source.H), h: source.rows[row] || 20.57 });
      near.forEach(({ row, y, h }, n) => {
        const own = rowIn(row), mine = { t0: lerp(k0, k1, n / near.length * .85), t1: s.after(2.6), tint: row };
        lit(() => ({ ...keySide, y, h }), mine.t0, mine.t1, row, { grow: 0, key: true });
        lit(() => ({ ...keyAt, ...own }), mine.t0, mine.t1, row, { grow: 0, key: true });
        marks.push({ kind: 'thread', from: () => [keySide.x + keySide.w, y + h / 2], to: () => [keyAt.x, own.y + own.h / 2], grow: .3, ...mine });
      });
      const keyBox = () => ({ ...keySide, y: headY, h: near.reduce((low, { y, h }) => Math.max(low, y + h), headY + 20) - headY }), theirs = () => ({ ...keyAt, y: shown.y, h: source.H });
      [keyBox, theirs].forEach(box => lit(box, k0 - .1, k1 + .1, 4, { over: true }));
      hire('key', { thing: 'key', t0: k0, t1: k1, at: t => onBox(keyBox, .85, lerp(.03, 1, between(t, k0, k1)))(t) });
      // In the source the hand goes to and fro between the partners; taken together over a few of them its way is one a hand can go.
      const ways = near.map((_, n) => { const some = near.slice(Math.max(0, n - 4), n + 5); return some.reduce((sum, { row }) => sum + rowIn(row).y + rowIn(row).h * .6, 0) / some.length; });
      if (ways.length > 1) hire('key', { thing: `key ${i}`, t0: k0 + .1, t1: k1 + .1, at: t => { const u = between(t, k0 + .1, k1 + .1) * (ways.length - 1), n = Math.min(ways.length - 2, Math.floor(u)); return onBox(() => ({ x: keyAt.x + keyAt.w * (.3 + .4 * between(t, k0, k1)), y: lerp(ways[n], ways[n + 1], u - n), w: 0, h: 0 }), 0, 0)(t); } });
      // The columns that will be wanted are pointed out at their headers.
      const spans = docked.slice(0, 5), reach = (k1 - k0) / spans.length, wanted = spans.flatMap((slot, n) => { const box = t => ({ x: shown.x(t) + source.X[slot.k], y: shown.y + source.Y[topOf(i)], w: slot.w, h: source.rows[topOf(i)] }), t0 = k0 - (n ? .1 : .3) + n * reach; lit(box, t0, k1, n, { over: true, grow: 0, key: true }); return [{ t: t0, at: onBox(box, .1, .4), hop: true }, { t: t0 + reach * .6, at: onBox(box, .9, .75) }]; });
      walk('pick', `source ${i}`, wanted);
      docked.forEach((slot, n) => {
        const c0 = s.after(2.4 + n * apart), t1 = c0 + s.after(1.12) - s.a, { c } = slot.to[0], head = source.cell(source.head, slot.k), rising = c0 + s.after(.2) - s.a, landing = c0 + s.after(1.02) - s.a;
        slot.track[0] = { x: x + source.X[slot.k], w: slot.w, dy: shown.y - headY };
        glide(slot.track, rising, landing, { x: slot.x, dy: 0, arc: [-44, 34, -14, 56][n % 4] });
        s.moves.push([rising, landing]);
        if (head) write({ col: slot.track, row: firstHead, born: c0 - .06, says: cellSays(head), slot, head: true, origin: [i, source.head, slot.k], cell: heads.get(c) });
        pairs.forEach(({ r, row, home }) => {
          const cell = source.cell(row, slot.k), target = productCell(r, c);
          if (!target || !target.src) return;
          const item = write({ col: slot.track, row: home, slot, born: c0 - .06, says: cell ? cellSays(cell) : [{ t: -1, text: rawOf(target), kind: target.kind, hidden: target.hidden }], origin: [i, row, slot.k], cell: target });
          if (cell && !cell.hidden) joinedCells.push({ item, shown, own: { x: x + source.X[slot.k], ...rowIn(row), w: source.cols[slot.k] }, from: t1 });
        });
        const box = bodyBox([slot.track]), one = hire('carry', { thing: `column ${headerAt(i, slot.k)} ${slot.k}`, t0: c0, t1, at: onBox(box, [.5, .92, .25, .7][n % 4], [.03, .42, .74, .22][n % 4]) });
        lit(() => ({ x: x + source.X[slot.k], y: shown.y, w: slot.w, h: source.H }), c0 - .15, c0 + .3, one.tint, { over: true, grow: .15 });
        lifts.push({ t0: c0, t1: t1 + .06, tint: one.tint, box, holds: new Set([slot.track]) });
      });
      s.moves = [[s.moves[0][0], s.moves.at(-1)[1]]];
    } });
  });

  const gone = slots.filter(slot => slot.i === MAIN && !slot.to.length), stay = slots.filter(slot => slot.to.length), headerOf = slot => headerAt(slot.i, slot.k);
  const targets = stay.flatMap(slot => slot.to.map(({ c }) => c)), swapped = targets.length > stay.length || targets.some((c, n) => n && c < targets[n - 1]);
  const settleColumns = (s, t0, t1, late = () => 0, arc = () => 0) => {
    stay.forEach(slot => slot.to.forEach(({ c }) => carriers.get(c).forEach(track => glide(track, t0 + late(c), t1 + late(c), { x: TABLE.X[c], w: SHEET.cols[c], ...(arc(c) && { arc: arc(c) }) }))));
    xEdges.push({ t0, t1, list: TABLE.X });
    s.moves.push([t0, t1 + Math.max(0, ...targets.map(late))]);
    pullWidths(t0, t1);
  };
  if (gone.length) {
    const from = [rows, cols];
    cols -= gone.length;
    last = settle = step('整理', 'drop', 1.7, `${unseenIn(SHEET.cols, HOME.left, HOME.right, 1) ? '收起' : '移除'} ${listed(gone.map(slot => headerOf(slot) || `${lettersOf(slot.k)} 欄`))}`, { icon: 'remove', lead: 'remove', needs: [[.45, last]], from, to: [rows, cols], play: s => {
      const [a, b] = [s.at(.47), s.at(.88)], narrow = running(stay.map(({ w }) => w));
      gone.forEach((slot, n) => {
        const { x } = slot.track[0], next = stay.findIndex(other => other.x > x), box = bodyBox([slot.track]);
        [slot.track, ...slot.below].forEach(track => glide(track, a, b, { x: settle === s ? TABLE.X[Math.max(0, targets[next] ?? 0)] : narrow[next] ?? x, w: 0 }));
        slot.gone = b;
        lit(box, s.after(.4), s.at(.92), 5);
        marks.push({ kind: 'cut', box, t0: s.at(.3), t1: s.at(.6), tint: 5 });
        if (!n || n === gone.length - 1) { const [t0, t1] = [s.after(.45 + (n && .15)), b]; hire('remove', { thing: `column ${slot.k}`, t0, t1, at: t => onBox(box, .5, lerp(n ? .9 : .02, .5, ease(between(t, t0, t1))))(t) }, n ? undefined : s.hand); }
      });
      if (settle === s) return settleColumns(s, a, b);
      stay.forEach((slot, n) => slot.to.forEach(({ c }) => carriers.get(c).forEach(track => glide(track, a, b, { x: narrow[n], w: slot.w }))));
      xEdges.push({ t0: a, t1: b, list: edges(stay.map(({ w }) => w)) });
      s.moves.push([a, b]);
    } });
    moved = last;
  }
  if (swapped) {
    // The fewest columns that have to be lifted: those outside the longest run that is already in order.
    const runs = targets.map(() => 1);
    targets.forEach((c, n) => range(n).forEach(m => { if (targets[m] < c) runs[n] = Math.max(runs[n], runs[m] + 1); }));
    const calm = new Set();
    for (let want = Math.max(...runs), n = targets.length - 1, last = Infinity; n >= 0; n--) if (runs[n] === want && targets[n] < last) { calm.add(targets[n]); last = targets[n]; want--; }
    const moving = targets.filter(c => !calm.has(c)), after = [rows, targets.length + slots.filter(slot => !slot.to.length && !gone.includes(slot)).length];
    last = settle = moved = step('整理', 'order', 2.1, `把 ${listed(moving.map(c => headerOf(stay.find(slot => slot.to.some(one => one.c === c)))).filter(Boolean)) || '欄位'} 移到定位`, { icon: 'insert', lead: 'carry', needs: [[.36, last]], from: [rows, cols], to: after, play: s => {
      const [a, b] = [s.at(.38), s.at(.78)], late = c => Math.max(0, moving.indexOf(c)) * Math.min(.18, .3 / moving.length);
      settleColumns(s, a, b, late, c => (moving.includes(c) ? (moving.indexOf(c) % 2 ? 26 : -30) : 0));
      moving.forEach((c, n) => {
        const box = bodyBox(carriers.get(c)), old = box(a - .01), [t0, t1] = [s.after(n ? .7 : .58), Math.min(s.t1, b + late(c) + .08)], one = hire('carry', { thing: `column ${c}`, t0, t1, at: onBox(box, [.5, .8, .2][n % 3], [.36, .7, .12, .55][n % 4]) }, n ? undefined : s.hand);
        marks.push({ kind: 'trace', box: () => old, t0: a, t1: b, tint: one.tint });
        lifts.push({ t0, t1, tint: one.tint, box, holds: new Set(carriers.get(c)) });
      });
    } });
    cols = after[1];
  }

  const named = stay.flatMap(slot => slot.to.map(({ c }) => ({ c, slot, head: heads.get(c), before: headerOf(slot) }))).filter(({ head, slot }) => head && !head.src || head && !SOURCES[slot.i].cell(SOURCES[slot.i].head, slot.k)).filter(({ head, before }) => wordOf(head) !== before);
  if (named.length) {
    // Two hands go towards each other, or one alone when there is little to rename.
    const half = named.length > 3 ? Math.ceil(named.length / 2) : named.length, first = settle ? .15 : .75, pace = Math.min(.46, 2.4 / half);
    last = step('整理', 'rename', first + half * pace + .3, named.length > 1 ? `改欄名：${named[0].before || '（空白）'} → ${wordOf(named[0].head)} 等 ${named.length} 欄` : `改欄名：${named[0].before || '（空白）'} → ${wordOf(named[0].head)}`, { icon: null, needs: settle ? [[1, last]] : [[.1, last]], from: [rows, cols], to: [rows, cols], play: s => {
      if (settle === s) settleColumns(s, s.a, s.after(.65));
      const across = [...named].sort((a, b) => a.c - b.c);
      [across.slice(0, half), across.slice(half).reverse()].forEach((list, side) => {
        if (!list.length) return;
        const stops = list.flatMap(({ c, head }, n) => {
          const t0 = s.after(first + n * pace + side * .2), t1 = t0 + s.after(pace * .58) - s.a, item = items.find(one => one.head && one.cell === head), box = wholeBox([carriers.get(c)[0]], [firstHead]);
          head.stand = t1;
          if (item) item.says.push({ t: t1, text: rawOf(head), kind: head.kind, hidden: head.hidden }); else write({ col: carriers.get(c)[0], row: firstHead, born: t1, says: [{ t: -1, text: rawOf(head), kind: head.kind, hidden: head.hidden }], head: true, cell: head });
          lit(box, t0 - .1, t1 + .5, n + side * 3);
          return [{ t: t0, at: onBox(box, .12, .5), hop: true }, { t: t1, at: onBox(box, .86, .72) }];
        });
        walk('rename', `headers ${side}`, stops);
      });
    } });
    if (!settle) settle = moved = last;
  }

  const headsMoved = new Set(stay.flatMap(slot => slot.to.map(({ c }) => heads.get(c))).filter(Boolean));
  typed = typed.filter(cell => !srcOf(cell) && !headsMoved.has(cell));
  spread(HOME.top, HOME.bottom).forEach(r => { if (sourcesAt.has(r)) HOME.rowsIn.add(r); });
  targets.forEach(c => HOME.colsIn.add(c));
  HOME.base = [rows - HOME.rowsIn.size, cols - HOME.colsIn.size];
  const more = typed.filter(cell => inBody(HOME, cell)), above = Math.max(0, ...[...heads.values()].map(({ r }) => r)) > Math.max(0, line), from = sizeOf(HOME), settleRows = (s, t0, t1) => {
    rowsOf.forEach(one => { if (one.r === undefined) one.gone ??= t1; });
    [...sourcesAt.keys()].forEach(r => stands.has(r) && glide(stands.get(r), t0, t1, { y: TABLE.Y[r], h: SHEET.rows[r] }));
    const top = HOME.heads.values().next().value;
    if (top) glide(firstHead, t0, t1, { y: TABLE.Y[top.r], h: SHEET.rows[top.r] });
    items.filter(item => item.over).forEach(item => { item.gone = t0; });
    yEdges.push({ t0, t1, list: TABLE.Y });
    s.moves.push([t0, t1]);
  };
  more.forEach(({ r, c }) => { HOME.rowsIn.add(r); HOME.colsIn.add(c); });
  if (typed.length || above) {
    const title = typed.find(cell => cell.r < HOME.top), words = title && above ? `上方插入標題「${wordOf(title).slice(0, 12)}」` : typed.length ? `補上手動輸入的 ${typed.length} 格` : '往下移到定位';
    last = moved = step('整理', 'title', 2, words, { icon: 'insert', lead: 'insert', needs: [[.22, moved ?? last], [.6, last]], from, to: sizeOf(HOME), play: s => {
      const box = bodyBox(targets.map(c => carriers.get(c)[0])), top = wholeBox(targets.map(c => carriers.get(c)[0]), [firstHead]), [a, b] = [s.at(.24), s.at(.56)];
      if (settle === s) settleColumns(s, a, b);
      settleRows(s, a, b);
      s.moves = [[a, b]];
      lit(box, s.after(.4), s.at(.62), 2, { grow: 0 });
      const lines = [...new Set(typed.map(({ r }) => r))], when = r => s.at(.68 + lines.indexOf(r) / lines.length * .2);
      typed.forEach(cell => { cell.stand = when(cell.r); standing(cell, cell.stand, undefined, { typed: true }); });
      const shown = lines.length > 3 ? [0, Math.floor(lines.length / 2), lines.length - 1].map(n => lines[n]) : lines, stops = [{ t: s.after(.45), at: onBox(top, .06, 1) }, { t: b, at: onBox(top, .3, 1) }];
      shown.forEach((r, n) => {
        const own = typed.filter(cell => cell.r === r), t0 = when(r), t1 = Math.min(s.t1, shown[n + 1] === undefined ? t0 + .4 : when(shown[n + 1]) - .12), area = hull(own), box = () => ({ ...area, w: clamp(area.w, 60, 130) });
        lit(t => ({ ...box(), w: box().w * between(t, t0, t0 + .3) }), t0, s.t1, 2, { grow: 0, key: true });
        lit(box, t0, s.t1, 2, { grow: 0, key: true });
        if (t1 > t0 + .05) stops.push({ t: t0, at: onBox(box, .05, .8), hop: true }, { t: t1, at: onBox(box, 1, .6) });
      });
      walk('insert', 'title', stops, s.hand);
    } });
    settle ||= last;
  } else if (settle) { const { play: before } = settle; settle.play = s => { before(s); const [t0, t1] = s.moves.at(-1); settleRows(s, t0, t1); s.moves.pop(); }; }
  else { moved = last; const { play: before } = last; last.play = s => { before(s); settleColumns(s, s.at(.95), s.t1); settleRows(s, s.at(.95), s.t1); s.moves.pop(); }; }

  const changed = [...new Set(targets)].sort((a, b) => a - b).map(c => {
    const cells = ALL.filter(cell => cell.c === c && srcOf(cell) && tableAt(cell) === HOME).map(cell => ({ cell, before: SOURCES[cell.src[0]].cell(cell.src[1], cell.src[2]) })).filter(({ cell, before }) => before && !cell.hidden && (before.kind !== cell.kind || cell.kind === 'text' && before.text !== cell.text));
    return { c, cells, turned: cells.find(({ cell, before }) => before.kind !== cell.kind) };
  }).filter(({ cells }) => cells.length);
  if (changed.length) {
    const turns = Math.ceil(changed.length / 2), pace = Math.min(1.25, 3.2 / turns);
    last = step('轉換', 'type', .6 + turns * pace, changed.length === 1 && changed[0].turned ? `「${columnName(HOME, changed[0].c)}」由${KINDS[changed[0].turned.before.kind]}轉成${KINDS[changed[0].turned.cell.kind]}` : `${changed.some(({ turned }) => turned) ? '轉換型別' : '整理文字'}：${listed(changed.map(({ c }) => columnName(HOME, c)))}`, { tab: '資料', icon: 'split', lead: 'convert', needs: [[.4 / (.6 + turns * pace), moved], [1, last]], from: sizeOf(HOME), to: sizeOf(HOME), play: s => {
      s.cell = changed[0].cells[0].cell;
      changed.forEach(({ c, cells }, n) => {
        // Every other column is gone through from below, by a second hand.
        const up = n % 2, t0 = s.after(.5 + Math.floor(n / 2) * pace + up * .2), t1 = t0 + s.after(pace * .74) - s.a, area = hull(cells.map(({ cell }) => cell)), front = t => (up ? 1 - between(t, t0, t1) : between(t, t0, t1));
        cells.forEach(({ cell }) => { const u = (cell.box.y + cell.box.h - area.y) / area.h; cell.item?.says.push({ t: lerp(t0, t1, up ? 1 - u : u), text: cell.kind === 'number' ? rawOf(cell) : cell.text, kind: cell.kind }); });
        const { tint } = hire('convert', { thing: `column ${c}`, t0, t1, at: t => onBox(() => area, up ? .15 : .9, front(t))(t) }, n ? undefined : s.hand);
        lit(() => area, t0 - .1, Math.min(s.t1, t1 + .4), tint);
        marks.push({ kind: 'scan', t0, t1, tint, box: t => ({ ...area, y: area.y + area.h * front(t), h: 0 }) });
      });
    } });
  }
  based = last;
  xEdges.unshift({ list: edges(slots.map(({ w }) => w)) });
  yEdges.unshift({ list: mainOf.Y });
} else {
  typed.forEach(cell => { standing(cell, -1); const table = tableAt(cell); if (table) { table.rowsIn.add(cell.r); table.colsIn.add(cell.c); } });
  xEdges = [{ list: TABLE.X }];
  yEdges = [{ list: TABLE.Y }];
  const table = [...TABLES].sort((a, b) => b.rowsIn.size * b.colsIn.size - a.rowsIn.size * a.colsIn.size)[0], [far, low] = [TABLE.W - SEEN.w > 1, TABLE.H - SEEN.h > 1], long = far || low;
  based = moved = step('讀入', 'read', long ? 3.8 : 1.9, `讀入「${SHEET.name}」的原始資料`, { to: sizeOf(table), table, most: 1.15, play: s => {
    const box = () => cropped(hull(typed)), [t0, t1] = [long ? s.at(.74) : s.a, s.at(.97)];
    if (long) s.scroll = { t0: s.a, t1: s.at(.72), far: low ? 0 : TABLE.W - SEEN.w, low: low ? TABLE.H - SEEN.h : 0 };
    if (long) hire('scroll', { thing: 'sheet', t0: s.a, t1: s.at(.72), at: t => { const { x, y, w, h } = thumbs(gridAt(t))[low ? 'down' : 'across']; return [x + w / 2, y + h / 2]; } });
    const { tint } = walk('read', 'table', [{ t: t0, at: onBox(box, 0, 0) }, { t: t1, at: onBox(box, 1, 1) }]);
    marks.push({ kind: 'pick', box: drawnOut(box, t0, t1), t0, t1: s.t1 + .3, tint });
  } });
}

// The group of the function library that holds the first function of a formula, as the program files them.
const LIBRARY = { sum: 'SUM', logic: 'IF|IFS|IFERROR|IFNA|AND|OR|NOT|SWITCH|XOR|LET|LAMBDA', look: 'VLOOKUP|HLOOKUP|LOOKUP|XLOOKUP|INDEX|MATCH|XMATCH|OFFSET|INDIRECT|CHOOSE|FILTER|SORT|SORTBY|UNIQUE|ROW|ROWS|COLUMN|COLUMNS|TRANSPOSE',
  math: 'SUMIF|SUMIFS|SUMPRODUCT|PRODUCT|ROUND|ROUNDUP|ROUNDDOWN|ABS|INT|MOD|SUBTOTAL|AGGREGATE|CEILING|FLOOR|POWER|SQRT|RAND|RANDBETWEEN|SEQUENCE', words: 'TEXT|LEFT|RIGHT|MID|LEN|TRIM|CONCAT|CONCATENATE|TEXTJOIN|SUBSTITUTE|REPLACE|FIND|SEARCH|UPPER|LOWER|PROPER|VALUE|EXACT|REPT',
  date: 'DATE|TODAY|NOW|YEAR|MONTH|DAY|WEEKDAY|WEEKNUM|EDATE|EOMONTH|DATEDIF|NETWORKDAYS|WORKDAY|DAYS|HOUR|MINUTE|TIME|DATEVALUE', cash: 'PMT|IPMT|PPMT|PV|FV|NPV|IRR|XNPV|XIRR|RATE|NPER|SLN|DB|DDB' };
const shelfOf = formula => { const [, name] = formula.match(/([A-Z][A-Z0-9.]*)\(/) || []; return name ? Object.keys(LIBRARY).find(shelf => LIBRARY[shelf].split('|').includes(name)) || 'other' : 'fx'; };
const arrives = (unit, t) => constant.filter(cell => cell.unit === unit && !unit.counted.some(one => one && one.label === cell && unit.kind === 'group')).forEach(cell => { cell.stand ??= t; if (!cell.item) standing(cell, cell.stand, undefined, { typed: true }); });
const result = (cell, t) => { cell.value = t; };
// What each reference of a whole column or row of formulas covers.
const readBy = cells => refsOf(cells[0]).map((_, j) => cells.map(cell => refsOf(cell)[j]).filter(Boolean).reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]));

// One writes the formula and points at what it reads, another pulls it over the rest of the column.
function playCalc(s, { cells, parts, rest }) {
  const area = hull(cells), first = cells[0], own = () => TABLE.box(first.r, first.c), flat = cells.length > 1 && new Set(cells.map(({ r }) => r)).size === 1, alone = cells.length === 1;
  const [f0, f1] = alone ? [s.at(.86), s.at(.86)] : [s.at(.52), s.at(.96)], front = t => between(t, f0, f1), refs = rest ? [] : readBy(parts[0].cells);
  cells.forEach(cell => { const box = TABLE.box(cell.r, cell.c); result(cell, alone ? f0 : lerp(f0, f1, flat ? (box.x + box.w - area.x) / area.w : (box.y + box.h - area.y) / area.h)); });
  const typing = (alone ? s.at(.8) : f0) - s.after(.42), stops = [{ t: s.after(.42), at: onBox(own, .2, .5) }, { t: s.after(.42) + typing * .3, at: onBox(own, .7, .62) }], seen = refs.slice(0, 2);
  lit(own, s.after(.3), alone ? s.t1 : f0 + .1, 0, { grow: .1, key: true });
  refs.forEach((ref, n) => {
    const box = () => areaOf(ref), t0 = s.after(.42) + typing * (.5 + Math.min(n, 1) * .23);
    lit(box, t0 - .05, s.at(.97), n + 1);
    if (n < 2) stops.push({ t: t0, at: onBox(box, .3, .1 + n * .1), hop: true }, { t: t0 + typing * (seen.length > 1 ? .09 : .26), at: onBox(box, .7, .2 + n * .1) });
    if (alone) return;
    const one = flat ? area.w / cells.length : 20;
    marks.push({ kind: 'row', box: t => (flat ? { ...box(), x: box().w > one * 1.5 ? box().x + (box().w - one) * front(t) : box().x, w: Math.min(box().w, one) } : { ...box(), y: box().h > 30 ? box().y + (box().h - 20) * front(t) : box().y, h: Math.min(box().h, 20) }), t0: f0, t1: f1, tint: n + 1 });
  });
  stops.push({ t: s.after(.42) + typing * (seen.length ? .97 : .6), at: onBox(own, .5, .8), hop: seen.length > 0 }, { t: alone ? s.at(.97) : f0 + .08, at: onBox(own, .95, .5) });
  walk('formula', `cell ${first.r} ${first.c}`, stops, s.hand);
  if (alone) return;
  lit(() => area, f0 - .1, s.t1, 0, { grow: .1 });
  marks.push({ kind: flat ? 'beam' : 'scan', t0: f0, t1: f1, tint: 0, box: t => (flat ? { ...area, x: area.x + area.w * front(t), w: 0 } : { ...area, y: area.y + area.h * front(t), h: 0 }) });
  hire('fill', { thing: `cells ${first.r} ${first.c}`, t0: f0, t1: f1, at: t => onBox(() => area, flat ? front(t) : 1, flat ? 1 : front(t))(t) });
}
function playTotal(s, { cells, parts, early, late }) {
  // The first hand sums up from the left, a second one from the right.
  const half = early.length > 2 ? Math.ceil(early.length / 2) : early.length;
  [early.slice(0, half), early.slice(half).reverse()].forEach((list, side) => {
    const stops = [];
    let tint = side + 1;
    list.forEach((cell, n) => {
      const ref = refsOf(cell).find(([r0, , r1]) => r1 > r0), to = TABLE.box(cell.r, cell.c), t0 = s.after(.45 + n * .72 + side * .3), t1 = t0 + s.after(.48) - s.a;
      result(cell, t1);
      if (!ref) return stops.push({ t: t0, at: onBox(() => to, .3, .5), hop: true }, { t: t1, at: onBox(() => to, .8, .7) });
      const area = areaOf(ref), box = t => mix(area, to, ease(between(t, t0, t1)));
      lit(box, t0 - .1, t1 + .3, n * 2 + side + 1);
      marks.push({ kind: 'fold', t0, t1, tint: n * 2 + side + 1, cells: ALL.filter(one => within(one, ref) && (one.item || one.formula)), to });
      stops.push({ t: t0, at: onBox(() => area, side ? .8 : .3, .04), hop: true }, { t: t1, at: onBox(() => to, side ? .8 : .3, .5) });
    });
    if (stops.length) walk('sum', `sums ${side}`, stops, side ? undefined : s.hand);
  });
  late.forEach(part => {
    const own = () => hull(part.cells), [t0, t1] = [s.t1 - .55 * s.haste, s.t1 - .12];
    part.cells.forEach(cell => result(cell, t1 - .02));
    readBy(part.cells).forEach((ref, n) => lit(() => areaOf(ref), t0, s.t1, n + 2, { grow: 0 }));
    lit(own, t0, s.t1, 0, { grow: 0 });
    hire('formula', { thing: `cell ${part.cells[0].r} ${part.cells[0].c}`, t0, t1, at: t => onBox(own, lerp(.1, .9, between(t, t0, t1)), .6)(t) });
  });
}
function playGroup(s, { cells, counted }) {
  const hands = [s.hand, null, null];
  cells.forEach((cell, n) => {
    const { rows, label: name, by, of } = counted[n], side = n % 2, when = u => s.after(.45 + Math.floor(n / 2) * 1.12 + side * .55 + u * .9), to = TABLE.box(cell.r, cell.c), lastRow = rows.at(-1), own = r => areaOf([r, of, r, of]);
    cell.begun = when(0);
    result(cell, when(.92));
    if (!name.item) { name.stand = when(.5); standing(name, name.stand, undefined, { typed: true }); }
    rows.forEach(r => lit(() => areaOf([r, Math.min(by, of), r, Math.max(by, of)]), when(-.05), when(.7), n, { grow: 0, key: true }));
    marks.push({ kind: 'fold', t0: when(.45), t1: when(.92), tint: n, cells: rows.flatMap(r => [placed.get(key(r, of))].filter(Boolean)), to });
    lit(() => areaOf([cell.r, Math.min(cell.c, name.c), cell.r, Math.max(cell.c, name.c)]), when(.5), s.t1, n, { grow: 0 });
    const held = t => mix(TABLE.box(lastRow, of), to, ease(between(t, when(.45), when(.92))));
    hands[side] = walk('group', `label ${n}`, [{ t: when(0), at: onBox(() => own(rows[0]), .2, .5) }, { t: when(.12), at: onBox(() => own(rows[0]), .8, .7) }, { t: when(.42), at: onBox(held, .3, .6), hop: true }, { t: when(.46), at: onBox(held, .4, .6) }, { t: when(1), at: onBox(held, .7, .7) }], hands[side]);
  });
}
const chainOf = new Map([[HOME ?? based.table, based]]);
units.forEach(unit => {
  const { table, kind, cells, rows, cols, rest, flat, parts } = unit, first = cells[0], names = list => listed([...new Set(list)].map(c => columnName(table, c)));
  const from = table ? sizeOf(table) : [0, 0], source = kind === 'group' && tableAt({ r: unit.counted[0].rows[0], c: unit.counted[0].of });
  const homes = [...new Set(cells.map(tableAt))], told = homes.length < 2;
  cells.forEach(cell => { const own = tableAt(cell); if (own) { own.rowsIn.add(cell.r); own.colsIn.add(cell.c); } });
  if (kind === 'group') unit.counted.forEach(({ label: name }) => table && inBody(table, name) && table.colsIn.add(name.c));
  unit.early = parts.filter(part => !part.needs.some(one => parts.includes(one))).flatMap(part => part.cells);
  unit.late = parts.filter(part => part.needs.some(one => parts.includes(one)));
  const rowName = constant.find(cell => cell.unit === unit && cell.r === first.r && cell.kind === 'text' && tableAt(cell) === table && !(table && [...table.heads.values()].includes(cell)));
  const how = /COUNTIF/.test(first.formula) ? '計數' : /AVERAGE/.test(first.formula) ? '平均' : '加總';
  const title = rest ? `算出其餘 ${cells.length} 個公式` : kind === 'group' ? `依「${columnName(source, unit.counted[0].by)}」${how}「${columnName(source, unit.counted[0].of)}」` : kind === 'total' ? `${/AVERAGE/.test(first.formula) ? '平均' : '加總'}成「${rowName ? wordOf(rowName) : '總計'}」列` : flat ? `計算「${rowName ? wordOf(rowName) : `第 ${first.r + 1} 列`}」列` : cells.length === 1 ? `算出 ${lettersOf(first.c)}${first.r + 1}` : `計算「${names(cols)}」欄`;
  const seconds = kind === 'group' ? .6 + (Math.floor((cells.length - 1) / 2) * 1.12 + (cells.length > 1 ? .55 : 0) + .95) : kind === 'total' ? .5 + Math.ceil(unit.early.length > 2 ? unit.early.length / 2 : unit.early.length) * .72 + (unit.early.length > 2 ? .15 : 0) + (unit.late.length ? .6 : 0) : cells.length === 1 ? 1.6 : 2.5;
  // How much of the work goes on before the first result is written.
  const lands = kind === 'calc' ? cells.length === 1 ? .8 : .5 : .42 / seconds, reads = parts.flatMap(({ needs }) => units.filter(other => other !== unit && other.step && other.parts.some(one => needs.includes(one)))).map(other => other.step);
  unit.step = step('計算', kind, seconds, title, { tab: '公式', icon: shelfOf(first.formula), lead: kind === 'total' ? 'sum' : kind === 'group' ? 'group' : 'formula', needs: [[.05, moved], [lands, based], ...homes.map(one => [lands, chainOf.get(one)]), ...reads.map(other => [lands, other])], table, from: !told ? null : source ? sizeOf(source).map((n, i) => (i ? n : counted0(unit))) : from, to: !told ? null : table ? sizeOf(table) : [rows.length, cols.length], unit, cell: first, play: s => {
    arrives(unit, s.at(lands));
    ({ calc: playCalc, total: playTotal, group: playGroup })[kind](s, unit);
  } });
  homes.forEach(one => chainOf.set(one, unit.step));
});
function counted0({ cells }) { const [r0, , r1] = refsOf(cells[0]).find(([a, , b]) => b > a); return r1 - r0 + 1; }

// ---- Colours, lines and number formats, headers first, then whole columns: each as soon as all that stands in it is there.
const styled = cell => { const { bg, bold, italic, underline, t, r, b, l } = SHEET.styles[cell.style]; return bg || bold || italic || underline || t || r || b || l || cell.bar || !cell.hidden && cell.raw && cell.raw !== cell.text; };
const headEnd = Math.min(...TABLES.map(({ top }) => TABLE.Y[Math.min(top, SHEET.rows.length)])), paints = [];
const paintBox = ({ box, down, up, t0, t1 }, t) => { const u = between(t, t0, t1); return up ? { ...box, y: box.y + box.h * (1 - u), h: box.h * u } : down ? { ...box, h: box.h * u } : { ...box, w: box.w * u }; };
const stepOf = cell => (cell.unit ?? (cell.group && units.find(({ parts }) => parts.includes(cell.group))))?.step ?? based;
if (CELLS.some(cell => cell.box.y < headEnd - 1 && styled(cell))) {
  const boxes = [];
  CELLS.filter(({ box }) => box.y < headEnd - 1).sort((a, b) => a.box.x - b.box.x).forEach(cell => { const { box } = cell, now = boxes.at(-1); if (now && box.x < now.box.x + now.box.w + 4) { now.cells.push(cell); now.box.w = Math.max(now.box.w, box.x + box.w - now.box.x); } else boxes.push({ box: { x: box.x, y: 0, w: box.w, h: Math.min(headEnd, VIEW.h) }, cells: [cell] }); });
  boxes.forEach(one => { one.long = clamp(one.box.w / 620, .45, 1.3); });
  step('排版', 'heads', 1.6, '標題與欄名套用格式', { icon: 'fill', lead: 'dress', boxes, hands: 2, play: s => {
    const hands = [s.hand, null, null];
    [...boxes].sort((a, b) => a.t0 - b.t0).forEach((one, n) => {
      const { box: whole, cells, t0, t1, hand } = one, edge = { ...one, down: false };
      cells.forEach(({ box }) => paints.push({ box, down: false, t0: lerp(t0, t1, (box.x - whole.x) / whole.w), t1: lerp(t0, t1, (box.x + box.w - whole.x) / whole.w) }));
      marks.push({ kind: 'brush', box: t => paintBox(edge, t), t0, t1 });
      hands[hand] = hire('dress', { thing: `headers ${n}`, t0, t1, at: t => onBox(() => paintBox(edge, t), 1, .8)(t) }, hands[hand]);
    });
  } });
}
if (CELLS.some(cell => cell.box.y > headEnd - 1 && styled(cell))) {
  const dressed = new Set(CELLS.filter(cell => cell.box.y > headEnd - 1 && styled(cell)).map(({ c }) => c)), top = steps.at(-1).kind === 'heads' ? Math.min(headEnd, VIEW.h) : 0;
  const boxes = [...new Set(CELLS.map(({ c }) => c))].sort((a, b) => a - b).flatMap(c => { const cells = CELLS.filter(cell => cell.c === c), bottom = Math.max(...cells.map(({ box }) => box.y + box.h)), box = visible({ x: TABLE.X[c], y: top, w: SHEET.cols[c], h: bottom - top }); return box.h > 0 ? [{ c, box, cells, long: clamp(box.h * WORK.s / 620, .45, .8) }] : []; });
  step('排版', 'columns', 3, `${dressed.size} 欄套用數字格式與外觀`, { icon: ALL.some(({ bar }) => bar) ? 'rules' : 'money', lead: 'format', boxes, hands: 3, play: s => {
    const hands = [s.hand, null, null];
    [...boxes].sort((a, b) => a.t0 - b.t0).forEach((one, n) => {
      Object.assign(one, { down: true, up: (n + one.hand) % 2 > 0 });
      const { box, t0, t1, c, hand, up } = one;
      paints.push(one);
      hands[hand] = hire('format', { thing: `column ${c}`, t0, t1, at: t => onBox(() => paintBox(one, t), hand === 1 ? .1 : .9, up ? 0 : 1)(t) }, hands[hand]);
      marks.push({ kind: 'scan', tint: hands[hand].tint, box: t => ({ ...box, y: box.y + box.h * (up ? 1 - between(t, t0, t1) : between(t, t0, t1)), h: 0 }), t0, t1 });
    });
  } });
}

SHEET.charts.forEach((chart, k) => {
  const names = { column: '直條圖', bar: '橫條圖', line: '折線圖', area: '區域圖', pie: '圓餅圖', doughnut: '環圈圖', scatter: '散佈圖' };
  const read = chart.series.slice(0, 4).flatMap(one => [(one.cells || []).filter(Boolean).map(([r, c]) => ({ r, c }))].filter(cells => cells.length)), reads = [...new Set(read.flat().map(({ r, c }) => placed.get(key(r, c))).filter(Boolean).map(stepOf))];
  step('圖表', 'chart', 2.8, `${names[chart.type]}「${chart.title || chart.series[0].name}」`, { tab: '插入', icon: chart.type, lead: 'chart', needs: reads.map(one => [.05, one]), k, play: s => {
    const box = { x: chart.box[0], y: chart.box[1], w: chart.box[2], h: chart.box[3] }, [open, ready, grow, grown] = [.45, 1.05, 1.1, 2.4].map(s.after), frame = t => { const u = ease(between(t, open, ready)); return { x: box.x, y: box.y, w: Math.max(4, box.w * u), h: Math.max(4, box.h * u) }; };
    Object.assign(s, { chart, box, frame, open, ready, grow, grown });
    // Out of the corner the frame is drawn, then the hand follows the first series as it grows.
    const count = Math.max(1, chart.series[0].values.length), points = [...new Set(range(Math.min(7, count)).map(i => Math.round(i * (count - 1) / Math.max(1, Math.min(7, count) - 1))))], lone = points.length < 2, path = chart.series[0].values[0] ? [0, ...points] : points, along = path.map((i, n) => ({ t: lerp(ready + .22, s.at(.97), n / (path.length - 1 + lone)), hop: !n, at: onBox(() => { const [x, y] = pointAt(chart, 0, i, n ? chart.series[0].values[i] || 0 : 0); return { x: clamp(x, box.x, box.x + box.w), y: clamp(y, box.y, box.y + box.h), w: 0, h: 0 }; }, 0, 0) }));
    walk('chart', `chart ${k}`, [{ t: open, at: onBox(frame, 1, 1) }, { t: ready, at: onBox(frame, 1, 1) }, ...along, ...(lone ? [{ t: s.at(.97), at: onBox(frame, .9, .95) }] : [])], s.hand);
    const stops = [];
    read.forEach((cells, n) => {
      const area = hull(cells), flat = cells[0].r === cells.at(-1).r, t0 = s.after(.05 + n * .55), t1 = t0 + s.after(.36) - s.a, tint = [0, 1, 4, 5][n];
      marks.push({ kind: 'pick', box: t => { const u = ease(between(t, t0, t1)); return flat ? { ...area, w: area.w * u } : { ...area, h: area.h * u }; }, t0, t1: s.at(.92), tint });
      lit(() => area, t0, t1, tint, { key: true, grow: 0 });
      stops.push({ t: t0, at: onBox(() => area, flat ? 0 : .6, flat ? .7 : 0), hop: true }, { t: t1, at: onBox(() => area, flat ? 1 : .8, flat ? .7 : 1) });
      marks.push({ kind: 'thread', t0: t1, t1: s.at(.92), tint, grow: .3, from: () => middle(area), to: t => { const now = frame(t); return [now.x + now.w * (n + 1) / (read.length + 1), now.y + (area.y > now.y + now.h ? now.h : 6)]; } });
    });
    if (stops.length) walk('pick', `data ${k}`, stops);
  } });
});

// ---- The clock. A step begins as soon as what it needs is there, though no two at once; a long list goes faster, a short one takes its time.
const OPEN = 2.6, BREATH = .9;
// Each hand takes the next box that is ready: one from the left, one from the right, one out of the middle.
function dealOut(boxes, hands, from, haste) {
  const free = range(hands).map(i => from + [.45, .15, .65][i]), left = [...boxes].sort((a, b) => a.box.x - b.box.x);
  while (left.length) {
    const hand = free.indexOf(Math.min(...free)), t0 = Math.max(free[hand], Math.min(...left.map(({ ready }) => ready))), able = left.filter(({ ready }) => ready <= t0 + .001), next = able[[0, able.length - 1, Math.floor(able.length / 2)][hand]];
    Object.assign(next, { hand, t0, t1: t0 + next.long * haste });
    free[hand] = next.t1 + .3;
    left.splice(left.indexOf(next), 1);
  }
}
function schedule(haste) {
  steps.forEach((s, n) => {
    const before = steps[n - 1], lead = (before ? before.tab : '常用') === s.tab ? .25 : .5, own = Math.min(haste, s.most ?? haste), long = s.seconds * own;
    s.haste = own;
    s.a = Math.max(before ? before.a + BREATH * Math.min(1, haste) : OPEN + .3 + lead, ...s.needs.map(([part, other]) => other.t1 + .05 - part * long));
    if (s.boxes) {
      s.boxes.forEach(one => { one.ready = Math.max(...one.cells.map(cell => stepOf(cell).t1)) + .05; });
      s.a = Math.max(s.a, Math.min(...s.boxes.map(({ ready }) => ready)) - .45);
      dealOut(s.boxes, s.hands, s.a, haste);
    }
    s.t0 = s.a - lead;
    s.t1 = s.boxes ? Math.max(...s.boxes.map(({ t1 }) => t1)) + .1 : s.a + long;
  });
  return Math.max(...steps.map(({ t1 }) => t1)) - steps[0].t0;
}
range(4).reduce(haste => { const long = schedule(haste); return clamp(haste * clamp(long, 14.6, 28.5) / long, .15, 1.4); }, 1);
const presses = [{ t0: 0, tab: '常用', until: 0 }], pressAt = ({ x, y, w, h }, t0) => t => [x + w * .5 + (t - t0) * 9, y + h * .6];
steps.forEach((s, n) => {
  Object.assign(s, { n, at: u => lerp(s.a, s.t1, u), after: seconds => s.a + seconds * s.haste });
  if (presses.at(-1).tab !== s.tab) s.hand = hire(s.lead ?? 'rename', { thing: `tab ${n}`, t0: s.t0 - .25, t1: s.t0, at: pressAt(TAB_AT[s.tab], s.t0) });
  if (s.icon) s.hand = hire(s.lead, { thing: `button ${n}`, t0: s.a - .15, t1: s.a + .15, at: pressAt(buttonOf(s.tab, s.icon), s.a) }, s.hand);
  presses.push({ t0: s.a, tab: s.tab, icon: s.icon, until: s.t1, step: s });
  s.play(s);
});
// A button springs back before the next one is pressed.
presses.forEach((one, n) => { if (presses[n + 1]) one.until = Math.min(one.until, presses[n + 1].t0 - .12); });
const WORKED = Math.max(...steps.map(({ t1 }) => t1)), PAINTED = Math.max(...paints.map(({ t1 }) => t1), ...steps.filter(({ act }) => act !== '圖表').map(({ t1 }) => t1)) + .3, charts = steps.filter(({ kind }) => kind === 'chart');

// No result stands before what it reads.
function settled(cell) {
  if (cell.settled) return cell.value;
  cell.settled = true;
  refsOf(cell).forEach(([r0, c0, r1, c1]) => spread(r0, r1).forEach(r => spread(c0, c1).forEach(c => { const input = placed.get(key(r, c)); if (input && input !== cell) cell.value = Math.max(cell.value, (input.formula ? settled(input) : input.stand ?? 0) + .001); })));
  return cell.value;
}
formulaCells.forEach(settled);
formulaCells.forEach(cell => standing(cell, cell.value, undefined, { result: true }));

// ---- After the last step the pane goes and the sheet takes the whole window.
const GROW = WORKED + .3, REVEAL = GROW + 1.1, CLEAR = REVEAL + 3.6, FINISH = CLEAR + 2.8, TOTAL = FINISH + 5.6;
presses.push({ t0: WORKED + .1, tab: '常用', until: 0 });
const widen = t => ease(between(t, GROW, GROW + .9));
const padded = (list, step, n) => [...list, ...range(Math.max(0, n - list.length)).map(i => list.at(-1) + step * (i + 1))];
const longest = list => Math.max(...list.map(one => one.list.length)) + Math.ceil(1700 / (list === xEdges ? 64 : 20));
const [manyX, manyY] = [longest(xEdges), longest(yEdges)], listAt = (list, t, many, size) => list.slice(1).reduce((now, next) => { if (t <= next.t0) return now; const u = ease(between(t, next.t0, next.t1)), to = padded(next.list, size, many); return now.map((at, i) => lerp(at, to[i], u)); }, padded(list[0].list, size, many));
// The lines between columns and rows at a moment, and how much of the window they have.
const gridAt = t => { const u = widen(t); return { x: listAt(xEdges, t, manyX, 64), y: listAt(yEdges, t, manyY, 20), s: lerp(WORK.s, FULL.s, u), w: lerp(SHEET_W, AREA.w, u), pane: 1 - u, scroll: scrollAt(t) }; };
const placeAt = t => { const { s, scroll: [right, down] } = gridAt(t); return { x: AREA.x - right * s, y: AREA.y - down * s, s }; };

constant.forEach(cell => { cell.stand ??= cell.item ? Math.max(0, cell.item.born) : 0; });
const finished = ALL.filter(cell => cell.kind !== 'blank').map(cell => ({ r: cell.r, c: cell.c, t: cell.formula ? cell.value : cell.stand }));
const share = (part, whole, all) => (whole ? Math.round(part / whole * all) : 0);
// Counts on the way are the share of the finished file that stands so far; they end at its true totals.
function factsAt(t) {
  const { total } = SHEET, stand = finished.filter(one => one.t <= t);
  return { cells: share(stand.length, finished.length, total.cells), formulas: share(formulaCells.filter(({ value }) => value <= t).length, formulaCells.length, total.formulas), charts: share(charts.filter(({ ready }) => ready <= t).length, charts.length, total.charts) };
}

const goneRows = new Map(rowsOf.map(one => [one.track, one])), goneAt = ({ gone, slot, row }) => gone ?? Math.min(slot?.gone ?? Infinity, goneRows.get(row)?.gone ?? Infinity);
// A source stays beside the sheet until its room is needed.
const meet = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
windows.forEach((shown, n) => {
  if (shown.gone < Infinity) return;
  const { source, i, y, x } = shown, own = { x: x(Infinity), y: y - 52, w: source.W, h: source.H + 52 }, joins = steps.find(one => one.kind === 'join' && one.i === i), taken = steps.filter(s => s.unit && meet(own, hull(s.unit.cells)) || s.box && meet(own, s.box) || s.kind === 'heads' || s.kind === 'columns');
  const crowded = slots.some(slot => slot.i === i && slot.x + slot.w > own.x) ? joins.t1 : meet(own, hull(ALL.filter(cell => cell.src))) ? moved.moves.at(-1)[0] : Infinity;
  shown.gone = Math.max(joins.t1, Math.min(crowded, WORKED, windows[n + 1]?.t0 ?? Infinity, ...taken.map(({ a }) => a)));
});
// A source window with its title bar, in window units.
const sourceBox = ({ source, x, y }, t) => { const box = onto(WORK, { x: x(t), y, w: source.W, h: source.H }); return { ...box, y: box.y - 38, w: Math.max(box.w, 150), h: box.h + 38 }; };
// The cell whose formula is in the bar while a step is in front.
const frontCell = (s, t) => (s.kind === 'group' ? s.unit.cells.filter(({ begun }) => begun <= t).at(-1) ?? s.cell : s.cell);
