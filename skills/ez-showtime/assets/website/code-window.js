// The code editor the page is written in, in the 1280x720 units of a full screen: both files, the page's colours and pictures, the live preview, the whole page small, the steps.
const TOP = 30, HEAD = 28, BELOW = 696, ROW = 17, GUTTER = 34;
const CODE = { x: 0, w: 344 }, TRAY = { x: 348, w: 136 }, SIDE = { x: 1118, w: 162 }, WINDOW = { x: 490, y: TOP + HEAD + 4, w: 612, h: BELOW - TOP - HEAD - 8 };
// Two places of each file are open at once, one below the other, as in a split editor.
const VIEWS = [['html', 58, 9], ['html', 217, 9], ['css', 402, 8], ['css', 544, 8]].map(([kind, y, rows]) => ({ kind, y, rows })), CSS_HEAD = 374;
const TABS = { html: { x: 92, y: TOP + HEAD / 2 }, css: { x: 92, y: CSS_HEAD + HEAD / 2 } };
const LIST = { y: 400, top: 430, rows: 10, high: 24 }, GO_LIVE = { x: 1192, y: BELOW, w: 80, h: 720 - BELOW };
const PALETTE = { y: 82, most: 22 }, SHELF = { y: 354, most: 10 };
const swatchAt = i => ({ x: TRAY.x + 5 + i % 2 * 64, y: PALETTE.y + Math.floor(i / 2) * 22, w: 62, h: 19 });
const shelfAt = i => ({ x: TRAY.x + 6 + i % 2 * 63, y: SHELF.y + Math.floor(i % SHELF.most / 2) * 50, w: 60, h: 45 });
const rowAt = i => LIST.top + i % LIST.rows * LIST.high + LIST.high / 2;
const PLACES = {
  html: { x: 0, y: TOP, w: 346, h: CSS_HEAD - TOP }, css: { x: 0, y: CSS_HEAD, w: 346, h: BELOW - CSS_HEAD }, tray: { x: 346, y: TOP, w: 140, h: BELOW - TOP },
  preview: { x: 486, y: TOP, w: 630, h: BELOW - TOP }, map: { x: 1116, y: TOP, w: 164, h: LIST.y - TOP }, steps: { x: 1116, y: LIST.y, w: 164, h: BELOW - LIST.y }, bar: { x: 0, y: BELOW, w: 1280, h: 24 },
};

const editorFrame = picture(1280, 720, 1, c => {
  const { editor: tone } = LOOK, say = (text, x, y, color, more) => label(c, text, x, y, 12, color, { weight: 500, ...more });
  rect(c, tone.paper, 0, 0, 1280, 720);
  rect(c, tone.title, 0, 0, 1280, TOP);
  ['檔案', '編輯', '選取項目', '檢視', '移至', '執行', '終端機', '說明'].reduce((x, name) => { say(name, x, 15.5, tone.ink); return x + name.length * 12 + 18; }, 12);
  panel(c, 470, 5, 340, 20, 5, tone.field, tone.line, 1);
  say('網站', 640, 15.5, tone.soft, { align: 'center' });
  [1166, 1212, 1258].forEach((x, i) => { c.strokeStyle = tone.ink; c.lineWidth = 1.1; c.beginPath(); if (i === 1) c.rect(x - 4.5, 10.5, 9, 9); else { c.moveTo(x - 5, i ? 10 : 15.5); c.lineTo(x + 5, i ? 20 : 15.5); } if (i === 2) { c.moveTo(x + 5, 10); c.lineTo(x - 5, 20); } c.stroke(); });
  [[0, 346, TOP], [0, 346, CSS_HEAD], [346, 140, TOP], [486, 630, TOP], [1116, 164, TOP], [1116, 164, LIST.y]].forEach(([x, w, y]) => rect(c, tone.tabs, x, y, w, HEAD));
  [['<>', '#e37933', 'HTML', 0, TOP], ['#', '#519aba', 'CSS', 0, CSS_HEAD], ['◫', tone.accent, '即時預覽', 486, TOP]].forEach(([mark, color, name, x, y]) => {
    rect(c, tone.paper, x, y, 108, HEAD);
    rect(c, tone.accent, x, y, 108, 1.5);
    say(mark, x + 12, y + HEAD / 2, color, { weight: 900 });
    say(name, x + 32, y + HEAD / 2 + .5, tone.ink);
  });
  say(`${PAGE.lines.toLocaleString()} 行`, 334, TOP + HEAD / 2, tone.soft, { align: 'right' });
  [['素材', 346, TOP], ['整頁', 1116, TOP], ['步驟', 1116, LIST.y]].forEach(([name, x, y]) => say(name, x + 12, y + HEAD / 2, tone.ink, { weight: 800 }));
  say('顏色', TRAY.x + 6, 71, tone.soft);
  if (PICTURES.length) say('圖片', TRAY.x + 6, SHELF.y - 12, tone.soft);
  [['‹', 612], ['›', 632], ['↻', 656]].forEach(([mark, x]) => label(c, mark, x, TOP + HEAD / 2, 16, tone.soft, { align: 'center' }));
  panel(c, 674, TOP + 4, 366, 20, 4, tone.field, tone.line, 1);
  say('/', 684, TOP + HEAD / 2 + .5, tone.soft);
  [346, 486, 1116].forEach(x => rect(c, tone.line, x, TOP, 1, BELOW - TOP));
  [[0, CSS_HEAD, 346], [0, VIEWS[1].y - 4, 346], [0, VIEWS[3].y - 4, 346], [1116, LIST.y, 164]].forEach(([x, y, w]) => rect(c, tone.line, x, y, w, 1));
  rect(c, tone.status, 0, BELOW, 1280, 720 - BELOW);
});

const HTML_PARTS = /(<\/?)([\w-]+)|([\w:-]+)(=)|("[^"]*"?)|(>)|([^<>"=\s]+|\s+|.)/g, WORDS = /<[^>]*>?|[^<]+/g, CSS_PARTS = /([\w-]+)(\s*:)|(#[\da-f]{3,8}\b|[\d.]+(?:px|em|rem|%|s|deg|fr|vh|vw)?|“[^”]*”)|([{}();,])|([^{}();,:\s]+|\s+|.)/gi;
const COLOUR = /#(?:[\da-f]{8}|[\da-f]{6}|[\da-f]{3,4})\b|(?:rgb|hsl)a?\([^()]*\)|var\(--[\w-]+\)|(?<=(?:color|background|border|outline|shadow|fill|stroke)[\w-]*\s*:[^;]*[\s,(:])[a-z]{3,20}(?![\w(-])/gi, NO_COLOUR = /^(transparent|currentcolor|inherit|initial|unset|revert)$/i;
// The colours a piece of style names, as they are written and as they are.
const coloursIn = text => [...text.matchAll(COLOUR)].map(({ 0: said, index }) => ({ said, index, colour: said.startsWith('var(') ? valueOf(said.slice(4, -1)) : said })).filter(({ colour }) => colour && !NO_COLOUR.test(colour) && !colour.includes('var(') && CSS.supports('color', colour));
// The pieces of a line of source, each with the name of its colour in the editor; what is not markup stays plain. A colour of the page is led by a sample of it.
function piecesOf(text, kind) {
  if (kind === 'css') {
    const [, open, body] = text.match(/^([^{]*\{\s*|)(.*)$/s), out = open ? [[open, 'selector']] : [], plain = part => out.push(...[...part.matchAll(CSS_PARTS)].flatMap(([, name, colon, value, mark, other]) => (name ? [[name, 'name'], [colon, 'mark']] : value ? [[value, 'value']] : [[mark ?? other, mark ? 'mark' : 'value']])));
    const end = coloursIn(body).reduce((at, { said, index, colour }) => { plain(body.slice(at, index)); out.push([said, 'value', colour]); return index + said.length; }, 0);
    plain(body.slice(end));
    return out;
  }
  return (text.match(WORDS) ?? []).flatMap(part => (part[0] !== '<' ? [[part, 'ink']] : [...part.matchAll(HTML_PARTS)].flatMap(([whole, open, element, name, equals, value]) => (open ? [[open, 'mark'], [element, 'tag']] : name ? [[name, 'name'], [equals, 'mark']] : [[whole, whole === '>' ? 'mark' : value ? 'value' : 'ink']]))));
}
const RULER = canvas(1, 1).getContext('2d'), CODE_FONT = `500 12px ${MONO}`, broken = new Map();
// Breaks a line of source over as many rows as it needs, as an editor with word wrap does. Words that run from the right stay in one piece.
function rowsOf(text, kind) {
  const key = kind + text;
  if (broken.has(key)) return broken.get(key);
  if (broken.size > 9000) broken.clear();
  RULER.font = CODE_FONT;
  const wide = CODE.w - GUTTER - 14, wideOf = said => RULER.measureText(said).width, hang = Math.min(8, text.search(/\S|$/) + 2) * wideOf(' '), rows = [[]];
  let at = 0;
  const put = (said, color) => { const last = rows.at(-1).at(-1); if (last?.color === color) last.said += said; else rows.at(-1).push({ said, color, x: at }); at += wideOf(said); };
  piecesOf(text, kind).forEach(([part, color, sample]) => (/[\u0590-\u08ff]/.test(part) ? [part] : part.match(/\s+|[^\s\u2e80-\u9fff\uff00-\uffef]+|./gsu) ?? []).forEach((word, i) => {
    const lead = sample && !i ? 12 : 0;
    if (at + lead + wideOf(word) > wide && at > hang && !/^[:;,.>)、，。]/.test(word)) { rows.push([]); at = hang; if (!word.trim()) return; }
    if (lead) { rows.at(-1).push({ sample, x: at }); at += lead; }
    if (at + wideOf(word) <= wide + 12) return put(word, color);
    [...word].forEach(one => { if (at + wideOf(one) > wide) { rows.push([]); at = hang; } put(one, color); });
  }));
  Object.assign(rows, { end: at });
  broken.set(key, rows);
  return rows;
}
function drawRow(v, { line, runs }, x, y) {
  const { editor: tone } = LOOK;
  v.textBaseline = 'middle';
  if (line) label(v, String(line), x + GUTTER - 8, y, 11, tone.soft, { align: 'right', font: MONO, weight: 500 });
  v.font = CODE_FONT;
  v.textAlign = 'left';
  runs.forEach(({ said, color, sample, x: at }) => {
    if (sample) return panel(v, x + GUTTER + at, y - 4.5, 9, 9, 1.5, sample, tone.soft, .8);
    v.fillStyle = tone[color];
    v.fillText(said, x + GUTTER + at, y);
  });
}
function drawSwatch(v, { x, y, w, h }, colour) {
  const { editor: tone } = LOOK;
  panel(v, x, y, w, h, 4, tone.field, tone.line, 1);
  panel(v, x + 3, y + 3, 13, h - 6, 2, colour, tone.soft, .8);
  label(v, colour, x + 19, y + h / 2 + .5, 10, tone.ink, { font: MONO, weight: 600, fit: w - 22 });
}

// The list of steps, turned over page by page; a step is ticked off once it has landed.
function drawSteps(v, steps, ticked, t) {
  const { editor: tone } = LOOK, done = steps.filter((_, i) => t >= ticked[i]).length, tall = LIST.rows * LIST.high, turned = steps.reduce((sum, _, i) => sum + (i && i % LIST.rows === 0 ? ease(between(t, ticked[i - 1] + .06, ticked[i - 1] + .3)) : 0), 0);
  label(v, `${done} / ${steps.length}`, 1270, LIST.y + HEAD / 2, 11, tone.soft, { align: 'right', weight: 600 });
  v.save();
  v.beginPath();
  v.rect(SIDE.x, LIST.top - 2, SIDE.w, tall + 4);
  v.clip();
  steps.forEach(({ title, hit }, i) => {
    const y = LIST.top + i * LIST.high - turned * tall + LIST.high / 2, landed = t >= hit;
    if (y < LIST.top - LIST.high || y > LIST.top + tall + LIST.high) return;
    if (i === done) { v.globalAlpha = .2; rect(v, tone.accent, SIDE.x, y - LIST.high / 2, SIDE.w, LIST.high); v.globalAlpha = 1; }
    panel(v, SIDE.x + 7, y - 6, 12, 12, 3, t >= ticked[i] ? tone.accent : tone.field, t >= ticked[i] ? tone.accent : tone.soft, 1);
    if (t >= ticked[i]) label(v, '✓', SIDE.x + 13, y + .5, 10, '#ffffff', { align: 'center', weight: 900 });
    label(v, title, SIDE.x + 25, y + .5, 11.5, landed ? tone.ink : tone.soft, { weight: landed ? 700 : 500, fit: SIDE.w - 32 });
  });
  v.restore();
}

// `now`: { share, told, counts, live, unsaved, wide }.
function drawEditor(v, { share, told, counts, live, unsaved, wide }) {
  const { editor: tone } = LOOK, y = BELOW + 12.5;
  v.drawImage(editorFrame(), 0, 0, 1280, 720);
  [['HTML', TABS.html], ['CSS', TABS.css]].forEach(([name, tab]) => { if (unsaved.includes(name)) dot(v, [tab.x, tab.y], 4, tone.ink); else label(v, '×', tab.x, tab.y, 13, tone.soft, { align: 'center', weight: 500 }); });
  label(v, `${wide} px`, 1104, TOP + HEAD / 2 + .5, 12, tone.ink, { align: 'right', weight: 700 });
  label(v, `建造 ${Math.round(share * 100)}%`, 14, y, 12.5, tone.statusInk, { weight: 800 });
  rect(v, tone.statusInk + '50', 92, BELOW + 9, 90, 6);
  rect(v, tone.statusInk, 92, BELOW + 9, 90 * share, 6);
  label(v, told, 200, y, 13, tone.statusInk, { weight: 600, fit: 460 });
  label(v, counts.map(([name, n]) => `${name}: ${n.toLocaleString()}`).join('　　'), 1160, y, 12.5, tone.statusInk, { align: 'right', weight: 600, fit: 460 });
  if (live) panel(v, GO_LIVE.x, GO_LIVE.y + 2, GO_LIVE.w, GO_LIVE.h - 4, 3, '#ffffff40', '#ffffff', 1);
  label(v, '◉ Go Live', GO_LIVE.x + GO_LIVE.w / 2, y, 12.5, tone.statusInk, { align: 'center', weight: 700 });
}
