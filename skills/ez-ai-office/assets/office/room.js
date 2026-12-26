// One sunny room seen at an angle. People move in floor units; `project` turns those into the picture.
const SIZE = 262, WALL = 62, HALL = 43, FRONT = 144;
const project = (x, y, height = 0) => [320 + x - y, 66 + (x + y) / 2 - height];
const DOOR = { x: 24, y: 232 }, LEAD_SPOT = { x: 162.5, y: 166 }, PERCH = { x: 320, y: 20 };
// x along the right wall or y along the left one.
const STATIONS = {
  read: { x: 76, name: '繪本牆' }, write: { x: 124, name: '縫紉桌' }, run: { x: 172, name: '小烤箱' }, web: { x: 222, name: '望遠鏡窗' },
  skill: { y: 74, name: '魔法櫃' }, mcp: { y: 120, name: '電話桌' }, other: { y: 164, name: '點心車' }, agent: { y: 252 },
};
// Every other place first, nearest the boss first, so small teams sit apart and together at once.
const DESKS = range(30).map(n => ({ column: n % 6, row: Math.floor(n / 6) })).filter(d => d.row !== 2 || d.column < 2 || d.column > 3)
  .map(d => ({ ...d, away: (d.column + d.row) % 2 * 9 + Math.abs(d.row - 2) + Math.abs(d.column - 2.5) })).sort((a, b) => a.away - b.away)
  .slice(0, Math.max(TEAM.length, 7)).map(({ column, row }, k) => {
    const x = 80 + column * 33, y = 80 + row * 42;
    return { k, x, y, gap: x + (column === 2 || column === 5 ? -16.5 : 16.5) };
  });
const OBSTACLES = [{ owner: 'command', x: 137, y: 153, w: 51, h: 24 }, ...DESKS.map(d => ({ owner: d.k, x: d.x - 11, y: d.y - 4, w: 22, h: 11 }))];
const seatOf = i => spot(deskOf(i).x, deskOf(i).y - 9);
const slide = i => i % 5 - 2;

function standAt(kind, i, n) {
  const { x, y } = STATIONS[KINDS[kind]], along = (noise(i * 3 + n) - .5) * 24, out = 25 + noise(i + n) * 4;
  return x ? spot(x + along, out) : spot(out, y + along);
}
const atRightWall = p => p.y < 32;
function toWall(from, { aisle, gap, hall }, stand) {
  if (atRightWall(stand)) return [from, spot(from.x, aisle), spot(gap, aisle), spot(gap, hall), spot(stand.x, hall), stand];
  return [from, spot(from.x, aisle), spot(hall, aisle), spot(hall, stand.y), stand];
}
const deskToStation = (i, stand) => toWall(seatOf(i), { aisle: deskOf(i).y - 21 + slide(i), gap: deskOf(i).gap + slide(i) / 5, hall: HALL + slide(i) }, stand);
const deskToDoor = i => deskToStation(i, DOOR);
function deskToLead(i) {
  const { x, y, gap } = deskOf(i);
  return [seatOf(i), spot(x, y - 21), spot(gap, y - 21), spot(gap, FRONT), spot(gap < 163 ? 148 : 177, FRONT)];
}
function throughHall(from, to) {
  if (from === LEAD_SPOT) return toWall(from, { aisle: FRONT, gap: 129.5, hall: HALL }, to);
  if (to === LEAD_SPOT) return throughHall(to, from).reverse();
  const inHall = p => (atRightWall(p) ? spot(p.x, HALL) : spot(HALL, p.y));
  const corner = atRightWall(from) === atRightWall(to) ? [] : [spot(HALL, HALL)];
  return [from, inHall(from), ...corner, inHall(to), to];
}
const SCHEDULES = ACTORS.map(actor => (actor.role === 'lead' ? leadSchedule : teamSchedule)(actor));
function place(p, t) {
  const next = p.pose === 'walk' && personAt(p.actor, t + .03) || p, dx = next.x - p.x, dy = next.y - p.y, [x, y] = project(p.x, p.y);
  return { ...p, x, y, facing: dx < dy ? -1 : 1, back: p.pose === 'use' || (dx + dy < 0 && !p.carry), tagDrop: p.seated && p.actor.i ? 14 : 0 };
}
const DELIVERIES = planDeliveries(p => spot(...project(p.x, p.y)));

function onWall(b, side, from, to, low, high, color) {
  range(Math.round(to - from)).forEach(i => {
    const [x, y] = side === 'right' ? project(from + i, 0) : project(0, from + i);
    rect(b, color, side === 'right' ? x : x - 1, y - high, 1, high - low);
  });
}
function onFloor(b, x, y, w, d, height, color) {
  range(d).forEach(j => range(w).forEach(i => rect(b, typeof color === 'function' ? color(x + i, y + j) : color, ...project(x + i, y + j, height), 1, 1)));
}
function cube(b, x, y, w, d, base, height, color) {
  onFloor(b, x, y, w, d, base + height, shade(color, 1.1));
  range(w).forEach(i => rect(b, color, ...project(x + i, y + d, base + height), 1, height));
  range(d).forEach(j => { const [sx, sy] = project(x + w, y + j, base + height); rect(b, shade(color, .82), sx - 1, sy, 1, height); });
}
function windowOn(b, side, at, w, low, high) {
  [[-2, 2, INK], [-1, 1, PAPER], [1, -1, light.sky[1]]].forEach(([from, grow, color]) => onWall(b, side, at + from, at + w - from, low - grow, high + grow, color));
  onWall(b, side, at + 1, at + w - 1, high - 10, high - 1, light.sky[0]);
  onWall(b, side, at + w * .25, at + w * .6, low + 6, low + 10, light.cloud);
  if (light === LIGHTS.night) onWall(b, side, at + w * .7, at + w * .7 + 4, high - 8, high - 4, '#fff3c4');
  onWall(b, side, at + w / 2 - 1, at + w / 2 + 1, low, high, PAPER);
  [at - 5, at + w - 1].forEach(from => onWall(b, side, from, from + 6, low - 4, high + 3, '#ff9db8'));
}
function paintShell(b) {
  sky(b, 0, 0, 640, 360);
  sunOrMoon(b, 200, 22, 12);
  [[60, 150, 1.6], [590, 160, 1.5], [200, 330, 1.8], [470, 336, 1.5]].forEach(([x, y, size]) => cloud(b, x, y, size));
  onFloor(b, -5, -5, SIZE + 10, SIZE + 10, -7, INK);
  cube(b, -4, -4, SIZE + 8, SIZE + 8, -8, 8, '#c98f5f');
  onFloor(b, 0, 0, SIZE, SIZE, 0, (x, y) => {
    const board = Math.floor(y / 13);
    return y % 13 < 1 || (x + board * 47) % 78 < 1 ? '#d9a873' : ['#f3cf9f', '#efc793', '#f6d5a8'][board % 3];
  });
  onFloor(b, 60, 60, 196, 196, 0, (x, y) => (Math.min(x, y) < 64 || Math.max(x, y) > 251 ? PAPER : (Math.floor(x / 14) + Math.floor(y / 14)) % 2 ? '#fbd9d2' : '#fde6e0'));
  [94, 158, 220].forEach(x => onFloor(b, x, 24, 30, 150, 0, `${light.beam}3c`));
  [['right', '#ffeccd', '#ffe3b5'], ['left', '#ffdccf', '#ffd0c0']].forEach(([side, base, stripe]) => {
    onWall(b, side, 0, SIZE, 0, WALL, base);
    range(22).forEach(i => onWall(b, side, i * 12, Math.min(SIZE, i * 12 + 5), 18, WALL, stripe));
    onWall(b, side, 0, SIZE, 0, 17, PAPER);
    onWall(b, side, 0, SIZE, 16, 18, '#e2c3a0');
    onWall(b, side, 0, SIZE, WALL - 3, WALL, '#c98f5f');
    range(21).forEach(i => onWall(b, side, 6 + i * 12, 7 + i * 12, 1, 16, '#eadcc8'));
  });
  windowOn(b, 'right', 205, 38, 24, 54);
  windowOn(b, 'left', 192, 20, 26, 54);
  [[222, 246, 0, 46, INK], [224, 244, 0, 44, '#8fd0a0'], [227, 241, 24, 40, '#c4ecce'], [227, 230, 18, 21, '#ffd24a']].forEach(part => onWall(b, 'left', ...part));
  [['right', 20, 0], ['right', 40, 3], ['left', 20, 2], ['left', 40, 1]].forEach(([side, at, hue]) => {
    onWall(b, side, at - 1, at + 15, 29, 49, INK);
    onWall(b, side, at, at + 14, 30, 48, PAPER);
    onWall(b, side, at + 2, at + 12, 33, 45, PASTELS[hue]);
  });
}
function paintStations(g) {
  cube(g, 58, 2, 36, 12, 0, 46, '#b87a4b');
  range(44).forEach(n => {
    const [x, y] = project(60 + n % 11 * 3, 14, 11 + Math.floor(n / 11) * 11);
    rect(g, ['#f0705c', '#ffd24a', '#6fb37a', '#3f9fd8', '#c9b0ff', '#ff9db8'][(n % 11 * 5 + Math.floor(n / 11) * 2) % 6], x, y, 3, 8);
  });
  cube(g, 106, 2, 36, 14, 0, 17, '#e8bd8b');
  [[112, 6, 20, 5, 17, 3], [127, 6, 5, 5, 20, 8], [112, 6, 20, 5, 28, 5]].forEach(part => cube(g, ...part, '#f0705c'));
  cube(g, 152, 2, 40, 14, 0, 18, '#fff6ea');
  cube(g, 158, 3, 22, 11, 18, 17, '#f0a37c');
  range(16).forEach(i => { const [x, y] = project(161 + i, 14, 32); rect(g, i % 15 ? '#ffb45c' : INK, x, y, 1, 10); });
  cube(g, 183, 5, 7, 7, 18, 9, '#d9553f');
  cube(g, 220, 8, 3, 3, 0, 20, '#8a5636');
  cube(g, 210, 6, 24, 7, 20, 7, '#6f86a8');
  cube(g, 232, 4, 6, 11, 18, 11, '#8ea6c8');
  cube(g, 2, 56, 12, 36, 0, 40, '#8a6bc0');
  range(12).forEach(n => {
    const [x, y] = project(14, 60 + n % 4 * 8, 14 + Math.floor(n / 4) * 12);
    rect(g, ['#ffd24a', '#ff9db8', '#8fd0a0', '#8ecbe8', '#fff'][(n % 4 + Math.floor(n / 4) * 2) % 5], x - 3, y, 5, 8);
  });
  cube(g, 2, 106, 14, 28, 0, 18, '#c9b8f5');
  [[5, 113, 8, 14, 18, 4], [4, 111, 5, 18, 22, 4]].forEach(part => cube(g, ...part, '#6b7fe6'));
  cube(g, 2, 148, 14, 32, 0, 6, '#c98f5f');
  cube(g, 2, 148, 14, 32, 14, 4, '#f3d2a6');
  ['#ff9db8', PAPER, '#a9dbb0'].forEach((color, i) => cube(g, 5, 151 + i * 9, 7, 7, 18, 6, color));
  cube(g, 4, 246, 12, 12, 0, 11, '#d9a26d');
}
const room = backdrop(b => {
  paintShell(b);
  b.drawImage(sprite('stations', 640, 360, paintStations), 0, 0);
});
function drawDesk(c, desk, tint, seated) {
  const [x, y] = project(desk.x, desk.y);
  put(c, sprite(`desk ${tint} ${seated}`, 60, 60, g => {
    g.translate(30 - 320, 40 - 66);
    cube(g, -11, -4, 22, 11, 0, 11, '#f0c595');
    range(22).forEach(i => rect(g, tint, ...project(i - 11, 7, 5), 1, 3));
    cube(g, -6, 2, 11, 2, 11, 7, seated ? '#ffffff' : '#c9cfdb');
    g.setTransform(1, 0, 0, 1, 0, 0);
  }), x - 30, y - 40);
  if (seated && light.lamps) glow(c, x, y - 14, 20, '#ffd98a', .45);
}
function drawClock(c, t) {
  box(c, '#b87a4b', 309, 26, 22, 24);
  rect(c, PAPER, 313, 30, 14, 14);
  [[319, 32, 1, 6], [319, 37, 5, 1]].forEach(hand => rect(c, INK, ...hand));
  range(7).forEach(r => rect(c, '#e9836f', 319 - r * 2, 19 + r, 3 + r * 4, 1));
  rect(c, '#ffd24a', 319 + Math.sin(t * 4) * 4, 52, 3, 5);
}
function drawBossRug(c) {
  range(9).forEach(ring => range(90).forEach(n => {
    const reach = 30 - ring * 3.3, [x, y] = project(162.5 + Math.cos(n / 14.3) * reach, 166 + Math.sin(n / 14.3) * reach * .55);
    rect(c, ['#f0a3b4', PAPER, '#ffd977'][ring % 3], x - 2, y, 4, 2);
  }));
}
function drawSunbeam(c) {
  c.save();
  c.globalAlpha = .13;
  c.fillStyle = light.beam;
  range(2).forEach(i => {
    const [x, y] = project(208 + i * 19, 0, 50);
    c.beginPath();
    [[0, 0], [17, 8], [-70, 150], [-110, 130]].forEach(([dx, dy]) => c.lineTo(x + dx, y + dy));
    c.fill();
  });
  c.restore();
}
function eventSpot({ kind }) {
  const { x, y } = STATIONS[KINDS[kind]];
  return spot(...(x ? project(x, 12, 30) : project(12, y, 30)));
}
function drawWorld(c, t, now, people) {
  const fresh = now.past.filter(e => t - e.t < 1.5), shown = people.map(p => place(p, t));
  c.drawImage(room(), 0, 0);
  if (TEAM.some(a => Math.abs(t - a.start - .4) < .7)) onWall(c, 'left', 226, 242, 0, 42, '#fff3c4');
  lampsAt(t).forEach((heat, kind) => { const { x, y } = eventSpot({ kind }); glow(c, x, y + 8, 44, COLORS[kind], heat * .4); });
  drawSunbeam(c);
  drawBossRug(c);
  drawClock(c, t);
  lightTheRoom(c, [[...project(76, 10, 40), 60], [...project(172, 10, 34), 60], [...project(10, 74, 40), 60], [...project(10, 164, 34), 60],
    [320, 200, 150, .4], [240, 260, 90, .3], [400, 260, 90, .3]]);
  const layers = [...people.map((p, i) => ({ depth: p.x + p.y, draw: () => drawActor(c, shown[i], t) })),
    ...fresh.map(e => ({ depth: 30, draw: () => playEvent(c, e, eventSpot(e).x, eventSpot(e).y + 12, t) })),
    ...[[252, 12, 'grey'], [12, 202, 'tuxedo']].map(([x, y, coat]) => ({ depth: 20, draw: () => cat(c, ...project(x, y), coat, t, houseMood(t)) }))];
  DESKS.forEach(desk => {
    const owner = ownerOf(desk, people);
    layers.push({ depth: desk.x + desk.y + 2, draw: () => drawDesk(c, desk, owner ? owner.actor.tint : '#d9b892', Boolean(owner && owner.seated)) });
  });
  layers.sort((a, b) => a.depth - b.depth).forEach(layer => layer.draw());
  fresh.forEach(e => {
    const p = shown.find(q => q.actor.i === e.who);
    if (p) fling(c, e, eventSpot(e), spot(p.x, headOf(p)), t);
  });
  drawPigeon(c, t);
}
function drawCards(v, t, now) {
  drawPhases(v, t, { x: 10, y: 9, w: 164, size: 7.8 });
  card(v, 10, 36, 118, ROOM_MIXED ? 76 : 58, '#c9b8f5');
  totalRows(v, now, { x: 17, y: 45, w: 104, step: 13.2, size: 8.4 });
  if (ROOM_MIXED) {
    panel(v, 17, 94, 104, 12, 5, '#ffe5a8', INK, .8);
    cute(v, ACTORS[0].name, 69, 100, 7.6, DARK, { fit: 98 });
  }
  card(v, 494, 10, 136, 84, '#a9dbb0');
  feedRows(v, now, { x: 500, y: 20, w: 124, rows: 6, step: 12.8, size: 7.6 });
  card(v, 10, 250, 128, 100, '#ffc6cf');
  countRows(v, now, { x: 17, y: 259, w: 113, step: 11.9, size: 7.8 });
  drawCaption(v, t, { x: 146, y: 331, w: 348, h: 25 });
}
openHome({
  title: '貓店長的陽光客廳', place, drawWorld, drawCards,
  labels: {
    signs: KINDS.flatMap((key, kind) => {
      const { x, y, name } = STATIONS[key], [left, top] = x ? project(x, 0, WALL - 13) : project(0, y, WALL - 13);
      return name ? [{ kind, name, x: left + (x ? 3 : -3) - 23, y: top - 4, w: 46, h: 8 }] : [];
    }),
    welcome: { x: 490, y: 312, w: 142, h: 14 },
    keepOut: [{ x: 0, y: 0, w: 176, h: 28 }, { x: 0, y: 28, w: 129, h: ROOM_MIXED ? 86 : 68 }, { x: 493, y: 0, w: 147, h: 95 }, { x: 0, y: 246, w: 139, h: 114 }, { x: 146, y: 330, w: 348, h: 30 }],
  },
});
