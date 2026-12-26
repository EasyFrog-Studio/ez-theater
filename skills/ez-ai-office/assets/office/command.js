// The command centre: big screen on top, office floor below. World units are 640x360.
const arrival = t => Math.max(0, ...TEAM.map(a => bump(t - a.start + .5, 1.6)));
function birdAt(t) {
  if (t > CURTAIN) {
    // The round over the hall begins at the perch.
    const u = t - CURTAIN, angle = Math.asin((PERCH.x - 320) / 230) + u * 1.5;
    return { x: 320 + Math.sin(angle) * 230, y: lerp(PERCH.y, 225 + Math.sin(angle * 2) * 28, ease(clamp(u))), facing: Math.cos(angle) > 0 ? 1 : -1, flying: true, letter: false };
  }
  return pigeonAt(t);
}
function alongPath(path, u) {
  let rest = u * path.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - path[i].x, p.y - path[i].y), 0);
  for (let i = 1; i < path.length; i++) {
    const [a, b] = [path[i - 1], path[i]], part = Math.hypot(b.x - a.x, b.y - a.y);
    if (rest <= part || i === path.length - 1) return spot(lerp(a.x, b.x, part ? clamp(rest / part) : 1), lerp(a.y, b.y, part ? clamp(rest / part) : 1));
    rest -= part;
  }
}

function paintStation(b, kind) {
  const box = (color, x, y, w, h) => rect(b, color, x, y, w, h);
  b.save();
  b.translate(STATION_AT[KINDS[kind]], WALL);
  box('#0005', -25, 0, 50, 4);
  ({
    read: () => range(3).forEach(q => {
    box(OUTLINE, -25 + q * 17, -30, 16, 32);
    box('#7d8ca6', -24 + q * 17, -29, 14, 30);
    range(3).forEach(r => {
      box('#5b6a86', -23 + q * 17, -28 + r * 10, 12, 8);
      box(COLORS[(q + r) % 3], -20 + q * 17, -25 + r * 10, 6, 2);
    });
  }),
    write: () => {
    box(OUTLINE, -24, -14, 48, 16);
    box('#a5784f', -23, -13, 46, 4);
    box('#7d5638', -23, -9, 46, 10);
    box(OUTLINE, -14, -29, 28, 17);
    box('#ffe9dd', -13, -28, 26, 14);
    [18, 12, 16, 9].forEach((w, r) => box('#ff7a59', -10, -26 + r * 3, w, 1));
  },
    run: () => range(3).forEach(q => {
    box('#060c16', -25 + q * 17, -31, 16, 33);
    box('#26364f', -24 + q * 17, -30, 14, 31);
  }),
    web: () => {
    box(OUTLINE, -22, -12, 44, 14);
    box('#4d6484', -21, -11, 42, 12);
    box('#8fa3c4', -2, -22, 4, 11);
    range(9).forEach(q => box(q < 2 ? '#fff' : '#c4d3ec', -14 + q, -32 + q, 28 - q * 2, 1));
    box('#52d6ff', -1, -36, 2, 6);
  },
    skill: () => {
    box(OUTLINE, -24, -30, 48, 32);
    box('#4b3f6e', -23, -29, 46, 30);
    range(8).forEach(q => {
      const x = -20 + q % 4 * 11, y = -26 + Math.floor(q / 4) * 14;
      box(COLORS[(q * 3 + 5) % 8], x, y, 3, 10);
      box('#dfe6f5', x - 1, y - 1, 5, 3);
    });
  },
    mcp: () => {
    box(OUTLINE, -24, -30, 48, 32);
    box('#3b4a86', -23, -29, 46, 30);
    range(21).forEach(q => box('#131a38', -19 + q % 7 * 6, -25 + Math.floor(q / 7) * 7, 3, 4));
  },
    other: () => {
    box(OUTLINE, -23, -14, 46, 16);
    box('#c98f62', -22, -13, 44, 4);
    box('#8f5f3d', -22, -9, 44, 10);
    box(OUTLINE, -17, -30, 17, 17);
    box('#d64f45', -16, -29, 15, 15);
    box('#2a1420', -13, -23, 9, 8);
    [4, 10, 16].forEach(x => box('#fff', x, -17, 4, 4));
  },
  })[KINDS[kind]]();
  b.restore();
}

const plugOf = desk => desk.x - DESK_WIDTH / 2 - 4;
function paintRoom() {
  const room = canvas(640, 360), b = room.getContext('2d'), wall = b.createLinearGradient(0, 0, 0, 170);
  wall.addColorStop(0, '#03060d');
  wall.addColorStop(1, '#0b1a2b');
  b.fillStyle = wall;
  b.fillRect(0, 0, 640, 170);
  rect(b, '#1a3552', 14, 4, 612, 130);
  rect(b, '#356791', 14, 4, 612, 1);
  rect(b, '#03101c', 18, 8, 604, 122);
  range(10).forEach(i => rect(b, '#0d2034', i * 64, 134, 2, 32));
  rect(b, '#1f4364', 0, 164, 640, 3);
  range(13).forEach(row => range(40).forEach(col => rect(b, (row + col) % 2 ? '#0a1522' : '#0d1a2a', col * 16, 167 + row * 16, 16, 16)));
  const pool = b.createLinearGradient(0, 167, 0, 300), sides = b.createRadialGradient(320, 200, 210, 320, 200, 420);
  pool.addColorStop(0, '#2f9fd62e');
  pool.addColorStop(1, '#2f9fd600');
  b.fillStyle = pool;
  b.fillRect(0, 167, 640, 133);
  sides.addColorStop(0, '#00000000');
  sides.addColorStop(1, '#000000a0');
  b.fillStyle = sides;
  b.fillRect(0, 134, 640, 226);
  const wire = '#15405a';
  TOOLS.forEach((tool, kind) => {
    if (KINDS[kind] === 'agent') return;
    rect(b, wire, STATION_AT[KINDS[kind]], 172, 1, 82 - kind * 2);
    rect(b, wire, 46, 254 - kind * 2, 548, 1);
    paintStation(b, kind);
  });
  DESKS.forEach(d => rect(b, wire, plugOf(d), 240, 1, d.y - 246));
  rect(b, OUTLINE, 572, 132, 40, 36);
  rect(b, '#5b7396', 574, 134, 36, 33);
  rect(b, '#0a1220', 577, 137, 30, 30);
  rect(b, '#3a5a80', 297, 160, 46, 2);
  rect(b, '#c77dff', 304, 162, 32, 1);
  [14, 626].forEach(x => {
    rect(b, OUTLINE, x - 7, 223, 14, 11);
    rect(b, '#e9eef7', x - 6, 224, 12, 9);
    range(18).forEach(q => rect(b, ['#3fae6a', '#2f8a55', '#6ad08a'][q % 3], x + (noise(q + x) - .5) * 20 - 2, 222 - noise(q * 3 + x) * 18, 5, 4));
  });
  return room;
}

// How strongly each kind of work is going on right now: it swells when somebody starts and fades when they stop.
function nowAt(t) {
  const now = tally(t), going = JOBS.filter(job => t >= job.t0 && t < job.t1), work = KINDS.map(() => 0);
  JOBS.forEach(job => { if (t >= job.t0 && t < job.t1 + .5) work[job.kind] = Math.max(work[job.kind], clamp((t - job.t0) * 4) * clamp((job.t1 + .5 - t) * 2)); });
  return { ...now, work, busy: new Map(going.map(job => [job.who, job])) };
}
function drawWall(c, t, { work }, people, coming) {
  const on = name => work[KINDS.indexOf(name)], step = name => (on(name) > .3 ? Math.floor(t * 6) : 0);
  range(54).forEach(i => rect(c, (i * 5 + Math.floor(i / 6) * 3 + step('run')) % 11 < 5 ? GREEN : '#17463c', 166 + i % 3 * 17 + i % 2 * 6, 139 + Math.floor(i / 6) * 3, 4, 1));
  range(21).forEach(i => (i * 3 + step('mcp')) % 7 < 2 && rect(c, COLORS[i % 8], 503 + i % 7 * 6, 141 + Math.floor(i / 7) * 7, 3, 4));
  const open = ease(Math.max(0, ...people.filter(p => p.actor.i).map(p => clamp(1.7 - Math.hypot(p.x - DOOR.x, p.y - DOOR.y) / 26)))), door = Math.round(15 * (1 - open));
  if (open > .05) {
    rect(c, '#ffe2a8', 577, 137, 30, 30);
    glow(c, 592, 160, 40, '#ffd08a', open * .8);
  }
  rect(c, '#8ca3c4', 577, 137, door, 30);
  rect(c, '#8ca3c4', 607 - door, 137, door, 30);
  rect(c, open > .05 ? '#7dff8a' : '#ff6b5e', 589, 133, 6, 2);
  work.forEach((h, kind) => {
    const x = STATION_AT[KINDS[kind]];
    glow(c, x, WALL - 14, 44, COLORS[kind], h * .8);
    c.save();
    c.translate(x, 196);
    c.scale(1, .42);
    glow(c, 0, 0, 58, COLORS[kind], h * .5);
    c.restore();
    if (h > .05) rect(c, COLORS[kind], x - 25, WALL + 1, 50, 1);
  });
  if (on('web')) range(3).forEach(i => { const k = (t * .8 + i / 3) % 1; ellipse(c, [452, 131], 5 + k * 16, 2 + k * 5, '#d6f6ff', 1, on('web') * (1 - k)); });
  glow(c, 320, 150, 320, '#2a86b8', .3 + coming * .14 + shareAt(t) * .16);
}
function drawHologram(c, t) {
  const spin = Math.sin(t * 1.6), width = Math.max(5, Math.round(44 * Math.abs(spin)));
  c.globalAlpha = .16;
  range(34).forEach(y => rect(c, '#a66bff', 314 - y * .5, 160 - y, 12 + y, 1));
  c.globalAlpha = .82;
  c.imageSmoothingEnabled = false;
  c.drawImage(PIGEON[1 + Math.floor(t * 9) % 6][spin > 0 ? 0 : 1], 320 - width / 2, 119, width, 44);
  c.globalAlpha = .3;
  range(12).forEach(i => rect(c, '#03060d', 300, 125 + i * 3, 40, 1));
  c.globalAlpha = 1;
  glow(c, 320, 146, 34, '#a66bff', .55);
}

// The station a job uses is wired to the desk it is done at; light runs to the desk for as long as it lasts.
function wirePath(job) {
  const x = STATION_AT[job.name], y = 254 - job.kind * 2, desk = deskAt(job.seat), end = desk ? spot(plugOf(desk), desk.y - 6) : spot(320, 228);
  return [spot(x, 172), spot(x, y), spot(end.x, y), end];
}
const PULSE = 1.7;
function drawWirePulses(c, t) {
  JOBS.filter(job => job.name !== 'agent' && !job.seat.key.startsWith('post') && !job.seat.key.startsWith('floor') && t > job.t0 && t < job.t1 + 1).forEach(job => {
    const path = wirePath(job);
    range(2).forEach(back => {
      const n = Math.floor((t - job.t0) / PULSE) - back, u = (t - job.t0 - n * PULSE) / 1.4;
      if (n < 0 || job.t0 + n * PULSE > job.t1 - .4 || u > 1.15) return;
      range(14).forEach(i => {
        const p = alongPath(path, clamp(u - i * .016)), big = i < 5;
        rect(c, i < 2 ? '#ffffff' : COLORS[job.kind], p.x - (big ? 1 : 0), p.y - (big ? 1 : 0), big ? 3 : 1, big ? 3 : 1);
      });
      const tip = alongPath(path, clamp(u));
      glow(c, tip.x, tip.y, 14, COLORS[job.kind], .8);
    });
  });
}

function drawPlatform(c, t, coming) {
  range(2).forEach(ring => range(72).forEach(i => {
    if (ring && i % 9 > 5) return;
    const angle = i / 72 * Math.PI * 2 + t * (ring ? -.3 : .2);
    rect(c, ring ? AMBER : CYAN, 320 + Math.cos(angle) * (ring ? 64 : 74), 224 + Math.sin(angle) * (ring ? 17 : 20), 2, 1);
  }));
  glow(c, 320, 220, 80 + coming * 30, CYAN, .2 + coming * .3);
}
// The nine lights are the eight kinds of work and, in the middle, the commander.
function drawConsole(c, now) {
  rect(c, OUTLINE, 288, 209, 64, 17);
  rect(c, '#4a78a0', 289, 210, 62, 3);
  rect(c, '#22405e', 289, 213, 62, 12);
  range(9).forEach(i => { const kind = i < 4 ? i : i - 1, lit = i === 4 || now.work[kind] > .1; rect(c, lit ? (i === 4 ? AMBER : COLORS[kind]) : '#132a40', 294 + i * 6, 217, 3, 2); });
  [298, 328].forEach(x => {
    rect(c, OUTLINE, x - 1, 199, 16, 11);
    rect(c, '#8fb3d0', x, 200, 14, 9);
  });
}
function drawPerch(c) {
  rect(c, OUTLINE, PERCH.x - 1, PERCH.y, 3, 30);
  rect(c, '#c98f62', PERCH.x, PERCH.y, 1, 30);
  rect(c, OUTLINE, PERCH.x - 9, PERCH.y, 19, 4);
  rect(c, '#c98f62', PERCH.x - 8, PERCH.y + 1, 17, 2);
  rect(c, OUTLINE, PERCH.x - 7, PERCH.y + 28, 15, 4);
}
function drawDesk(c, desk, owner, job) {
  const { x, y, k } = desk, left = x - DESK_WIDTH / 2, color = owner ? owner.look.main : '#22384f', lit = job ? COLORS[job.kind] : color;
  rect(c, '#0005', left, y + 14, DESK_WIDTH, 4);
  rect(c, OUTLINE, left, y - 3, DESK_WIDTH, 18);
  rect(c, job ? '#8db8dc' : '#5f86a8', left + 1, y - 2, DESK_WIDTH - 2, 3);
  rect(c, '#2a4866', left + 1, y + 1, DESK_WIDTH - 2, 13);
  rect(c, color, left + 1, y + 12, DESK_WIDTH - 2, 2);
  rect(c, OUTLINE, x + 2, y - 13, 17, 12);
  rect(c, job ? '#e6eefb' : owner ? '#6d8db3' : '#41597a', x + 3, y - 12, 15, 10);
  rect(c, job ? lit : owner ? color : '#2a3f5a', x + 9, y - 9, 3, 3);
  if (job) glow(c, x + 10, y - 8, 26, lit, .55);
  rect(c, '#fff', x - 17, y - 5, 8, 3);
  if (k % 3 === 0) rect(c, AMBER, x - 6, y - 6, 3, 4);
}
function drawPigeon(c, t) {
  const p = birdAt(t);
  if (p.flying) {
    rect(c, '#0004', p.x - 6, p.y + 24, 12, 3);
    range(5).forEach(i => rect(c, i % 2 ? '#ff8ad0' : '#c9b0ff', p.x - p.facing * (13 + i * 5), p.y - 6 + Math.sin(t * 9 + i) * 4, 2, 2));
  }
  glow(c, p.x, p.y - 8, 22, '#a66bff', .4);
  pigeon(c, p.x, p.y + (p.flying ? 6 : Math.floor(t * 2.5) % 5 === 0 ? 1 : 0), p.flying ? flap(t) : 0, p.facing);
  if (!p.letter) return;
  const x = p.x + p.facing * 15 - 5;
  rect(c, INK, x - 1, p.y - 1, 13, 10);
  rect(c, '#fff', x, p.y, 11, 8);
  rect(c, '#ff5f7a', x + 4, p.y + 2, 3, 3);
}

const HALL = paintRoom();
const seated = p => Boolean(p.actor.i && deskAt(p) && p.pose !== 'walk');
// What someone's hands do: the work itself, or how they take a failure and a success.
function gestureOf(p, t) {
  const { x, actor } = p, y = p.y + (seated(p) ? -3 : 0), chest = y - heightOf(actor.look);
  const low = PLATED || p.y === BOSS.y;
  if (p.pose === 'work') {
    const how = { s: t - p.job.t0, u: partOf(p.job, t), d: p.job.seat.side, low, stage: p.y === BOSS.y }, work = WORKS[p.job.name];
    return { hands: work.hands(x, y, actor.look, how), prop: c => work.paint(c, x, y, actor.look, how) };
  }
  // Over the head at a desk; at a station, where the names hang, on the side the work was on.
  const beside = low ? [x + 17, chest + 1] : seated(p) || !p.job ? [x, chest - 16] : [x + p.job.seat.side * 23, y - 6];
  if (p.pose === 'shock') return { hands: [[x - 8, chest - 5], [x + 8, chest - 5]], prop: c => { const s = t - p.job.t1; glow(c, x, chest, low ? 26 : 46, ALARM, .8 * clamp(2 - s)); warning(c, ...beside, s, low); } };
  if (p.pose === 'cheer' && p.job && t < CURTAIN) return { prop: c => approval(c, beside[0], beside[1] - (low ? 6 : 13), t - p.job.t1, low) };
  if (p.pose === 'pat') {
    const side = Math.sign(p.visit.broken.seat.x - x), reach = Math.floor(t * 5) % 2;
    return { hands: side > 0 ? [[x - 8, chest + 8], [x + 14, chest + 2 + reach]] : [[x - 14, chest + 2 + reach], [x + 8, chest + 8]],
      prop: c => range(3).forEach(i => { const k = (t * .9 + i / 3) % 1, px = x + side * (4 + i * 5), py = chest - 6 - k * 14; c.globalAlpha = 1 - k; rect(c, GREEN, px - 3, py - 1, 6, 2); rect(c, GREEN, px - 1, py - 3, 2, 6); c.globalAlpha = 1; }) };
  }
  return {};
}
function drawFloor(c, t, now, people) {
  const coming = arrival(t);
  c.drawImage(HALL, 0, 0);
  drawWall(c, t, now, people, coming);
  drawPlatform(c, t, coming);
  drawWirePulses(c, t);
  drawHologram(c, t);
  const layers = [{ y: BOSS.y + 9, draw: () => drawConsole(c, now) }, { y: PERCH.y + 31, draw: () => drawPerch(c) }];
  DESKS.forEach(desk => {
    const at = ownerOf(desk, people, t), job = people.find(p => p.pose === 'work' && deskAt(p) === desk)?.job;
    layers.push({ y: desk.y + 8, draw: () => drawDesk(c, desk, at && at.actor, job) });
  });
  people.forEach(p => {
    const y = p.y + (seated(p) ? -3 : 0), { hands, prop } = gestureOf(p, t), pose = { cheer: 'cheer', walk: 'walk', work: 'type' }[p.pose] || 'wait';
    if (p.job && p.pose === 'work') layers.push({ y: p.y - 1, draw: () => glow(c, p.x, y - 14, 40, COLORS[p.job.kind], .5) });
    layers.push({ y: p.y, draw: () => person(c, p.x, y, p.actor.i, p.actor.look, { pose, t, facing: p.pose === 'walk' ? p.facing : p.job ? p.job.seat.side : 1, back: p.pose === 'walk' && p.to.y < p.from.y - 6, hands }) });
    if (prop) layers.push({ y: p.y + (p.y === BOSS.y || seated(p) ? 9 : .5), draw: () => prop(c) });
  });
  layers.sort((a, b) => a.y - b.y).forEach(layer => layer.draw());
  drawPigeon(c, t);
}
// Whoever came first keeps the desk until they have left.
const ownerOf = (desk, people) => people.find(p => p.actor.i && deskOf(p.actor.i) === desk && !people.some(q => q.actor.i === BEFORE.get(p.actor.i)));

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const SIGNS = Object.entries(STATION_AT).map(([name, x]) => ({ x: x - 27, y: 170, w: 54, h: 7, text: `${TOOLBOX[name].station}・${TOOLBOX[name].plain}`, kind: KINDS.indexOf(name) })).concat({ x: 578, y: 170, w: 28, h: 7, text: '入口' });
const countOf = job => (job.calls.length > 1 ? `共 ${job.calls.length} 個動作` : `第 ${NTH[job.id]} 次`);
function labelsAt(people, t) {
  const newest = TEAM.filter(a => t >= a.start && t < a.start + 1.8).at(-1), banner = newest && t < CURTAIN && !PLATED ? [{ actor: newest, x: 244, y: 230, w: 152, h: 10 }] : [], taken = [...SIGNS, ...banner];
  const bubbles = t > CURTAIN ? [] : people.filter(p => ['work', 'shock'].includes(p.pose)).sort((a, b) => (b.pose === 'shock') - (a.pose === 'shock') || a.job.t0 - b.job.t0).flatMap(p => {
    const { x, y } = p, w = 46, h = PLATED ? 8.6 : 16;
    if (PLATED && y === BOSS.y) return [{ x: x - 30, y: 219.8, w: 60, h: 6, person: p, line: null }];
    const at = y === BOSS.y ? spot(x - 84, 186) : seated(p) ? spot(x - w / 2, y - 70) : spot(x - w / 2, y + 2.4);
    const box = { ...at, w, h, person: p, line: p.y === BOSS.y ? [[at.x + w, 194], [x - 9, 190]] : seated(p) ? [[x, at.y + h], [x, y - 50]] : null };
    if (PLATED && (seated(p) || FLOOR.some(f => f.x === p.x && f.y === p.y)) || taken.some(other => overlaps(other, box))) return [];
    taken.push(box);
    return [box];
  });
  const plates = DESKS.flatMap(desk => { const p = ownerOf(desk, people); return p ? [{ x: desk.x - DESK_WIDTH / 2 + 1, y: desk.y + 1.4, w: DESK_WIDTH - 2, h: 10.6, person: p }] : []; });
  return { signs: SIGNS, banner, bubbles, plates };
}
function drawBubble(v, { x, y, w, h, person: p, line: link }) {
  const failed = p.pose === 'shock', color = failed ? ALARM : COLORS[p.job.kind], middle = x + w / 2;
  v.shadowColor = color;
  v.shadowBlur = 10;
  panel(v, x, y, w, h, 1.5, failed ? '#3d0a17f0' : '#040c16e6', color, .9);
  v.shadowBlur = 0;
  if (link) line(v, ...link, color, .8, .9);
  if (PLATED) return label(v, `${p.actor.short}　${p.job.deed}`, middle, y + h / 2 + .3, h < 8 ? 4.8 : 5.6, '#fff', { align: 'center', fit: w - 4 });
  label(v, p.job.deed, middle, y + 5, 6.2, '#fff', { align: 'center', fit: w - 4 });
  label(v, `${p.actor.short}　${failed ? '失敗' : countOf(p.job)}`, middle, y + 11.8, 5, failed ? '#ffb3bf' : color, { align: 'center', fit: w - 4 });
}
function drawCaptions(v, t, now, people) {
  const { signs, banner, bubbles, plates } = labelsAt(people, t);
  signs.forEach(({ x, y, w, text, kind }) => label(v, text, x + w / 2, y + 3.7, 5.6, now.work[kind] > .05 ? '#fff' : '#8fb3cc', { align: 'center' }));
  plates.forEach(({ x, y, w, person: p }) => {
    const said = PLATED && ['work', 'shock'].includes(p.pose) && p.job, failed = p.pose === 'shock', text = said ? `${p.job.deed}${failed ? ' 失敗' : ''}` : DUTIES[p.actor.i] || '';
    label(v, p.actor.name, x + w / 2, y + 2.8, 5, p.actor.look.main, { align: 'center', fit: w - 3 });
    label(v, text, x + w / 2, y + 8, 4.5, failed && said ? '#ff9db0' : said ? COLORS[p.job.kind] : '#9fd3e6', { align: 'center', weight: 700, fit: w - 3 });
  });
  bubbles.forEach(bubble => drawBubble(v, bubble));
  banner.forEach(({ actor, x, y, w, h }) => {
    const u = t - actor.start, duty = DUTIES[actor.i];
    v.globalAlpha = clamp(u * 5) * clamp((1.8 - u) * 3);
    panel(v, x, y, w, h, 1, '#04140ee6', GREEN, .8);
    label(v, `${actor.name}${actor.modelLabel ? ` · ${actor.modelLabel}` : ''} 報到${duty ? `　主要負責：${duty}` : ''}`, x + w / 2, y + 5.3, 6.4, GREEN, { align: 'center', fit: w - 6 });
    v.globalAlpha = 1;
  });
}

function drawIntro(v, t) {
  const alpha = clamp((INTRO - t) * 2.2), come = ease(clamp((t - .3) * 1.4));
  if (!alpha) return;
  v.globalAlpha = alpha;
  rect(v, NIGHT, 0, 0, 1280, 720);
  glow(v, 640, 350, 420, '#1787ff', .4 * alpha);
  v.globalAlpha = alpha * come;
  pigeon(v, 640, 280, 0, 1, 5);
  label(v, document.title, 640, 350, 64, '#eaf7ff', { align: 'center', weight: 800 });
  rect(v, CYAN, 640 - 180 * come, 402, 360 * come, 2);
  label(v, factsLine(TEAM), 640, 440, 24, '#9fd3e6', { align: 'center' });
  if (SHOW.name) label(v, shortened(v, SHOW.name, 18, 740), 640, 482, 22, AMBER, { align: 'center', fit: 740 });
  v.globalAlpha = 1;
}
// The finished task has the stage to itself before the card comes.
const CARD_AT = CURTAIN + 2.4;
function drawFinale(v, t, now) {
  if (t > CURTAIN) confetti(v, t - CURTAIN, COLORS);
  const u = t - CARD_AT;
  if (u <= 0) return;
  const shown = ease(clamp(u * 2)), middle = 147, name = SHOW.name ? 26 : 0;
  const { figures, notes } = endingOf({ calls: CALLS, team: TEAM, now, models: TEAM.filter(a => a.role === 'agent').map(a => a.look.name) });
  // The card must cover the whole screen behind it, so few facts stand in its middle.
  const own = 178 + name + notes.length * 24, high = Math.max(244, own), top = (high - own) / 2, lower = top + name;
  v.save();
  v.globalAlpha = shown;
  v.translate(618, 12 + (1 - shown) * 40);
  v.shadowColor = '#000a';
  v.shadowBlur = 30;
  panel(v, -394, 0, 866, high, 4, '#040c16f7', CYAN, 1.5);
  v.shadowBlur = 0;
  pigeon(v, -282, 190 - Math.abs(Math.sin(t * 4)) * 8, 0, 1, 6);
  label(v, '工作完成', middle, 40 + top, 40, '#fff', { align: 'center', weight: 800 });
  if (SHOW.name) label(v, shortened(v, SHOW.name, 15, 540), middle, 76 + top, 19, AMBER, { align: 'center', fit: 540 });
  bigNumbers(v, figures, { x: middle - 285, y: 98 + lower, w: 570, size: 46, share: ease(clamp(u / 1.2)), colors: [CYAN, GREEN, AMBER], ink: '#9fd3e6' });
  rect(v, '#2b5a72', middle - 270 * shown, 160 + lower, 540 * shown, 1);
  notes.forEach((facts, i) => label(v, fitting(v, facts, 15, 560), middle, 182 + lower + i * 24, i ? 16 : 18, i ? '#9db4d8' : '#fff', { align: 'center', weight: i ? 600 : 700, fit: 560 }));
  v.restore();
  if (t > TOTAL - .8) {
    v.globalAlpha = clamp((t - TOTAL + .8) / .8);
    rect(v, NIGHT, 0, 0, 1280, 720);
    v.globalAlpha = 1;
  }
}

const stage = makeStage(document.getElementById('stage'));
function draw(t) {
  const now = nowAt(t), people = peopleAt(t), opening = ease(clamp(1 - t / INTRO));
  drawFloor(stage.c, t, now, people);
  const view = stage.show(320, lerp(180, 215, opening), 1 + opening * .92);
  view.inWorld();
  drawScreen(stage.v, now, t, people);
  drawCaptions(stage.v, t, now, people);
  view.onScreen();
  drawFinale(stage.v, t, now);
  drawIntro(stage.v, t);
}
window.show = {
  total: TOTAL, obstacles: OBSTACLES, seek: play(TOTAL, draw), snapshot: stage.snapshot,
  state: t => {
    const people = peopleAt(t);
    return {
      people: people.map(p => ({ name: p.actor.name, duty: DUTIES[p.actor.i], desk: p.actor.i ? deskOf(p.actor.i).k : 'command', x: p.x, y: p.y, pose: p.pose, seated: seated(p), doing: p.pose === 'work' ? p.job.deed : null, failing: p.pose === 'shock' })),
      pigeon: birdAt(t), phase: phaseAt(t), made: shareAt(t), cracked: t < CURTAIN && Boolean(brokenAt(t)),
      labels: Object.values(labelsAt(people, t)).flat().map(({ x, y, w, h }) => ({ x, y, w, h })),
    };
  },
};
