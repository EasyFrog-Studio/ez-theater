// How the room acts out the work: effects at the stations, the people's props, captions and ending.
function note(c, x, y) {
  [[0, 0, 1, 7], [0, 0, 4, 2], [-2, 5, 3, 2]].forEach(([dx, dy, w, h]) => rect(c, INK, x + dx, y + dy, w, h));
}
// What a kind of work looks like where it happens; u is seconds since then, fade its opacity.
const SCENES = {
  read: (c, x, y, u) => range(5).forEach(i => {
    const w = 2 + Math.abs(Math.sin(u * 9 + i)) * 5, left = x + (i - 2) * 9 + Math.sin(u * 4 + i) * 5, top = y - 6 - u * (18 + i * 4);
    rect(c, INK, left - 1, top - 1, w + 2, 7);
    rect(c, '#fffdf4', left, top, w, 5);
  }),
  write: (c, x, y, u) => {
    const sewn = clamp(u * 1.6);
    range(Math.floor(sewn * 11)).forEach(i => rect(c, i % 2 ? '#f0705c' : '#ffd24a', x - 20 + i * 4, y - 10 + i % 2 * 3, 3, 1));
    rect(c, '#8f9bb0', x - 20 + sewn * 42, y - 18 + Math.floor(u * 20) % 2 * 4, 1, 9);
    if (u > .6) heart(c, '#f0705c', x, y - 20 - (u - .6) * 14);
  },
  run: (c, x, y, u, fade, kind) => {
    range(4).forEach(i => puff(c, '#fffdf6', x - 8 + i * 6 + Math.sin(u * 4 + i) * 3, y - 14 - u * (16 + i * 3), 3 + u * 3, fade * .8));
    if (u < .35) return;
    put(c, icon(kind), x - 5, y - 16 - bump(u - .35, 1.1) * 14);
    range(4).forEach(i => spark(c, '#ffd24a', x + Math.cos(i * 1.6 + u * 3) * 14, y - 18 + Math.sin(i * 1.6 + u * 3) * 9, i % 2));
  },
  web: (c, x, y, u, fade, kind) => range(2).forEach(i => {
    const flown = clamp(u * .8 - i * .15);
    if (flown) put(c, icon(kind), x - 5 - flown * (40 + i * 14), y - 12 - Math.sin(flown * 2.4) * 34, true);
  }),
  agent: (c, x, y, u) => range(12).forEach(i =>
    rect(c, PASTELS[i % 4], x + Math.cos(i * 2.4) * u * 30, y - 10 - Math.abs(Math.sin(i * 2.4)) * u * 34 + u * u * 22, 2, 2)),
  skill: (c, x, y, u) => range(9).forEach(i => {
    const angle = i * .7 + u * 5, reach = 5 + u * 17;
    spark(c, ['#ffd24a', '#ff9db8', '#c9b0ff'][i % 3], x + Math.cos(angle) * reach, y - 14 + Math.sin(angle) * reach * .7 - u * 5, i % 2);
  }),
  mcp: (c, x, y, u, fade, kind) => range(3).forEach(i => {
    const wave = (u * 1.6 + i / 3) % 1 * 20;
    [-1, 1].forEach(side => rect(c, COLORS[kind], x + side * (6 + wave), y - 22, 1, 13));
    note(c, x - 12 + i * 12, y - 22 - u * 16 - i % 2 * 5);
  }),
  other: (c, x, y, u, fade, kind) => {
    put(c, icon(kind), x - 5, y - 14 - bump(u, .8) * 7);
    range(3).forEach(i => puff(c, '#ffffff', x - 4 + i * 4, y - 18 - u * 14 - i * 2, 2 + u * 2, fade * .7));
  },
};
function burnt(c, x, y, u, fade, kind, seed) {
  range(7).forEach(i => puff(c, i % 2 ? '#8d8488' : '#6b6469', x + (noise(i + seed) - .5) * 26 * u + Math.sin(u * 5 + i) * 2,
    y - 8 - u * (14 + noise(i) * 20), 3 + u * 5, fade * .85));
  put(c, icon(kind, true), x - 5 + Math.sin(u * 40) * 2 * (1 - u / 1.5), y - 14 + Math.min(12, u * u * 26));
  range(5).forEach(i => rect(c, '#ff6a4d', x + Math.cos(i * 1.3) * u * 24, y - 10 - Math.sin(i * 1.3) * u * 14 + u * u * 14, 2, 2));
}
function playEvent(c, event, x, y, t) {
  const u = t - event.t, fade = clamp((1.5 - u) * 2);
  c.globalAlpha = fade;
  if (event.failed) burnt(c, x, y, u, fade, event.kind, event.second);
  else SCENES[KINDS[event.kind]](c, x, y, u, fade, event.kind);
  c.globalAlpha = 1;
}
// The result flies from its station to whoever asked for it.
function fling(c, event, from, to, t) {
  const u = (t - event.t) / .9, at = k => [lerp(from.x, to.x, k), lerp(from.y, to.y, k) - Math.sin(k * Math.PI) * 26];
  if (u > 1.05) return;
  range(6).forEach(i => {
    const k = ease(clamp(u - .05 - i * .04));
    if (k) rect(c, i % 2 ? '#fff' : COLORS[event.kind], ...at(k), 2, 2);
  });
  const [x, y] = at(ease(clamp(u)));
  put(c, icon(event.kind, event.failed), x - 5, y - 5);
}

const lampsAt = t => KINDS.map((_, kind) => Math.max(0, ...EVENTS.filter(e => e.kind === kind).map(e => bump(t - e.t, 1.2))));
const failedLately = t => EVENTS.some(e => e.failed && t >= e.t && t - e.t < 1.2);
const houseMood = t => (t > CURTAIN ? 'happy' : failedLately(t) ? 'sad' : 'calm');
const ROOM_MIXED = TEAM.some(actor => actor.model === 'codex' || actor.model === 'gpt');
if (ROOM_MIXED) ACTORS[0].name = `${SHOW.leader} 店長`;

function drawActor(c, p, t) {
  const oops = p.job && p.job.failed, mood = p.pose === 'cheer' ? 'happy' : oops ? 'sad' : 'calm';
  if (p.actor.i) mate(c, p.x, p.y, p.actor.i, p.actor.tint, { ...p, t, mood, apron: p.actor.role === 'tool', model: p.actor.model });
  else bossCat(c, p.x, p.y, { ...p, t, mood });
  if (p.pose === 'walk' && p.carry && p.job) put(c, icon(p.job.kind, oops), p.x - 5 + (p.actor.i ? 0 : p.facing * 16), p.y - 17);
}
function feedRows(v, now, { x, y, w, rows, step, size }) {
  const recent = now.past.slice(-rows);
  recent.forEach((e, i) => {
    const middle = y + (i + rows - recent.length) * step, result = e.failed ? ' 失敗' : e.lines ? ` +${e.lines}行` : '';
    pixelIcon(v, e.kind, x, middle - size * .7, size * 1.4, e.failed);
    cute(v, ACTORS[e.who].name, x + size * 1.8, middle, size * .82, DARK, { align: 'left', weight: 700, fit: w * .36 });
    cute(v, e.deed + result, x + w, middle, size, e.failed ? OOPS : TOOLS[e.kind].deep, { align: 'right', fit: w * .52 });
  });
}

const HOLD = 1.1;
// One large line that stays readable on a phone: it holds each moment, and a failure cuts in at once.
function captionAt(t) {
  const oops = EVENTS.filter(e => e.failed && e.t <= t && t - e.t < 1.5).at(-1);
  return oops || EVENTS.filter(e => e.t <= Math.floor(t / HOLD) * HOLD).at(-1);
}
function drawCaption(v, t, { x, y, w, h }) {
  const e = captionAt(t);
  if (!e) return;
  panel(v, x, y, w, h, h / 2, e.failed ? '#ffe3e3' : PAPER, e.failed ? OOPS : COLORS[e.kind], 2);
  pixelIcon(v, e.kind, x + h * .3, y + h * .14, h * .72, e.failed);
  const actor = ACTORS[e.who], model = actor.modelLabel ? ` · ${actor.modelLabel}` : '';
  const text = `${actor.name}${model}　${e.deed}${e.failed ? '　失敗了！' : ''}`;
  cute(v, text, x + w / 2 + h * .35, y + h / 2 + .5, h * .62, e.failed ? OOPS : TOOLS[e.kind].deep, { fit: w - h * 1.7 });
}
const PHASE_STARTS = range(Math.round((CURTAIN - INTRO) * 10)).map(i => INTRO + i / 10).filter(t => phaseAt(t) && phaseAt(t) !== phaseAt(t - .1));
function drawPhases(v, t, { x, y, w, size }) {
  const current = phaseAt(t), step = w / 4, since = t - Math.max(-9, ...PHASE_STARTS.filter(start => start <= t));
  v.strokeStyle = '#a56e45';
  v.lineWidth = 1.2;
  v.beginPath();
  v.moveTo(x - 4, y - 1);
  v.quadraticCurveTo(x + w / 2, y + 5, x + w + 4, y - 1);
  v.stroke();
  SHOW.phases.forEach((phase, i) => {
    const lit = phase === current, left = x + i * step + 1.5, wide = step - 3, high = size * 1.75;
    const top = y - (lit && since < 1.6 ? Math.abs(Math.sin(since * 9)) * 3 * (1 - since / 1.6) : 0);
    v.beginPath();
    [[0, 0], [wide, 0], [wide, high], [wide / 2, high + 4], [0, high]].forEach(([dx, dy]) => v.lineTo(left + dx, top + dy));
    v.closePath();
    v.fillStyle = lit ? PASTELS[i] : '#fff7ea';
    v.fill();
    v.lineWidth = lit ? 1.6 : .7;
    v.strokeStyle = lit ? INK : '#c9a98f';
    v.stroke();
    cute(v, phase, left + wide / 2, top + high / 2 + .8, size, lit ? DARK : '#80604f', { fit: wide - 4, weight: lit ? 800 : 600 });
  });
}

function drawEnding(v, t, now) {
  const u = t - CURTAIN;
  if (u <= 0) return;
  petals(v, u);
  const shown = ease(clamp(u * 2)), ending = teamEnding(now), high = endingHigh(ending);
  v.save();
  v.globalAlpha = shown;
  v.translate(246, 14 + (1 - shown) * 40);
  card(v, 0, 0, 788, high, '#ffc6cf');
  v.beginPath();
  v.roundRect(18, 20, 190, high - 40, 6);
  v.fillStyle = light.sky[1];
  v.fill();
  pigeon(v, 113, high - 52 - Math.abs(Math.sin(t * 4)) * 8, 0, 1, 5);
  endingCard(v, ending, { x: 496, w: 544, u });
  v.restore();
  v.globalAlpha = Math.max(clamp(1 - u / .35), clamp((t - TOTAL + .8) / .8));
  rect(v, CREAM, 0, 0, 1280, 720);
  v.globalAlpha = 1;
}

// Nobody shows work before it happened, and an old failure is not worn over somebody else's new one.
function castAt(t) {
  const bossJob = t > CURTAIN ? null : EVENTS.filter(e => !e.who && e.t <= t && t - e.t < 1.6).at(-1);
  return peopleAt(t).map(p => {
    const job = (!p.actor.i && bossJob) || (p.job && t >= p.job.t ? p.job : null);
    return { ...p, job: job && job.failed && t - job.t > 4 ? { ...job, failed: false } : job };
  });
}
// A home gives its title, its map for the tests, where its writing goes, and how to draw itself.
function openHome({ title, place, labels, drawWorld, drawCards }) {
  const stage = makeStage(document.getElementById('stage'));
  let latest = 0;
  const placed = (t, people) => placeLabels({ people: people.map(p => place(p, t)), t, ...labels });
  function draw(t) {
    latest = t;
    stage.v.lineJoin = 'round';
    const now = tally(t), people = castAt(t);
    drawWorld(stage.c, t, now, people);
    const view = stage.show(320, 180, 1);
    view.inWorld();
    if (t <= CURTAIN) drawCards(stage.v, t, now);
    drawLabels(stage.v, placed(t, people), now, t);
    view.onScreen();
    drawEnding(stage.v, t, now);
    drawOpening(stage.v, t, title);
  }
  document.body.style.background = CREAM;
  const seek = play(TOTAL, draw);
  lightSwitch(() => draw(latest));
  window.show = {
    total: TOTAL, obstacles: OBSTACLES, seek, snapshot: stage.snapshot,
    state: t => ({
      people: castAt(t).map(({ actor, x, y, seated, pose, job }) => ({
        name: actor.name, duty: DUTIES[actor.i], desk: actor.i ? deskOf(actor.i).k : 'command', x, y, seated, working: pose === 'use' && Boolean(job), failing: Boolean(job && job.failed),
      })),
      pigeon: t > CURTAIN ? null : pigeonAt(t), phase: phaseAt(t), lamps: lampsAt(t),
      labels: Object.values(placed(t, castAt(t))).flat().map(({ x, y, w, h }) => ({ x, y, w, h })),
    }),
  };
}
