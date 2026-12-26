// The crew that builds the page.
const JOBS = { write: '寫內容', rules: '寫排版', style: '寫樣式', proof: '校對', pull: '拉版面', paint: '上色', swatch: '收色票', place: '放圖', measure: '量間距', align: '對齊', check: '檢查', compare: '對照', scroll: '捲動', tick: '勾進度', save: '存檔', narrow: '試寬度', live: '上線' };
// Colours by job, so that those who meet in one place can be told apart; a second one of a job wears the next but one.
const DRESS = { write: 0, rules: 1, style: 3, proof: 5, pull: 1, paint: 5, swatch: 0, place: 1, measure: 2, align: 3, check: 4, compare: 3, scroll: 0, tick: 5, save: 4, narrow: 1, live: 1 };
const INNER = { x: WINDOW.x + 8, y: WINDOW.y + 8, w: WINDOW.w - 20, h: 648 - WINDOW.y - 8 }, FIELD = { x: 4, y: TOP + 2, w: 1256, h: 620 }, AWAY = 1.7;
const pinned = (x, y) => t => bounded([WINDOW.x + x * SCALE, WINDOW.y + (y - topAt(t)) * SCALE], INNER);
const still = spot => () => spot;

// ---- What the page needs: a step lands when the one who brings it about lets go.
// A pointer follows what it types a little behind, line by line.
function caretPath({ view, w0, w1 }) {
  const spots = range(Math.ceil((w1 - w0) / .05) + 1).map(i => viewAt(view, Math.min(w1, w0 + i * .05)).caret);
  const calm = spots.map((_, i) => { const last = spots.slice(Math.max(0, i - 6), i + 1); return [0, 1].map(side => last.reduce((sum, spot) => sum + spot[side], 0) / last.length + 4); });
  return t => { const at = clamp((t - w0) / .05, 0, calm.length - 1), i = Math.min(calm.length - 2, Math.floor(at)); return calm.length < 2 ? calm[0] : [0, 1].map(side => lerp(calm[i][side], calm[i + 1][side], at - i)); };
}
WRITING.forEach(one => hire({ html: 'write', css: one.step.stage === 'look' ? 'style' : 'rules' }[one.kind], { place: one.kind, thing: `${one.kind} ${one.step.k}`, t0: one.w0, t1: one.w1, at: caretPath(one) }));

steps.forEach(step => {
  const { k, stage, hit, box: [x, y, w, h], n } = step, writing = WRITING.find(one => one.step === step && (one.kind === 'html') === (stage === 'markup')), t0 = hit - Math.min(.6, PACE * .8);
  const top = Math.max(y, topAt(hit)), end = Math.min(y + h, topAt(hit) + SEEN - 90);
  if (stage === 'layout' || !writing && stage !== 'pictures') {
    // An edge or the corner is drawn to where the real layout has it.
    const [across, down] = [[.6, 1], [1, .55], [1, 1], [.3, 1]][n % 4], to = [x + w * across, lerp(top, end, down)], from = [to[0] - (across === 1 ? 210 : 40), to[1] - (down === 1 ? Math.min(150, h * .5 + 40) : 30)];
    drag('pull', { place: 'preview', thing: `part ${k}`, t0, t1: hit, from: pinned(...from), to: pinned(...to), frame: { x, y, w, h, across, down } });
  } else if (writing?.pick) {
    const here = samplesIn(3, writing.picked), chosen = here.find(({ line, said }) => line === writing.pick.line && writing.pick.said.includes(said)) ?? here[0];
    drag('paint', { place: 'preview', thing: `part ${k}`, t0: writing.picked, t1: hit, from: still([chosen.x, chosen.y]), to: pinned(x + w * (n % 2 ? .93 : .08), lerp(top, end, .4 + noise(n) * .45)), bend: n % 2 ? -.08 : -.2, carries: { colour: chosen.colour, said: chosen.said } });
  }
});
PICTURES.forEach(({ step, shot, hit, i }) => {
  const from = middle(shelfAt(i)), t0 = Math.max(START, hit - .75 - noise(i + 4) * .35);
  drag('place', { place: 'preview', thing: `picture ${i}`, t0, t1: hit, from: still(from), to: t => { const { x, y, w, h } = onScreen(shot, t); return bounded([x + w * .5, y + h * .55], INNER); }, bend: [-.22, .1, .26, -.08][i % 4], picture: shot });
});
camera.forEach(({ t0, t1 }, i) => {
  // No hand drags along a ruler.
  const sway = t => 11 * Math.sin(Math.PI * between(t, t0, t1));
  const bar = t => { const { x, y, w, h } = barAt(t); return [x + w / 2 - sway(t), y + h * .5]; }, frame = t => { const { x, y, w, h } = frameOnMap(t); return [x + w * .7 - sway(t), y + h * .5]; };
  hire('scroll', { place: i % 2 ? 'preview' : 'map', thing: 'camera', t0, t1, at: i % 2 ? bar : frame });
});

// ---- What a crew does all the while.
const TICKED = LISTED.map(({ hit }) => hit + .24);
LISTED.forEach((_, i) => {
  const y = rowAt(i), t1 = TICKED[i];
  // The arm of a tick: down, then up to the right.
  hire('tick', { place: 'steps', thing: `step ${i}`, t0: t1 - .16, t1, at: t => { const u = between(t, t1 - .16, t1); return u < .4 ? [SIDE.x + 10 + u * 8, y + u * 10] : [SIDE.x + 13 + (u - .4) * 14, y + 4 - (u - .4) * 14]; } });
});
// A file is saved once something has been typed in it since the last time.
const typedBetween = (kind, a, b) => WRITING.some(one => one.kind === kind && one.w0 < b && one.w1 > a), SAVES = [];
for (let t = START + .9, turn = 0; t < ONLINE - .4;) {
  const since = kind => SAVES.findLast(one => one.kind === kind)?.t ?? 0, kind = [['html', 'css'], ['css', 'html']][turn % 2].find(one => typedBetween(one, since(one), t));
  if (kind) { SAVES.push({ kind, t }); turn = kind === 'html' ? 1 : 0; const { x, y } = TABS[kind]; hire('save', { place: kind, thing: `file ${kind}`, t0: t - .1, t1: t, at: still([x, y + 2]) }); }
  t += kind ? .85 + noise(t) * .4 : .1;
}
const unsavedAt = t => ['html', 'css'].filter(kind => typedBetween(kind, SAVES.findLast(one => one.kind === kind && one.t <= t)?.t ?? 0, t));
// Every colour that has been written goes to the palette once.
const SWATCHES = [];
for (let t = START + .4; t < BUILT - .7 && SWATCHES.length < PALETTE.most; t += .1) {
  const fresh = [3, 2].flatMap(view => samplesIn(view, t)).find(({ colour }) => !SWATCHES.some(one => one.colour === colour));
  if (!fresh) continue;
  const slot = swatchAt(SWATCHES.length), t1 = t + .5;
  drag('swatch', { place: 'tray', thing: `colour ${SWATCHES.length}`, t0: t, t1, from: still([fresh.x, fresh.y]), to: still([slot.x + 34, slot.y + 11]), bend: .1, carries: { colour: fresh.colour, said: fresh.said } });
  SWATCHES.push({ colour: fresh.colour, t: t1 });
  t = t1 + .25 + noise(t) * .15;
}

// ---- What is looked after on the page while it grows: true sizes, true edges, true boxes.
const parts = t => STATES[stateAt(t)].boxes.flatMap((box, k) => (box && box[3] > 20 ? [{ k, x: box[0], y: box[1], w: box[2], h: box[3] }] : [])), seenAt = (y, t) => y > topAt(t) + 25 && y < topAt(t) + SEEN - 120;
const same = (k, a, b) => String(boxAt(k, a)) === String(boxAt(k, b));
// The room a layout keeps, as long as the look of its part has not changed it, where it stands now.
const roomsAt = (t, till) => steps.filter(({ stage, hit, k }) => stage === 'layout' && hit < t && !steps.some(one => one.k === k && one.hit > hit && one.hit < till)).flatMap(({ k, state }) => {
  const now = boxAt(k, t), then = STATES[state].boxes[k];
  return now[2] !== then[2] || now[3] !== then[3] ? [] : STATES[state].room.map(([kind, x, y, w, h], i) => ({ key: `${kind} ${k}.${i}`, k, kind, x: x + now[0] - then[0], y: y + now[1] - then[1], w, h })).filter(({ w, h }) => Math.min(w, h) >= 12);
});
busy('measure', START + 1.3, BUILT - .8, .42, .3, (t, till) => {
  const spots = roomsAt(t, till).map(one => {
    const flat = one.h < one.w, share = .15 + noise(one.x + one.y * 3) * .7, a = flat ? [one.x + one.w * share, one.y] : [one.x, one.y + one.h * share], b = flat ? [a[0], one.y + one.h] : [one.x + one.w, a[1]];
    return { thing: one.key, worth: 60, a, b, size: { kind: one.kind, px: flat ? one.h : one.w, part: one.k }, area: one };
  });
  const whole = parts(t).filter(({ k }) => same(k, t, till)).flatMap(({ k, x, y, w, h }) => [
    { thing: `part ${k} h`, a: [x + w * (k % 2 ? .03 : .965), y], b: [x + w * (k % 2 ? .03 : .965), y + h], size: { kind: 'part', px: h, part: k } }, { thing: `part ${k} w`, a: [x, y + h - 16], b: [x + w, y + h - 16], size: { kind: 'part', px: w, part: k }, worth: -90 }]);
  return [...spots, ...whole].filter(({ a, b }) => [a, b].every(([, y]) => seenAt(y, t) && seenAt(y, till))).map(({ a, b, ...one }) => ({ ...one, from: pinned(...a), to: pinned(...b), a, b }));
});
busy('align', START + 1.7, BUILT - .8, .5, .25, (t, till) => parts(t).filter(({ k }) => same(k, t, till)).flatMap(({ k, x, y, w, h }) => {
  const inner = roomsAt(t, till).filter(one => one.k === k && one.kind === 'padding').flatMap(one => [one.x, one.x + one.w]), shots = PICTURES.filter(one => one.step.k === k && one.hit < t).flatMap(({ shot }) => [shot.x, shot.x + shot.w]);
  const upright = [...new Set([x, x + w, ...inner, ...shots])].filter(at => at > 20 && at < PAGE.w - 20).map(at => { const from = at > PAGE.w / 2 ? at - 260 : at + 260, high = clamp(y + h * noise(at + k), topAt(t) + 60, topAt(t) + SEEN - 140); return { thing: `x ${at}`, worth: 30, edge: { x: at }, from: pinned(from, high), to: pinned(at, high) }; });
  const level = [y, y + h].filter(at => seenAt(at, t) && seenAt(at, till)).map(at => { const across = PAGE.w * (.2 + noise(at + 5) * .6), from = at > topAt(t) + 340 ? at - 280 : at + 280; return { thing: `y ${at}`, edge: { y: at }, from: pinned(across, from), to: pinned(across, at) }; });
  return [...upright, ...level];
}));
busy('check', START + 1.5, BUILT - .7, .55, .3, (t, till) => parts(t).filter(({ k, y, h }) => same(k, t, till) && Math.min(y + h, topAt(t) + SEEN) - Math.max(y, topAt(t)) > 60).flatMap(({ k, x, y, w, h }) => {
  const low = Math.max(y, topAt(t)) + 14, high = Math.min(y + h, topAt(t) + SEEN - 100);
  return [{ thing: `part ${k}`, part: k, from: pinned(x + w * .56, low), to: pinned(x + w * .88, Math.min(high, low + 24)) }, { thing: `part ${k} `, part: k, from: pinned(x + w * .92, high), to: pinned(x + w * .66, Math.max(low, high - 90)) }];
}));
// What stands is compared with the whole on the small picture.
busy('compare', START + 1.4, ONLINE - .3, .45, .25, t => parts(t).map(one => ({ ...one, h: Math.min(one.h, HIGHEST - one.y) })).flatMap(({ k, x, y, w, h }) => [0, 1].map(side => {
  const at = (across, down) => still([MAP.x + (x + w * across) * SMALLER, MAP.y + (y + h * down) * SMALLER]);
  return { place: 'map', thing: `small ${k}${' '.repeat(side)}`, small: { x, y, w, h }, from: at(side ? .9 : .08, .15), to: at(side ? .3 : .7, .85) };
})));
// Once the last lines of a pane are typed, they are read again, by one for each file.
['html', 'css'].forEach(kind => {
  const done = VIEWS.flatMap((one, view) => { const last = one.kind === kind && WRITING.findLast(writing => writing.view === view); return last ? [{ view, from: last.w1 + (last.pick ? .8 : .4) }] : []; });
  for (let t = Math.min(...done.map(({ from }) => from)), i = 0; t < ONLINE - .5; t += .72 + noise(t) * .15, i++) {
    const ready = done.filter(({ from }) => from <= t), { view } = ready[i % ready.length], { seen } = viewAt(view, t), row = (i * 2 + Math.floor(i * 2 / seen.length) % 2) % seen.length, y = VIEWS[view].y + (row + .5) * ROW, end = CODE.x + GUTTER + RULER.measureText(seen[row].runs.map(({ said = '' }) => said).join('')).width;
    drag('proof', { place: kind, thing: `${kind} ${view} ${row}`, t0: t, t1: t + .48, from: still([CODE.x + GUTTER + 4, y + 3]), to: still([Math.max(CODE.x + 110, Math.min(end, CODE.w - 20)), y + 3]), line: { view, row } });
  }
});
// The narrow screen is tried by one while the others go on checking.
hire('narrow', { place: 'preview', thing: 'width', t0: DRAG.t0, t1: ONLINE - .35, at: t => { const { x, w } = previewAt(t); return [x + w, WINDOW.y + WINDOW.h * .5 + Math.sin(t * 5) * 9]; } });
hire('live', { place: 'bar', thing: 'Go Live', t0: ONLINE - .1, t1: ONLINE + .12, at: still([GO_LIVE.x + 20, GO_LIVE.y + 12]) });

loosen(START, BUILT);

// ---- Everybody in sight at a moment.
const tagOf = ({ job, i }, [x, y]) => { const w = JOBS[job].length * 11 + 12, left = x + 17 + w > 1276, up = y + 52 > BELOW; return { x: left ? x - w - 6 : x + 17, y: Math.min(up ? y - 20 : y + 24, BELOW - 18), w, h: 16 }; };
const crewAt = t => CREW.flatMap(one => {
  const { at, task, pressed, seen } = whereIs(one, t);
  return seen > 0 ? [{ who: one.i, job: JOBS[one.job], place: task.place ?? 'preview', thing: task.thing, x: at[0], y: at[1], pressed, seen, carries: task.carries ?? (task.picture && { picture: task.picture }) ?? null, size: task.size ?? null, tag: tagOf(one, at), one, task }] : [];
});
