// Where things stand in the house: three floors, two lifts, a seat for every kind of work.
const TOP = 108, MIDDLE = 230, GROUND = 318, LIFTS = [146, 622], DOOR = spot(590, GROUND), BOSS = spot(424, GROUND), PERCH = spot(470, 16);
const SCREEN = { x: 264, y: 117, w: 240, h: 74 };
const ACTORS = SHOW.actors.map((actor, i) => ({ ...actor, i })), TEAM = ACTORS.slice(1), CROWD = TEAM.length > 8;
const SEATS = {
  read: [CROWD ? [174, 200, 226, 252, 278, 304] : [178, 206, 234, 262, 288], TOP], skill: [[332, 360, 388, 414], TOP], web: [[466, 502, 538, 574, 598], TOP],
  write: [[240, 528, 190, 580, ...(CROWD ? [270, 498, 215, 553, 165, 604] : [])], MIDDLE],
  run: [CROWD ? [168, 200, 232, 264, 296, 328, 360] : [172, 224, 276], GROUND], agent: [[388, 456], GROUND],
  mcp: [CROWD ? [456, 486, 516] : [466, 514], GROUND], other: [CROWD ? [546, 566] : [564], GROUND],
};
const CUSHIONS = [...range(12).map(k => 304 + k * 15), ...range(11).map(k => 311 + k * 15)];
// Where someone stands to help: beside the person, on the side with room.
const besideOf = seat => spot(seat.x + (seat.y === GROUND && seat.x > 200 ? -26 : 26), seat.y);
const RESTING = MIDDLE;

function gatherSpot(i) {
  if (!i) return spot(366, MIDDLE);
  const side = i % 2 ? -1 : 1, step = Math.min(30, 200 / Math.ceil(TEAM.length / 2));
  return spot(384 + side * (24 + Math.ceil(i / 2) * step), MIDDLE);
}

const WALK = 185, LIFT = 260, LONE_PACE = .72;
function route(from, to) {
  if (from.y === to.y) return [from, to];
  const detour = shaft => Math.abs(from.x - shaft) + Math.abs(to.x - shaft), shaft = detour(LIFTS[0]) <= detour(LIFTS[1]) ? LIFTS[0] : LIFTS[1];
  return [from, spot(shaft, from.y), spot(shaft, to.y), to];
}
const legTime = (a, b) => (a.y === b.y ? Math.abs(a.x - b.x) / WALK : Math.abs(a.y - b.y) / LIFT);
const gaitOf = (a, b) => (a.y === b.y ? 'walk' : 'lift');

// A seat for a stretch of work: a free place at its machine, the nearest first.
function seatFor(job, from, isFree) {
  const [xs, y] = !job.who && job.name === 'agent' ? [[BOSS.x], BOSS.y] : SEATS[job.name];
  const beside = range(4).flatMap(row => xs.map((x, k) => ({ row, k, x: x + (row % 2 ? 13 : 0) - Math.floor(row / 2) * 5 })));
  // When the places at the machine are full, people stand along its floor.
  const along = [165, 171].flatMap((left, n) => range(37).map(k => ({ row: 4 + n, k: 0, x: left + k * 12 })));
  const all = [...beside, ...along].map(place => ({ ...place, key: `${place.x} ${y}`, y }));
  const open = all.filter(isFree), near = seat => (job.name === 'write' ? seat.k * (CROWD ? 45 : 130) : 0) + travel(from, seat) * 40;
  return (open.length ? open.filter(s => s.row === open[0].row) : all.slice(-1)).sort((a, b) => near(a) - near(b))[0];
}
const restFor = (who, from, isFree) => CUSHIONS.map(x => ({ key: `${x} ${RESTING}`, x, y: RESTING })).find(isFree);
// Where somebody sits down for good: a cushion nobody else uses from then on, or else their place in the finale.
const KEPT = [];
function lastRest(i, from) {
  const inUse = RESTS.filter(r => JOBS.find(j => j.who === r.who && j.t0 > r.t0).t0 > from).map(r => r.place.x);
  const x = CUSHIONS.map((_, k) => CUSHIONS[(i + k) * 7 % CUSHIONS.length]).find(x => !inUse.includes(x) && !KEPT.includes(x));
  KEPT.push(x);
  return x ? spot(x, RESTING) : gatherSpot(i);
}
const PAUSE = CROWD ? 3.5 : 7, pauseAt = (who, place) => (who && place.key ? PAUSE : Infinity), lingerOf = i => (i ? PAUSE + 4 : Infinity);
const leaves = () => false;
