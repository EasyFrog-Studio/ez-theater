// Draws the editing program at time t: the window, the clips in it, what the mice carry, the opening and the ending.
const THEME = SKINS[LOOK.night ? 'dark' : 'light'];
function still(v, set, i, { x, y, w, h }) {
  const sheet = set.images[Math.floor(i / (set.cols * set.rows))], place = i % (set.cols * set.rows), [sw, sh] = [set.w, set.h];
  const s = Math.max(w / sw, h / sh), [cw, ch] = [Math.min(sw, w / s), Math.min(sh, h / s)];
  if (w > 0 && h > 0) v.drawImage(sheet, place % set.cols * sw + (sw - cw) / 2, Math.floor(place / set.cols) * sh + (sh - ch) / 2, cw, ch, x, y, w, h);
}
// More shots than pictures: a shot is narrower than a line, so only pictures are drawn, each from where its shot starts.
const DENSE = shots.length > REEL.count;
function strip(v, { at, end, own }, box, backwards) {
  const count = Math.max(1, Math.round(box.w / (box.h * ASPECT)));
  range(count).forEach(i => { const part = (i + .5) / count; still(v, REEL, latestOf(own, lerp(at, end, backwards ? 1 - part : part)), { ...box, x: box.x + box.w * i / count, w: box.w / count }); });
}
function sourceStrip(v, source, box) {
  if (source.offline) { rect(v, '#7a2424', box.x, box.y, box.w, box.h); if (box.w > 60) words(v, '媒體離線', box.x + 8, box.y + box.h / 2, 11, '#ffd9d2', 'left', { weight: 600 }); return; }
  const count = Math.max(1, Math.round(box.w / (box.h * ASPECT)));
  range(count).forEach(i => still(v, source.set, source.stillOf(Math.floor((i + .5) / count * source.count)), { ...box, x: box.x + box.w * i / count, w: box.w / count + .5 }));
}
// A shot is named with the speed and length it has at the moment; while they change it has only its name.
function nameOf(shot, t = TOTAL) {
  const done = !shot.sped || t >= shot.paced, changing = !done && paces.some(({ pace }) => pace.settled === shot.paced && t >= pace.begin);
  if (changing) return shot.source.name;
  return `${shot.source.name}${done && shot.back ? '（倒轉）' : ''}${done && shot.sped && (shot.about || Math.abs(shot.rate - 1) > .001) ? ` [${nearly(shot.about)}${(shot.rate * 100).toFixed(0)}%]` : ''}　${nearly(shot.about && !done)}${timecodeOf(done ? shot.long : shot.wide)}`;
}
const shotStrip = (v, shot, box, t, band) => clipStrip(v, THEME, box, nameOf(shot, t), frames => (shot.own.length ? strip(v, shot, frames, !turned(shot, t)) : still(v, REEL, pictureAt(shot.at), frames)), band);

// Rows of the timeline that do not change any more are drawn once.
const rowPicture = (row, paint) => picture(AXIS.w, row.h, 1, c => { c.translate(-AXIS.x, -row.y); paint(c); });
const FILM_ROWS = { y: ROWS.lanes.at(-1).y, h: ROWS.lanes[0].y + ROWS.lanes[0].h - ROWS.lanes.at(-1).y };
const TIMELINE = {
  film: rowPicture(FILM_ROWS, c => {
    if (!DENSE) return shots.forEach(shot => shotStrip(c, shot, onAxis(shot.at, shot.end, ROWS.lanes[shot.lane]), TOTAL, bandOf(ROWS.lanes[shot.lane])));
    rect(c, THEME.clip, AXIS.x, ROWS.lanes[0].y, AXIS.w, ROWS.lanes[0].h);
    REEL.times.forEach((at, i) => { const x = i ? xOf(shotAt(at).at) : AXIS.x, end = i + 1 < REEL.count ? shotAt(REEL.times[i + 1]).at : film.seconds; strip(c, { at, end: at, own: [i] }, { x, ...PICTURES, w: xOf(end) - x + .5 }); });
  }),
  sounds: tracks.map((track, k) => rowPicture(ROWS.sounds[k], c => {
    const wave = waveOf(k), one = AXIS.w / track.wave.length;
    c.beginPath();
    c.moveTo(AXIS.x, wave.y + wave.h);
    track.wave.forEach((level, i) => { const top = wave.y + wave.h * (1 - level); c.lineTo(AXIS.x + i * one, top); c.lineTo(AXIS.x + (i + 1) * one, top); });
    c.lineTo(AXIS.x + AXIS.w, wave.y + wave.h);
    c.fillStyle = THEME.wave;
    c.fill();
  })),
};
const onAxis = (at, end, { y, h }) => ({ x: xOf(at), y, w: xOf(end) - xOf(at), h });
// The part of a row between two seconds of the film, where the timeline shows them now.
function part(v, layer, row, from, to, t) {
  const left = Math.round((xOf(from) - AXIS.x) * DENSITY), wide = Math.max(1, Math.round((xOf(to) - AXIS.x) * DENSITY) - left), tall = Math.ceil(row.h * DENSITY), scale = film.seconds / spanAt(t);
  v.drawImage(layer(), left, 0, wide, tall, AXIS.x + left / DENSITY * scale, row.y, wide / DENSITY * scale, tall / DENSITY);
}

function textClip(v, subtitle, at) {
  slab(v, at, THEME.text, 3);
  if (at.w > 24) words(v, subtitle.text, at.x + 5, at.y + at.h / 2 + .5, 11, THEME.textInk, 'left', { weight: 600, fit: at.w - 9 });
}
// The glow or paper of a look suits a picture; a long strip is only framed.
function drawCarried(v, at, tint, paint) {
  if (at.w > 14 && at.w < 320) return LOOK.carried(v, at, tint, paint);
  paint();
  v.strokeStyle = tintOf(tint);
  v.lineWidth = at.w > 14 ? 2 : 1;
  v.strokeRect(at.x, at.y, at.w, at.h);
}

const wholeClip = (v, source, box) => clipStrip(v, THEME, box, `${source.name}　${timecodeOf(source.seconds)}`, frames => sourceStrip(v, source, frames));
// The clips being cut: whole, with their in and out points, cut, without what is not used.
function drawTurn(v, turn, t) {
  const { lays: own, lay, drop } = turn, shift = shiftOf(turn, t), whole = (c, fall = 0) => own.forEach(({ source, at }) => { const box = timed(at + shift, source.seconds, ROWS.raw, t); wholeClip(c, source, { ...box, y: box.y + fall }); });
  if (t < lay.land) return;
  const apart = turn.blade ? turn.cutAt.at(-1) : turn.mark.t1;
  if (t < (drop ? drop.fall : apart)) whole(v);
  else if (drop && t < drop.fallen) {
    const u = between(t, drop.fall, drop.fallen), fall = u * u * 46;
    v.save();
    v.beginPath();
    turn.gaps.forEach(({ lay: { at }, from, to }) => { const { x, y, w, h } = timed(at + from + shift, to - from, ROWS.raw, t); v.rect(x, y + fall, w, h); });
    v.clip();
    v.globalAlpha = 1 - u;
    whole(v, fall);
    rect(v, '#ff3b4a66', AXIS.x, ROWS.raw.y, AXIS.w + AXIS.more, ROWS.raw.h * 2);
    v.restore();
  }
  turn.shots.forEach(shot => {
    if (t < shot.marked || shot.group.step.a <= t) return;
    const box = rawBox(shot, t);
    if (t >= apart) shotStrip(v, shot, box, t);
    else within(v, box, () => (shot.own.length ? strip(v, shot, { ...box, ...framesOf(ROWS.raw) }, !turned(shot, t)) : still(v, REEL, pictureAt(shot.at), { ...box, ...framesOf(ROWS.raw) })));
    if (t < (drop ? drop.fallen : apart)) [[box.x, 1], [box.x + box.w, -1]].forEach(([x, inward]) => { const { accent } = THEME; if (box.w < 8) return rect(v, accent, x - .4, box.y - 5, .8, box.h + 8); rect(v, accent, x - 1, box.y - 5, 2.5, box.h + 8); if (box.w < 14) return; rect(v, accent, inward > 0 ? x : x - 6, box.y - 5, 7, 2.5); rect(v, accent, inward > 0 ? x : x - 6, box.y + box.h + 1, 7, 2.5); });
  });
  turn.cuts.forEach((at, i) => { if (t >= turn.cutAt?.[i] && (!drop || t < drop.fall)) rect(v, THEME.back, timed(at + shift, 0, ROWS.raw, t).x - .75, ROWS.raw.y, 1.5, ROWS.raw.h); });
}

const aloneClip = (v, box) => clipStrip(v, THEME, box, `${SOURCES[0].name}　${timecodeOf(film.seconds)}`, frames => strip(v, { at: 0, end: film.seconds, own: range(REEL.count) }, frames));
function drawFilmRow(v, t) {
  const settled = !paces.length || t >= paces.at(-1).pace.settled, landed = shots.filter(shot => t >= joinedAt(shot)), last = landed.at(-1);
  if (ALONE) {
    if (t < ALONE_LAY.land) return;
    const box = ALONE_LAY.boxAt(t), from = last && landed.length > 1 ? last.at : 0;
    if (landed.length === shots.length && shots.length > 1) part(v, TIMELINE.film, FILM_ROWS, 0, film.seconds, t);
    else {
      if (from) part(v, TIMELINE.film, FILM_ROWS, 0, from, t);
      within(v, { ...box, x: xOf(from), w: xOf(film.seconds - from) - AXIS.x }, () => aloneClip(v, box));
    }
    shots.forEach(shot => { if (t >= shot.marked && t < shot.joined) sign(v, 'marker', xOf(shot.at), box.y - 2, 12, THEME.accent, true); });
    return;
  }
  if (settled && landed.length === shots.length) part(v, TIMELINE.film, FILM_ROWS, 0, film.seconds, t);
  else landed.forEach(shot => shotStrip(v, shot, laneBox(shot, t), t, bandOf(ROWS.lanes[shot.lane])));
  groups.forEach(({ step: { a, land }, runs, dense }) => {
    if (t >= a && t < land) runs.forEach(run => drawCarried(v, runBox(run, t), run[0].source.tint, () => run.forEach(shot => shotStrip(v, shot, shotBox(shot, t), t, shot.lane ? 0 : BAND))));
    if (!dense && t >= land && t < land + .4) runs.forEach(run => LOOK.land(v, runBox(run, t), (t - land) / .4, run[0].source.tint));
  });
}

function drawSounds(v, t) {
  tracks.forEach((track, k) => {
    const { step, from, parts } = track;
    if (t < step.a) return;
    const row = ROWS.sounds[k], boxes = parts.map(part => timed(part.from, part.to - part.from, row, t)), [box] = boxes;
    boxes.forEach(one => slab(v, one, THEME.sound, 3));
    if (step.front(t) > from) part(v, TIMELINE.sounds[k], row, from, step.front(t), t);
    if (bandOf(row)) words(v, soundNames[k], box.x + 5, row.y + 7, 10, THEME.soundInk, 'left', { weight: 600, fit: box.w - 8 });
  });
  if (BEAT && t >= BEAT.a) beats.forEach(at => {
    if (at > film.seconds * BEAT.front(t)) return;
    const x = xOf(at), { y, h } = ROWS.lanes[0], fresh = 1 - between(t, BEAT.t1, BEAT.t1 + .5);
    if (fresh > 0) line(v, [x, y], [x, ROWS.sounds[0].y + ROWS.sounds[0].h], THEME.select, 1.5, fresh);
    dot(v, [x, y + h + 2], 3.2, '#ffd23c');
  });
}

function drawRows(v, t) {
  const { x, w } = EDITOR.heads, left = x + w + 1, starts = kind => steps.find(one => one.kind === kind)?.t0 ?? Infinity;
  const rows = [...(ROWS.text ? [{ row: ROWS.text, kind: 'text', bare: t < starts('caption') }] : []), ...(ROWS.raw ? [{ row: ROWS.raw, kind: 'video', bare: t < turns[0].lay.land || t >= groups.at(-1).step.land }] : []),
    ...ROWS.lanes.map((row, lane) => ({ row, kind: 'video', main: !lane })).reverse(), ...ROWS.sounds.map((row, k) => ({ row, kind: 'audio', bare: t < tracks[k].step.a }))];
  rows.forEach(({ row, kind, main, bare }) => {
    if (bare) return;
    rect(v, THEME.row, left, row.y, 1274 - left, row.h);
    EDITOR.trackHead(v, THEME, { kind, main }, row);
  });

  turns.forEach(turn => drawTurn(v, turn, t));
  drawSounds(v, t);
  drawFilmRow(v, t);
  extras.forEach(extra => { if (t < extra.step.a) return; const at = dropped(timed(extra.at, extra.end - extra.at, ROWS.lanes[Math.min(extra.lane, 2)], t), extra.step, t); slab(v, at, THEME.extra, 3); if (at.w > 40) words(v, '圖層', at.x + 6, at.y + at.h / 2, 10.5, THEME.textInk, 'left', { weight: 600 }); });
  subtitles.forEach(subtitle => { if (t >= subtitle.step.a) textClip(v, subtitle, dropped(timed(subtitle.at, subtitle.end - subtitle.at, ROWS.text, t), subtitle.step, t)); });
  drawMarks(v, t);
}
function drawMarks(v, t) {
  marks.forEach(({ box, t0, t1, by, plain, cut, beam }) => {
    if (plain || t < t0 || t >= t1) return;
    const at = box(t), tint = by?.tint ?? 0;
    if (beam) return LOOK.brush(v, middle(at), at.h, tintOf(tint), t);
    if (cut === undefined) return LOOK.marquee(v, at, tint, t);
    const { x, y, w, h } = grown(at, -5), late = (t - cut) / .45;
    if (late < 0) line(v, [x, y - 6], [x, y + h + 4], tintOf(tint), 1.5, .9); else if (late < 1) LOOK.slash(v, { x, y: y + h / 4, w, h: h / 2 }, late, tint);
  });
}

// The media panel: the clips, or the sounds, or the texts, as the lit tab says.
function drawBin(v, t, tab) {
  const { bin } = EDITOR, scrubbed = during('scrub', t), listed = listAt(t, tab);
  if (listed) {
    listed.forEach(({ name, note, wave }, i) => {
      const { y } = listBox(i);
      slab(v, listBox(i), THEME.field, 4);
      slab(v, { x: bin.x + 4, y: y + 4, w: 19, h: 19 }, wave ? THEME.sound : THEME.text, 3);
      sign(v, wave ? 'audio' : 'text', bin.x + 13.5, y + 13.5, 13, wave ? THEME.wave : THEME.textInk);
      words(v, name, bin.x + 31, y + 14, 12, THEME.ink, 'left', { fit: note ? bin.w - 90 : 118 });
      if (note) digits(v, note, bin.x + bin.w - 8, y + 14, 11, THEME.dim, 'right');
      if (wave) range(60).forEach(k => { const level = wave[k * 10]; rect(v, THEME.wave, bin.x + bin.w - 158 + k * 2.5, y + 22 - level * 17, 1.5, Math.max(1, level * 17)); });
    });
    return;
  }
  const open = stepAt(t)?.turn ? previewAt(t).name : selectedAt(t)?.name;
  SOURCES.forEach(source => {
    if (t < source.landed) return;
    const { x, y, w, h } = source.box, by = scrubbed.find(one => one.source === source);
    cellPicture(v, source, source.box);
    if (by) {
      const u = clamp((by.at(t)[0] - x) / w, 0, .999);
      still(v, source.set, source.stillOf(Math.floor(u * source.count)), fitted(source.box));
      rect(v, tintOf(by.tint), x + w * u - 1, y, 2, h);
    }
    if (t >= (ALONE_LAY || lays.find(lay => lay.source === source).shots[0].turn.lay).land) { slab(v, { x: x + 4, y: y + 4, w: 38, h: 14 }, '#000000a0', 3); words(v, '已加入', x + 23, y + 11.5, 10, '#ffffff', 'center'); }
    if (source.offline) words(v, '離線', x + w - 5, y + 11, 10.5, '#ff8f80', 'right', { weight: 700 });
    const long = shortTime(source.seconds);
    slab(v, { x: x + w - 36, y: y + h - 17, w: 33, h: 14 }, '#000000a0', 3);
    digits(v, long, x + w - 19.5, y + h - 9.5, 10, '#ffffff', 'center');
    words(v, source.name, x + 1, y + h + 9.5, 11, open === source.name ? THEME.accent : THEME.dim, 'left', { fit: w });
    if (open === source.name) { v.strokeStyle = THEME.accent; v.lineWidth = 2; v.strokeRect(x, y, w, h); }
  });
}
const cellPicture = (v, source, box) => { const used = shots.find(shot => shot.source === source); rect(v, '#000000', box.x, box.y, box.w, box.h); still(v, REEL, pictureAt((used.at + used.end) / 2), fitted(box)); };
function drawFlights(v, t) {
  SOURCES.forEach((source, i) => { if (t < source.carried || t >= source.landed) return; const box = source.boxAt(t); drawCarried(v, box, i, () => cellPicture(v, source, box)); });
  (ALONE_LAY ? [ALONE_LAY] : turns.map(({ lay }) => lay)).forEach(s => {
    if (t < s.a || t >= s.land) return;
    const box = s.boxAt(t);
    v.save();
    v.globalAlpha = between(t, s.a, s.at(.2));
    drawCarried(v, box, 0, () => (s.turn ? s.turn.lays.forEach(({ source, at }) => wholeClip(v, source, { ...box, x: box.x + timed(at - s.turn.before, 0, box, t).x - AXIS.x, w: timed(0, source.seconds, box, t).w })) : aloneClip(v, box)));
    v.restore();
  });
}
function drawNotes(v, t) {
  const note = task => {
    const { t0, t1, tint, note: own } = task, u = own ? Math.min(between(t, t0 + .06, t0 + .2), 1 - between(t, t1 + own.stay - .15, t1 + own.stay)) : 0;
    if (u <= 0) return;
    const box = noteBox(own, t);
    v.globalAlpha = u;
    slab(v, box, THEME.panel, 4, tintOf(tint));
    words(v, own.tell(t), box.x + box.w / 2, box.y + box.h / 2 + .5, 12, THEME.ink, 'center', { weight: 700 });
    v.globalAlpha = 1;
  };
  during('frame', t, .1).forEach(({ guide, view: { x, y, w, h }, tint }) => {
    v.strokeStyle = tintOf(tint);
    v.lineWidth = 1.2;
    if (guide === 'safe') [.05, .1].forEach(part => v.strokeRect(x + w * part, y + h * part, w * (1 - 2 * part), h * (1 - 2 * part)));
    else [1 / 3, 2 / 3].forEach(part => { line(v, [x + w * part, y], [x + w * part, y + h], tintOf(tint), 1.2, .9); line(v, [x, y + h * part], [x + w, y + h * part], tintOf(tint), 1.2, .9); });
  });
  during('skim', t).forEach(task => { const [x] = task.at(t); rect(v, tintOf(task.tint), x - .6, EDITOR.rows.y - 2, 1.2, ROWS.end - EDITOR.rows.y); note(task); });
  during('facts', t, .1).forEach(({ place, tint }) => slab(v, place(t), tintOf(tint) + '2e', 3, tintOf(tint)));
  during('length', t, .3).forEach(task => {
    const { x, y, w } = task.box(t), long = w * ease(between(t, task.t0, task.t1)), at = y - 9, color = tintOf(task.tint);
    line(v, [x + 1, at], [x + long, at], color, 2);
    [x + 1, x + long].forEach(end => line(v, [end, at - 3], [end, at + 3], color, 2));
    note(task);
  });
  during('listen', t).forEach(({ heard: { k, a, along }, place, tint }) => { const { x, y, h } = place(t), [now] = onWave(k, along(t), t); rect(v, tintOf(tint) + '55', x, y, now - x, h); });
  during('accent', t, .3).forEach(task => {
    const { x, y, w, h } = task.place(t);
    line(v, [x + w / 2, y], [x + w / 2, y + h * ease(between(t, task.t0, task.t1))], tintOf(task.tint), 2);
    note(task);
  });
  during('spell', t, .3).forEach(task => { LOOK.marquee(v, task.place(t), task.tint, t); note(task); });
  SAVES.forEach(at => { const u = 1 - between(t, at, at + .5); if (t >= at && u > 0) { v.globalAlpha = u; slab(v, EDITOR.save, THEME.accent + '55', 4, THEME.accent); v.globalAlpha = 1; } });
}

function windowAt(t) {
  const s = stepAt(t), preview = previewAt(t), second = secondAt(t), head = headAt(t), end = endAt(t), playing = t >= PLAYED && t < PLAYED + PLAY_LONG;
  const shown = ['lay', 'mark'].includes(s?.kind) && preview ? { head: preview.at, end: preview.whole, second } : { head, end, second: waits(t) ? kept(t) ? kept(t).end - .001 : null : second }, facts = factsAt(t);
  return {
    ...litAt(t), act: t >= PLAY ? '輸出' : s?.act, step: s && steps.indexOf(s), kind: s?.kind, preview, selected: selectedAt(t), shown, head, end, playing, span: spanAt(t), zoom: zoomAt(t),
    line: t < OPEN ? '打開剪輯軟體' : s?.title ?? (t < EXPORT ? `從頭播放一次　${clockOf(film.seconds)}` : `匯出　${film.w} × ${film.h}　每秒 ${film.fps} 格　${clockOf(film.seconds)}`),
    acts: ACTS.map(({ name, own }) => ({ name, share: sum(own.map(({ t0, t1 }) => between(t, t0, t1))) / own.length, now: own.some(({ t0, t1 }) => t >= t0 && t < t1) })),
    counts: [['鏡頭', facts.shots], ['秒', Math.round(facts.seconds)], ...(subtitles.length ? [['字幕', facts.subtitles]] : [])],
    film: [['名稱', document.title], ['比例', about(film)], ['解析度', `${film.w} × ${film.h}`], ['影格率', `${film.fps.toFixed(2)} 影格/秒`], ['時間軸長度', timecodeOf(end)], ['素材', `${GIVEN.filter(({ landed }) => t >= landed).length} 段`]],
  };
}

// The highest track with a shot, which is the first to stay in sight when the timeline gets lower for the playback.
const HIGHEST = Math.max(...shots.map(shot => shot.lane));
const CHROME = { upper: picture(1280, 720, 1, c => EDITOR.upper(c, THEME)), lower: picture(1280, EDITOR.end - EDITOR.low, 1, c => EDITOR.lower(c, THEME)) };
function drawWindow(v, t) {
  const u = widened(t), drop = EDITOR.drop * u, s = windowAt(t), rows = EDITOR.rows.y - 2, { heads } = EDITOR;
  v.drawImage(CHROME.upper(), 0, 0, 1280, 720);
  if (u < 1) {
    EDITOR.live(v, THEME, s);
    drawBin(v, t, s.tab);
  }
  within(v, { x: 0, y: EDITOR.low + drop, w: 1280, h: EDITOR.end - EDITOR.low - drop }, () => {
    v.translate(0, drop);
    v.drawImage(CHROME.lower(), 0, EDITOR.low, 1280, EDITOR.end - EDITOR.low);
    EDITOR.lowerLive(v, THEME, s);
    within(v, { x: heads.x, y: rows, w: 1280 - heads.x, h: EDITOR.end - rows - 4 - drop }, () => {
      v.translate(0, -(ROWS.lanes[HIGHEST].y - EDITOR.rows.y) * u);
      drawRows(v, t);
    });
    if (s.end) EDITOR.playhead(v, THEME, xOf(s.head, s.span), rows, EDITOR.end - 5 - drop);
  });
  const frame = EDITOR.player(u), pic = fitted(EDITOR.picture(frame));
  EDITOR.monitor(v, THEME, s, frame);
  rect(v, '#000000', pic.x, pic.y, pic.w, pic.h);
  if (s.shown.second !== null) still(v, REEL, pictureAt(s.shown.second), pic);
  if (s.playing && SPEED > 1.05) label(v, `快轉 ${SPEED < 10 ? SPEED.toFixed(1) : Math.round(SPEED)} 倍`, pic.x + pic.w - 12, pic.y + 18, 15, '#ffffff', { align: 'right' });
  if (t > EXPORT && t < FINISH + .3) drawExport(v, t);
  drawFlights(v, t);
  drawNotes(v, t);
  statusBar(v, THEME, s, EDITOR.end, 720 - EDITOR.end);
}
function drawExport(v, t) {
  const { x, y, w, h } = DIALOG, u = written(t), going = t >= EXPORT + .8;
  const [left, top] = EDITOR.spot('匯出');
  if (t < EXPORT + .3) slab(v, { x: left - 24, y: top - 11, w: 48, h: 22 }, THEME.accent + '66', 4);
  // The dialog closes as the ending opens, so that nothing lies behind its words.
  v.globalAlpha = Math.min(between(t, EXPORT + .2, EXPORT + .45), 1 - between(t, FINISH, FINISH + .3));

  slab(v, grown(DIALOG, 5), '#00000055', 12);
  slab(v, DIALOG, THEME.panel, 8, THEME.line);
  words(v, '匯出', x + 24, y + 26, 15, THEME.ink, 'left', { weight: 700 });
  rect(v, THEME.line, x, y + 46, w, 1);
  [['名稱', document.title], ['解析度', `${film.w} × ${film.h}`], ['影格率', `${film.fps} 影格/秒`], ['長度', timecodeOf(film.seconds)]].forEach(([name, value], i) => { words(v, name, x + 24, y + 68 + i * 26, 13, THEME.dim); words(v, value, x + w - 24, y + 68 + i * 26, 13, THEME.ink, 'right', { weight: 600 }); });
  slab(v, BAR, THEME.field, 4);
  if (u > 0) slab(v, { ...BAR, w: Math.max(8, BAR.w * u) }, THEME.accent, 4);
  slab(v, GO, going ? THEME.field : THEME.button, 5);
  words(v, u === 1 ? '完成' : going ? '匯出中' : '匯出', GO.x + GO.w / 2, GO.y + GO.h / 2 + .5, 13, going ? THEME.dim : THEME.buttonInk, 'center', { weight: 700 });
  v.globalAlpha = 1;
}

// What moves at a moment: a whole clip, a stated part of one, a block of shots, a whole sound, a layer, a text. Times are those of the clip.
function movingAt(t) {
  const clip = shot => SOURCES.indexOf(shot.source), moved = (kind, shot, box) => ({ kind, what: 'shot', n: shot.n, clip: clip(shot), from: shot.from, to: shot.to, box });
  if (ALONE) return t >= ALONE_LAY.a && t < ALONE_LAY.land ? [{ kind: 'lay', what: 'clip', clip: 0, from: 0, to: film.seconds, box: ALONE_LAY.boxAt(t) }] : [];
  return [...turns.flatMap(({ lays: own, lay, drop, gaps, shots: mine }) => {
    if (t >= lay.a && t < lay.land) return own.map(({ source }) => ({ kind: 'lay', what: 'clip', clip: SOURCES.indexOf(source), from: 0, to: source.seconds, box: { ...lay.boxAt(t), w: timed(0, source.seconds, ROWS.raw, t).w } }));
    if (!drop || t < drop.fall || t >= drop.shut) return [];
    return t < drop.fallen ? gaps.map(({ lay: { source, at }, from, to }) => ({ kind: 'drop', what: 'unused', clip: SOURCES.indexOf(source), from, to, box: timed(at + from, to - from, ROWS.raw, t) })) : mine.map(shot => moved('drop', shot, rawBox(shot, t)));
  }), ...groups.filter(({ step: { a, land } }) => t >= a && t < land).flatMap(({ shots: mine }) => mine.map(shot => moved('join', shot, shotBox(shot, t))))];
}
const HELD = 10;
const heldAt = t => [...marks.filter(({ t0, t1 }) => t >= t0 - .02 && t <= t1 + .02).map(({ box }) => box(t)), ...presses.filter(({ t0, t1 }) => t >= t0 - .06 && t <= t1 + .05).map(({ at: [x, y] }) => grown({ x, y, w: 0, h: 0 }, HELD))];

// The pigeon has its place in the window, in the warm style with the cat that wears the crown.
function drawMascots(v, t) {
  if (t > FINISH) return LOOK.pigeon(v, t, { finish: FINISH, reveal: PLAY });
  const come = easeOut(between(t, .9, 2.6)), [x, y] = EDITOR.pigeon(widened(t)), moving = come < 1 || (t > PLAY && t < PLAY + .95);
  pigeon(v, lerp(-40, x, come), lerp(300, y, come), moving ? flap(t) : 0, 1, 1.4);
  if (LOOK.night || t < 2.6 || widened(t) > 0) return;
  const [cx, cy] = EDITOR.cat();
  v.save();
  v.translate(cx, cy);
  v.scale(1.05, 1.05);
  bossCat(v, 0, 0, { t, mood: 'calm', pose: 'sit', facing: 1 });
  v.restore();
}

const minutes = seconds => (seconds < 59.95 ? `${seconds.toFixed(1)} 秒` : `${Math.floor(Math.round(seconds) / 60)} 分 ${Math.round(seconds) % 60} 秒`);
const lengths = shots.map(shot => shot.end - shot.at), hiddenShots = shots.filter(shot => shot.hidden).length;
const given = FILM.clips.length, voices = tracks.filter(track => track.file).length, frame = `${film.w}×${film.h}`;
const BEGINNING = given ? `${given} 段素材　→　${minutes(film.seconds)}` : `${shots.length.toLocaleString()} 個鏡頭　${minutes(film.seconds)}`;
const ENDING = endingOf(
  [[minutes(film.seconds), '片長'], [shots.length, '鏡頭'], [given, '素材'], [subtitles.length && FILM.said, '字幕', `${FILM.said} 句字幕`], [voices, '聲音', `${voices} 條聲音`], [frame, '畫面', frame], [`${film.fps}`, '每秒格數', `每秒 ${film.fps} 格`]],
  [FILM.guessed && '切點由畫面變化推算', FILM.project && '切點來自剪輯專案', hiddenShots && `${hiddenShots} 個鏡頭有模糊`, given && `素材共 ${minutes(FILM.clips.reduce((sum, clip) => sum + clip.seconds, 0))}`, shots.length > 1 && `最短的鏡頭 ${Math.min(...lengths).toFixed(1)} 秒，最長 ${Math.max(...lengths).toFixed(1)} 秒`]);

let latest = 0;
const screen = makeScreen(document.getElementById('stage'));
function draw(t) {
  latest = t;
  const v = screen.begin(), open = easeOut(between(t, 2.05, 2.7));
  if (open < 1) LOOK.backdrop(v, t);
  if (open > 0) {
    v.save();
    v.globalAlpha = open;
    v.translate(640, 360);
    v.scale(lerp(.94, 1, open), lerp(.94, 1, open));
    v.translate(-640, -360);
    drawWindow(v, t);
    v.restore();
  }
  if (t < 2.6) LOOK.opening(v, t, between(t, 1.9, 2.6), BEGINNING);
  if (t < FINISH) drawMascots(v, t);
  drawPointers(v, t, crewAt(t));
  if (t > FINISH) { LOOK.finale(v, t - FINISH, ENDING, 'film'); drawMascots(v, t); }
  const dark = Math.max(1 - between(t, 0, .4), between(t, TOTAL - .6, TOTAL));
  if (dark) { v.globalAlpha = dark; rect(v, LOOK.edge, 0, 0, 1280, 720); v.globalAlpha = 1; }
}
const seek = play(TOTAL, draw);
window.show = {
  total: TOTAL, seek, snapshot: () => screen.snapshot(() => draw(latest)), open: OPEN, finished: PLAYED, monitor: SCREEN, minutes, joined: PLAY - .05, axis: { ...PICTURES, x: AXIS.x, w: AXIS.w }, acts: ACTS,
  tracks: tracks.map(({ from, to }, k) => ({ x: xOf(from), w: xOf(to - from) - AXIS.x, ...waveOf(k), wave: THEME.wave })),
  steps: steps.map(({ act, kind, title, t0, a, t1, until, land = null }) => ({ act, kind, title, t0, a, t1, land, until: Math.min(until, t1) })), worked: WORKED,
  crew: t => crewAt(t).filter(({ seen }) => seen > .5).map(({ seen, one, ...told }) => told), places: zones, times: t => EDITOR.times(EDITOR.player(widened(t))),
  state: t => ({ ...windowAt(t), facts: factsAt(t), second: secondAt(t), landed: shots.filter(shot => t >= joinedAt(shot)).map(shot => laneBox(shot, t)).map(({ x, w }) => [x, w]), moving: movingAt(t), held: heldAt(t), mice: CREW.map(one => { const { at: [x, y], pressed, seen } = whereIs(one, t); return { x, y, pressed, seen }; }) }),
};
