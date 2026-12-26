// A style must define DOOR, LEAD_SPOT, PERCH, DESKS, OBSTACLES, standAt, deskToDoor, deskToStation, deskToLead, throughHall, COLORS, AMBER, SCHEDULES and DELIVERIES.
const WRAP_UP = 6.5, FINALE = 6.5, DISPATCH = KINDS.indexOf('agent');
const WORK_END = INTRO + SHOW.workSeconds, CURTAIN = WORK_END + WRAP_UP, TOTAL = CURTAIN + FINALE;
const ACTORS = SHOW.actors.map((actor, i) => ({ ...actor, i, start: actor.start + INTRO, end: actor.end + INTRO }));
const TEAM = ACTORS.slice(1);
const EVENTS = SHOW.events.map(([t, who, kind, word, lines, second, action, failed]) => {
  const [deed, phase] = SHOW.actions[action];
  return { t: t + INTRO, who, kind, word, lines, second, deed, phase, failed };
});
function phaseAt(t) {
  const past = EVENTS.filter(e => e.t <= t), lately = past.filter(e => e.phase && e.t > t - 3);
  const [top] = ranked((lately.length < 4 ? past.slice(-12).filter(e => e.phase).slice(-4) : lately).map(e => e.phase).reverse());
  return top ? top[0] : null;
}
const MAX_DESKS = 28, deskOf = i => DESKS[(i - 1) % MAX_DESKS];
const ownerOf = (desk, people) => people.filter(p => p.actor.i && deskOf(p.actor.i) === desk).at(-1);
const DUTIES = dutiesOf(EVENTS);
const TOKENS = SHOW.tokens.map(([t, n]) => [t + INTRO, n]);

const lengthOf = path => path.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - path[i].x, p.y - path[i].y), 0);

function makeSchedule(actor) {
  const steps = [], now = { t: actor.start, at: actor.role === 'lead' ? LEAD_SPOT : DOOR };
  return {
    steps, now,
    stay(seconds, pose, extra) {
      steps.push({ from: now.at, to: now.at, begin: now.t, end: now.t += seconds, pose, ...extra });
    },
    walk(path, speed, extra) {
      path.slice(1).forEach((to, i) => {
        const distance = Math.hypot(to.x - path[i].x, to.y - path[i].y);
        if (distance) steps.push({ from: path[i], to, begin: now.t, end: now.t += distance / speed, pose: 'walk', ...extra });
      });
      now.at = path.at(-1);
    },
  };
}

function teamSchedule(actor) {
  const { i } = actor, day = makeSchedule(actor), { now } = day, successor = ACTORS[i + MAX_DESKS];
  const shiftEnd = successor ? successor.start : Infinity, arrive = deskToDoor(i).reverse();
  if (actor.start + .4 + lengthOf(arrive) / 230 > shiftEnd) return [];
  const tasks = EVENTS.filter(e => e.who === i && e.kind !== DISPATCH);
  const batches = tasks.filter((e, n) => !n || tasks[n - 1].kind !== e.kind || n % 4 === 0);
  day.stay(.4, 'use');
  day.walk(arrive, 230);
  batches.forEach((job, n) => {
    const path = deskToStation(i, standAt(job.kind, i, n)), leave = Math.max(now.t, job.t), there = leave + lengthOf(path) / 230;
    if (now.t > job.t + 16 || there > CURTAIN || there + .75 + lengthOf(path) / 210 > shiftEnd) return;
    if (leave > now.t) day.stay(leave - now.t, 'type', { seated: true });
    day.walk(path, 230, { job });
    day.stay(.4, 'use', { job });
    day.walk(path.reverse(), 210, { job, carry: COLORS[job.kind] });
    day.stay(.35, 'type', { seated: true });
  });
  const done = Math.min(actor.end, shiftEnd), path = deskToLead(i);
  if (done > now.t) day.stay(done - now.t, 'type', { seated: true });
  if (now.t + lengthOf(path) / 210 < CURTAIN && now.t + .5 + lengthOf(path) / 105 < shiftEnd) {
    day.walk(path, 210, { carry: AMBER });
    day.stay(.5, 'use');
    day.walk(path.reverse(), 210);
  }
  if (successor) {
    if (shiftEnd > now.t) day.stay(shiftEnd - now.t, 'type', { seated: true });
    day.walk(deskToDoor(i), 260);
  } else {
    day.stay(TOTAL, 'type', { seated: true });
  }
  return day.steps;
}

function leadSchedule(actor) {
  const day = makeSchedule({ ...actor, start: 0 }), { now } = day, speed = 230;
  const tasks = EVENTS.filter(e => e.who === 0 && e.kind !== DISPATCH);
  const goHome = extra => now.at !== LEAD_SPOT && day.walk(throughHall(now.at, LEAD_SPOT), speed, extra);
  tasks.forEach((job, n) => {
    const stand = standAt(job.kind, 0, job.kind), path = throughHall(now.at, stand);
    const near = Math.hypot(now.at.x - stand.x, now.at.y - stand.y) < 1, travel = near ? 0 : lengthOf(path) / speed, leave = Math.max(now.t, job.t - travel);
    if (leave + travel > job.t + 1.3) return;
    if (leave > now.t) day.stay(leave - now.t, now.at === LEAD_SPOT ? 'type' : 'use', { seated: now.at === LEAD_SPOT });
    if (!near) day.walk(path, speed, { job });
    day.stay(.4, 'use', { job });
    const next = tasks[n + 1];
    if (!next || next.t > now.t + 2.4) goHome({ job, carry: COLORS[job.kind] });
  });
  goHome();
  day.stay(TOTAL, 'type', { seated: true });
  return day.steps;
}

function personAt(actor, t) {
  const step = SCHEDULES[actor.i].find(s => t < s.end);
  if (!step || t < step.begin) return null;
  const u = clamp((t - step.begin) / (step.end - step.begin)), party = t > CURTAIN;
  const { from, to } = step, up = to.y < from.y;
  return {
    actor, x: lerp(from.x, to.x, u), y: lerp(from.y, to.y, u), seated: Boolean(step.seated),
    pose: party ? 'cheer' : step.pose, facing: to.x < from.x ? -1 : 1,
    back: !party && (step.pose === 'walk' ? up && !step.carry : step.pose === 'use'),
    carry: party ? null : step.carry, job: party ? null : step.job,
  };
}
const peopleAt = t => ACTORS.map(actor => personAt(actor, t)).filter(Boolean);

// The pigeon's visits to newcomers; `place` turns a spot on the map into one on the picture.
function planDeliveries(place) {
  const visits = [];
  TEAM.forEach(actor => {
    const begin = Math.max(visits.length ? visits.at(-1).begin + 1.9 : 0, actor.start + .2), person = personAt(actor, begin + .9);
    if (!person || begin >= actor.start + 4 || begin >= CURTAIN - 2) return;
    const { x, y } = place(person);
    visits.push({ begin, to: spot(x - 20, y - 34) });
  });
  return visits;
}
function pigeonAt(t) {
  const trip = DELIVERIES.find(d => t >= d.begin && t < d.begin + 1.8);
  if (!trip) return { ...PERCH, facing: -1, flying: false, letter: false };
  const u = (t - trip.begin) / 1.8, outbound = u < .5, k = ease(outbound ? u * 2 : u * 2 - 1);
  const [from, to] = outbound ? [PERCH, trip.to] : [trip.to, PERCH];
  return {
    x: lerp(from.x, to.x, k), y: lerp(from.y, to.y, k) - Math.sin(k * Math.PI) * 22,
    facing: to.x >= from.x ? 1 : -1, flying: true, letter: outbound,
  };
}

function tally(t) {
  const past = EVENTS.filter(e => e.t <= t), counts = KINDS.map(() => 0), heat = KINDS.map(() => 0), busy = new Map();
  past.forEach(e => {
    counts[e.kind]++;
    const fresh = 1 - (t - e.t) / .8;
    if (fresh <= 0) return;
    heat[e.kind] = Math.max(heat[e.kind], fresh);
    busy.set(e.who, { job: e, fresh });
  });
  return {
    past, counts, heat, busy, lines: past.reduce((sum, e) => sum + e.lines, 0),
    tokens: TOKENS.reduce((sum, [at, n]) => (at <= t ? sum + n : sum), 0),
    second: t > CURTAIN ? SHOW.realSeconds : past.length ? past.at(-1).second : 0,
  };
}
