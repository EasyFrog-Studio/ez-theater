const TINTS = ['#ff9fb0', '#ffc46b', '#8fd3a8', '#8ec5f0', '#c3a8f0', '#ffab87'];
const COCOA = '#5d3f36', MILK = '#fffaf0';
function love(v, x, y, size, color) {
  v.fillStyle = color;
  v.beginPath();
  v.moveTo(x, y + size * .9);
  v.bezierCurveTo(x - size * 1.5, y - size * .1, x - size * .75, y - size * 1.05, x, y - size * .35);
  v.bezierCurveTo(x + size * .75, y - size * 1.05, x + size * 1.5, y - size * .1, x, y + size * .9);
  v.fill();
}
function paw(v, x, y, size, color) {
  v.fillStyle = color;
  v.beginPath();
  v.ellipse(x, y + size * .3, size * .62, size * .5, 0, 0, 7);
  v.fill();
  [[-.72, -.18], [-.27, -.62], [.27, -.62], [.72, -.18]].forEach(([dx, dy]) => dot(v, [x + dx * size, y + dy * size], size * .23, color));
}
const tape = (v, x, y, w, tilt, color) => { v.save(); v.translate(x, y); v.rotate(tilt); v.globalAlpha *= .82; rect(v, color, -w / 2, -9, w, 18); range(Math.floor(w / 12)).forEach(i => rect(v, '#ffffff70', -w / 2 + 4 + i * 12, -9, 4, 18)); v.restore(); };
const shadow = (v, { x, y, w, h }, deep, alpha) => { v.save(); v.shadowColor = `rgba(110,60,30,${alpha})`; v.shadowBlur = deep * 2; v.shadowOffsetY = deep; rect(v, MILK, x, y, w, h); v.restore(); };
const dots = (v, { x, y, w, h }, color, t, wide = 2.5) => { v.save(); v.setLineDash([2, 7]); v.lineCap = 'round'; v.lineDashOffset = -t * 18; v.strokeStyle = color; v.lineWidth = wide; v.beginPath(); v.roundRect(x, y, w, h, 7); v.stroke(); v.restore(); };
const DESK = (() => {
  const el = canvas(1280, 720), c = el.getContext('2d'), wood = c.createLinearGradient(0, 0, 1280, 720);
  [[0, '#ffe9c9'], [.5, '#fbd9ae'], [1, '#f3c493']].forEach(([at, color]) => wood.addColorStop(at, color));
  c.fillStyle = wood;
  c.fillRect(0, 0, 1280, 720);
  range(6).forEach(i => { rect(c, '#d99c6440', 0, i * 124 + 40, 1280, 2); range(9).forEach(k => { c.globalAlpha = .1; rect(c, '#b87840', noise(i * 9 + k) * 1200, i * 124 + 52 + noise(k + i) * 100, 90 + noise(k) * 220, 1.5); c.globalAlpha = 1; }); });
  glow(c, 120, 0, 640, '#fff6c8', .85);
  return el;
})();
const LOOK = {
  night: false,
  edge: '#fff1dc', plain: { ink: '#6b4a3f', line: '#efc9a2', lineAlpha: .75, fill: MILK, hot: '#ff6f8b', ruler: '#a87852', track: '#fbe6cb' },
  editor: { title: '#fdeef1', ink: '#4a3b40', soft: '#9a868c', field: '#ffffff', line: '#f0d5db', rail: '#fbe3e8', railInk: '#c39aa5', railOn: '#d9587a', tabs: '#fbe3e8', paper: '#fffdfb', accent: '#ff8fa3', status: '#f07f98', statusInk: '#ffffff', mark: '#a08f94', tag: '#b0447a', name: '#3d7ab8', value: '#c2612c', selector: '#8a5a2b' },
  done: { sheet: '報表做好了', film: '影片剪好了', site: '網頁蓋好了' },
  backdrop(v, t) {
    v.drawImage(DESK, 0, 0);
    v.save();
    v.globalAlpha = .34;
    v.fillStyle = '#fffbe0';
    range(3).forEach(i => { const x = 90 + i * 330 + Math.sin(t * .25) * 14; v.beginPath(); v.moveTo(x, 0); v.lineTo(x + 210, 0); v.lineTo(x + 520, 720); v.lineTo(x + 250, 720); v.fill(); });
    v.restore();
    range(16).forEach(i => {
      const fall = (noise(i) * 800 + t * (22 + noise(i + 3) * 20)) % 800 - 40, x = (noise(i + 7) * 1400 + Math.sin(t * .8 + i) * 34) % 1300;
      v.save();
      v.translate(x, fall);
      v.rotate(t * .7 + i);
      v.globalAlpha = .75;
      v.fillStyle = i % 3 ? '#ffb7c5' : '#fff';
      v.beginPath();
      v.ellipse(0, 0, 8, 4.5, 0, 0, 7);
      v.fill();
      v.restore();
    });
  },
  marquee(v, box, tint, t) { v.globalAlpha = .28; rect(v, tintOf(tint), box.x, box.y, box.w, box.h); v.globalAlpha = 1; dots(v, box, tintOf(tint), t, 3.5); },
  chip(v, { x, y, w, h }, tint, u, { r, c }) {
    const lift = Math.sin(Math.PI * clamp(u)) * 7;
    panel(v, x - 1 + lift * .5, y + 2 + lift, w + 2, h, 6, '#8a502830', '#00000000', 0);
    panel(v, x - 1, y - 1, w + 2, h + 2, 6, ['#fff3b8', '#ffdfe4', '#dff3e2', '#dcedfb', '#ece2fb', '#ffe6d6'][(tint + (r + c) % 2) % 6], tintOf(tint), 1.3);
  },
  spark(v, [x, y], u, tint, t) { love(v, x, y + Math.sin(t * 9) * 2, 6.5, '#fff'); love(v, x, y + Math.sin(t * 9) * 2, 5, tintOf(tint)); },
  land(v, { x, y, w, h }, u, tint) {
    v.globalAlpha = 1 - u;
    dots(v, grown({ x, y, w, h }, u * 6), tintOf(tint), 0, 2);
    if (tint % 2 === 0) love(v, x + w * .7, y - u * 20, 4 + u * 2, tintOf(tint));
    v.globalAlpha = 1;
  },
  scan(v, { x, y, w }, tint) {
    ['#ffb3c1', '#ffd98a', '#a9dbb0', '#a9d0f0'].forEach((color, i) => { v.globalAlpha = .6; panel(v, x - 8, y - 6 - i * 6, w + 16, 6, 3, color, '#00000000', 0); });
    v.globalAlpha = 1;
    love(v, x + w + 14, y - 14, 6, tintOf(tint));
  },
  reads(v, box, tint, u, t) { const part = { ...box, h: box.h * u }, now = v.globalAlpha; v.globalAlpha = now * .26; panel(v, part.x, part.y, part.w, part.h, 6, tintOf(tint), '#00000000', 0); v.globalAlpha = now; dots(v, part, tintOf(tint), t, 3); },
  link(v, from, to, u, tint, t) {
    v.save();
    v.setLineDash([7, 6]);
    v.lineCap = 'round';
    [['#ffffff', 5], [tintOf(tint), 2.6]].forEach(([color, wide]) => { traceCurve(v, from, to, u); v.strokeStyle = color; v.lineWidth = wide; v.stroke(); });
    v.restore();
    range(2).forEach(i => { const k = (t * .9 + i / 2) % 1; if (k < u) { const [x, y] = curve(from, to, k, .16); love(v, x, y, 7, '#fff'); love(v, x, y, 5.5, tintOf(tint)); } });
  },
  browser(v, { x, y, w, h }) {
    shadow(v, { x: x - 6, y: y - 28, w: w + 12, h: h + 34 }, 12, .3);
    panel(v, x - 6, y - 28, w + 12, h + 34, 12, '#ffe3e8', '#ffffff', 3);
    ['#ff9fb0', '#ffc46b', '#8fd3a8'].forEach((color, i) => love(v, x + 14 + i * 20, y - 14, 6.5, color));
    panel(v, x + 76, y - 22, w - 100, 17, 8, MILK, '#ffc9d3', 1);
  },
  phone(v, box) { const { x, y, w, h } = grown(box, 10); shadow(v, { x: x + 10, y: y + 10, w: w - 20, h: h - 14 }, 14, .35); panel(v, x, y, w, h, 30, '#fffaf0', '#ffb3c1', 4); },
  carried(v, { x, y, w, h }, tint, paint) {
    shadow(v, { x: x - 5, y: y - 5, w: w + 10, h: h + 10 }, 8, .35);
    rect(v, '#ffffff', x - 5, y - 5, w + 10, h + 10);
    paint();
    if (h > 40) tape(v, x + w / 2, y - 4, Math.min(60, w * .5), -.05, tintOf(tint));
  },
  slash(v, { x, y, w, h }, u, tint) {
    v.globalAlpha = 1 - u;
    [x, x + w].forEach(at => { v.setLineDash([4, 4]); line(v, [at, y - 8], [at, y + h + 8], '#ff6f8b', 2.5, 1 - u); v.setLineDash([]); love(v, at, y - 8 - u * 14, 6, tintOf(tint)); });
    v.globalAlpha = 1;
  },
  brush(v, [x, y], tall, color, t) {
    const soft = color === '#ffffff' ? '#ffd9e0' : color;
    panel(v, x - 5, y - tall / 2 - 3, 10, tall + 6, 5, soft, '#ffffff', 2);
    range(3).forEach(i => { v.globalAlpha = .7; dot(v, [x - 12 + noise(i + Math.floor(t * 8)) * 24, y + (noise(i * 5 + Math.floor(t * 8)) - .5) * tall * 1.6], 2.5, soft); });
    v.globalAlpha = 1;
  },
  frame(v, box, t) { v.globalAlpha = .6; rect(v, '#ffffff', box.x, box.y, box.w, box.h); v.globalAlpha = 1; dots(v, box, '#ff9fb0', t, 4); },
  mouse(v, now, past, i, t, alpha) { drawMouse(v, cuteMouse, now, past, i, t, alpha); },
  opening(v, t, out, facts) {
    v.save();
    v.globalAlpha = between(t, .4, 1) * (1 - out);
    v.lineJoin = 'round';
    v.textAlign = 'center';
    v.textBaseline = 'alphabetic';
    v.font = `900 74px ${FONT}`;
    [...document.title].forEach((letter, i) => { const x = 640 + (i - (document.title.length - 1) / 2) * 82, y = 330 - Math.abs(Math.sin(clamp((t - .4 - i * .1) * 1.3) * Math.PI)) * 17; v.strokeStyle = '#fff'; v.lineWidth = 16; v.strokeText(letter, x, y + 24); v.fillStyle = TINTS[[0, 5, 1, 2, 4][i % 5]]; v.fillText(letter, x, y + 24); });
    label(v, facts, 640, 400, 26, COCOA, { align: 'center' });
    v.restore();
  },
  reveal(v, u, box, { whole, plates }) {
    const open = spring(between(u, 0, .3)) * (1 - ease(between(u, .56, .72))), { w, h } = box, [cx, cy] = middle(box), lay = layer => v.drawImage(layer(), -w / 2, -h / 2, w, h);
    plates.forEach(({ name, layer }, k) => {
      if (open < .02) return;
      v.save();
      const small = lerp(1, Math.min(420 / w, 205 / h), open), [across, down] = [k % 2 * 2 - 1, k > 1 ? 1 : -1];
      v.translate(cx + across * (w * small / 2 + 24) * open, cy - 6 + down * 134 * open);
      v.rotate([-.035, .03, .025, -.03][k] * open);
      v.scale(small, small);
      const card = { x: -w / 2 - 14, y: -h / 2 - 14, w: w + 28, h: h + 78 * open + 28 };
      shadow(v, card, 14, .35);
      rect(v, '#ffffff', card.x, card.y, card.w, card.h);
      rect(v, k === 0 ? '#ffffff' : ['', '#fff8e2', '#e9f6ec', '#fdeef1'][k], -w / 2, -h / 2, w, h);
      lay(layer);
      label(v, name, 0, h / 2 + 46, 56 * open, tintOf([0, 1, 2, 4][k]), { align: 'center', weight: 900 });
      v.restore();
    });
    if (open >= .02) return;
    const press = between(u, .74, .84), squash = Math.sin(Math.PI * between(u, .82, .92)) * .03;
    v.save();
    v.translate(cx, cy);
    v.scale(1 + squash, 1 - squash);
    whole.forEach(lay);
    v.restore();
    if (press > 0) {
      const gone = between(u, .9, 1);
      v.globalAlpha = press * (1 - gone);
      paw(v, cx, cy, lerp(330, 170, easeOut(press)), '#ff8fa3');
      if (press === 1) range(18).forEach(i => { const a = i / 18 * Math.PI * 2, r = 190 + gone * 260; love(v, cx + Math.cos(a) * r * 1.3, cy + Math.sin(a) * r, 13, tintOf(i)); });
      v.globalAlpha = 1;
    }
  },
  finale(v, u, { figures, notes }, kind) {
    const come = easeOut(between(u, 0, .6)), y = lerp(760, 142, spring(between(u, 0, .9)));
    v.globalAlpha = come * .62;
    rect(v, '#fff1dc', 0, 0, 1280, 720);
    v.globalAlpha = 1;
    shadow(v, { x: 270, y, w: 740, h: 336 }, 16, .3);
    panel(v, 270, y, 740, 336, 18, MILK, '#ffc9a0', 3);
    tape(v, 640, y, 210, 0, '#ffb3c1');
    label(v, LOOK.done[kind], 640, y + 66, 46, '#c8405c', { align: 'center', weight: 900 });
    bigNumbers(v, figures, { x: 300, y: y + 146, w: 680, size: 62, share: ease(between(u, .1, 1.2)), colors: ['#c2570f', '#2f7a4a', '#2f6da8'], ink: COCOA });
    rect(v, '#f0cfa8', 320, y + 232, 640, 2);
    notes.forEach((told, i) => { v.globalAlpha = easeOut(between(u, .6 + i * .3, 1.1 + i * .3)); label(v, fitting(v, told, 15, 660), 640, y + 262 + i * 34, i ? 18 : 21, i ? '#7a5540' : COCOA, { align: 'center', weight: 700, fit: 660 }); });
    v.globalAlpha = 1;
  },
  pigeon(v, t, { finish, reveal, bird = [1262, 96, 1], boss: seat = [42, 62 - (1 - easeOut(between(t, 2, 2.8))) * 90, 1.15] }) {
    const over = t > finish;
    const boss = (x, y, size, mood) => { v.save(); v.translate(x, y); v.scale(size, size); bossCat(v, 0, 0, { t, mood, pose: 'sit', facing: 1 }); v.restore(); };
    const mood = t > reveal ? 'happy' : 'calm';
    if (over) boss(330, 700, 3.6, 'happy'); else if (t > 2) boss(...seat, mood);
    if (over) { const u = easeOut(between(t, finish + .4, finish + 1.7)); return pigeon(v, lerp(1340, 940, u), 690 - Math.sin(Math.PI * u) * 110, u < 1 ? flap(t) : 0, -1, 4); }
    const [x, y, size] = bird;
    pigeon(v, x, y, t > reveal ? flap(t) : 0, -1, 1.5 * size);
  },
};
