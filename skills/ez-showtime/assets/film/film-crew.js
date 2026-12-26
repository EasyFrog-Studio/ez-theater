// Who works on the film: a name tag and a colour for every job, what is done beside the operations, and where everybody is. Whatever is told here is measured in the files.
const JOBS = { import: '匯入', lay: '放素材', in: '設入點', out: '設出點', blade: '下刀', drop: '刪多餘', close: '補空隙', join: '接鏡頭', sound: '鋪聲音', speed: '調速度', caption: '上字幕', overlay: '疊圖層', find: '找切點', beat: '標重音', zoom: '放大', tab: '換分頁', tool: '換工具', border: '拉版面', play: '播放', export: '匯出',
  scrub: '看素材', list: '看清單', skim: '看時間', length: '量長度', listen: '聽聲音', accent: '對節拍', spell: '校字幕', frame: '看構圖', facts: '讀參數', head: '拉播放頭', save: '存檔' };
const DRESS = { import: 1, lay: 0, in: 2, out: 5, blade: 5, drop: 1, close: 3, join: 1, sound: 2, speed: 3, caption: 5, overlay: 4, find: 1, beat: 3, zoom: 4, tab: 4, tool: 3, border: 0, play: 3, export: 2, scrub: 2, list: 2, skim: 3, length: 0, listen: 4, accent: 3, spell: 0, frame: 5, facts: 4, head: 0, save: 1 };
const FIELD = { x: 4, y: 6, w: 1268, h: 684 }, AWAY = .48, START = steps[0].t0 + .35, TILL = WORKED - .3;
causes.sort((a, b) => a.task.t0 - b.task.t0).forEach(({ job, task }) => hire(job, task));

// ---- Beside the operations.
const holds = (t, t1, tell) => range(12).every(i => tell(lerp(t, t1, i / 11)) === tell(t));
const checkedTwice = (job, thing) => CREW.filter(one => one.job === job).flatMap(({ tasks }) => tasks).filter(task => task.thing === thing).length > 1;
const nobodyElseAt = (job, t, t1) => ({ thing }) => !CREW.some(one => one.job === job && one.tasks.some(task => task.thing === thing && task.t0 < t1 + .4 && task.t1 > t - .4));
const clips = SOURCES.filter(source => !source.offline).flatMap((source, i) => [{ source, from: [.08, .75], to: [.92, .3] }, { source, from: [.94, .4], to: [.1, .8] }].map((way, k) => ({ ...way, thing: `${source.name} ${k}`, worth: (i + k) % 2 * 20 })));
[0, .45].forEach(late => busy('scrub', START + late, TILL, .62, .3, (t, t1) => (holds(t, t1, u => litAt(u).tab) && !listAt(t) ? clips.filter(({ source }) => source.landed < t && !CREW.some(one => one.job === 'scrub' && one.tasks.some(task => task.source === source && task.t0 < t1 + .2 && task.t1 > t - .2))) : []).map(({ source, from, to, thing, worth }) => ({ loose: true, place: () => source.box, thing, worth, source, from: onBox(() => source.box, ...from), to: onBox(() => source.box, ...to) }))));
busy('list', START, TILL, .58, .3, (t, t1) => (holds(t, t1, u => litAt(u).tab) && listAt(t) || []).flatMap((_, i) => [[.06, .9], [.94, .12]].map(([left, right]) => ({ loose: true, thing: `line ${i} ${left}`, place: () => listBox(i), from: onBox(() => listBox(i), left, .5), to: onBox(() => listBox(i), right, .6) }))));

const calm = (t, t1) => !paces.some(({ pace }) => t1 > pace.begin && t < pace.settled + .05);
[0, .4].forEach(late => busy('length', START + late, TILL, .56, .3, (t, t1) => [
  ...turns.filter(({ lays: own, lay, drop }) => own.length === 1 && t > lay.t1 && drop && t1 + .3 < drop.a).map(turn => ({ thing: turn.lays[0].source.name, told: { kind: 'length', clip: SOURCES.indexOf(turn.lays[0].source), seconds: turn.lays[0].source.seconds }, box: u => timed(turn.before + shiftOf(turn, u), turn.end - turn.before, ROWS.raw, u) })),
  ...shots.filter(({ turn, group, about }) => !about && turn?.blade && t > turn.blade.t1 - .1 && t1 + .3 < group.step.a).map(shot => ({ thing: `shot ${shot.n}`, told: { kind: 'length', shot: shot.n, seconds: shot.wide }, box: u => rawBox(shot, u) })),
  ...(calm(t, t1 + .3) ? shots.filter(shot => joinedAt(shot) + .1 < t && (!shot.about || t > shot.paced) && (!shot.cutting || shot.n === shots.length || shots[shot.n].joined < t)).map(shot => ({ thing: `shot ${shot.n}`, worth: Math.max(0, 60 - (t - joinedAt(shot)) * 20), told: { kind: 'length', shot: shot.n, seconds: placeOf(shot, t).long }, box: u => laneBox(shot, u) })) : []),
].filter(({ box }) => box(t).w > 26).filter(nobodyElseAt('length', t, t1)).map(one => ({ loose: Math.abs(one.box(t).x - one.box(t1).x) < 1, ...one, place: one.box, from: onBox(one.box, .04, .3), to: onBox(one.box, .96, .55) }))
  .filter(({ from, to }) => roomFor(u => curve(from(u), to(u), between(u, t, t1), 0), t, t1) > 45)));

const PIECES = tracks.flatMap((track, k) => track.parts.flatMap(({ from, to }) => { const n = Math.max(1, Math.round(6 * (to - from) / (track.to - track.from))); return range(n).map(i => ({ track, k, a: lerp(from, to, i / n), b: lerp(from, to, (i + .8) / n) })); }))
  .filter(({ track, a, b }) => range(9).filter(i => levelAt(track, lerp(a, b, i / 8)) > .02).length > 5);
busy('listen', START, TILL, .66, .3, (t, t1) => PIECES.filter(({ track, b }) => track.step.front(t) > b && t > track.step.a).map(({ k, a, b }) => {
  const along = u => lerp(a, b, ease(between(u, t, t1)));
  return { thing: `sound ${k} ${a.toFixed(1)}`, place: u => timed(a, b - a, ROWS.sounds[k], u), from: u => onWave(k, a, u), to: u => onWave(k, b, u), at: u => onWave(k, along(u), u), heard: { k, a, along }, told: { kind: 'listen', track: k, along } };
}));

// Several sounds may lie under a cut; the accent is that of the one that swells there.
const swellOf = (track, at) => Math.max(...[0, .05, .1].map(late => levelAt(track, at + late))) - Math.min(...[.1, .15, .2].map(early => levelAt(track, at - early)));
const ACCENTS = beats.map(at => ({ at, k: tracks.reduce((best, track, k) => (swellOf(track, at) > swellOf(tracks[best], at) ? k : best), 0) })).filter(({ at, k }) => tracks.length && swellOf(tracks[k], at) > .05);
busy('accent', START, TILL, .56, .3, (t, t1) => ACCENTS.flatMap(({ at, k }) => {
  const shot = shots.find(one => Math.abs(one.at - at) < .01), { step: s } = tracks[k];
  if (!shot || t < s.a || s.front(t) <= at || joinedAt(shot) + .1 > t || !calm(t, t1 + .3) || Math.abs(placeOf(shot, t).at - shot.at) > .002 || checkedTwice('accent', `beat ${at}`)) return [];
  const place = u => { const { y } = ROWS.lanes[0], { h } = ROWS.sounds[k]; return { x: xOf(at, spanAt(u)) - 15, y, w: 30, h: ROWS.sounds[k].y + h - y }; };
  return [{ loose: true, thing: `beat ${at}`, place, told: { kind: 'accent', at }, from: onBox(place, .5, .12), to: u => onWave(k, at, u) }];
}));

busy('spell', START, TILL, .56, .3, t => subtitles.filter(({ at, step: s }) => s.t1 < t && !checkedTwice('spell', `subtitle ${at}`)).map(line => { const box = u => timed(line.at, line.end - line.at, ROWS.text, u); return { loose: true, thing: `subtitle ${line.at}`, place: box, line, told: { kind: 'spell', at: line.at, end: line.end }, from: onBox(box, .06, .7), to: onBox(box, .94, .4) }; }));

// 'safe' is the edge that a television cuts off.
const VIEW = fitted(EDITOR.picture(EDITOR.player(0)));
const isBlank = t => secondAt(t) === null || waits(t) && !kept(t) && !previewAt(t), GUIDES = [['safe', [.07, .08], [.93, .86]], ['thirds', [.33, .1], [.36, .88]], ['safe', [.92, .1], [.1, .84]], ['thirds', [.08, .35], [.92, .3]]];
busy('frame', START, TILL, .62, .32, (t, t1) => (isBlank(t) || isBlank(t1) ? [] : GUIDES.map(([guide, from, to], i) => ({ loose: true, thing: `view ${i} ${VIEW.x}`, guide, view: VIEW, place: () => VIEW, from: onBox(() => VIEW, ...from), to: onBox(() => VIEW, ...to) }))));

const rowsAt = t => EDITOR.factRows(selectedAt(t));
busy('facts', START, TILL, .58, .32, (t, t1) => (holds(t, t1, u => JSON.stringify(rowsAt(u))) ? rowsAt(t) : []).map((box, i) => ({ loose: true, thing: `row ${box.y} ${i}`, place: () => box, from: onBox(() => box, .04, .6), to: onBox(() => box, .94, .7) })));

busy('skim', START, TILL, .6, .3, (t, t1) => (spanAt(t) !== spanAt(t1) ? [] : range(8)).filter(i => (i + 1) / 8 * spanAt(t) < Math.max(spanAt(t) * .55, endAt(t))).map(i => {
  const [left, right] = (i % 2 ? [.95, .1] : [.05, .9]).map(part => AXIS.x + AXIS.w * (i + part) / 8), y = EDITOR.rows.y - 12;
  return { thing: `ruler ${i}`, place: () => ({ x: AXIS.x + AXIS.w * i / 8, y: y - 6, w: AXIS.w / 8, h: 14 }), from: () => [left, y], to: () => [right, y + 4], told: { kind: 'skim', along: u => (lerp(left, right, ease(between(u, t, t1))) - AXIS.x) / AXIS.w * spanAt(u) } };
}));

busy('head', START, TILL, .5, .3, (t, t1) => {
  const at = u => xOf(headAt(u), spanAt(u)), way = range(11).map(i => at(lerp(t, t1, i / 10))), hops = way.slice(1).map((x, i) => x - way[i]);
  if (hops.some(one => one < .8 || one > 34) || stepAt(t) !== stepAt(t1)) return [];
  const spot = u => [at(u), EDITOR.rows.y - 6];
  if (roomFor(spot, t, t1) < 60) return [];
  return [{ thing: `head ${t}`, worth: 200, place: u => { const [x, y] = spot(u); return { x: x - 4, y: y - 6, w: 8, h: 10 }; }, from: spot, to: spot, at: spot }];
});
const SAVES = [];
for (let t = START + .9; t < TILL; t += 1.9 + noise(t) * .6) {
  const { x, y, w, h } = EDITOR.save;
  SAVES.push(t + .3);
  hire('save', { thing: 'file', place: () => EDITOR.save, t0: t, t1: t + .34, at: u => [x + w * lerp(.35, .8, between(u, t, t + .3)), y + h * .7] });
}
loosen(START, WORKED);
// Not every row of three can be parted by another way; only what an operation asks for has no `place`.
const canGo = ({ task }) => task.place;
for (let t = START; t < WORKED; t += .05) {
  const here = CREW.map(one => ({ one, ...whereIs(one, t) })).filter(({ seen }) => seen > .4), pairs = here.flatMap((a, i) => here.slice(0, i).map(b => [a, b])).filter(([a, b]) => distance(a.at, b.at) < 440);
  const row = pairs.flatMap(([a, b]) => here.filter(mid => mid !== a && mid !== b && distance(mid.at, [(a.at[0] + b.at[0]) / 2, (a.at[1] + b.at[1]) / 2]) < 8).map(mid => [mid, a, b])).find(three => three.some(canGo));
  if (!row) continue;
  // The job that is done most often can best spare one.
  const often = ({ one: { job } }) => sum(CREW.filter(one => one.job === job).map(({ tasks }) => tasks.length)), { one, task } = row.filter(canGo).sort((a, b) => often(b) - often(a))[0];
  one.tasks.splice(one.tasks.indexOf(task), 1);
  t = Math.max(START, t - 1.5);
}
CREW.forEach(({ tint, tasks }) => tasks.forEach(task => { task.tint = tint; if (task.place) lit(task.place, task.t0, task.t1, task, { plain: true }); }));

// ---- What these jobs show while they last.
const doing = job => CREW.filter(one => one.job === job).flatMap(({ tasks }) => tasks), DOING = Object.fromEntries(['scrub', 'skim', 'length', 'listen', 'accent', 'spell', 'frame', 'facts', 'save'].map(job => [job, doing(job)]));
function during(job, t, stay = 0) { return DOING[job].filter(({ t0, t1 }) => t >= t0 && t < t1 + stay); }

// ---- Where everybody is. The first place that holds a point is where it is.
const zones = t => {
  const player = EDITOR.player(widened(t)), { rows: { y }, low, end, bin } = EDITOR, tall = row => ({ x: EDITOR.heads.x, y: row.y - 2, w: 1280, h: row.h + 4 }), pictures = hullOf([...(ROWS.raw ? [ROWS.raw] : []), ...ROWS.lanes].map(tall));
  return [...EDITOR.zones, { name: 'player', ...player }, { name: 'media', x: bin.x - 6, y: bin.y - 8, w: bin.w + 12, h: bin.h + 8 }, { name: 'ruler', x: EDITOR.heads.x, y: low, w: 1280, h: y - low - 2 },
    ...(ROWS.text ? [{ name: 'texts', ...tall(ROWS.text) }] : []), { name: 'pictures', ...pictures }, { name: 'sounds', x: EDITOR.heads.x, y: pictures.y + pictures.h, w: 1280, h: end - pictures.y - pictures.h }];
};
const TAG = 16, hits = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const keptFree = t => [...presses.filter(({ t0, t1 }) => t >= t0 - .1 && t < t1 + .1).map(({ at: [x, y] }) => grown({ x, y, w: 0, h: 0 }, 15)), ...EDITOR.times(EDITOR.player(widened(t)))];
function tagOf(job, [x, y], taken) {
  const w = JOBS[job].length * 11 + 12, places = [[17, 24], [-w - 7, 24], [19, 4], [-w - 9, 2], [14, -20], [-w - 4, -20], [17, 44], [-w - 7, 44], [17, -42], [-w - 7, -42]].map(([dx, dy]) => ({ x: x + dx, y: y + dy, w, h: TAG }));
  const free = places.find(tag => tag.x > 2 && tag.x + w < 1278 && tag.y > 1 && tag.y + TAG < EDITOR.end - 1 && !taken.some(one => hits(tag, one)));
  return free ?? { ...places[0], x: clamp(places[0].x, 2, 1278 - w), y: Math.min(places[0].y, EDITOR.end - TAG - 1) };
}
const crewAt = t => {
  const taken = keptFree(t);
  return CREW.flatMap(one => { const { at: [x, y], task, pressed, seen } = whereIs(one, t); return seen > 0 ? [{ who: one.i, job: JOBS[one.job], thing: task.thing, x, y, pressed, seen, told: pressed && task.told ? { ...task.told, second: task.told.along?.(t) } : null, tag: tagOf(one.job, [x, y], taken), one }] : []; });
};

// ---- Notes: what is told stands where no words, no name tag and no pointer are for as long as it is seen, and never on another note.
const PEN = document.createElement('canvas').getContext('2d'), TICK = .04, NOTE = 18, HEAD = EDITOR.heads.x + EDITOR.heads.w + 2;
const noteBox = ({ over, dx, y, w }, t) => ({ x: clamp(over(t) + dx - w / 2, HEAD, AXIS.x + AXIS.w + AXIS.more - w), y: y - NOTE / 2, w, h: NOTE });
// Words fill the row of the texts and the top of every clip; a low row is all words.
const WORDS = [...(ROWS.text ? [ROWS.text] : []), ...[...(ROWS.raw ? [ROWS.raw] : []), ...ROWS.lanes].map(row => ({ y: row.y, h: bandOf(row) || row.h }))].map(row => ({ x: 0, w: 1280, ...row }));
const inTheWay = t => [...WORDS, ...tracks.flatMap(({ from, step: s }, k) => (t < s.a ? [] : [{ ...timed(from, 0, ROWS.sounds[k], t), w: soundNames[k].length * 10 + 12, h: 13 }])), ...crewAt(t).filter(({ seen }) => seen > .3).flatMap(({ x, y, tag }) => [tag, { x: x - 2, y: y - 2, w: 17, h: 23 }]),
  ...[...turns.map(({ lay }) => lay), ...(ALONE_LAY ? [ALONE_LAY] : [])].filter(s => t >= s.a && t < s.land).map(s => ({ ...s.boxAt(t), h: BAND })), ...groups.filter(({ step: s }) => t >= s.a && t < s.land).flatMap(({ runs: own }) => own.map(run => ({ ...runBox(run, t), h: BAND }))),
  ...turns.filter(({ lays: own, lay, drop }) => own.some(({ source }) => source.offline) && t >= lay.land && !(t >= drop?.fall)).map(turn => timed(turn.before + shiftOf(turn, t), turn.end - turn.before, ROWS.raw, t))];
const across = place => t => { const { x, w } = place(t); return x + w / 2; };
const TELLS = {
  length: ({ box, told }) => ({ tell: () => `${told.seconds.toFixed(2)} 秒`, over: across(box), home: box, stay: .3, line: t => { const { x, y, w } = box(t); return { x, y: y - 13, w, h: 8 }; } }),
  accent: ({ place }) => ({ tell: () => '切在重音上', over: across(place), home: t => { const { y, h } = place(t); return { y: y + h - 34 }; }, stay: .3 }),
  spell: ({ place, line }) => ({ tell: () => `${clockOf(line.at)} 到 ${clockOf(line.end)}`, over: across(place), home: place, stay: .3 }),
  skim: ({ at, told }) => ({ tell: t => clockOf(told.along(t)), over: t => at(t)[0], home: () => EDITOR.rows, stay: 0 }),
};
const busyAt = new Map(), NOTED = [];
Object.entries(TELLS).forEach(([job, tells]) => DOING[job].forEach(task => {
  const note = tells(task), ticks = range(Math.ceil((task.t1 + note.stay) / TICK) - Math.floor(task.t0 / TICK) + 1).map(i => (Math.floor(task.t0 / TICK) + i) * TICK), middle = (task.t0 + task.t1) / 2;
  PEN.font = `700 12px ${FONT}`;
  note.w = PEN.measureText(note.tell(middle)).width + 14;
  const far = (job === 'length' ? note.home(middle).w : 0) / 2 + note.w / 2 + 6, around = ticks.map(t => { if (!busyAt.has(t)) busyAt.set(t, inTheWay(t)); return { t, own: note.line ? [note.line(t)] : [], others: NOTED.filter(one => t >= one.from && t <= one.till) }; });
  const places = range(Math.floor((EDITOR.end - EDITOR.rows.y - NOTE - 4) / 3)).flatMap(i => [0, -far / 2, far / 2, -far, far, -far - 14, far + 14].map(dx => { const y = EDITOR.rows.y + 11 + i * 3; return { place: { ...note, dx, y }, away: Math.abs(y - note.home(middle).y - 25) + Math.abs(dx) * .4 }; })).sort((a, b) => a.away - b.away);
  let best = { cost: Infinity };
  for (const { place, away } of places) {
    let cost = away;
    for (const { t, own, others } of around) {
      if (cost >= best.cost) break;
      const box = grown(noteBox(place, t), 2), step = Math.abs(note.over(t + TICK) - note.over(t)), wide = { ...box, x: box.x - step, w: box.w + step * 2 };
      if (others.some(one => hits(wide, grown(noteBox(one, t), Math.abs(one.over(t + TICK) - one.over(t)))))) cost = Infinity;
      if (own.some(one => hits(box, one)) || busyAt.get(t).some(one => hits(box, one))) cost += 50;
    }
    if (cost < best.cost) best = { place, cost };
  }
  if (!best.place) return;
  task.note = { ...best.place, from: ticks[0], till: ticks.at(-1) };
  NOTED.push(task.note);
}));
