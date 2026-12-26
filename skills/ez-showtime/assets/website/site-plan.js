// The finished web page built the way it is written: markup, layout, look, pictures, several parts under way at once. Every state of the preview is the page as a browser really rendered it; pace and pointers are acted.
const SITE = JSON.parse(document.getElementById('data').textContent);
const { page: PAGE, sections: PARTS, rules: RULES, total: WHOLE } = SITE;
const loaded = data => { const image = new Image(); image.src = data; return image; };
const pictures = (w, h, tall, tiles) => ({ w, h, tall, images: tiles.map(loaded) });
const FULL = pictures(PAGE.w, PAGE.h, SITE.full.h, SITE.full.tiles), PHONE = pictures(SITE.phone.w, SITE.phone.h, SITE.phone.tile, SITE.phone.tiles);
const NARROWER = SITE.narrower.map(([w, data]) => ({ w, image: loaded(data) }));
const SCALE = WINDOW.w / PAGE.w, SEEN = WINDOW.h / SCALE;
// A name that means different things in different parts tells no colour.
const NAMED = Map.groupBy(RULES.flat().map(([, text]) => text.match(/^(--[\w-]+)\s*:\s*(.+?);?$/)).filter(Boolean), ([, name]) => name);
const valueOf = (name, deep = 0) => { const values = new Set(NAMED.get(name)?.map(([, , value]) => value)), [value] = values, [, next] = value?.match(/^var\((--[\w-]+)\)$/) ?? []; return values.size !== 1 || deep > 9 ? null : next ? valueOf(next, deep + 1) : value; };

const KINDS = { header: '頁首', nav: '導覽列', footer: '頁尾', title: '標題區', form: '表單', table: '表格' }, STAGES = { markup: '標記', layout: '版面', look: '外觀', pictures: '圖片' }, LEVEL = { layout: 1, look: 2 };
const told = (part, stage) => {
  if (stage === 'markup') return part.lines ? `${(part.lines[1] - part.lines[0] + 1).toLocaleString()} 行` : `${part.count.elements.toLocaleString()} 個元素`;
  if (stage === 'pictures') return `${part.count.pictures} 張`;
  const { length } = part.rules.filter(id => RULES[id].some(([, , level]) => level === LEVEL[stage]));
  return length ? `${length} 條規則` : '';
};

// ---- The steps: each lands on its own beat, not quite evenly.
const STATES = [{ h: 0, ground: '#ffffff', patches: [], boxes: PARTS.map(() => null), room: [] }, ...SITE.states.map(state => ({ ...state, patches: state.patches.map(([x, y, w, h, data]) => ({ x, y, w, h, image: loaded(data) })) }))];
const START = 3.4, PACE = Math.min(1.05, 20.6 / Math.max(1, SITE.states.length - 1));
const steps = SITE.states.map(({ part: k, stage, boxes }, n) => ({
  n, k, stage, part: PARTS[k], state: n + 1, box: boxes[k] ?? [0, 0, 0, 0], pieces: [], title: `${KINDS[PARTS[k].kind] ?? `區塊 ${k + 1}`}　${STAGES[stage]} ${told(PARTS[k], stage)}`.trim(),
  hit: START + 1.15 + (n + (n && n < SITE.states.length - 1 ? (noise(n * 3 + 1) - .5) * .3 : 0)) * PACE,
}));
const BUILT = steps.at(-1).hit + 1.5;
const stateAt = t => steps.findLast(({ hit }) => t >= hit)?.state ?? 0;
const boxAt = (k, t) => STATES[stateAt(t)].boxes[k];

// The pictures of a step where they stand once it lands; the reader measured them on the finished page.
const shotsOf = ({ part, k, box: [x, y], stage, state }) => {
  if (stage !== 'pictures') return [];
  const [lastX, lastY] = STATES.at(-1).boxes[k], shots = part.shots.map(([left, top, w, h]) => ({ x: left - lastX + x, y: top - lastY + y, w, h }));
  return shots.length ? shots : STATES[state].patches.slice(0, 8);
};
const PICTURES = steps.flatMap(step => {
  const shots = shotsOf(step), gap = Math.min(.24, PACE * .8 / shots.length);
  return shots.map((shot, i) => ({ step, shot, hit: step.hit - (shots.length - 1 - i) * gap }));
}).map((one, i) => ({ ...one, i }));

// ---- Both files. Every piece of a line belongs to the step it is typed for; a rule that several parts use is typed with the first of them.
const FILES = { html: [], css: [] };
const typedFor = (step, line, said) => { const piece = { line, said }; step.pieces.push(piece); line.pieces.push(piece); };
const addLine = (kind, number, indent) => { const line = { kind, number, indent, order: FILES[kind].length, pieces: [] }; FILES[kind].push(line); return line; };
PARTS.forEach((part, k) => {
  const own = steps.find(step => step.k === k && step.stage === 'markup') ?? steps.find(step => step.k >= k) ?? steps.at(-1);
  part.source.forEach(([number, text]) => typedFor(own, addLine('html', number, ''), text));
});
RULES.forEach((rule, id) => {
  const users = steps.filter(({ part, stage }) => LEVEL[stage] && part.rules.includes(id)), whole = [...new Set(rule.map(([, , level]) => level))];
  const writer = level => users.find(({ stage }) => LEVEL[stage] === level) ?? users.at(-1) ?? steps.find(({ part, stage }) => stage !== 'pictures' && part.rules.includes(id));
  const first = whole.filter(Boolean).map(writer).sort((a, b) => a.n - b.n)[0];
  if (first) [...new Set(rule.map(([line]) => line))].forEach(number => {
    const own = rule.filter(([line]) => line === number), line = addLine('css', number, number === rule[0][0] || own[0][1] === '}' ? '' : '  ');
    own.forEach(([, said, level]) => typedFor(level ? writer(level) : first, line, said));
  });
});
// Who types for a step: `w0` to `w1`. What is typed for the look rests a moment, so that its colour can be taken from there at `picked`.
const free = VIEWS.map(() => START + .05);
const WRITING = steps.flatMap(step => ['html', 'css'].map(kind => ({ step, kind, pieces: step.pieces.filter(({ line }) => line.kind === kind) }))).filter(({ pieces }) => pieces.length).map(({ step, kind, pieces }, i, all) => {
  const look = kind === 'css' && step.stage === 'look', view = kind === 'css' ? (look ? 3 : 2) : all.slice(0, i).filter(one => one.kind === 'html').length % 2;
  const pick = look && pieces.filter(({ said }) => coloursIn(said).length).sort((a, b) => /background/.test(b.said) - /background/.test(a.said) || b.line.order - a.line.order)[0];
  const chars = pieces.reduce((sum, piece) => { piece.from = sum; return sum + piece.said.length; }, 0);
  const before = steps.findLast(one => one.stage === 'look' && one.n < step.n), lead = clamp((step.hit - (before?.hit ?? START)) * .55, .36, .72);
  const w1 = step.hit - (kind === 'html' ? 0 : pick ? lead : look ? 0 : .42), w0 = Math.max(Math.min(free[view], w1 - .15), w1 - clamp(chars / 70, .7, 5)), writing = { step, kind, view, pieces, chars, pick, w0, w1, picked: w1 + .1 };
  free[view] = w1 + (pick ? .34 : .32);
  pieces.forEach(piece => { piece.writing = writing; });
  return writing;
});
const typedIn = ({ writing, from, said }, t) => said.slice(0, Math.max(0, Math.round(writing.chars * between(t, writing.w0, writing.w1)) - from));
const lineAt = (line, t) => { const said = line.pieces.map(piece => typedIn(piece, t)).filter(Boolean).join(' '); return said && line.indent + said; };
let kept = new Map(), keptAt = null;
// The rows of a file as far as it is written.
function rowsAt(kind, t) {
  if (keptAt !== t) { kept = new Map(); keptAt = t; }
  if (!kept.has(kind)) kept.set(kind, FILES[kind].flatMap(line => { const text = lineAt(line, t); return text ? rowsOf(text, kind).map((runs, i) => ({ line: i ? null : line.number, runs, of: line })) : []; }));
  return kept.get(kind);
}
// What one of the panes shows: the rows around the place that is typed at, and where on the screen that place is.
function viewAt(view, t) {
  const writing = WRITING.findLast(one => one.view === view && t >= one.w0 - .2);
  if (!writing) return null;
  const { kind, y, rows: many } = VIEWS[view], rows = rowsAt(kind, t), done = writing.chars * between(t, writing.w0, writing.w1), piece = writing.pieces.findLast(({ from }) => from <= done);
  const before = piece.line.pieces.slice(0, piece.line.pieces.indexOf(piece)).map(one => typedIn(one, t)), last = rowsOf(piece.line.indent + [...before, piece.said.slice(0, Math.round(done) - piece.from)].filter(Boolean).join(' '), kind);
  const at = rows.findIndex(({ of }) => of.order >= piece.line.order), row = (at < 0 ? rows.length : at) + last.length - 1, chosen = t >= writing.w1 && writing.pick ? rows.findIndex(({ of, runs }) => of === writing.pick.line && runs.some(({ sample }) => sample)) : row;
  const begin = rows.findIndex(({ of }) => of === piece.line || writing.pieces.some(({ line }) => line === of)), first = Math.max(0, Math.min(Math.max(row - many + 3, begin - 1), chosen - 1));
  return { writing, kind, rows, first, seen: rows.slice(first, first + many), caret: [CODE.x + GUTTER + last.end, y + (row - first + .5) * ROW] };
}
// The samples of colour that stand in a pane, of what is typed to its end.
const samplesIn = (view, t) => { const now = viewAt(view, t); return now ? now.seen.slice(0, VIEWS[view].rows - 1).flatMap(({ runs, of }, i) => runs.flatMap(({ sample, x }, n) => {
    const own = sample && of.pieces.filter(piece => typedIn(piece, t) === piece.said).flatMap(({ said }) => coloursIn(said)).find(({ colour }) => colour === sample);
    return own ? [{ ...own, line: of, x: CODE.x + GUTTER + x + 4, y: VIEWS[view].y + (i + .5) * ROW }] : [];
  })) : []; };

// ---- The camera: it shows what lands, and as much as it can of what comes next.
const regionOf = step => {
  const [, y, , h] = step.box, shots = shotsOf(step);
  if (shots.length) return [Math.min(...shots.map(shot => shot.y)), Math.max(...shots.map(shot => shot.y + shot.h))];
  const own = steps.filter(({ k }) => k === step.k), over = Math.max(0, h - SEEN + 40);
  const low = y + over * own.indexOf(step) / Math.max(1, own.length - 1);
  return [low, low + h - over];
};
const camera = [];
steps.reduce((top, step, n) => {
  const [low, high] = regionOf(step), near = steps.slice(n, n + 3).map(regionOf), longest = Math.max(0, STATES[step.state].h - SEEN);
  const best = (Math.min(...near.map(one => one[0])) + Math.max(...near.map(one => one[1])) - SEEN) / 2, wanted = clamp(clamp(best, high + 24 - SEEN, Math.max(high + 24 - SEEN, low - 60)), 0, longest);
  const seen = Math.min(high, top + SEEN) - Math.max(low, top);
  if (seen >= (high - low) * .8 && Math.abs(wanted - top) < 260 || Math.abs(wanted - top) < 4) return top;
  const t1 = step.hit - .08, t0 = Math.max(t1 - .6, camera.length ? camera.at(-1).t1 + .25 : START);
  camera.push({ t0, t1, from: top, top: wanted });
  return wanted;
}, 0);
if (camera.length) camera.push({ t0: steps.at(-1).hit + .65, t1: BUILT - .05, from: camera.at(-1).top, top: 0 });
const topAt = t => camera.reduce((top, one) => (t <= one.t0 ? top : lerp(top, one.top, ease(between(t, one.t0, one.t1)))), 0);

// ---- The check on a narrow screen, then the page goes online.
const DRAG = { t0: BUILT + .1, t1: BUILT + 1.9 }, ONLINE = BUILT + 2.8, LEFT = [ONLINE + .15, ONLINE + .6];
const previewAt = t => { const wide = Math.round(lerp(PAGE.w, PHONE.w, ease(between(t, DRAG.t0, DRAG.t1)))), scale = lerp(SCALE, .95, (PAGE.w - wide) / (PAGE.w - PHONE.w)), w = wide * scale; return { x: WINDOW.x + (WINDOW.w - w) / 2, y: WINDOW.y, w, h: WINDOW.h, scale, wide }; };
const LISTED = [...steps, { title: `窄螢幕　${SITE.phone.rules ? `${SITE.phone.rules} 條規則` : `${PHONE.w} px`}`, hit: DRAG.t1 }];
const REVEAL = LEFT[1], CLEAR = REVEAL + 1.8, SHOWN = CLEAR + .7, LIVE = 2.4, FINISH = SHOWN + LIVE + .1, TOTAL = FINISH + 3.4;

// ---- Where things stand in the window at a moment.
const onScreen = ({ x, y, w, h }, t) => ({ x: WINDOW.x + x * SCALE, y: WINDOW.y + (y - topAt(t)) * SCALE, w: w * SCALE, h: h * SCALE });
const boxed = ([x, y, w, h]) => ({ x, y, w, h });
// The whole page small, in the shape it has at its highest.
const HIGHEST = Math.max(...STATES.map(({ h }) => h)), SMALLER = Math.min(146 / PAGE.w, 326 / HIGHEST), MAP = { x: SIDE.x + (SIDE.w - PAGE.w * SMALLER) / 2, y: TOP + HEAD + 6, w: PAGE.w * SMALLER, h: HIGHEST * SMALLER };
const frameOnMap = t => ({ x: MAP.x, y: MAP.y + topAt(t) * SMALLER, w: MAP.w, h: Math.min(SEEN, HIGHEST) * SMALLER });
const barAt = t => { const high = Math.max(STATES[stateAt(t)].h, 1), h = clamp(SEEN / high, .08, 1) * WINDOW.h; return { x: WINDOW.x + WINDOW.w + 3, y: WINDOW.y + (WINDOW.h - h) * clamp(topAt(t) / Math.max(1, high - SEEN)), w: 7, h }; };
