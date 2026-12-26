// The clock of a show: who works where and when. Everyone is in place before a job starts and stays until the next one.
// A map file loaded before says where the seats are, how to get from one to another (route, legTime, gaitOf), which one a job or a rest takes (seatFor, restFor, lastRest), how much of the usual time the lead needs for a way while still alone (LONE_PACE), after how long a wait (pauseAt, lingerOf), and who goes home early (leaves).
const CALLS = SHOW.events.map(([at, who, kind, word, lines, second, action, failed, took], id) => {
  const [deed, phase] = SHOW.actions[action];
  // A helper is sent off at once, however long the call then waits for them.
  const lasted = KINDS[kind] === 'agent' && !failed ? 0 : took;
  return { id, at, who, kind, name: KINDS[kind], action, deed, phase, lines, failed, ok: !failed && took !== null, s: second, e: Math.max(second, Math.min(second + lasted, SHOW.realSeconds)), tokens: 0 };
});
SHOW.tokens.forEach(([at, n]) => { const call = CALLS.find(c => c.at >= at); if (call) call.tokens += n; });
const ALL_TOKENS = SHOW.tokens.reduce((sum, [, n]) => sum + n, 0);
const repairs = (broken, call) => call.ok && call.who === broken.who && call.action === broken.action && call.s >= broken.e;
CALLS.filter(c => c.failed).forEach(call => {
  const repair = CALLS.find(c => repairs(call, c));
  if (repair) repair.isRepair = true;
});
const makes = CALLS.filter(c => c.ok && (c.name === 'write' || c.deed === '處理影片'));
// A session that hardly wrote fills the screen with everything that went well.
const PIECES = new Set(makes.length * 20 >= CALLS.length && makes.length ? makes : CALLS.filter(c => c.ok));

const travel = (() => {
  const known = new Map();
  return (from, to) => {
    const way = `${from.x} ${from.y} ${to.x} ${to.y}`;
    if (!known.has(way)) known.set(way, route(from, to).slice(1).reduce((sum, p, i, path) => sum + legTime(i ? path[i - 1] : from, p), 0));
    return known.get(way);
  };
})();

// Real time is squeezed onto the show's length: long stretches shrink most, time in which nobody works shrinks to a moment, and order is kept.
const HELPERS = TEAM.filter(a => a.role === 'agent').length;
const SPAN = clamp(CALLS.length * 3.8, 8, HELPERS <= 3 ? 45 : HELPERS <= 12 ? 76 : 104), OPENED = INTRO + .3;
const MOMENTS = [...new Set([0, ...CALLS.flatMap(c => [c.s, c.e]), ...ACTORS.map(a => a.born)])].sort((a, b) => a - b);
const WEIGHTS = (() => {
  const spans = CALLS.filter(c => c.e > c.s).sort((a, b) => a.s - b.s);
  let reach = 0, n = 0;
  return MOMENTS.slice(1).map((m, i) => {
    while (n < spans.length && spans[n].s <= MOMENTS[i]) reach = Math.max(reach, spans[n++].e);
    return { long: Math.sqrt(Math.min(16, m - MOMENTS[i])), busy: reach >= m };
  });
})();
const stepOf = (i, pace) => (WEIGHTS[i].busy ? pace * WEIGHTS[i].long : Math.min(1.5, pace * WEIGHTS[i].long * .35));
const PACE = SPAN / (WEIGHTS.reduce((sum, w) => sum + (w.busy ? w.long : w.long * .35), 0) || 1);
const guess = (() => {
  const at = new Map([[0, 0]]);
  MOMENTS.slice(1).forEach((m, i) => at.set(m, at.get(MOMENTS[i]) + stepOf(i, PACE)));
  return (from, to) => at.get(to) - at.get(from);
})();

// Seconds of the show one stretch of work gets, walking included.
const ROOM = CROWD ? 11 : 4.2;
const matters = call => Boolean(call.failed || call.isRepair);
// Neighbouring calls of one person become one stretch of work until there is time to act them all: close ones first, failures and repairs last, a failure and its repair last of all.
function stretchesOf(calls, room) {
  if (!calls.length) return [];
  const groups = [];
  calls.forEach(call => {
    const last = groups.at(-1);
    if (last && call.s < last.until && !matters(call) && !matters(last.lead)) Object.assign(last, { until: Math.max(last.until, call.e), calls: [...last.calls, call], lead: call.e - call.s > last.lead.e - last.lead.s ? call : last.lead });
    else groups.push({ lead: call, calls: [call], until: call.e });
  });
  const most = Math.max(1, Math.floor(clamp(guess(calls[0].s, Math.max(...calls.map(c => c.e))), 3 * ROOM, SPAN) / room));
  const cost = (a, b) => (matters(a.lead) ? (matters(b.lead) ? (a.lead.failed && !b.lead.failed ? 20 : 9) : 6) : 0) + (a.lead.kind !== b.lead.kind) + Math.max(0, guess(a.until, b.calls[0].s)) + Math.min(a.calls.length, b.calls.length) * .01 + Math.max(a.calls.length, b.calls.length) * .001;
  while (groups.length > most) {
    let best = 0, least = Infinity;
    for (let i = 0; i + 1 < groups.length; i++) { const now = cost(groups[i], groups[i + 1]); if (now < least) [best, least] = [i, now]; }
    const [a, b] = groups.splice(best, 2), first = !matters(b.lead) && (matters(a.lead) || a.lead.e - a.lead.s >= b.lead.e - b.lead.s), lead = first ? a.lead : b.lead;
    // A failure is acted the moment it happens, so its stretch ends with it.
    groups.splice(best, 0, { lead, calls: [...a.calls, ...b.calls], until: matters(lead) ? lead.e : Math.max(a.until, b.until) });
  }
  return groups.map(({ lead, calls: all, until }) => ({ ...lead, calls: all, s: all[0].s, until, took: all.reduce((sum, c) => sum + c.e - c.s, 0) }));
}
const isPiece = job => job.calls.some(c => PIECES.has(c));
const mendedBy = (fixes, job) => fixes.find(f => f.fixed === job);
const played = job => (job.name === 'agent' ? 1.2 : clamp(.7 + .42 * Math.sqrt(job.took), 1.2, 4)), longest = job => (job.name === 'agent' ? 1.2 : Math.max(played(job) * 3, HELPERS ? 0 : 9));

// One pass over the session in its real order. Everything is told at its own real moment; where acting needs more time than there is, the moment waits (`strict`) or that person runs late.
function setTheClock(rooms, pace, strict) {
  const jobs = ACTORS.flatMap(actor => stretchesOf(CALLS.filter(c => c.who === actor.i), rooms[actor.i])).sort((a, b) => a.s - b.s || a.id - b.id), rests = [], told = [];
  const fixes = jobs.filter(j => j.failed).map(broken => {
    const job = jobs.find(j => j !== broken && j.s >= broken.s && j.calls.some(c => repairs(broken, c)));
    return { broken, heal: job && job.calls.find(c => repairs(broken, c)), fixed: job && !job.failed ? job : undefined };
  });
  const free = ACTORS.map(() => OPENED), at = ACTORS.map(a => (a.i ? DOOR : BOSS)), kindAt = ACTORS.map(() => null), taken = {}, active = ACTORS.map(() => null), queue = ACTORS.map(() => []), pushed = ACTORS.map(() => 0), left = ACTORS.map(a => jobs.filter(j => j.who === a.i).length);
  let x = OPENED, now = 0, alone = true;
  const need = (when, who) => {
    if (when > x && strict) { pushed[who] += when - x; x = when; }
    return Math.max(when, x);
  };
  const release = (place, when) => { if (place.key) taken[place.key] = when; };
  const settle = (who, place, pace = 1) => { const open = taken[place.key] || 0; taken[place.key] = Infinity; free[who] = Math.max(free[who] + travel(at[who], place) * pace, open) + .3; at[who] = place; };
  function start(job) {
    const { who } = job;
    if (active[who]) return queue[who].push(job);
    active[who] = job;
    job.pace = alone && !who ? LONE_PACE : 1;
    if (x - free[who] > pauseAt(who, at[who])) {
      const place = restFor(who, at[who], c => (taken[c.key] || 0) <= free[who], job);
      if (place) { release(at[who], free[who]); rests.push({ who, t0: free[who], place }); settle(who, place); kindAt[who] = null; job.rested = true; }
    }
    if (kindAt[who] !== job.kind) {
      const when = Math.max(free[who], x - 1), seat = seatFor(job, at[who], s => (taken[s.key] || 0) <= when, Math.max(0, x - free[who]) + Math.max(played(job), guess(job.s, job.until)));
      if (seat.key !== at[who].key) {
        release(at[who], Math.max(free[who], x - travel(at[who], seat)));
        settle(who, seat, job.pace);
      }
      kindAt[who] = job.kind;
    }
    Object.assign(job, { seat: at[who], ready: free[who], due: x });
  }
  function end(job) {
    const { who } = job;
    if (active[who] !== job) return;
    job.t1 = need(job.ready + played(job), who);
    if (matters(job)) told[job.id] = job.t1;
    free[who] = job.t1 + (job.failed ? 2.2 : mendedBy(fixes, job) ? 1.8 : .2);
    const fix = who && fixes.find(f => f.broken === job), mended = who && mendedBy(fixes, job), seat = besideOf(job.seat), away = travel(at[0], seat);
    // After helping, the lead goes back to their own place.
    const errand = begin => { release(at[0], begin); free[0] = Math.max(begin + away, job.t1) + 1.8 + travel(seat, BOSS); at[0] = BOSS; kindAt[0] = null; };
    const early = Math.max(free[0], job.t1 - away - .1), soon = Math.max(free[0], job.t1 + .2);
    if (fix && !active[0] && soon + away < job.t1 + 2.3) {
      fix.visit = { begin: soon, seat, arrived: soon + away };
      free[who] = Math.max(free[who], soon + away + 1.7);
      errand(soon);
    } else if (mended && !active[0] && early + away < job.t1 + .7) {
      mended.party = { begin: early, seat };
      errand(early);
    }
    active[who] = null;
    if (!--left[who]) release(job.seat, free[who] + (leaves(who) ? 0 : lingerOf(who)));
    const next = queue[who].shift();
    if (next) { start(next); if (next.until <= now) end(next); }
  }
  // At one and the same second: first what ends, then what the lead begins, then newcomers, then everybody else.
  const steps = [
    ...ACTORS.map(a => ({ at: a.born, rank: 2, job: a.i, act: () => { a.start = free[a.i] = x; alone = false; } })).slice(1),
    ...jobs.flatMap((job, n) => {
      const rank = when => (when > job.s ? 0 : job.who ? 3 : 1), tells = job.calls.filter(c => !(matters(job) && c.id === job.id)).sort((a, b) => a.e - b.e || a.id - b.id);
      return [{ at: job.s, rank: rank(job.s), job: n, act: () => start(job) },
        ...tells.map((call, k) => ({ at: call.e, rank: rank(call.e), job: n, act: () => { told[call.id] = k || job.ready === undefined || job.t1 ? x : need(job.ready + .25, job.who); } })),
        { at: job.until, rank: rank(job.until), job: n, act: () => end(job) }];
    })].map((step, n) => ({ ...step, n })).sort((a, b) => a.at - b.at || a.rank - b.rank || a.job - b.job || a.n - b.n);
  const map = [];
  let n = 0;
  MOMENTS.forEach((moment, i) => {
    now = moment;
    if (i) x += stepOf(i - 1, pace);
    const into = x;
    while (n < steps.length && steps[n].at === moment) steps[n++].act();
    map.push([moment, into, x]);
  });
  jobs.forEach(job => {
    job.t0 = Math.max(job.ready, Math.min(job.due, job.t1 - played(job)));
    if (!job.rested) job.t0 = clamp(job.t1 - longest(job), job.ready, job.t0);
  });
  // Somebody is always at it: whoever is next begins as early as they can, and until then somebody keeps at what they are doing.
  const mayStayUntil = job => {
    const { who, seat, t1 } = job, later = jobs.filter(j => j.who === who && j.t0 >= t1).sort((a, b) => a.t0 - b.t0)[0], rest = rests.find(r => r.who === who && r.t0 >= t1);
    const way = rest && later && rest.t0 < later.t0 ? travel(seat, rest.place) + travel(rest.place, later.seat) : later && travel(seat, later.seat) * later.pace;
    const errands = who ? [] : fixes.flatMap(f => [f.visit, f.party]).filter(e => e && e.begin >= t1).map(e => e.begin), taker = jobs.filter(j => j !== job && j.seat.key === seat.key && j.t0 >= t1).map(j => j.t0 - 1.5);
    return Math.min(...errands, ...taker, later ? later.t0 - way - .6 : Infinity);
  };
  const inOrder = [...jobs].sort((a, b) => a.t0 - b.t0);
  inOrder.reduce((busy, job, n) => {
    if (job.t0 > busy + 1.5 && job.name !== 'agent') job.t0 = clamp(busy + .8, job.ready - .2, job.t0);
    if (job.t0 > busy + 1.5) {
      const [longer, until] = inOrder.slice(0, n).filter(j => !matters(j) && !mendedBy(fixes, j)).map(j => [j, Math.min(job.t0, mayStayUntil(j))]).sort((a, b) => b[1] - a[1])[0] || [];
      if (until > busy) longer.t1 = busy = until;
    }
    return Math.max(busy, job.t1 + (job.failed ? 1.1 : 0));
  }, OPENED);
  const gathered = ACTORS.map(({ i }) => free[i] + Math.max(travel(at[i], gatherSpot(i)), i ? 0 : travel(BOSS, gatherSpot(0))) + .3);
  return { JOBS: jobs, FIXES: fixes, RESTS: rests, READY: Math.max(...gathered), TOLD_AT: told, MAP: map, pushed, end: Math.max(...jobs.map(j => j.t1), ...told.filter(Boolean)) };
}
// Whoever holds the others up has their work folded further; then the pace is set so that the work fills its time.
const { JOBS, FIXES, RESTS, READY, TOLD_AT, MAP } = (() => {
  const rooms = ACTORS.map(() => ROOM), limit = OPENED + Math.max(SPAN * 1.04, 20);
  let plan = setTheClock(rooms, 0, true);
  for (let tries = 0; tries < 14 && plan.end > limit; tries++) {
    const most = Math.max(...plan.pushed);
    plan.pushed.forEach((n, who) => { if (n > most * .5) rooms[who] *= 1.3; });
    plan = setTheClock(rooms, 0, true);
  }
  const strict = plan.end <= limit + 6;
  let [low, high] = [0, PACE * 3];
  for (let tries = 0; tries < 8; tries++) {
    const middle = (low + high) / 2;
    if (setTheClock(rooms, middle, strict).end > OPENED + SPAN) high = middle; else low = middle;
  }
  return setTheClock(rooms, low, strict);
})();
const mends = job => Boolean(mendedBy(FIXES, job));
// Which real second it is at a moment of the show.
function secondAt(t) {
  const i = MAP.findIndex(([, into]) => into > t);
  if (i < 1) return i ? MAP.at(-1)[0] : 0;
  const [from, , out] = MAP[i - 1], [to, into] = MAP[i];
  return t <= out ? from : lerp(from, to, (t - out) / (into - out));
}
JOBS.forEach(job => [...job.calls].sort((a, b) => TOLD_AT[a.id] - TOLD_AT[b.id]).reduce((from, call) => Object.assign(call, { from: Math.min(from, TOLD_AT[call.id] - .2), t: TOLD_AT[call.id] }).t, job.t0));

const WORK_END = Math.max(...JOBS.map(j => j.t1), ...CALLS.map(c => c.t)), GATHERED = Math.max(WORK_END + 2.6, READY), CURTAIN = GATHERED + 1.4, TOTAL = CURTAIN + 8;
const EVENTS = CALLS.map(c => ({ ...c, second: c.e })).sort((a, b) => a.t - b.t || a.id - b.id);
const DUTIES = dutiesOf(CALLS);
// Every failure and every repair is named for a while, one after the other when several come at once, and all of them before the finale.
const NEWS = [.8, .6, .4, .2].map(gap => EVENTS.filter(e => e.failed || e.isRepair)
  .reduce((all, call) => { const t = Math.max(call.t, all.length ? all.at(-1).t + gap : 0); return [...all, { t, until: t + 2, job: { ...call, t1: t } }]; }, []))
  .find((all, i) => i === 3 || !all.length || all.at(-1).t < CURTAIN - 1);

const STEPS = ACTORS.map(actor => {
  const mine = JOBS.filter(j => j.who === actor.i), steps = [];
  let at = actor.i ? DOOR : BOSS, t = actor.i ? actor.start : 0;
  const stay = (until, pose, extra) => { if (until > t) { steps.push({ from: at, to: at, t0: t, t1: until, pose, ...extra }); t = until; } };
  const go = (to, extra, pace = 1) => {
    route(at, to).slice(1).forEach(p => {
      const took = legTime(at, p) * pace;
      if (took) steps.push({ from: at, to: p, t0: t, t1: t += took, pose: gaitOf(at, p), ...extra });
      at = p;
    });
    at = to;
  };
  const plans = [...mine.map(job => ({ job, t0: job.t0, to: job.seat })), ...RESTS.filter(r => r.who === actor.i).map(r => ({ rest: true, t0: r.t0, to: r.place })),
    ...(actor.i ? [] : FIXES.flatMap(fix => [fix.visit && { visit: fix, t0: fix.visit.begin, to: fix.visit.seat }, fix.party && { party: fix, t0: fix.party.begin, to: fix.party.seat }].filter(Boolean)))];
  const over = mine.length ? mine.at(-1).t1 + (mine.at(-1).failed ? 2 : .3) : actor.start;
  const wanted = actor.i && mine.length && JOBS.some(j => j.t0 > over && j.seat.key === mine.at(-1).seat.key);
  const corner = !leaves(actor.i) && (wanted || GATHERED - over > lingerOf(actor.i)) && lastRest(actor.i, over);
  if (corner) plans.push({ rest: true, t0: over, to: corner });
  plans.sort((a, b) => a.t0 - b.t0);
  plans.forEach((plan, n) => {
    const { job, to, rest, visit, party } = plan, last = n ? plans[n - 1].job : null, next = plans[n + 1];
    if (job) {
      stay(plan.t0 - travel(at, to) * job.pace - .25, 'wait', { last });
      go(to, { hurry: job.pace < 1 }, job.pace);
      stay(plan.t0, 'wait', { last: job });
      stay(job.t1, 'work', { job });
      const comfort = job.failed && FIXES.find(f => f.broken === job).visit;
      if (job.failed) stay(Math.max(t + 1.1, comfort ? comfort.arrived + 1.5 : 0), 'shock', { job });
      else if (mends(job)) stay(t + 1.6, 'cheer', { job });
      return;
    }
    stay(plan.t0, 'wait', { last });
    go(to, { hurry: Boolean(visit) });
    if (rest) return stay(next ? next.t0 - travel(at, next.to) - .25 : GATHERED - travel(at, gatherSpot(actor.i)) - .1, 'rest');
    if (visit) stay(t + 1.6, 'pat', { visit });
    else { stay(party.fixed.t1, 'wait'); stay(Math.max(t, party.fixed.t1) + 1.6, 'cheer'); }
    // The boss leaves the machine free again, unless the next call comes too soon.
    if (!next || next.t0 - t > travel(at, BOSS) + (next.job ? travel(BOSS, next.to) + .8 : 0)) go(BOSS);
  });
  if (leaves(actor.i)) {
    stay(over, 'wait');
    go(DOOR);
    return steps;
  }
  const place = gatherSpot(actor.i);
  stay(GATHERED - travel(at, place) - .1, 'wait', { last: mine.at(-1) });
  go(place);
  stay(TOTAL + 1, 'wait', { gathered: true });
  return steps;
});
function personAt(actor, t) {
  const step = STEPS[actor.i].find(s => t < s.t1);
  if (!step || t < step.t0) return null;
  const u = (t - step.t0) / (step.t1 - step.t0), { from, to } = step;
  return { ...step, actor, x: lerp(from.x, to.x, u), y: lerp(from.y, to.y, u), facing: to.x < from.x ? -1 : 1, pose: t > CURTAIN ? 'cheer' : step.pose };
}
const peopleAt = t => ACTORS.map(actor => personAt(actor, t)).filter(Boolean);

function phaseAt(t) {
  const lately = EVENTS.filter(e => e.t <= t && e.phase).slice(-5), [top] = ranked(lately.map(e => e.phase).reverse());
  return top ? top[0] : null;
}
function tally(t) {
  const past = EVENTS.filter(e => e.t <= t), counts = KINDS.map(() => 0), heat = KINDS.map(() => 0);
  past.forEach(e => { counts[e.kind]++; heat[e.kind] = Math.max(heat[e.kind], 1 - (t - e.t) / .8); });
  const over = past.length === EVENTS.length, sum = key => past.reduce((all, e) => all + e[key], 0);
  return { past, counts, heat, lines: sum('lines'), tokens: over ? ALL_TOKENS : sum('tokens'), second: over ? SHOW.realSeconds : Math.floor(CALLS.reduce((least, c) => (c.from > t ? Math.min(least, c.s) : least), secondAt(t))) };
}

const DELIVERIES = [];
[...TEAM].sort((a, b) => a.start - b.start).forEach(actor => {
  const begin = Math.max(actor.start + .1, DELIVERIES.length ? DELIVERIES.at(-1).begin + 1.9 : 0), person = personAt(actor, begin + .9);
  if (person && begin < actor.start + 3 && begin < CURTAIN - 2) DELIVERIES.push({ begin, to: spot(person.x - 16, person.y - 34) });
});
function pigeonAt(t) {
  const trip = DELIVERIES.find(d => t >= d.begin && t < d.begin + 1.8);
  if (!trip) return { ...PERCH, facing: -1, flying: false, letter: false };
  const u = (t - trip.begin) / 1.8, out = u < .5, k = ease(out ? u * 2 : u * 2 - 1), [from, to] = out ? [PERCH, trip.to] : [trip.to, PERCH];
  return { x: lerp(from.x, to.x, k), y: lerp(from.y, to.y, k) - Math.sin(k * Math.PI) * 18, facing: to.x >= from.x ? 1 : -1, flying: true, letter: out };
}

// The big screen is as full as the share of the writes already done, and cracked from a failure until its repair.
const partOf = (job, t) => clamp((t - job.t0) / (job.t1 - job.t0));
const shareAt = t => (PIECES.size ? [...PIECES].reduce((sum, c) => sum + clamp((t - c.from) / (c.t - c.from)), 0) / PIECES.size : 0);
const FAULTS = EVENTS.filter(e => e.failed).map(e => ({ t: e.t, healed: CALLS.find(c => repairs(e, c))?.t ?? TOTAL }));
function brokenAt(t) {
  const fault = FAULTS.filter(f => t >= f.t && t < f.healed + .7).at(-1);
  return fault && { share: shareAt(fault.t), healed: t - fault.healed, since: t - fault.t };
}
