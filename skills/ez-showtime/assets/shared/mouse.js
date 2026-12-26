// The workers of the assembling shows: arrow pointers dressed as chibi mice. The tip of the arrow is the nose and the point they work at; the back corners stay bare, as on any arrow.
const MOUSE = { w: 78, h: 84, x: 26, y: 18, size: 1.12 }, mice = new Map();

// Drawn once per colour and step; `coat` is the look's own, drawn pointing straight up from the origin.
function mousePicture(coat, tint, step, busy, blink) {
  const name = [DENSITY, tint % TINTS.length, step, busy, blink].join();
  if (!mice.has(name)) {
    if (mice.size > 300) mice.clear();
    const el = canvas(MOUSE.w * DENSITY, MOUSE.h * DENSITY), c = el.getContext('2d');
    c.scale(DENSITY, DENSITY);
    c.translate(MOUSE.x, MOUSE.y);
    c.scale(MOUSE.size, MOUSE.size);
    c.rotate(-Math.PI / 8);
    c.lineCap = c.lineJoin = 'round';
    coat(c, { color: tintOf(tint), step, busy, blink });
    mice.set(name, el);
  }
  return mice.get(name);
}
const oval = (c, x, y, rx, ry, fill, edge, wide) => {
  c.beginPath();
  c.ellipse(x, y, rx, ry, 0, 0, 7);
  if (fill) { c.fillStyle = fill; c.fill(); }
  if (edge) { c.strokeStyle = edge; c.lineWidth = wide; c.stroke(); }
};
const arrow = (c, fill, edge, wide) => {
  c.beginPath();
  [[0, 0], [13.4, 28.6], [4.2, 25.4], [4.2, 36], [-4.2, 36], [-4.2, 25.4], [-13.4, 28.6]].forEach(p => c.lineTo(...p));
  c.closePath();
  c.strokeStyle = edge;
  c.lineWidth = wide;
  c.stroke();
  c.fillStyle = fill;
  c.fill();
};
const mouseTail = (c, step, color, wide) => {
  c.beginPath();
  c.moveTo(0, 36);
  c.bezierCurveTo(-step, 46, 10, 47, 12 + step, 39);
  c.strokeStyle = color;
  c.lineWidth = wide;
  c.stroke();
};

function cuteMouse(c, { color, step, busy, blink }) {
  const line = '#4b342d';
  mouseTail(c, step, '#ffffff', 7.5);
  arrow(c, '#ffffff', '#ffffff', 8);
  mouseTail(c, step, line, 4.6);
  mouseTail(c, step, '#ffb3c1', 2.2);
  arrow(c, color, line, 3.6);
  [-1, 1].forEach(side => {
    if (blink || busy) { c.beginPath(); c.arc(side * 4.4, 19.4, 2.2, 3.4, 6); c.strokeStyle = line; c.lineWidth = 1.5; c.stroke(); }
    else { oval(c, side * 4.4, 18.4, 2.1, 2.8, line); oval(c, side * 4.4 - .6, 17.3, .8, .9, '#ffffff'); }
    oval(c, side * 6.8, 22.8, 1.8, 1.2, '#ff7f94b0');
    c.beginPath();
    c.moveTo(side * 3.6, 9.5); c.lineTo(side * 9.5, 7);
    c.moveTo(side * 4.6, 12); c.lineTo(side * 10.5, 11.6);
    c.strokeStyle = line;
    c.lineWidth = .9;
    c.stroke();
  });
  oval(c, 0, 1.4, 3, 2.8, '#ff5f80', line, 1.2);
}

function coolMouse(c, { color, step, busy }) {
  const dark = '#0c1222', glowing = (blur, paint) => { c.shadowColor = color; c.shadowBlur = blur * DENSITY; paint(); c.shadowBlur = 0; };
  glowing(9, () => { mouseTail(c, step, color, 2.8); oval(c, 12 + step, 39, 2, 2, '#ffffff'); });
  glowing(busy ? 14 : 10, () => arrow(c, '#18213a', color, 3));
  c.beginPath();
  c.moveTo(0, 0); c.lineTo(0, 35.2); c.lineTo(-3.4, 35.2); c.lineTo(-3.4, 24.4); c.lineTo(-12, 27.2);
  c.fillStyle = '#ffffff16';
  c.fill();
  glowing(8, () => {
    c.beginPath();
    [[-7.4, 14.6], [7.4, 14.6], [9.8, 20.8], [2.4, 20.8], [0, 18.6], [-2.4, 20.8], [-9.8, 20.8]].forEach(p => c.lineTo(...p));
    c.closePath();
    c.fillStyle = '#ffffff';
    c.fill();
  });
  c.beginPath();
  c.moveTo(-7.2, 19); c.lineTo(-4.4, 16.2); c.moveTo(3, 19); c.lineTo(5.8, 16.2);
  c.strokeStyle = color;
  c.lineWidth = 1.7;
  c.stroke();
  glowing(6, () => oval(c, 0, 1.4, 2.3, 2.3, '#ffffff'));
}

// `past(k)` is where it was k seconds ago.
function drawMouse(v, coat, { at: [x, y], pressed }, past, i, t, alpha) {
  const runs = distance([x, y], past(.1)) > 3, step = runs ? [-2, 0, 2, 0][Math.floor(t * 18 + i) % 4] : Math.round(Math.sin(t * 5 + i)), size = pressed ? .92 : 1;
  v.save();
  v.globalAlpha = alpha;
  v.translate(x, y);
  v.scale(size, size);
  v.drawImage(mousePicture(coat, i, step, pressed, Math.sin(t * 1.3 + i * 2) > .96), -MOUSE.x, -MOUSE.y, MOUSE.w, MOUSE.h);
  v.restore();
}
