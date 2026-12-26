// Where things stand in the command centre: eight stations along the wall, the command platform, and rows of desks in front of it.
const STATION_AT = { read: 48, write: 118, run: 188, other: 258, agent: 320, skill: 382, web: 452, mcp: 522 };
const WALL = 166, DOOR = { ...spot(592, 174), key: 'door' }, BOSS = { ...spot(320, 210), key: 'console' }, PERCH = spot(366, 193);
const PLATFORM = { owner: 'command', x: 244, y: 203, w: 152, h: 42 };
// A tool specialist is called in when the first job of their kind comes up.
const ACTORS = SHOW.actors.map((actor, i) => ({ ...actor, i, born: actor.role === 'tool' ? SHOW.events.find(e => e[1] === i)[5] : actor.born })), TEAM = ACTORS.slice(1), CROWD = TEAM.length > 8;

// With more than one row of desks, what people do is told on their name plates and kept low, so that no row hides the next.
const PLATED = TEAM.length > 7;
const MAX_DESKS = 28, COLUMNS = TEAM.length > 14 ? 10 : 7, SPACING = 540 / (COLUMNS - 1), DESK_WIDTH = COLUMNS > 7 ? 40 : 44;
const DESK_ROWS = COLUMNS > 7 ? [258, 300, 342] : PLATED ? [284, 334] : [304];
const DESKS = range(clamp(TEAM.length, 7, MAX_DESKS)).map(k => ({ k, row: Math.floor(k / COLUMNS), x: 50 + k % COLUMNS * SPACING, y: DESK_ROWS[Math.floor(k / COLUMNS)] }));
const GAPS = range(COLUMNS - 1).map(k => 50 + (k + .5) * SPACING);
// A small team spreads over the row; from the 29th on, people take over the desk of whoever is done first.
const lastSecond = i => SHOW.events.reduce((last, e) => (e[1] === i ? Math.max(last, e[5] + e[8]) : last), ACTORS[i].born);
const DESK_OF = [null, ...TEAM.slice(0, MAX_DESKS).map((_, n) => DESKS[TEAM.length < 7 ? Math.round((n + .5) * 7 / TEAM.length - .5) : n])], BEFORE = new Map();
TEAM.slice(MAX_DESKS).sort((a, b) => a.born - b.born).reduce((holders, { i }) => {
  const [first, ...rest] = holders.sort((a, b) => lastSecond(a) - lastSecond(b));
  BEFORE.set(i, first);
  DESK_OF[i] = DESK_OF[first];
  return [...rest, i];
}, TEAM.slice(0, MAX_DESKS).map(a => a.i));
const LEAVERS = new Set(BEFORE.values()), deskOf = i => DESK_OF[i], leaves = i => LEAVERS.has(i);
const deskAt = p => DESKS.find(d => d.x === p.x && d.y === p.y);
const OBSTACLES = [PLATFORM, ...DESKS.map(d => ({ owner: d.k, x: d.x - DESK_WIDTH / 2, y: d.y - 3, w: DESK_WIDTH, h: 18 }))];

const POST_LINE = PLATED ? 212 : 224, POSTS = {
  read: [48], write: [118], run: [188], other: [234], agent: [280], skill: [408], web: [456], mcp: [522],
};
const postsOf = name => POSTS[name].map((x, k) => ({ key: `post ${name} ${k}`, x, y: name === 'agent' ? 198 : POST_LINE, side: name === 'agent' || x > 320 ? 1 : -1 }));
// Between the stations, then behind the desks, then wherever the floor is open.
const FLOOR = [...[83, 557, 153, 487, 223, 417].map(x => spot(x, 204)), ...[80, 560, 140, 500, 200, 440].map(x => spot(x, 236)), ...range(30).map(k => spot(k % 2 ? 608 - k * 6 : 32 + k * 6, 240))].map((at, k) => ({ ...at, key: `floor ${k}`, side: k % 2 ? -1 : 1 }));
const homeOf = i => (i ? { key: `desk ${deskOf(i).k}`, x: deskOf(i).x, y: deskOf(i).y, side: -1 } : { ...BOSS, side: -1 });
const hasDesk = (who, second, isFree) => !BEFORE.has(who) || lastSecond(BEFORE.get(who)) < second && isFree(homeOf(who));
// Without a desk: the station of the work, else the spot they have, else any other station, and only then the floor.
const standFor = (who, name, from, isFree) => [...postsOf(name), ...(from.key === 'door' ? [] : [from]), ...KINDS.flatMap(postsOf), ...FLOOR].find(place => place.key === from.key || isFree(place)) || { ...FLOOR[who % FLOOR.length], key: `floor for ${who}` };

const STRIDE = 210, LONE_PACE = 1;
const legTime = (a, b) => Math.hypot(a.x - b.x, a.y - b.y) / STRIDE;
const gaitOf = () => 'walk';
const byPlatform = (p, slack) => p.x > PLATFORM.x - slack && p.x < PLATFORM.x + PLATFORM.w + slack && p.y > PLATFORM.y && p.y < PLATFORM.y + PLATFORM.h;
const isClear = path => path.slice(1).every((b, i) => range(41).every(n => !byPlatform({ x: lerp(path[i].x, b.x, n / 40), y: lerp(path[i].y, b.y, n / 40) }, 5)));
const CORNERS = [[237, 197], [403, 197], [403, 248], [237, 248]].map(at => spot(...at));
const AROUND = [[], ...CORNERS.map(p => [p]), ...CORNERS.flatMap((p, i) => [[p, CORNERS[(i + 1) % 4]], [CORNERS[(i + 1) % 4], p]])];
// From a seat to open floor: up from the console, or between the desks to the aisle.
function wayOut(p, towards) {
  if (p.y === BOSS.y) return [p, spot(p.x, 197)];
  const row = DESK_ROWS.findIndex(y => p.y === y || p.y === y - 9);
  if (row < 0) return [p];
  const alley = spot(p.x, DESK_ROWS[row] - 9);
  if (!row) return [p, alley];
  const [gap] = [...GAPS].sort((a, b) => Math.abs(a - p.x) + Math.abs(a - towards.x) - Math.abs(b - p.x) - Math.abs(b - towards.x));
  return [p, alley, spot(gap, alley.y), spot(gap, DESK_ROWS[0] - 9)];
}
function route(from, to) {
  if (from.x === to.x && from.y === to.y) return [from, to];
  const out = wayOut(from, to), back = wayOut(to, from).reverse(), size = path => path.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - path[i].x, p.y - path[i].y), 0);
  const [middle] = AROUND.map(via => [out.at(-1), ...via, back[0]]).filter(isClear).sort((a, b) => size(a) - size(b));
  return [...out, ...middle.slice(1, -1), ...back];
}

// Someone goes to a station when the way there is short against the time they have; everybody else does the same work at their own desk. With more people than desks the stations are for those without one.
const NEAR_ENOUGH = .4;
function seatFor({ who, name, s }, from, isFree, time) {
  const posts = !who && name === 'agent' ? [] : postsOf(name);
  if (ACTORS[who].role === 'tool') return posts[0];
  if (!hasDesk(who, s, isFree)) return standFor(who, name, from, isFree);
  const [post] = BEFORE.size ? [] : posts.filter(isFree);
  return post && travel(from, post) < NEAR_ENOUGH * time ? post : homeOf(who);
}
function restFor(who, from, isFree, { name, s }) {
  if (hasDesk(who, s, isFree)) return from.key.startsWith('desk') || from.key === 'console' ? undefined : homeOf(who);
  return from.key === 'door' ? standFor(who, name, from, isFree) : undefined;
}
const pauseAt = (who, place) => (place.key === 'door' ? .3 : 2.5);
const lingerOf = () => 0;
// Whoever waits for a desk stays put until the one before them has gone.
const lastRest = i => (JOBS.some(j => j.who === BEFORE.get(i) && !JOBS.some(own => own.who === i && own.t1 > j.t1 + 2)) ? null : homeOf(i));
const gatherSpot = i => (i ? spot(homeOf(i).x, homeOf(i).y) : BOSS);
// Where the commander stands to help: beside the person, behind the desks.
const besideOf = seat => (seat.key === 'console' ? BOSS : deskAt(seat) ? spot(seat.x - 24, seat.y - 9) : spot(seat.x + (seat.x < 210 || seat.x > 320 && seat.x < 430 ? 24 : -24), seat.y + 4));
