let DENSITY = 1;

// The ending of a show: the first three facts [value, name, in words] that are not zero become its big numbers, the others its first note.
function endingOf(facts, ...more) {
  const real = facts.filter(([told]) => told);
  return { figures: real.slice(0, 3), notes: [real.slice(3).map(([, , words]) => words), ...more].map(row => row.filter(Boolean)).filter(row => row.length) };
}

// One crisp canvas addressed in 1280x720 units, for shows that assemble a finished product.
function makeScreen(parent) {
  const el = canvas(1280, 720), v = el.getContext('2d');
  let fixed = 0;
  el.style.imageRendering = 'auto';
  parent.append(el);
  function begin() {
    const width = fixed || clamp(Math.round(el.clientWidth * devicePixelRatio), 640, 1920);
    if (el.width !== width) { el.width = width; el.height = Math.round(width * 9 / 16); }
    // No pen setting may leak from one frame into the next.
    v.restore();
    v.save();
    DENSITY = width / 1280;
    v.setTransform(DENSITY, 0, 0, DENSITY, 0, 0);
    v.imageSmoothingQuality = 'high';
    return v;
  }
  function snapshot(redraw) {
    fixed = 1920;
    redraw();
    const picture = el.toDataURL('image/jpeg', .93);
    fixed = 0;
    return picture;
  }
  return { begin, snapshot };
}

// A drawing kept as pixels of exactly the size the screen needs now, since small Chinese text loses strokes when it is resized.
function picture(w, h, scale, paint) {
  const kept = new Map();
  return () => {
    if (!kept.has(DENSITY)) {
      if (kept.size > 1) kept.clear();
      const el = canvas(Math.ceil(w * scale * DENSITY), Math.ceil(h * scale * DENSITY)), c = el.getContext('2d');
      c.scale(scale * DENSITY, scale * DENSITY);
      paint(c);
      kept.set(DENSITY, el);
    }
    return kept.get(DENSITY);
  };
}

const between = (t, from, to) => clamp((t - from) / (to - from));
const easeOut = u => 1 - (1 - u) ** 3;
const spring = u => (u >= 1 ? 1 : 1 - Math.cos(u * 9) * Math.exp(-u * 5));
const mix = (a, b, u) => ({ x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), w: lerp(a.w, b.w, u), h: lerp(a.h, b.h, u) });
const middle = ({ x, y, w, h }) => [x + w / 2, y + h / 2];
const grown = ({ x, y, w, h }, by) => ({ x: x - by, y: y - by, w: w + by * 2, h: h + by * 2 });
