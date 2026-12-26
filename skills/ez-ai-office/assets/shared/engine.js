const FONT = '"Microsoft JhengHei UI", "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif';
const MONO = `Consolas, "Cascadia Mono", Menlo, monospace, ${FONT}`;

const clamp = (v, low = 0, high = 1) => Math.max(low, Math.min(high, v));
const lerp = (a, b, u) => a + (b - a) * u;
const ease = u => u * u * (3 - 2 * u);
const bump = (x, width) => (x < 0 || x > width ? 0 : Math.sin(Math.PI * x / width));
const noise = n => { const s = Math.sin(n * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s); };
const range = n => Array.from({ length: n }, (_, i) => i);
const shade = (hex, factor) => '#' + [1, 3, 5]
  .map(i => Math.round(clamp(parseInt(hex.slice(i, i + 2), 16) * factor, 0, 255)).toString(16).padStart(2, '0')).join('');

function canvas(width, height) {
  const el = document.createElement('canvas');
  el.width = width;
  el.height = height;
  return el;
}

function rect(c, color, x, y, w, h) {
  c.fillStyle = color;
  c.fillRect(Math.round(x), Math.round(y), w, h);
}

const glows = new Map();
// How light mixes with what lies under it: on white paper only darkening is seen.
let shine = 'lighter';
function glow(c, x, y, radius, color, alpha = 1) {
  if (alpha <= 0) return;
  if (!glows.has(color)) {
    const sprite = canvas(64, 64), g = sprite.getContext('2d'), fade = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    fade.addColorStop(0, color);
    fade.addColorStop(.35, color + '66');
    fade.addColorStop(1, color + '00');
    g.fillStyle = fade;
    g.fillRect(0, 0, 64, 64);
    glows.set(color, sprite);
  }
  c.save();
  c.globalCompositeOperation = shine;
  c.globalAlpha = Math.min(1, alpha);
  c.drawImage(glows.get(color), x - radius, y - radius, radius * 2, radius * 2);
  c.restore();
}

function label(v, text, x, y, size, color, { align = 'left', weight = 700, font = FONT, fit = 0 } = {}) {
  v.font = `${weight} ${size}px ${font}`;
  if (fit) v.font = `${weight} ${size * Math.min(1, fit / Math.max(1, v.measureText(text).width))}px ${font}`;
  v.textAlign = align;
  v.textBaseline = 'middle';
  v.fillStyle = color;
  v.fillText(text, x, y);
}
const code = (v, text, x, y, size, color, align) => label(v, text, x, y, size, color, { align, font: MONO });

function panel(v, x, y, w, h, radius, fill, border, thickness = 1) {
  v.beginPath();
  v.roundRect(x, y, w, h, radius);
  v.fillStyle = fill;
  v.fill();
  v.strokeStyle = border;
  v.lineWidth = thickness;
  v.stroke();
}

function line(v, from, to, color, width, alpha = 1) {
  v.globalAlpha = alpha;
  v.strokeStyle = color;
  v.lineWidth = width;
  v.beginPath();
  v.moveTo(...from);
  v.lineTo(...to);
  v.stroke();
  v.globalAlpha = 1;
}

function dot(v, [x, y], radius, color, blur = 0) {
  v.shadowColor = color;
  v.shadowBlur = blur;
  v.fillStyle = color;
  v.beginPath();
  v.arc(x, y, radius, 0, 7);
  v.fill();
  v.shadowBlur = 0;
}

function ellipse(v, [x, y], rx, ry, color, width, alpha) {
  v.globalAlpha = alpha;
  v.strokeStyle = color;
  v.lineWidth = width;
  v.beginPath();
  v.ellipse(x, y, rx, ry, 0, 0, 7);
  v.stroke();
  v.globalAlpha = 1;
}

// As many of the facts as stay readable on one line; the last ones are left out first.
function fitting(v, facts, size, wide) {
  const kept = [...facts];
  v.font = `700 ${size}px ${FONT}`;
  while (kept.length > 1 && v.measureText(kept.join('　')).width > wide) kept.pop();
  return kept.join('　');
}
function shortened(v, text, size, wide) {
  const kept = [...text];
  v.font = `700 ${size}px ${FONT}`;
  if (v.measureText(text).width <= wide) return text;
  while (kept.length > 1 && v.measureText(`${kept.join('')}…`).width > wide) kept.pop();
  return `${kept.join('')}…`;
}

// Big numbers side by side, each over its name. Numbers count up with `share`; text such as a length stands still.
function bigNumbers(v, figures, { x, y, w, size, share, colors, ink }) {
  const wide = w / figures.length;
  figures.forEach(([told, name], i) => {
    const at = x + wide * (i + .5);
    label(v, typeof told === 'string' ? told : Math.round(told * share).toLocaleString('en-US'), at, y, size, colors[i], { align: 'center', weight: 900, fit: wide - 20 });
    label(v, name, at, y + size * .82, Math.max(17, size * .32), ink, { align: 'center', weight: 700 });
  });
}

function confetti(v, t, colors) {
  range(50).forEach(i => {
    v.save();
    v.translate(noise(i + 9) * 1280 + Math.sin(t * 2 + i) * 24, -20 - noise(i) * 500 + t * (170 + noise(i + 5) * 200));
    v.rotate(t * 4 + i);
    v.fillStyle = colors[i % colors.length];
    v.fillRect(-5, -3, 10, 6);
    v.restore();
  });
}

function cursor(v, x, y, color, name) {
  v.save();
  v.translate(x, y);
  v.beginPath();
  [[0, 0], [0, 25], [7, 19], [12, 30], [17, 28], [12, 17], [21, 17]].forEach(point => v.lineTo(...point));
  v.closePath();
  v.fillStyle = color;
  v.fill();
  v.strokeStyle = '#fff';
  v.lineWidth = 2;
  v.stroke();
  v.font = `700 14px ${FONT}`;
  panel(v, 18, 26, v.measureText(name).width + 16, 23, 7, color, '#fff', 1.5);
  label(v, name, 26, 38, 14, '#fff');
  v.restore();
}

// A 640x360 pixel world under a crisp overlay addressed in 1280x720 units.
function makeStage(parent) {
  const world = canvas(640, 360), base = canvas(1280, 720), overlay = canvas(1280, 720);
  const b = base.getContext('2d'), v = overlay.getContext('2d');
  parent.append(base, overlay);
  function show(centerX, centerY, zoom) {
    const width = clamp(Math.round(base.clientWidth * devicePixelRatio), 640, 1920);
    if (overlay.width !== width) {
      overlay.width = width;
      overlay.height = Math.round(width * 9 / 16);
    }
    const w = 640 / zoom, h = 360 / zoom, unit = overlay.width / 1280, scale = 2 * zoom * unit;
    const x = clamp(centerX - w / 2, 0, 640 - w), y = clamp(centerY - h / 2, 0, 360 - h);
    b.imageSmoothingEnabled = false;
    b.drawImage(world, x, y, w, h, 0, 0, 1280, 720);
    v.setTransform(unit, 0, 0, unit, 0, 0);
    v.clearRect(0, 0, 1280, 720);
    return {
      inWorld: () => v.setTransform(scale, 0, 0, scale, -x * scale, -y * scale),
      onScreen: () => v.setTransform(unit, 0, 0, unit, 0, 0),
    };
  }
  function snapshot() {
    const out = canvas(1920, 1080), o = out.getContext('2d');
    o.imageSmoothingEnabled = false;
    o.drawImage(base, 0, 0, 1920, 1080);
    o.imageSmoothingEnabled = true;
    o.drawImage(overlay, 0, 0, 1920, 1080);
    return out.toDataURL('image/jpeg', .93);
  }
  return { c: world.getContext('2d'), v, show, snapshot };
}

// Every frame is a pure function of time, so a show can loop, jump and be recorded frame by frame.
function play(total, draw) {
  let frozen = null, last = -99;
  const began = performance.now();
  (function loop(now) {
    requestAnimationFrame(loop);
    if (frozen !== null || now - last < 32) return;
    last = now;
    draw((now - began) / 1000 % total);
  })(began);
  return t => { frozen = t; draw(t); };
}
