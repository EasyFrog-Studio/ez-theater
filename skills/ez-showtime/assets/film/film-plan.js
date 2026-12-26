// The finished film retold as the work of an editing crew: every operation, what it needs, what it does to which clips, and when. Every number follows from the files; the order, the pace and the pointers are acted.
const FILM = JSON.parse(document.getElementById('data').textContent);
const { film, play: PLAY_SET, thumbs: THUMBS, shots, tracks, subtitles, extras, beats } = FILM;
const ASPECT = film.w / film.h;
const loaded = set => ({ ...set, images: set.sheets.map(data => { const image = new Image(); image.src = data; return image; }) });
const REEL = loaded(PLAY_SET), STILLS = loaded(THUMBS);
const shotAt = second => shots.findLast(shot => shot.at <= second) ?? shots[0];
shots.forEach((shot, n) => { shot.n = n + 1; shot.long = shot.end - shot.at; shot.own = range(REEL.count).filter(i => REEL.times[i] >= shot.at && REEL.times[i] < shot.end); });
const latestOf = (own, second) => own.findLast(i => REEL.times[i] <= second) ?? own[0];
// A picture of another shot stands in only where a very long film left a shot without one.
const pictureAt = second => latestOf(shotAt(second).own, second) ?? latestOf(range(REEL.count), second);
const timecodeOf = second => timecode(second, film.fps);
const clockOf = second => { const told = +Math.abs(second).toFixed(1); return `${second < 0 && told ? '-' : ''}${Math.floor(told / 60)}:${(told % 60).toFixed(1).padStart(4, '0')}`; };

// The media panel holds the clips; shots whose clip is not known are taken from the film itself. A film alone is cut where it lies.
const ALONE = !FILM.clips.length;
const SOURCES = [...FILM.clips.map((clip, i) => ({ ...clip, set: STILLS, name: `素材 ${i + 1}` })),
  ...(shots.some(shot => shot.clip === null) ? [{ seconds: film.seconds, set: REEL, first: 0, count: Math.min(16, REEL.count), name: ALONE ? '整支影片' : '成品影片', whole: true }] : [])];
const UNKNOWN = ALONE ? null : SOURCES.find(({ whole }) => whole), GIVEN = SOURCES.filter(source => source !== UNKNOWN);
const cells = cellsIn(EDITOR.bin, SOURCES.length);
SOURCES.forEach((source, i) => {
  source.box = cells[i];
  source.tint = i;
  source.stillOf = k => (source.whole ? pictureAt((k + .5) * film.seconds / source.count) : source.first + k);
});
// Before its speed is changed a shot is as long as the piece of the clip it was taken from.
shots.forEach(shot => {
  const source = SOURCES[shot.clip ?? SOURCES.length - 1], from = shot.clip === null ? shot.at : shot.from, rate = shot.rate ?? 1, to = Math.min(source.seconds, from + shot.long * rate), sped = Math.abs(rate - 1) > .001 || !!shot.about || !!shot.back;
  Object.assign(shot, { source, from, rate, to, sped, wide: sped ? Math.max(.01, to - from) : shot.long, lane: Math.min(shot.lane ?? 0, 2) });
});

const chunks = (list, most) => { const n = Math.max(1, Math.ceil(list.length / most)); return range(Math.ceil(list.length / n)).map(i => list.slice(i * n, (i + 1) * n)); };
const sampled = (list, most) => (list.length <= most ? list : range(most).map(i => list[Math.floor((i + .5) * list.length / most)]));
// More than this many operations of one kind are done for several clips or shots together.
const MOST = 10;

// ---- Rough cut: a clip is laid down whole behind what is kept so far; one that serves the same seconds twice is laid down again.
const lays = ALONE ? [] : SOURCES.flatMap(source => {
  const own = [];
  shots.filter(shot => shot.source === source).sort((a, b) => a.from - b.from || a.at - b.at).forEach(shot => {
    const free = own.find(lay => lay.shots.at(-1).to <= shot.from + .01);
    if (free) free.shots.push(shot); else own.push({ source, shots: [shot] });
  });
  return own;
});
let keptSoFar = 0;
const turns = chunks(lays, MOST).map(own => {
  const turn = { lays: own, before: keptSoFar, shots: own.flatMap(lay => lay.shots) };
  let at = keptSoFar;
  own.forEach(lay => {
    const { source: { seconds }, shots: mine } = lay, edges = [0, ...mine.flatMap(({ from, to }) => [from, to]), seconds];
    lay.at = at;
    at += seconds;
    mine.forEach(shot => { Object.assign(shot, { turn, raw: lay.at + shot.from, packed: keptSoFar }); keptSoFar += shot.wide; });
    lay.gaps = range(edges.length / 2).map(i => ({ lay, from: edges[2 * i], to: edges[2 * i + 1] })).filter(({ from, to }) => to - from > .02);
    lay.cuts = [...new Set(edges.filter(one => one > .02 && one < seconds - .02).map(one => +one.toFixed(3)))];
  });
  turn.freed = at - keptSoFar;
  return Object.assign(turn, { end: at, cuts: own.flatMap(lay => lay.cuts.map(one => lay.at + one)), gaps: own.flatMap(lay => lay.gaps) });
});

// ---- Assembly: neighbours in the film that also lie side by side among the kept parts of a clip move as one block.
const runs = [];
if (!ALONE) shots.forEach(shot => {
  const last = runs.at(-1)?.at(-1);
  if (last && last.turn === shot.turn && last.source === shot.source && last.lane === shot.lane && Math.abs(last.packed + last.wide - shot.packed) < .005) runs.at(-1).push(shot); else runs.push([shot]);
});
const groups = chunks(runs, MOST).map(own => { const group = { runs: own, shots: own.flat() }; group.shots.forEach(shot => { shot.group = group; }); return group; });

// ---- Where the shots lie on the film's tracks before, between and after the changes of speed; the last is the film itself.
const paces = chunks(shots.filter(shot => shot.sped), 4);
const stages = range(paces.length + 1).map(n => {
  if (n === paces.length) return shots.map(({ at, long }) => ({ at, long }));
  const done = new Set(paces.slice(0, n).flat());
  let at = 0;
  return shots.map(shot => { const long = done.has(shot) ? shot.long : shot.wide; at += long; return { at: at - long, long }; });
});
const stageEnd = n => stages[n].at(-1).at + stages[n].at(-1).long;
const spans = stages.map((_, n) => (n === paces.length ? film.seconds : Math.max(film.seconds, stageEnd(n))));
// A clip may be laid down while the one before it is still whole.
const RAW_SPAN = Math.max(...turns.map((turn, k) => turn.end + (turns[k - 1]?.freed ?? 0)), spans[0]);

// The tracks from the top: texts, the clips being cut, pictures over the film, the film, its sounds.
const AXIS = EDITOR.axis, xOf = (second, span = film.seconds) => AXIS.x + AXIS.w * second / span;
const LANES = 1 + Math.min(2, Math.max(0, ...shots.map(shot => shot.lane), ...extras.map(one => one.lane)));
const ROWS = (() => {
  const gap = 4, main = ALONE ? 84 : 60, text = subtitles.length ? 22 : 0, upper = 20, room = EDITOR.rows.h - main - gap - (text && text + gap) - (LANES - 1) * (upper + gap);
  const sounds = Math.min(46 * tracks.length, room - (ALONE ? 0 : 38)), raw = Math.min(54, room - sounds - gap);
  let y = EDITOR.rows.y;
  const next = h => { const row = { y, h }; y += h + gap; return row; };
  const out = { text: text ? next(text) : null, raw: ALONE ? null : next(raw), lanes: [] };
  range(LANES).reverse().forEach(lane => { out.lanes[lane] = next(lane ? upper : main); });
  out.sounds = tracks.map(() => next(sounds / tracks.length - gap));
  return { ...out, end: y };
})();
const framesOf = ({ y, h }, band = BAND) => ({ y: y + band, h: h - band - 1.5 });
const PICTURES = framesOf(ROWS.lanes[0]);
const bandOf = row => (row.h > 32 ? BAND : 0);
const fitted = ({ x, y, w, h }) => { const s = Math.min(w / ASPECT, h); return { x: x + (w - s * ASPECT) / 2, y: y + (h - s) / 2, w: s * ASPECT, h: s }; };
const SCREEN = fitted(EDITOR.picture(EDITOR.player(1)));

// ---- The operations: `needs` names the steps, and how far they must have come, before one can start; `lead` is how long it stands in front before another one starts; `play` says what it moves once its time is known.
const steps = [], causes = [], marks = [], presses = [];
const step = (act, kind, seconds, lead, title, more) => { const one = { act, kind, seconds, lead, title, needs: [], ...more }; steps.push(one); return one; };
const timed = (at, long, { y, h }, t) => { const span = spanAt(t); return { x: xOf(at, span), y, w: AXIS.w * long / span, h }; };
const hullOf = boxes => { const x = Math.min(...boxes.map(one => one.x)), y = Math.min(...boxes.map(one => one.y)); return { x, y, w: Math.max(...boxes.map(one => one.x + one.w)) - x, h: Math.max(...boxes.map(one => one.y + one.h)) - y }; };
const lit = (box, t0, t1, by, more = {}) => marks.push({ box, t0, t1, by, ...more });
const cause = (job, thing, t0, t1, at) => { const task = { thing, t0, t1, at }; causes.push({ job, task }); return task; };
const onBox = (boxAt, across, down) => t => { const { x, y, w, h } = boxAt(t); return [x + w * across, y + h * down]; };
const tour = stops => t => { const n = clamp(stops.findLastIndex(([when]) => t >= when), 0, stops.length - 2), [[t0, from], [t1, to]] = stops.slice(n); return curve(from(t), to(t), between(t, t0, t1), 0); };
// Parts too narrow to be framed one by one are lit together.
const crowded = (seconds, parts) => AXIS.w * seconds / RAW_SPAN / parts < 14;
const listed = (many, tell, most = 3) => (many.length > most ? `${many.length} 段：${many.slice(0, most - 1).map(tell).join('、')}…` : many.map(tell).join('、'));
const numbered = mine => (mine.length > 2 ? `第 ${mine[0].n} 到 ${mine.at(-1).n} 個` : `第 ${mine.map(({ n }) => n).join('、')} 個`);
const nearly = some => (some ? '約 ' : '');
const sum = list => list.reduce((all, one) => all + one, 0);

const RAWS = sum(SOURCES.map(({ seconds }) => seconds)), intakes = chunks(SOURCES, MOST);
const landsAt = i => (intakes.length > 1 ? .85 * i / intakes.length + .7 / (1.6 + .3 * intakes.length) : .5);
const INTAKE = step('素材', 'import', 1.6 + .3 * intakes.length, .8, `匯入${ALONE ? '影片' : ` ${GIVEN.length} 段素材${UNKNOWN ? '和成品影片' : ''}`}　共 ${clockOf(RAWS)}`, { press: 'import', play: s => intakes.forEach((own, i) => {
  const from = [8, EDITOR.end - 60 - (i * 5 % 9) * 62], hull = hullOf(own.map(({ box }) => box)), [t0, t1] = [s.at(intakes.length > 1 ? .85 * i / intakes.length : 0), s.at(landsAt(i))];
  own.forEach(source => Object.assign(source, { landed: t1, carried: t0, boxAt: t => { const [x, y] = curve([from[0] - hull.w / 2, from[1]], [hull.x, hull.y], between(t, t0, t1), i % 2 ? .12 : -.12); return { ...source.box, x: x + source.box.x - hull.x, y: y + source.box.y - hull.y }; } }));
  const hand = t => ({ ...hull, ...(({ x, y }) => ({ x: x - own[0].box.x + hull.x, y: y - own[0].box.y + hull.y }))(own[0].boxAt(t)) });
  lit(hand, t0, t1, cause('import', own[0].name, t0, t1, onBox(hand, .5, .55)));
}) });
const hasLanded = source => [INTAKE, landsAt(intakes.findIndex(own => own.includes(source)))];

turns.forEach((turn, k) => {
  const { lays: own, cuts, gaps, before, end, shots: mine } = turn, names = [...new Set(own.map(({ source }) => source.name))], name = listed(names, one => one), slow = k ? 1 : 1.2, last = turns[k - 1];
  const dense = crowded(end - before, mine.length), row = ROWS.raw, seen = sampled(mine, 3), whole = t => timed(before + shiftOf(turn, t), end - before, row, t), ready = one => one.drop ?? one.blade ?? one.mark;
  const along = s => t => { const u = between(t, s.a, s.over(1)) * seen.length, i = Math.min(seen.length - 1, Math.floor(u)); return { shot: seen[i], f: Math.min(.98, u - i) }; };
  turn.lay = step('粗剪', 'lay', 1.05 * slow, .55 * slow, `${name}　整段放上時間軸${own.length > names.length ? `，共 ${own.length} 份` : ''}　長 ${clockOf(end - before)}`, { press: 'lay', turn, needs: [...own.map(({ source }) => hasLanded(source)), ...(last ? [[last.mark, 1]] : []), ...(k > 1 ? [[ready(turns[k - 2]), 1]] : [])], show: () => ({ shot: mine[0], f: 0 }), play: s => {
    s.land = s.at(.62);
    const cell = own[0].source.box;
    s.boxAt = t => { const home = whole(t), u = ease(between(t, s.a, s.land)); return { ...home, x: lerp(cell.x, home.x, u), y: lerp(cell.y + cell.h / 2 - home.h / 2, home.y, u) - Math.sin(Math.PI * u) * 24 }; };
    const grip = Math.min(.5, 46 / whole(s.a).w);
    lit(s.boxAt, s.a, s.t1, cause('lay', name, s.a, s.at(.68), onBox(s.boxAt, grip, .6)));
  } });
  const roughly = nearly(mine.some(shot => shot.about)), unused = `${roughly}${sum(gaps.map(({ from, to }) => to - from)).toFixed(1)} 秒`;
  turn.mark = step('粗剪', 'mark', .95 * slow, .8 * slow, cuts.length ? `${name}　取${roughly.trim()} ${listed(mine, ({ from, to }) => `${clockOf(from)} 到 ${clockOf(to)}`)}` : `${name}　整段都用`, { press: 'mark', turn, needs: [[turn.lay, .64]], show: t => along(turn.mark)(t), play: s => {
    const when = (i, part, all = seen.length) => s.over((i + part) / all * .96), bar = EDITOR.points, spot = (shot, second, y) => () => [bar.x + bar.w * clamp(second / shot.source.seconds), bar.y + y], [first] = seen, far = first.source.seconds;
    mine.forEach((shot, i) => { shot.marked = when(i, .9, mine.length); lit(t => rawBox(shot, t), shot.marked, s.t1, null, { plain: dense || crowded(shot.wide, 1) }); });
    const starts = cause('in', name, s.a, when(seen.length - 1, .5), tour([[s.a, spot(first, first.from > far * .08 ? 0 : far * .3, 0)], ...seen.map((shot, i) => [when(i, .45), spot(shot, shot.from, 0)])]));
    const ends = cause('out', name, s.a, when(seen.length - 1, .92), tour([[s.a, spot(first, first.to < far * .92 ? far : far * .7, 3)], ...seen.map((shot, i) => [when(i, .9), spot(shot, shot.to, 3)])]));
    [starts, ends].forEach(by => lit(() => ({ x: bar.x, y: bar.y - 4, w: bar.w, h: 9 }), by.t0, by.t1, by, { plain: true }));
    lit(whole, s.a, s.t1, starts, { plain: !dense });
  } });
  if (cuts.length) turn.blade = step('粗剪', 'blade', (.8 + .03 * Math.min(6, cuts.length)) * slow, .5 * slow, `${name}　在入點、出點切 ${cuts.length} 刀`, { press: 'split', turn, needs: [[turn.mark, 1]], show: t => ({ ...along(turn.blade)(t), f: 0 }), play: s => {
    turn.cutAt = cuts.map((_, i) => s.at(.18 + .66 * (i + 1) / cuts.length));
    const cutBox = at => t => timed(at + shiftOf(turn, t), 0, row, t), stops = sampled(cuts.map((at, i) => [at, turn.cutAt[i]]), 6).flatMap(([at, when]) => [[when - .06, onBox(cutBox(at), 0, .05)], [when, onBox(cutBox(at), 0, .9)]]);
    const by = cause('blade', name, s.a, stops.at(-1)[0] + .04, tour([[s.a, onBox(cutBox(cuts[0]), 0, .9)], ...stops]));
    cuts.forEach((at, i) => lit(t => grown(cutBox(at)(t), 5), s.a, s.t1, by, { cut: turn.cutAt[i], plain: dense }));
    lit(whole, s.a, s.t1, by, { plain: !dense });
  } });
  if (gaps.length) turn.drop = step('粗剪', 'drop', 1.25 * slow, .5 * slow, `${name}　刪掉沒用到的 ${unused}，留下的靠攏`, { press: 'remove', turn, needs: [[turn.blade ?? turn.mark, 1]], show: () => ({ shot: mine[0], f: 0 }), play: s => {
    [s.fall, s.fallen, s.shut] = [s.at(.06), s.at(.4), s.at(.88)];
    const widest = [...gaps].sort((a, b) => b.to - b.from - a.to + a.from)[0], gap = t => ({ ...timed(widest.lay.at + widest.from + shiftOf(turn, t), widest.to - widest.from, row, t), y: row.y + 46 * between(t, s.fall, s.fallen) ** 2 }), tail = mine.at(-1);
    lit(gap, s.a, s.fallen, cause('drop', name, s.a, s.fallen, tour([[s.a, onBox(gap, .4, .3)], [s.fallen, onBox(gap, .55, .6)]])), { plain: true });
    lit(t => hullOf(mine.map(shot => rawBox(shot, t))), dense ? s.a : s.fallen, s.t1, tail.raw - tail.packed > .3 ? cause('close', name, s.at(.3), s.shut, tour([[s.at(.3), t => { const { x, y, w, h } = rawBox(tail, t); return [x + w * .7, y + h * .9]; }], [s.fallen, onBox(t => rawBox(tail, t), .97, .5)], [s.shut, onBox(t => rawBox(tail, t), .97, .5)]])) : null);
    mine.forEach(shot => lit(t => rawBox(shot, t), s.a, s.fallen, null, { plain: dense }));
  } });
  turn.ready = ready(turn);
});
const gatherAt = ({ drop }, t) => (drop ? ease(between(t, drop.fallen, drop.shut)) : 1);
const shiftOf = (turn, t) => sum(turns.slice(0, turns.indexOf(turn)).map(one => one.freed * (1 - gatherAt(one, t))));
const rawAt = (shot, t) => lerp(shot.raw, shot.packed, gatherAt(shot.turn, t)) + shiftOf(shot.turn, t);
const rawBox = (shot, t) => timed(rawAt(shot, t), shot.wide, ROWS.raw, t);

const ZOOM = RAW_SPAN / spans[0] > 1.02 && step('粗剪', 'zoom', .95, .5, `放大時間軸，留下的共 ${nearly(shots.some(({ about }) => about))}${clockOf(keptSoFar)}`, { needs: turns.map(turn => [turn.ready, 1]), play: s => {
  const slider = t => EDITOR.zoomGrip(zoomAt(t)), by = cause('zoom', 'timeline', s.a, s.t1, slider);
  lit(t => { const [x, y] = slider(t); return grown({ x, y, w: 0, h: 0 }, 6); }, s.a, s.t1, by, { plain: true });
  lit(t => hullOf(shots.map(shot => (t < joinedAt(shot) ? rawBox(shot, t) : laneBox(shot, t)))), s.a, s.t1, by);
} });

const ALONE_LAY = ALONE && step('粗剪', 'lay', 1.3, .7, `整支影片放上時間軸　長 ${clockOf(film.seconds)}`, { press: 'lay', needs: [hasLanded(SOURCES[0])], show: () => ({ shot: shots[0], f: 0 }), play: s => {
  const [cell] = cells, home = timed(0, film.seconds, ROWS.lanes[0], 0);
  s.land = s.at(.62);
  s.boxAt = t => { const u = ease(between(t, s.a, s.land)); return { ...home, x: lerp(cell.x, home.x, u), y: lerp(cell.y, home.y, u) }; };
  lit(s.boxAt, s.a, s.t1, cause('lay', SOURCES[0].name, s.a, s.at(.68), onBox(s.boxAt, 60 / AXIS.w, .5)));
} });
if (ALONE) {
  const [row] = ROWS.lanes, cuts = shots.slice(1), foundAt = shot => .05 + .87 * shot.at / film.seconds;
  const find = cuts.length && step('粗剪', 'find', 2.6, .9, `由畫面變化推算出 ${cuts.length} 個切點`, { needs: [[ALONE_LAY, .64]], show: t => momentOf(film.seconds * find.front(t)), play: s => {
    s.front = t => between(t, s.at(.05), s.at(.92)) * .9999;
    const beam = t => ({ ...row, x: xOf(film.seconds * s.front(t)), w: 0 });
    cuts.forEach(shot => { shot.marked = s.at(foundAt(shot)); });
    lit(t => grown(beam(t), 3), s.a, s.t1, cause('find', 'film', s.a, s.at(.93), t => { const { x, y, h } = beam(t); return [x, y + h * (.5 + .3 * Math.sin(t * 7))]; }), { beam: true });
  } });
  chunks(cuts, MOST).reduce((before, mine) => {
    const [first, last] = [mine[0].n - 1, mine.at(-1).n - 1], one = step('粗剪', 'blade', 1, .6, `第 ${first === last ? first : `${first} 到 ${last}`} 個切點　切在 ${mine.length > 3 ? `${clockOf(mine[0].at)} 到 ${clockOf(mine.at(-1).at)}` : mine.map(({ at }) => clockOf(at)).join('、')}`,
      { press: 'split', pick: true, needs: [[find, foundAt(mine.at(-1)) + .02], ...(before ? [[before, .6]] : [])], show: t => ({ shot: mine[Math.min(mine.length - 1, Math.floor(between(t, one.a, one.over(1)) * mine.length))], f: 0 }), play: s => {
        mine.forEach((shot, i) => { shot.joined = s.at(.3 + .45 * i / mine.length); });
        const cutBox = shot => t => timed(shot.at, 0, row, t), by = cause('blade', `cut ${first}`, s.a, mine.at(-1).joined + .06, tour([[s.a, onBox(cutBox(mine[0]), 0, .75)], ...sampled(mine, 6).flatMap(shot => [[shot.joined - .06, onBox(cutBox(shot), 0, .1)], [shot.joined + .05, onBox(cutBox(shot), 0, .85)]])]));
        mine.forEach(shot => lit(t => grown(cutBox(shot)(t), 5), s.a, s.t1, by, { cut: shot.joined }));
        lit(t => hullOf(mine.map(shot => grown(cutBox(shot)(t), 5))), s.a, s.t1, by, { plain: true });
      } });
    mine.forEach(shot => { shot.cutting = one; });
    return one;
  }, null);
}

groups.forEach((group, k) => {
  const { shots: mine, runs: own } = group, places = mine.map(({ n }) => stages[0][n - 1]), long = sum(places.map(one => one.long)), lands = `${nearly(shots.slice(0, mine[0].n - 1).some(({ about }) => about))}${clockOf(places[0].at)}`;
  group.dense = crowded(long, own.length);
  group.step = step('拼接', 'join', 1.1, .68, `${numbered(mine)}鏡頭　${nearly(mine.some(({ about }) => about))}${long.toFixed(2)} 秒　接到 ${lands}`, { press: 'join', pick: true, needs: [...[...new Set(mine.map(({ turn }) => turn))].map(turn => [turn.ready, 1]), ...(k ? [[groups[k - 1].step, .43]] : [])], play: s => {
    s.land = s.at(.42);
    const carried = own[Math.floor(own.length / 2)], box = t => runBox(carried, t), by = cause('join', `shot ${mine[0].n}`, s.a, s.at(.47), onBox(box, clamp(26 / box(s.land).w, .3, .5), .55));
    own.forEach(run => lit(t => runBox(run, t), s.t0, s.t1, by, { plain: group.dense }));
    if (group.dense) lit(t => hullOf(own.map(run => runBox(run, t))), s.land, s.t1, by);
  }, show: t => {
    if (t < group.step.land) return k ? groups[k - 1].step.show(Infinity) : { shot: mine[0], f: 0 };
    const into = between(t, group.step.land, group.step.over(1)) * long * .999, i = places.findLastIndex(({ at }) => at - places[0].at <= into);
    return { shot: mine[i], f: clamp((into - places[i].at + places[0].at) / places[i].long, 0, .999) };
  } });
});
const joinedAt = shot => (ALONE ? shot.joined ?? ALONE_LAY.land : shot.group.step.land);
// A block of shots on its way from where it was cut to its place in the film.
function shotBox(shot, t) {
  const { a, land } = shot.group.step, u = ease(between(t, a, land)), home = laneBox(shot, t), start = rawBox(shot, t);
  return u < 1 ? { ...mix(start, home, u), y: lerp(start.y, home.y, u) - Math.sin(Math.PI * u) * 20 } : home;
}
const runBox = (run, t) => hullOf([run[0], run.at(-1)].map(shot => shotBox(shot, t)));

const levelAt = (track, second) => track.wave[clamp(Math.floor(second / film.seconds * track.wave.length), 0, track.wave.length - 1)];
const waveOf = k => framesOf(ROWS.sounds[k], bandOf(ROWS.sounds[k]) && 12);
// The body of a pointer hangs below its tip, and the status line must stay free.
const onWave = (k, second, t) => { const { x, y, h } = timed(second, 0, waveOf(k), t); return [x, Math.min(y + h * (1 - levelAt(tracks[k], second)), EDITOR.end - 38)]; };
const soundNames = tracks.map(({ file }, k) => (file ? `聲音 ${k + 1}` : tracks[0].file ? '影片裡的其他聲音' : '影片的聲音'));
// A shorter silence belongs to the sound.
const PAUSE = 1;
tracks.forEach((track, k) => {
  const { wave } = track, one = film.seconds / wave.length, from = Math.max(0, wave.findIndex(level => level > 0)) * one, to = (wave.findLastIndex(level => level > 0) + 1) * one;
  const loud = range(wave.length).filter(i => wave[i] > 0), parts = loud.flatMap((i, n) => (n && (i - loud[n - 1]) * one < PAUSE ? [] : [{ from: i * one }]));
  parts.forEach((part, n) => { part.to = (loud.findLast(i => i * one < (parts[n + 1]?.from ?? Infinity)) + 1) * one; });
  Object.assign(track, { from, to, parts });
  track.step = step('聲音', 'sound', clamp(5 * (to - from) / film.seconds, 1.8, Math.min(5, 1.8 + shots.length * .4)), .85, `${soundNames[k]}　鋪在 ${listed(parts, part => `${clockOf(part.from)} 到 ${clockOf(part.to)}`)}　畫出波形`, { press: 'audio', needs: [k ? [tracks[k - 1].step, .6] : ALONE ? [ALONE_LAY, .64] : [groups[0].step, .43]], play: s => {
    s.front = t => lerp(from, to, between(t, s.at(.06), s.at(.95)));
    const by = cause('sound', soundNames[k], s.a, s.at(.96), t => onWave(k, Math.min(s.front(t), to - one / 2), t));
    lit(t => timed(from, to - from, ROWS.sounds[k], t), s.a, s.t1, by, { plain: true });
    lit(t => { const { x, y, h } = timed(s.front(t), 0, ROWS.sounds[k], t); return { x: x - 2, y, w: 4, h }; }, s.at(.06), s.at(.95), by, { beam: true });
  } });
});

const speedOf = ({ rate, about, back }) => `${nearly(about)}${about ? +rate.toFixed(1) : +rate.toFixed(2)} 倍速${back ? '、倒轉' : ''}`;
// A change of speed pushes everything behind it, so the picture must be whole.
paces.forEach((mine, k) => {
  const [first] = mine, alike = mine.every(shot => speedOf(shot) === speedOf(first)), before = sum(mine.map(({ wide }) => wide)), after = sum(mine.map(({ long }) => long)), roughly = nearly(mine.some(({ about }) => about));
  const one = step('調整', 'speed', 1.7, 1.2, `${numbered(mine)}鏡頭　${alike ? `調成 ${speedOf(first)}` : '調整速度'}　${Math.abs(before - after) < .005 ? `${after.toFixed(2)} 秒` : `${roughly}${before.toFixed(2)} 秒 → ${after.toFixed(2)} 秒`}`,
    { press: 'speed', pick: true, needs: [[k ? paces[k - 1].pace : groups.at(-1).step, 1], ...(ZOOM ? [[ZOOM, 1]] : [])], show: t => { const u = between(t, one.a, one.over(1)) * mine.length, i = Math.min(mine.length - 1, Math.floor(u)); return { shot: mine[i], f: Math.min(.999, u - i) }; }, play: s => {
      [s.begin, s.settled] = [s.at(.2), s.at(.55)];
      mine.forEach(shot => { shot.paced = s.settled; });
      const hands = sampled(mine, 2).map(shot => {
        // Where the end of a shot stays in its place there is nothing to pull, so the pointer runs the shot through to its start.
        const box = t => laneBox(shot, t), stays = Math.abs(shot.wide - shot.long) * AXIS.w / film.seconds < 12;
        return [shot, cause('speed', `shot ${shot.n}`, s.a, s.at(.62), tour([[s.a, onBox(box, .7, .4)], [s.begin, onBox(box, .98, stays ? .2 : .6)], [s.settled, onBox(box, stays ? .04 : .98, stays ? .85 : .6)], [s.at(.62), onBox(box, stays ? .12 : .8, .7)]]))];
      });
      mine.forEach(shot => lit(t => laneBox(shot, t), s.a, s.t1, hands.find(([own]) => own === shot)?.[1] ?? hands[0][1]));
    } });
  mine.pace = one;
});
const paceAt = t => paces.findLastIndex(({ pace }) => t >= pace.begin);
const pacing = (n, t) => ease(between(t, paces[n].pace.begin, paces[n].pace.settled));
function placeOf(shot, t) {
  const n = paceAt(t), i = shot.n - 1;
  if (n < 0) return stages[0][i];
  const u = pacing(n, t), a = stages[n][i], b = stages[n + 1][i];
  return { at: lerp(a.at, b.at, u), long: lerp(a.long, b.long, u) };
}
const laneBox = (shot, t) => { const { at, long } = placeOf(shot, t); return timed(at, long, ROWS.lanes[shot.lane], t); };
function spanAt(t) {
  const n = paceAt(t);
  if (n >= 0) return lerp(spans[n], spans[n + 1], pacing(n, t));
  const far = ALONE ? film.seconds : RAW_SPAN;
  return ZOOM ? far * (spans[0] / far) ** ease(between(t, ZOOM.a, ZOOM.t1)) : far;
}
const zoomAt = t => clamp(.7 - .22 * Math.log2(spanAt(t) / film.seconds), .1, .9);
// What must stand before something can be put over the film from its start to `second`: those shots, at their own times.
function coveredTo(second) {
  const under = shots.filter(({ at }) => at < second), changed = paces.filter(mine => mine.some(shot => under.includes(shot)));
  return [ALONE ? [under.at(-1).cutting ?? ALONE_LAY, 1] : [under.at(-1).group.step, .43], ...changed.map(({ pace }) => [pace, .6])];
}

chunks(extras, 4).forEach((mine, k) => {
  const boxOf = extra => t => dropped(timed(extra.at, extra.end - extra.at, ROWS.lanes[Math.min(extra.lane, 2)], t), extra.step, t);
  const one = step('調整', 'overlay', 1.3, .7, `${mine.length > 1 ? `${mine.length} 個圖層` : '圖層'}　蓋在 ${listed(mine, ({ at, end }) => `${clockOf(at)} 到 ${clockOf(end)}`, 2).replace(/^\d+ 段：/, '')}`, { press: 'join', needs: coveredTo(Math.min(film.seconds, Math.max(...mine.map(({ end }) => end)))), show: t => momentOf(lerp(mine[0].at, Math.min(mine[0].end, film.seconds), between(t, one.a, one.over(1)) * .99)), play: s => {
    s.land = s.at(.45);
    mine.forEach(extra => { extra.step = s; });
    const hands = sampled(mine, 2).map((extra, i) => cause('overlay', `layer ${k} ${extras.indexOf(extra)}`, s.a, s.at(.7 + i * .1), t => onBox(boxOf(extra), lerp(.3, .75, ease(between(t, s.a, s.t1))), .5)(t)));
    mine.forEach((extra, i) => lit(boxOf(extra), s.a, s.t1, hands[i] ?? hands[0]));
  } });
});
const dropped = (box, s, t) => ({ ...box, y: box.y - 12 * (1 - easeOut(between(t, s.a, s.land))) });

const BEAT = beats.length > 0 && tracks.length > 0 && step('調整', 'beat', 2.4, 1.1, `${shots.length - 1} 個切點裡，有 ${beats.length} 個正好落在聲音的重音上`, { needs: [...coveredTo(film.seconds), ...tracks.map(track => [track.step, 1]), ...(ALONE ? [] : [[groups.at(-1).step, 1]])], show: t => momentOf(film.seconds * BEAT.front(t)), play: s => {
  s.front = t => between(t, s.at(.05), s.at(.92)) * .9999;
  const [filmRow] = ROWS.lanes, beam = t => ({ x: xOf(film.seconds * s.front(t)), y: filmRow.y, w: 0, h: ROWS.sounds[0].y + ROWS.sounds[0].h - filmRow.y });
  lit(t => grown(beam(t), 3), s.a, s.t1, cause('beat', 'film', s.a, s.at(.93), t => { const { x, y } = beam(t); return [x, y + filmRow.h + 2]; }), { beam: true });
} });

chunks(subtitles, MOST).reduce((before, mine) => {
  const boxOf = ({ at, end, step: s }) => t => dropped(timed(at, end - at, ROWS.text, t), s, t);
  const one = step('字幕', 'caption', 1.1, .72, `字幕${mine.length > 1 ? ` ${mine.length} 句` : ''}　${mine[0].text}`, { press: 'caption', text: mine.at(-1), needs: [...coveredTo(Math.max(...mine.map(({ end }) => end))), ...(before ? [[before, .4]] : [])], show: t => momentOf(lerp(mine[0].at, mine[0].end, between(t, one.a, one.over(1)) * .99)), play: s => {
    s.land = s.at(.35);
    mine.forEach(subtitle => { subtitle.step = s; });
    const lines = sampled(mine, 3), by = cause('caption', `subtitle ${subtitles.indexOf(mine[0])}`, s.a, s.at(.9), tour([[s.a, onBox(boxOf(lines[0]), .02, .7)], ...lines.map((line, i) => [s.at(.9 * (i + 1) / lines.length), onBox(boxOf(line), .98, .7)])]));
    mine.forEach(subtitle => lit(boxOf(subtitle), s.a, s.t1, by));
    lit(t => hullOf(mine.map(subtitle => boxOf(subtitle)(t))), s.a, s.t1, by, { plain: true });
  } });
  return one;
}, null);

// ---- The clock: the operation that has been ready longest starts next. A long list goes faster.
const OPEN = 3, LONGEST = 40;
function schedule(haste) {
  const waiting = new Set(steps), now = { tab: EDITOR.steps.media.tab };
  let clock = OPEN;
  steps.forEach(s => { s.t0 = undefined; });
  while (waiting.size) {
    const [{ s, from }] = [...waiting].filter(({ needs }) => needs.every(([one]) => one.t0 !== undefined)).map(s => { const ready = Math.max(0, ...s.needs.map(([one, u]) => one.at(u))); return { s, ready, from: Math.max(clock, ready) }; }).sort((a, b) => a.from - b.from || a.ready - b.ready);
    const wants = EDITOR.steps[s.press] ?? {}, clicks = ['tab', 'tool', 'button'].filter(kind => wants[kind] && wants[kind] !== now[kind]).map(kind => ({ [kind]: wants[kind], at: EDITOR.spot(wants[kind]) }));
    Object.assign(now, wants, { button: null });
    const a = from + .06 + clicks.length * .2, t1 = a + s.seconds * haste;
    Object.assign(s, { t0: from, a, t1, clicks, until: Infinity, at: u => lerp(a, t1, u), over: u => lerp(a, Math.min(t1, s.until - .03), u) });
    waiting.delete(s);
    clock = a + s.lead * haste;
  }
  steps.sort((a, b) => a.t0 - b.t0).forEach((s, i) => { if (steps[i + 1]) s.until = steps[i + 1].t0; });
  return Math.max(...steps.map(({ t1 }) => t1)) - OPEN;
}
const LONG = schedule(1);
if (LONG > LONGEST) schedule(LONGEST / LONG);
function click(one, t0, job = one.tab ? 'tab' : 'tool') {
  presses.push({ t0, t1: t0 + .18, ...one });
  cause(job, one.button ?? one.tab ?? one.tool, t0, t0 + .18, () => one.at);
}
const CLICKER = { import: 'import', mark: 'in', speed: 'speed' };
steps.forEach(s => { s.clicks.forEach((one, i) => click(one, s.t0 + .03 + i * .2, one.button && CLICKER[s.kind])); s.play(s); });

// Playing takes nine seconds at most.
const WORKED = Math.max(...steps.map(({ t1 }) => t1)), PLAY = WORKED + .15, PLAYED = PLAY + 1.5, PLAY_LONG = Math.min(9, film.seconds), SPEED = film.seconds / PLAY_LONG, EXPORT = PLAYED + PLAY_LONG + .35, FINISH = EXPORT + 2.6, TOTAL = FINISH + 5.6;
const widened = t => ease(between(t, PLAY + .05, PLAY + .95));
const borderAt = t => ({ x: 380, y: EDITOR.low - 6 + EDITOR.drop * widened(t), w: 520, h: 8 });
[.08, .92].forEach(across => lit(borderAt, PLAY, PLAY + 1, cause('border', 'border', PLAY, PLAY + 1, onBox(borderAt, across, .5)), { plain: true }));
click({ button: '播放', at: EDITOR.playAt(EDITOR.player(1)) }, PLAYED - .2, 'play');
click({ button: '匯出', at: EDITOR.spot('匯出') }, EXPORT + .05, 'export');
// The export window: the film's own size, frame rate and length; its bar tells no number.
const DIALOG = { x: 440, y: 212, w: 400, h: 252 }, GO = { x: DIALOG.x + DIALOG.w - 96, y: DIALOG.y + DIALOG.h - 42, w: 80, h: 28 }, BAR = { x: DIALOG.x + 24, y: DIALOG.y + 178, w: DIALOG.w - 48, h: 8 };
const written = t => between(t, EXPORT + .95, FINISH - .3);
lit(() => GO, EXPORT + .55, EXPORT + .8, cause('export', 'button', EXPORT + .55, EXPORT + .8, () => [GO.x + 44, GO.y + 16]), { plain: true });
lit(() => BAR, EXPORT + 1.05, FINISH - .1, cause('export', 'file', EXPORT + 1.05, FINISH - .1, t => [BAR.x + BAR.w * written(t), BAR.y + BAR.h]), { plain: true });

const ACTS = [...new Set(steps.map(({ act }) => act))].map(name => { const own = steps.filter(({ act }) => act === name); return { name, own, t0: own[0].t0, t1: Math.max(...own.map(({ t1 }) => t1)) }; }).concat({ name: '輸出', own: [{ t0: PLAY, t1: FINISH }], t0: PLAY, t1: FINISH });

// ---- What the window tells at a moment: that of the operation in front, the last one that started. `f` is how far into a shot the playhead stands.
const stepAt = t => (t >= PLAY ? null : steps.findLast(({ t0 }) => t >= t0) ?? null);
const momentOf = second => { const shot = shotAt(second); return { shot, f: clamp((second - shot.at) / shot.long, 0, .9999) }; };
const turned = (shot, t) => !shot.back || t >= shot.paced;
function momentAt(t) {
  if (t >= PLAYED) return momentOf(Math.min(film.seconds - .001, (t - PLAYED) * SPEED));
  if (t >= PLAY) return momentOf(0);
  const s = steps.findLast(({ show, t0 }) => show && t >= t0);
  return s ? s.show(t) : null;
}
// The second of the film whose picture is shown; until it is reversed a reversed shot still runs as its clip does.
const secondAt = t => { const now = momentAt(t); return now && (turned(now.shot, t) ? now.shot.at + now.f * now.shot.long : now.shot.end - Math.max(.001, now.f * now.shot.long)); };
// Until a clip has landed the playhead waits behind what is kept, where it will be put in.
const waits = t => stepAt(t)?.kind === 'lay' && t < stepAt(t).land;
const kept = t => shots.filter(shot => shot.turn && t >= (shot.turn.drop?.shut ?? shot.turn.lay.t1)).sort((a, b) => a.packed - b.packed).at(-1);
function headAt(t) {
  const now = momentAt(t);
  if (!now) return 0;
  if (waits(t)) return ALONE ? 0 : stepAt(t).turn.before + shiftOf(stepAt(t).turn, t);
  const { shot, f } = now, { at, long } = ALONE || t >= joinedAt(shot) ? placeOf(shot, t) : { at: rawAt(shot, t), long: shot.wide };
  return at + f * long;
}
// Lengths change only when an operation is done; nothing in between is told.
const mainEnd = t => { const last = shots.findLast(shot => t >= joinedAt(shot)), n = paces.findLastIndex(({ pace }) => t >= pace.settled) + 1; return ALONE ? (t >= ALONE_LAY.land ? film.seconds : 0) : last ? stages[n][last.n - 1].at + stages[n][last.n - 1].long : 0; };
function endAt(t) {
  const whole = ({ drop }) => drop && t < drop.shut;
  const waiting = turns.filter(({ lay }) => t >= lay.land).map((turn, k) => { const left = turn.shots.filter(shot => t < joinedAt(shot)); return left.length ? sum(turns.slice(0, k).filter(whole).map(({ freed }) => freed)) + (whole(turn) ? turn.end : Math.max(...left.map(shot => shot.packed + shot.wide))) : 0; });
  return Math.max(0, ...waiting, mainEnd(t), ...tracks.filter(track => t >= track.step.a).map(({ to }) => to));
}
const placed = mine => (mine.every(({ place }) => JSON.stringify(place) === JSON.stringify(mine[0].place)) ? mine[0].place : undefined);
function clipFacts(shot, t) {
  const done = !shot.sped || t >= shot.paced, { at, long } = ALONE ? shot : stages[paces.findLastIndex(({ pace }) => t >= pace.settled) + 1][shot.n - 1];
  return { name: shot.source.name, n: shot.n, at, long, from: shot.from, rate: done ? shot.rate : 1, back: done && shot.back, about: done && shot.about, vague: shot.about, rough: shot.about && !done, open: shot.source === UNKNOWN, place: shot.place, whole: shot.source.seconds };
}
// What is selected on the timeline: the whole clip until it is cut, the part, the shot, the text.
function selectedAt(t) {
  const s = stepAt(t);
  if (!s) return null;
  if (s.turn) { const { shot } = momentAt(t), { source } = shot; return s.kind === 'drop' || s.kind === 'blade' && t >= s.turn.cutAt.at(-1) ? { ...clipFacts(shot, t), at: rawAt(shot, t) } : { name: source.name, at: 0, long: source.seconds, from: 0, rate: 1, open: source === UNKNOWN, place: placed(s.turn.shots), whole: source.seconds }; }
  if (s.kind === 'caption' && t >= s.land) return { name: '字幕', text: s.text.text, at: s.text.at, long: s.text.end - s.text.at };
  if (s.kind === 'join' && t < groups[0].step.land) return null;
  return s.pick ? clipFacts(momentAt(t).shot, t) : null;
}
// The clip in the preview with the in and out points set so far.
function previewAt(t) {
  const s = stepAt(t);
  if (s === ALONE_LAY && ALONE) return { name: SOURCES[0].name, second: 0, at: 0, whole: film.seconds, points: [] };
  if (!s?.turn) return null;
  const { shot, f } = momentAt(t), at = shot.from + f * shot.wide;
  return { name: shot.source.name, second: secondAt(t), at, whole: shot.source.seconds, points: s.turn.shots.filter(one => one.source === shot.source && t >= one.marked).map(({ from, to }) => [from, to]) };
}
const listBox = i => ({ x: EDITOR.bin.x, y: EDITOR.bin.y + i * 32, w: EDITOR.bin.w, h: 27 });
function listAt(t, tab = litAt(t).tab) {
  const list = tab === '音訊' ? tracks.map(({ step, wave }, k) => ({ name: soundNames[k], step, wave })) : tab === '字幕' ? subtitles.map(({ text, at, step }) => ({ name: text, note: clockOf(at), step })) : null;
  return list && list.filter(({ step }) => t >= step.a).slice(-Math.floor(EDITOR.bin.h / 32));
}
const litAt = t => ({ tab: presses.findLast(one => one.tab && one.t0 <= t)?.tab ?? EDITOR.steps.media.tab, tool: presses.findLast(one => one.tool && one.t0 <= t)?.tool, pressed: (now => now?.button ?? now?.tab ?? now?.tool)(presses.findLast(one => one.t0 <= t && t < one.t1)) });
function factsAt(t) {
  const said = subtitles.filter(({ step }) => t >= step.land).length;
  return { shots: shots.filter(shot => t >= joinedAt(shot)).length, seconds: mainEnd(t), subtitles: said === subtitles.length ? FILM.said : said };
}
