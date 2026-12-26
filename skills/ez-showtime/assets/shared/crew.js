const tintOf = i => TINTS[i % TINTS.length];
const distance = ([x, y], [a, b]) => Math.hypot(x - a, y - b);

function curve(from, to, u, bend) {
  const k = ease(clamp(u)), [dx, dy] = [to[0] - from[0], to[1] - from[1]], lift = Math.sin(Math.PI * k) * bend;
  return [from[0] + dx * k - dy * lift, from[1] + dy * k + dx * lift];
}

function traceCurve(v, from, to, u) {
  v.beginPath();
  range(25).forEach(i => v.lineTo(...curve(from, to, i / 24 * u, .16)));
}

// Every pointer is somebody with one JOB in its own DRESS; a show names both, the FIELD they walk in, and AWAY, the longest gap that is walked and not spent out of sight.
const CREW = [], POINTER = .8;
const bounded = ([x, y], { x: left, y: top, w, h }) => [clamp(x, left, left + w), clamp(y, top, top + h)];
function hire(job, task, one = CREW.find(({ job: own, tasks }) => own === job && tasks.at(-1).t1 + .22 <= task.t0)) {
  if (!one) CREW.push(one = { job, i: CREW.length, tint: DRESS[job] + CREW.filter(({ job: own }) => own === job).length * 2, tasks: [] });
  one.tasks.push(task);
  return one;
}
function drag(job, { t0, t1, from, to, ...more }) {
  const task = { t0, t1, at: t => curve(from(t), to(t), between(t, t0, t1), task.bend ?? 0), ...more };
  return hire(job, task);
}

// Where somebody is and how much of them is seen: at work, on the way to the next task, or gone until there is one.
function whereIs({ tasks, i }, t) {
  const next = tasks.findIndex(({ t1 }) => t < t1), task = tasks[next], before = next < 0 ? tasks.at(-1) : tasks[next - 1], side = i % 2 ? 1 : -1;
  if (task && t >= task.t0) return { at: task.at(t), task, pressed: !(task.lifted && task.lifted(t)), seen: 1 };
  const gap = task && before ? task.t0 - before.t1 : Infinity;
  if (gap <= AWAY) {
    const from = before.at(before.t1), to = task.at(task.t0), u = between(t, before.t1, task.t0), k = ease(u), lift = (task.bow ?? 1) * Math.sin(Math.PI * u) * Math.min(90, 12 + gap * 16 + distance(from, to) * .1) * side, long = Math.max(1, distance(from, to));
    return { at: bounded([lerp(from[0], to[0], k) - (to[1] - from[1]) / long * lift, lerp(from[1], to[1], k) + (long === 1 ? 1 : (to[0] - from[0]) / long) * lift], FIELD), task: u < .5 ? before : task, pressed: false, seen: 1 };
  }
  const come = task ? easeOut(between(t, task.t0 - Math.min(.35, gap / 2), task.t0)) : 0, gone = before ? between(t, before.t1, before.t1 + Math.min(.3, gap * .4)) : 1;
  if (come > 0) { const [x, y] = task.at(task.t0); return { at: [x + 54 * side * (1 - come), y + 34 * (1 - come)], task, pressed: false, seen: come }; }
  const [x, y] = before ? before.at(before.t1) : [0, 0];
  return { at: [x + 40 * side * gone, y + 22 * gone], task: before, pressed: false, seen: 1 - gone };
}
// A place where nobody else is while a task would be done there, and how near the nearest comes.
const roomFor = (at, t0, t1) => Math.min(...[0, .33, .67, 1].flatMap(u => { const t = lerp(t0, t1, u), here = at(t); return CREW.map(one => { const { at: there, seen } = whereIs(one, t); return seen > .3 ? distance(here, there) : 999; }); }));
// How many tasks ago somebody of this job was at a thing.
const sinceLast = (job, thing) => Math.min(...CREW.filter(one => one.job === job).map(({ tasks }) => { const at = tasks.findLastIndex(one => one.thing === thing); return at < 0 ? 99 : tasks.length - at; }), 99);
// Of all that could be done now, the one that is furthest from everybody else and longest ago.
function busy(job, from, till, long, rest, offers) {
  for (let t = from; t < till; t += .1) {
    const t1 = t + long, best = offers(t, t1).filter(({ thing }) => sinceLast(job, thing) > 1).map(one => ({ ...one, score: Math.min(150, roomFor(u => curve(one.from(u), one.to(u), between(u, t, t1), 0), t, t1)) + (one.worth ?? 0) + Math.min(8, sinceLast(job, one.thing)) * 30 + noise(t * 7 + one.thing.length * 3 + one.from(t)[0]) * 40 })).sort((a, b) => b.score - a.score)[0];
    if (!best) continue;
    drag(job, { ...best, t0: t, t1 });
    t = t1 + rest - .1 + noise(t) * .12;
  }
}
// Pointers in a row at even distances look drilled: whoever is on the way there takes another way, or one whose task is `loose` bends it.
function loosen(from, till) {
  for (let pass = 0; pass < 6; pass++) for (let t = from; t < till; t += .05) {
    const here = CREW.map(one => ({ one, ...whereIs(one, t) })).filter(({ seen }) => seen > .4);
    here.forEach((mid, m) => here.forEach((a, i) => here.slice(0, i).forEach((b, j) => {
      if (m === i || m === j || distance(a.at, b.at) > 440 || distance(mid.at, middle({ x: a.at[0], y: a.at[1], w: b.at[0] - a.at[0], h: b.at[1] - a.at[1] })) > 9) return;
      const walker = [mid, a, b].find(({ pressed }) => !pressed), next = walker?.one.tasks.find(({ t0 }) => t0 > t), free = walker ? null : [mid, a, b].find(({ task }) => task.loose);
      if (next) next.bow = [-1, 2, -2, 3, .4, -.4][pass];
      if (free) free.task.bend = [11, -11, 14, -14, 17, -17][pass] / Math.max(60, distance(free.task.at(free.task.t0), free.task.at(free.task.t1)));
    })));
  }
}

// The pointers of a moment, their name tags on top.
function drawPointers(v, t, seen) {
  seen.forEach(({ x, y, pressed, seen: alpha, one }) => {
    v.save();
    v.translate(x, y);
    v.scale(POINTER, POINTER);
    v.translate(-x, -y);
    LOOK.mouse(v, { at: [x, y], pressed }, k => whereIs(one, Math.max(0, t - k)).at, one.tint, t, alpha);
    v.restore();
  });
  seen.forEach(({ job, tag, seen: alpha, one }) => {
    v.globalAlpha = alpha;
    panel(v, tag.x, tag.y, tag.w, tag.h, 8, tintOf(one.tint), '#ffffff', 1.2);
    label(v, job, tag.x + tag.w / 2, tag.y + tag.h / 2 + .5, 11, '#1c1622', { align: 'center', weight: 800 });
    v.globalAlpha = 1;
  });
}
