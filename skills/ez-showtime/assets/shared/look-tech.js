const TINTS = ['#38e1ff', '#ff4fd8', '#a6ff4d', '#ffb020', '#9b7bff', '#ff6a5c'];
const HAZE = (() => {
  const el = canvas(1280, 720), c = el.getContext('2d'), sky = c.createLinearGradient(0, 0, 0, 720);
  [[0, '#03040d'], [.55, '#081027'], [1, '#04030f']].forEach(([at, color]) => sky.addColorStop(at, color));
  c.fillStyle = sky;
  c.fillRect(0, 0, 1280, 720);
  glow(c, 180, 120, 460, '#0b4bff', .32);
  glow(c, 1130, 190, 480, '#a012ff', .3);
  glow(c, 640, 720, 560, '#00b7ff', .22);
  range(170).forEach(i => { c.globalAlpha = .15 + noise(i) * .5; rect(c, '#cfeaff', noise(i + 3) * 1280, noise(i + 8) * 500, 1, 1); });
  c.globalAlpha = 1;
  return el;
})();
const LOOK = {
  night: true,
  edge: '#02030a', plain: { ink: '#a9ecff', line: '#2f7fa8', lineAlpha: .38, fill: '#061222f2', hot: '#ffffff', ruler: '#5fb8d8', track: '#0d2036' },
  editor: { title: '#1f1f1f', ink: '#cccccc', soft: '#8b8b8b', field: '#2a2a2a', line: '#333333', rail: '#181818', railInk: '#868686', railOn: '#ffffff', tabs: '#181818', paper: '#1f1f1f', accent: '#0a84ff', status: '#0a6fd1', statusInk: '#ffffff', mark: '#808080', tag: '#569cd6', name: '#9cdcfe', value: '#ce9178', selector: '#d7ba7d' },
  blueprint: '#071a33',
  done: { sheet: '報表完成', film: '影片完成', site: '網頁完成' },
  backdrop(v, t) {
    v.drawImage(HAZE, 0, 0);
    v.save();
    v.globalCompositeOperation = shine;
    range(27).forEach(i => line(v, [640 + (i - 13) * 46, 470], [640 + (i - 13) * 260, 720], '#1c6cff', 1, .3));
    range(11).forEach(i => { const u = ((i + t * .6 % 1) / 11) ** 2.4; line(v, [0, 470 + u * 250], [1280, 470 + u * 250], '#22a8ff', 1, .1 + u * .5); });
    range(26).forEach(i => { const y = (noise(i) * 720 - t * (14 + noise(i + 2) * 30)) % 720, x = noise(i + 4) * 1280; glow(v, x, y < 0 ? y + 720 : y, 5, tintOf(i), .5); });
    v.restore();
  },
  marquee(v, { x, y, w, h }, tint, t) {
    v.save();
    v.globalCompositeOperation = shine;
    rect(v, tintOf(tint) + '2e', x, y, w, h);
    v.setLineDash([6, 4]);
    v.lineDashOffset = -t * 40;
    v.strokeStyle = tintOf(tint);
    v.lineWidth = 2;
    v.strokeRect(x, y, w, h);
    v.restore();
  },
  chip(v, box, tint, u) {
    const { x, y, w, h } = box;
    glow(v, x + w / 2, y + h / 2, w * .7, tintOf(tint), .35);
    panel(v, x, y, w, h, 3, '#0b2140e0', tintOf(tint), 1.2);
  },
  spark(v, [x, y], u, tint) { glow(v, x, y, 15, tintOf(tint), .9); dot(v, [x, y], 2.6, '#fff'); },
  land(v, { x, y, w, h }, u, tint) {
    v.save();
    v.globalCompositeOperation = shine;
    v.globalAlpha = 1 - u;
    rect(v, tintOf(tint) + '66', x, y, w, h);
    const out = grown({ x, y, w, h }, u * 9);
    v.strokeStyle = tintOf(tint);
    v.lineWidth = 1.5;
    v.strokeRect(out.x, out.y, out.w, out.h);
    v.restore();
  },
  scan(v, { x, y, w }, tint) {
    v.save();
    v.globalCompositeOperation = shine;
    const beam = v.createLinearGradient(0, y - 46, 0, y);
    beam.addColorStop(0, tintOf(tint) + '00');
    beam.addColorStop(1, tintOf(tint) + '88');
    v.fillStyle = beam;
    v.fillRect(x - 6, y - 46, w + 12, 46);
    rect(v, '#ffffff', x - 12, y - 1, w + 24, 2);
    glow(v, x + w / 2, y, w * .8, tintOf(tint), .7);
    v.restore();
  },
  reads(v, box, tint, u, t) { LOOK.marquee(v, { ...box, h: box.h * u }, tint, t); },
  link(v, from, to, u, tint, t) {
    v.save();
    v.globalCompositeOperation = shine;
    [[7, .16], [2, .9]].forEach(([wide, alpha]) => {
      traceCurve(v, from, to, u);
      v.globalAlpha *= alpha;
      v.strokeStyle = tintOf(tint);
      v.lineWidth = wide;
      v.stroke();
    });
    v.restore();
    range(4).forEach(i => { const k = (t * 1.6 + i / 4) % 1; if (k < u) glow(v, ...curve(from, to, k, .16), 9, '#ffffff', .8); });
  },
  browser(v, { x, y, w, h }) {
    glow(v, x + w / 2, y + h, w * .5, '#1787ff', .3);
    panel(v, x - 4, y - 26, w + 8, h + 30, 8, '#0b1a30', '#38e1ff', 1.5);
    ['#ff6a5c', '#ffb020', '#a6ff4d'].forEach((color, i) => dot(v, [x + 12 + i * 16, y - 12], 4.5, color));
    panel(v, x + 66, y - 21, w - 90, 17, 8, '#050d1c', '#2a86b8', 1);
  },
  phone(v, box) { const { x, y, w, h } = grown(box, 9); glow(v, x + w / 2, y + h / 2, h * .6, '#a012ff', .35); panel(v, x, y, w, h, 26, '#05070f', '#ff4fd8', 2); },
  carried(v, { x, y, w, h }, tint, paint) {
    glow(v, x + w / 2, y + h / 2, w * .8, tintOf(tint), .6);
    paint();
    v.strokeStyle = tintOf(tint);
    v.lineWidth = 2;
    v.strokeRect(x, y, w, h);
  },
  slash(v, { x, y, w, h }, u, tint) {
    [x, x + w].forEach(at => { glow(v, at, y + h / 2, Math.min(h, 160) * (1.4 - u), tintOf(tint), 1 - u); v.globalAlpha = 1 - u; rect(v, '#ffffff', at - 1, y - 14 * u - 6, 2.5, h + 28 * u + 12); v.globalAlpha = 1; });
  },
  brush(v, [x, y], tall, color) {
    glow(v, x, y, 40, color, .6);
    v.save();
    v.globalCompositeOperation = shine;
    rect(v, '#ffffffcc', x - 1, y - tall / 2 - 4, 3, tall + 8);
    v.restore();
  },
  frame(v, { x, y, w, h }) { rect(v, '#38e1ff22', x, y, w, h); v.strokeStyle = '#38e1ff'; v.lineWidth = 2; v.setLineDash([7, 5]); v.strokeRect(x, y, w, h); v.setLineDash([]); },
  mouse(v, now, past, i, t, alpha) {
    const color = tintOf(i), trail = [now.at, ...range(7).map(k => past((k + 1) * .028))];
    v.save();
    v.globalCompositeOperation = shine;
    v.lineCap = 'round';
    v.strokeStyle = color;
    // A mouse that has just come back leaves no trail from where it worked before.
    trail.slice(1).every((p, k) => { if (distance(p, trail[k]) > 110) return false; v.globalAlpha = alpha * .6 * (1 - k / 7); v.lineWidth = 7 * (1 - k / 8); v.beginPath(); v.moveTo(...trail[k]); v.lineTo(...p); v.stroke(); return true; });
    v.restore();
    drawMouse(v, coolMouse, now, past, i, t, alpha);
  },
  opening(v, t, out, facts) {
    const come = easeOut(between(t, .4, 1.2));
    v.save();
    v.globalAlpha = 1 - out;
    rect(v, '#05080f', 0, 0, 1280, 720);
    glow(v, 640, 350, 460, '#1787ff', .4 * (1 - out));
    v.globalAlpha = come * (1 - out);
    label(v, document.title, 640, 335, 64, '#ffffff', { align: 'center', weight: 800 });
    rect(v, '#38e1ff', 640 - 180 * come, 390, 360 * come, 2);
    label(v, facts, 640, 430, 26, '#a9dcf0', { align: 'center' });
    v.restore();
  },
  reveal(v, u, box, { whole, plates, pane = '#061430' }) {
    const open = ease(between(u, 0, .22)) * (1 - easeOut(between(u, .74, .86))), { x, y, w, h } = box, size = Math.min(1, 700 / w, 420 / h);
    const plate = (k, paint, tint) => {
      v.save();
      v.translate(x + w / 2 + open * 40, y + h / 2 + ((plates.length - 1) / 2 - k) * 112 * open);
      v.transform(lerp(1, size, open), 0, -open * .5 * size, lerp(1, size * .46, open), 0, 0);
      paint();
      if (open > .02) { v.strokeStyle = tint; v.lineWidth = 2.5; v.strokeRect(-w / 2, -h / 2, w, h); }
      v.restore();
    };
    v.globalAlpha = Math.min(1, open * 1.2) * .9;
    rect(v, '#03040d', 0, 0, 1280, 720);
    v.globalAlpha = 1;
    const lay = layer => v.drawImage(layer(), -w / 2, -h / 2, w, h), glass = () => { v.globalAlpha = open * .72; rect(v, pane, -w / 2, -h / 2, w, h); v.globalAlpha = 1; };
    if (open < .02) plate(0, () => whole.forEach(lay), '#fff');
    else plates.forEach(({ layer }, k) => plate(k, () => { if (k) glass(); else rect(v, '#ffffff', -w / 2, -h / 2, w, h); lay(layer); }, tintOf(k)));
    if (open > .3) plates.forEach(({ name }, k) => { v.globalAlpha = open; label(v, name, Math.max(80, x + w / 2 + 40 - w / 2 * size - h * .115 * size - 24), y + h / 2 + ((plates.length - 1) / 2 - k) * 112 + 60, 28, tintOf(k), { weight: 900, align: 'right' }); v.globalAlpha = 1; });
    const hit = between(u, .84, 1);
    if (hit > 0 && hit < 1) range(3).forEach(i => { v.globalAlpha = 1 - hit; v.strokeStyle = tintOf(i); v.lineWidth = 10 * (1 - hit); const out = grown(box, hit * (170 + i * 90)); v.strokeRect(out.x, out.y, out.w, out.h); v.globalAlpha = 1; });
    if (hit > 0) { v.globalAlpha = (1 - hit) * .8; rect(v, '#ffffff', 0, 0, 1280, 720); v.globalAlpha = 1; }
  },
  finale(v, u, { figures, notes }, kind) {
    const come = easeOut(between(u, 0, .6));
    v.globalAlpha = come * .93;
    rect(v, '#02040c', 0, 0, 1280, 720);
    v.globalAlpha = come;
    glow(v, 640, 270, 460, '#1787ff', .3 * come);
    label(v, LOOK.done[kind], 640, 130, 48, '#ffffff', { align: 'center', weight: 800 });
    bigNumbers(v, figures, { x: 190, y: 268, w: 900, size: 88, share: ease(between(u, .1, 1.2)), colors: ['#38e1ff', '#ffffff', '#ffcf6b'], ink: '#a9dcf0' });
    rect(v, '#38e1ff', 640 - 400 * come, 392, 800 * come, 1.5);
    notes.forEach((told, i) => { v.globalAlpha = easeOut(between(u, .6 + i * .3, 1.1 + i * .3)); label(v, fitting(v, told, 18, 1000), 640, 434 + i * 42, i ? 21 : 25, i ? '#a9bfd6' : '#ffffff', { align: 'center', weight: 700, fit: 1000 }); });
    v.globalAlpha = 1;
  },
  pigeon(v, t, { finish, bird = [34, 57, 1] }) {
    if (t > finish) { const u = easeOut(between(t, finish + .4, finish + 1.6)); return pigeon(v, lerp(-60, 640, u), 610 - Math.sin(Math.PI * u) * 90, u < 1 ? flap(t) : 0, 1, 4); }
    const [x, y, size] = bird, u = easeOut(between(t, .9, 3.4));
    pigeon(v, lerp(-40, x, u), lerp(300, y, u), u < 1 ? flap(t) : 0, u < 1 || x < 640 ? 1 : -1, 1.4 * size);
  },
};
