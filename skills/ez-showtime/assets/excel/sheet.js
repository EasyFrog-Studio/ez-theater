// The real sheet: where its cells lie and how the finished file looks. Sizes are the file's own pixels.
const SHEET = JSON.parse(document.getElementById('data').textContent);
const edges = sizes => sizes.reduce((all, size) => [...all, all.at(-1) + size], [0]);
const key = (r, c) => r + ' ' + c;

function tableOf({ cols, rows, cells, merges = [] }) {
  const X = edges(cols), Y = edges(rows), joined = new Map(merges.map(m => [key(m[0], m[1]), m])), byPlace = new Map(cells.map(cell => [key(cell.r, cell.c), cell]));
  const box = (r, c) => {
    const [, , bottom, right] = joined.get(key(r, c)) || [r, c, r, c], at = (list, n) => list[Math.min(n, list.length - 1)];
    return { x: at(X, c), y: at(Y, r), w: at(X, right + 1) - at(X, c), h: at(Y, bottom + 1) - at(Y, r) };
  };
  return { X, Y, W: X.at(-1), H: Y.at(-1), box, cells, cell: (r, c) => byPlace.get(key(r, c)) };
}
const TABLE = tableOf(SHEET), SOURCES = SHEET.sources.map(source => ({ ...source, ...tableOf(source) }));

const VIEW = SHEET.view;
const visible = ({ x, y, w, h }) => ({ x, y, w: Math.min(w, VIEW.w - x), h: Math.min(h, VIEW.h - y) });

const joined = ({ r, c }) => SHEET.merges.some(([top, left]) => top === r && left === c);
const fontOf = style => `${style.italic ? 'italic ' : ''}${style.bold ? 700 : 400} ${style.size * 4 / 3}px "${style.font}", ${FONT}`;

// Blurred content is not in the page at all: only its length is.
function mosaic(c, length, { x, y, w, h }, ink) {
  const size = Math.min(5, h / 4), wide = Math.min(w - 8, length * size * 1.7), count = Math.max(2, Math.floor(wide / size));
  range(count * 2).forEach(i => {
    c.globalAlpha = .16 + noise(i * 3 + length) * .4;
    rect(c, ink, x + (w - count * size) / 2 + i % count * size, y + h / 2 + (i < count ? -size : 0), size, size);
  });
  c.globalAlpha = 1;
}

function linesOf(c, text, style, width) {
  if (!style.wrap) return [text.replace(/\n/g, '')];
  const lines = [], fits = line => c.measureText(line.trimEnd()).width <= width;
  text.split('\n').forEach(part => {
    lines.push('');
    // A Latin word stays whole unless it is wider than the cell; any Chinese character may end a line.
    (part.match(/[\u2e80-\uffff]|[^\s\u2e80-\uffff]+\s*|\s+/g) || []).flatMap(word => (fits(word) ? [word] : [...word])).forEach(word => {
      if (lines.at(-1) && !fits(lines.at(-1) + word)) lines.push('');
      lines[lines.length - 1] += word;
    });
  });
  return lines;
}

// Text that does not wrap runs on over empty neighbours, as far as it needs.
function spillOf(cell, { x, w }, wide, side) {
  const goes = { left: [0, 1], right: [1, 0], center: [.5, .5] }[side], empty = c => { const next = TABLE.cell(cell.r, c); return !next || (next.kind === 'blank' && !next.hidden); };
  const reach = (step, need) => { let got = 0; for (let c = cell.c + step; got < need && c >= 0 && c < SHEET.cols.length && empty(c); c += step) got += SHEET.cols[c]; return got; };
  const extra = Math.max(0, wide + 6 - w), before = reach(-1, extra * goes[0]);
  return { x: x - before, w: w + before + reach(1, extra * goes[1]) };
}

function roomOf(c, cell, box) {
  const style = SHEET.styles[cell.style];
  if (cell.kind !== 'text' || cell.hidden || style.wrap || joined(cell)) return box;
  c.font = fontOf(style);
  return { ...box, ...spillOf(cell, box, c.measureText(cell.text).width + (style.indent || 0), style.h) };
}

function writeCell(c, cell, box, text, ink = null) {
  const style = SHEET.styles[cell.style], { x, y, w, h } = box, size = style.size * 4 / 3, indent = style.indent || 0;
  if (cell.hidden) return mosaic(c, cell.hidden, box, ink || style.fg);
  const room = roomOf(c, cell, box);
  c.font = fontOf(style);
  if (cell.kind === 'number' || cell.kind === 'date') {
    const wide = c.measureText(text).width / (w - 2);
    if (wide > 1.12) text = '#'.repeat(Math.floor((w - 2) / c.measureText('#').width)); else if (wide > 1) c.font = fontOf({ ...style, size: style.size / wide });
  }
  c.fillStyle = ink || style.fg;
  c.textBaseline = 'alphabetic';
  c.textAlign = style.h;
  const lines = linesOf(c, text, style, w - 6 - indent), step = size * 1.32, tall = lines.length * step;
  const left = style.h === 'left' ? x + 3 + indent : style.h === 'right' ? x + w - 3 - indent : x + w / 2, top = style.v === 'top' ? y + 1 : style.v === 'center' ? y + (h - tall) / 2 : y + h - tall - 1;
  c.save();
  c.beginPath();
  c.rect(room.x, y, room.w, h);
  c.clip();
  lines.forEach((line, i) => {
    const base = top + i * step + size * 1.03;
    c.fillText(line, left, base);
    const wide = c.measureText(line).width, from = left - (style.h === 'left' ? 0 : style.h === 'right' ? wide : wide / 2);
    if (style.underline) c.fillRect(from, base + size * .09, wide, 1);
    if (style.strike) c.fillRect(from, base - size * .32, wide, 1);
  });
  c.restore();
}

function fillCell(c, cell, { x, y, w, h }) {
  const { bg } = SHEET.styles[cell.style];
  if (bg) { c.fillStyle = bg; c.fillRect(x, y, w, h); }
}
function barCell(c, { bar }, { x, y, w, h }, grow = 1) {
  if (!bar || !bar[0]) return;
  const wide = Math.max(1, (w - 4) * bar[0] * grow), fade = c.createLinearGradient(x, 0, x + wide, 0);
  fade.addColorStop(0, bar[1]);
  fade.addColorStop(1, bar[1] + '30');
  c.fillStyle = fade;
  c.fillRect(x + 2, y + 2, wide, h - 4);
}
function edgeCell(c, cell, { x, y, w, h }) {
  const style = SHEET.styles[cell.style], sides = { t: [x, y, x + w, y], r: [x + w, y, x + w, y + h], b: [x, y + h, x + w, y + h], l: [x, y, x, y + h] };
  Object.entries(sides).forEach(([side, [x0, y0, x1, y1]]) => {
    if (!style[side]) return;
    const [color, wide, kind] = style[side];
    c.strokeStyle = color;
    c.lineWidth = wide;
    c.setLineDash({ dashed: [4, 3], dotted: [1, 2] }[kind] || []);
    (kind === 'double' ? [-1, 1] : [0]).forEach(shift => { c.beginPath(); c.moveTo(x0 + shift * (x0 === x1), y0 + shift * (y0 === y1)); c.lineTo(x1 + shift * (x0 === x1), y1 + shift * (y0 === y1)); c.stroke(); });
  });
  c.setLineDash([]);
}

const CHART_INK = '#595959';
const isRound = ({ type }) => ['pie', 'doughnut'].includes(type), isPile = ({ type }) => ['column', 'bar'].includes(type);
const about = text => [...text].reduce((wide, letter) => wide + (letter > '\u2e80' ? 11 : 6.2), 0), widest = texts => Math.max(0, ...texts.map(about));
function chartPlot(chart) {
  const { box: [x, y, w, h], title, legend, type } = chart, top = title ? 34 : 12, side = legend ? 74 : 12, axes = !isRound(chart);
  const left = axes ? clamp(widest(type === 'bar' ? chart.categories : chart.ticks.map(([, text]) => text)) + 12, 30, w * .34) : 14;
  return { x: x + left, y: y + top, w: w - left - side, h: h - top - (axes ? 26 : 14) };
}
const along = (ticks, value) => (value - ticks[0][0]) / (ticks.at(-1)[0] - ticks[0][0]);
// What a stacked value stands on: everything below it, for bars only what points the same way.
function baseOf(chart, s, i) {
  const own = chart.series[s].values[i] || 0;
  return chart.stacked ? chart.series.slice(0, s).reduce((sum, { values }) => sum + (isPile(chart) && (values[i] < 0) !== (own < 0) ? 0 : values[i] || 0), 0) : 0;
}
function pileOf(chart, s, i) {
  const plot = chartPlot(chart), slot = (chart.type === 'bar' ? plot.h : plot.w) / chart.categories.length, wide = slot * .62 / (chart.stacked ? 1 : chart.series.length);
  return { start: slot * (i + .19) + (chart.stacked ? 0 : s * wide), wide };
}
// The middle of one point as it will be drawn, in sheet pixels.
function pointAt(chart, s, i, value = chart.series[s].values[i] || 0) {
  const plot = chartPlot(chart), n = chart.categories.length;
  if (isRound(chart)) {
    const all = chart.series[s].values.map(v => Math.abs(v || 0)), sum = all.reduce((a, b) => a + b, 0) || 1, a = ((all.slice(0, i).reduce((x, y) => x + y, 0) + all[i] / 2) / sum - .25) * Math.PI * 2, r = Math.min(plot.w, plot.h) * .3;
    return [plot.x + plot.w / 2 + Math.cos(a) * r, plot.y + plot.h / 2 + Math.sin(a) * r];
  }
  const up = along(chart.ticks, baseOf(chart, s, i) + value), pile = isPile(chart) && pileOf(chart, s, i), middleOf = pile ? pile.start + pile.wide / 2 : plot.w * (i + .5) / n;
  if (chart.type === 'bar') return [plot.x + plot.w * up, plot.y + plot.h - middleOf];
  return [plot.x + (chart.type === 'scatter' ? plot.w * along(chart.xticks, chart.series[s].x[i] || 0) : middleOf), plot.y + plot.h * (1 - up)];
}
function drawRound(c, chart, plot, each) {
  const r = Math.min(plot.w, plot.h) / 2, [cx, cy] = [plot.x + plot.w / 2, plot.y + plot.h / 2], [{ values: given, colors = [], color }] = chart.series, values = given.map(v => Math.abs(v || 0)), sum = values.reduce((a, b) => a + b, 0) || 1;
  let from = -Math.PI / 2;
  values.forEach((value, i) => {
    const turn = value / sum * Math.PI * 2;
    c.beginPath();
    c.moveTo(cx, cy);
    c.arc(cx, cy, r * easeOut(each(i)), from, from + turn * ease(each(i)));
    c.closePath();
    c.fillStyle = colors[i] || color;
    c.fill();
    c.strokeStyle = '#fff';
    c.stroke();
    from += turn;
  });
  if (chart.type === 'doughnut') dot(c, [cx, cy], r * .55, '#fff');
}
function drawAxes(c, chart, plot) {
  const { type, ticks, xticks, categories } = chart, flat = type === 'bar', n = categories.length, write = (text, x, y, align, fit = 0) => label(c, text, x, y, 11, CHART_INK, { align, weight: 400, fit });
  ticks.forEach(([value, text]) => {
    const p = along(ticks, value);
    rect(c, value ? '#e3e3e3' : '#a6a6a6', flat ? plot.x + plot.w * p : plot.x, flat ? plot.y : plot.y + plot.h * (1 - p), flat ? 1 : plot.w, flat ? plot.h : 1);
    if (flat) write(text, plot.x + plot.w * p, plot.y + plot.h + 13, 'center'); else write(text, plot.x - 5, plot.y + plot.h * (1 - p), 'right', plot.x - chart.box[0] - 8);
  });
  if (type === 'scatter') return xticks.forEach(([value, text]) => write(text, plot.x + plot.w * along(xticks, value), plot.y + plot.h + 13, 'center'));
  if (chart.bare) return;
  const room = flat ? plot.h / 14 : plot.w / Math.min(90, widest(categories) + 8), skip = Math.ceil(n / Math.max(1, room));
  categories.forEach((text, i) => {
    if (i % skip) return;
    if (flat) write(text, plot.x - 5, plot.y + plot.h * (1 - (i + .5) / n), 'right', plot.x - chart.box[0] - 8); else write(text, plot.x + plot.w * (i + .5) / n, plot.y + plot.h + 13, 'center', plot.w / n * skip - 4);
  });
}
function drawPiles(c, chart, plot, each) {
  const zero = clamp(along(chart.ticks, 0));
  chart.series.forEach((one, s) => one.color && one.values.forEach((value, i) => {
    if (value === null) return;
    const { start, wide } = pileOf(chart, s, i), base = baseOf(chart, s, i), a = base ? along(chart.ticks, base) : zero, b = lerp(a, along(chart.ticks, base + value), spring(each(i)));
    c.fillStyle = (one.colors || [])[i] || one.color;
    if (chart.type === 'bar') c.fillRect(plot.x + plot.w * Math.min(a, b), plot.y + plot.h - start - wide, plot.w * Math.abs(b - a), wide);
    else c.fillRect(plot.x + start, plot.y + plot.h * (1 - Math.max(a, b)), wide, plot.h * Math.abs(b - a));
  }));
}
function drawLines(c, chart, plot, grow, each) {
  const { type, gaps, smooth } = chart;
  c.save();
  c.beginPath();
  c.rect(plot.x - 6, plot.y - 8, (plot.w + 12) * ease(clamp(grow)), plot.h + 16);
  c.clip();
  chart.series.forEach((one, s) => {
    if (!one.color) return;
    const runs = [[]];
    one.values.forEach((value, i) => { if (value !== null) runs.at(-1).push(i); else if (gaps) runs.push([]); });
    if (type === 'scatter') return runs.flat().forEach(i => one.x[i] !== null && dot(c, pointAt(chart, s, i), 4 * each(i), one.color));
    runs.filter(run => run.length).forEach(run => {
      const way = run.map(i => pointAt(chart, s, i));
      c.beginPath();
      way.forEach(([px, py], i) => {
        const [qx, qy] = way[i - 1] || [px, py];
        if (i && smooth) c.bezierCurveTo((px + qx) / 2, qy, (px + qx) / 2, py, px, py); else c.lineTo(px, py);
      });
      if (type === 'area') { [...run].reverse().forEach(i => c.lineTo(...pointAt(chart, s, i, 0))); c.fillStyle = one.color; c.fill(); return; }
      if (way.length === 1) return dot(c, way[0], 3, one.color);
      c.strokeStyle = one.color;
      c.lineWidth = 3;
      c.stroke();
    });
  });
  c.restore();
}
// `grow` tells how much of each bar, line and slice is there.
function drawChart(c, chart, grow = 1) {
  const { box: [x, y, w, h], series } = chart, plot = chartPlot(chart), n = chart.categories.length || 1, each = i => clamp(grow * (1 + n * .12) - i * .12);
  c.fillStyle = '#fff';
  c.fillRect(x, y, w, h);
  c.strokeStyle = '#d9d9d9';
  c.lineWidth = 1;
  c.strokeRect(x, y, w, h);
  if (chart.title) label(c, chart.title, x + w / 2, y + 18, 15, CHART_INK, { align: 'center', weight: 400, fit: w - 20 });
  if (isRound(chart)) drawRound(c, chart, plot, each);
  else {
    drawAxes(c, chart, plot);
    if (isPile(chart)) drawPiles(c, chart, plot, each); else drawLines(c, chart, plot, grow, each);
  }
  if (!chart.legend) return;
  const names = isRound(chart) ? chart.categories.map((text, i) => [text, (series[0].colors || [])[i] || series[0].color]) : series.filter(one => one.color).map(one => [one.name, one.color]);
  names.slice(0, Math.floor(plot.h / 19)).forEach(([text, color], i, { length }) => { const ty = y + h / 2 + (i - (length - 1) / 2) * 19; rect(c, color, x + w - 66, ty - 4, 9, 9); label(c, text, x + w - 52, ty + 1, 12, CHART_INK, { weight: 400, fit: 46 }); });
}
