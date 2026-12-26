const SKINS = {
  dark: { back: '#0b0b0d', panel: '#1b1b1e', head: '#1b1b1e', field: '#2a2a2f', line: '#2e2e33', ink: '#ececef', dim: '#96969e', faint: '#5c5c64', accent: '#1fd0dc', lit: '#123c41', stage: '#111113', row: '#222226',
    clip: '#14565e', clipInk: '#c9f4f7', sound: '#123a68', wave: '#4c9cf0', soundInk: '#cfe4ff', text: '#b45f38', textInk: '#fff0e6', extra: '#6a4a9c', head2: '#ffffff', select: '#ffffff', button: '#17b9c6', buttonInk: '#04282b' },
  light: { back: '#e4e7eb', panel: '#ffffff', head: '#ffffff', field: '#f0f2f5', line: '#dde1e6', ink: '#23252b', dim: '#757b86', faint: '#b3b9c2', accent: '#00a5b5', lit: '#d8f4f6', stage: '#f3f5f7', row: '#f1f3f6',
    clip: '#a9dfe4', clipInk: '#0d4b52', sound: '#c5defb', wave: '#3d86dd', soundInk: '#1c4678', text: '#ffb48a', textInk: '#6a2f12', extra: '#d5c1f2', head2: '#33363d', select: '#00a5b5', button: '#00b4c4', buttonInk: '#ffffff' },
};

// Line icons on a 24 x 24 grid.
const SIGNS = {
  media: 'M4 5h16v14H4z M10 9l5 3-5 3z', audio: 'M9 18V6l10-2v12 M9 18a2.5 2.5 0 1 1-2.5-2.5H9 M19 16a2.5 2.5 0 1 1-2.5-2.5H19', text: 'M5 6h14 M12 6v13 M9 19h6 M5 6v3 M19 6v3', sticker: 'M12 4a8 8 0 1 0 8 8l-8-8z M12 4v5a3 3 0 0 0 3 3h5',
  effect: 'M12 4l2 5.5L20 12l-6 2.5L12 20l-2-5.5L4 12l6-2.5z', transition: 'M4 6l8 6-8 6z M20 6l-8 6 8 6z', caption: 'M4 6h16v12H4z M7 14h5 M14 14h3 M7 11h3 M12 11h5', filter: 'M12 4a5 5 0 1 0 .1 0z M8 11a5 5 0 1 0 5 5 M16 11a5 5 0 1 1-5 5', adjust: 'M4 8h9 M17 8h3 M4 16h3 M11 16h9 M15 6v4 M9 14v4',
  arrow: 'M7 4l11 9-5 .6L10 19z', undo: 'M8 6L4 10l4 4 M4 10h10a5 5 0 0 1 0 10h-3', redo: 'M16 6l4 4-4 4 M20 10H10a5 5 0 0 0 0 10h3', split: 'M12 3v18 M8 7H5v10h3 M16 7h3v10h-3', cutleft: 'M13 4v16 M17 7h3v10h-3 M4 9l5 6 M9 9l-5 6', cutright: 'M11 4v16 M7 7H4v10h3 M15 9l5 6 M20 9l-5 6',
  bin: 'M5 7h14 M9 7V4h6v3 M7 7l1 13h8l1-13 M10.5 11v5 M13.5 11v5', freeze: 'M4 6h11v12H4z M18 8v8 M21 10v4', reverse: 'M19 6l-8 6 8 6z M10 6l-6 6 6 6z', mirror: 'M12 4v16 M9 7L4 17h5z M15 7l5 10h-5z', turn: 'M5 12a7 7 0 1 1 3 5.7 M5 7v5h5', crop: 'M7 3v14h14 M3 7h14v14', magnet: 'M6 4v8a6 6 0 0 0 12 0V4h-4v8a2 2 0 0 1-4 0V4z M6 8h4 M14 8h4', link: 'M10 14l4-4 M9 9l2-2a3.5 3.5 0 0 1 5 5l-2 2 M15 15l-2 2a3.5 3.5 0 0 1-5-5l2-2',
  mic: 'M12 4a2.5 2.5 0 0 1 2.5 2.5v5a2.5 2.5 0 0 1-5 0v-5A2.5 2.5 0 0 1 12 4z M6 11a6 6 0 0 0 12 0 M12 17v3', minus: 'M6 12h12', plus: 'M12 6v12 M6 12h12', lock: 'M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3', eye: 'M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z M12 9.5a2.5 2.5 0 1 0 .1 0z', sound: 'M4 10v4h4l5 4V6l-5 4z M16 9a4 4 0 0 1 0 6',
  play: 'M8 5l11 7-11 7z', pause: 'M8 5h3v14H8z M14 5h3v14h-3z', full: 'M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5', menu: 'M4 7h16 M4 12h16 M4 17h16', search: 'M11 5a6 6 0 1 0 .1 0z M15.5 15.5L20 20', grid: 'M5 5h5v5H5z M14 5h5v5h-5z M5 14h5v5H5z M14 14h5v5h-5z', down: 'M7 10l5 5 5-5',
  pen: 'M12 3l4 9-2.5 5h-3L8 12z M12 3v8 M9 20h6',
  inmark: 'M14 5h-3v5l-2 2 2 2v5h3', outmark: 'M10 5h3v5l2 2-2 2v5h-3', marker: 'M7 4h10v10l-5 6-5-6z', lift: 'M5 17h14 M12 14V5 M8.5 8.500L12 5l3.5 3.5',
};
const signPaths = new Map(Object.entries(SIGNS).map(([name, path]) => [name, new Path2D(path)]));
function sign(v, name, x, y, size, color, solid = false) {
  v.save();
  v.translate(x - size / 2, y - size / 2);
  v.scale(size / 24, size / 24);
  v.lineCap = v.lineJoin = 'round';
  v.lineWidth = 1.2 * 24 / size;
  v.strokeStyle = v.fillStyle = color;
  if (solid) v.fill(signPaths.get(name)); else v.stroke(signPaths.get(name));
  v.restore();
}
// Text that is too wide shrinks to READABLE at most; what is still too long ends in dots.
const READABLE = 10;
function shortened(v, text, fit, size, weight, font) {
  v.font = `${weight} ${Math.min(size, READABLE)}px ${font}`;
  if (v.measureText(text).width <= fit) return text;
  const letters = [...text], cut = n => `${letters.slice(0, n).join('')}…`;
  let low = 0, high = letters.length;
  while (high - low > 1) { const half = (low + high) >> 1; if (v.measureText(cut(half)).width <= fit) low = half; else high = half; }
  return cut(low);
}
const words = (v, text, x, y, size, color, align = 'left', { weight = 400, fit = 0, font = FONT } = {}) => label(v, fit ? shortened(v, text, fit, size, weight, font) : text, x, y, size, color, { align, weight, fit, font });
const DIGITS = `"Segoe UI", "Helvetica Neue", Arial, ${FONT}`;
const digits = (v, text, x, y, size, color, align, weight = 400) => words(v, text, x, y, size, color, align, { weight, font: DIGITS });
const slab = (v, { x, y, w, h }, color, radius = 0, border = '') => { v.beginPath(); v.roundRect(x, y, w, h, radius); v.fillStyle = color; v.fill(); if (border) { v.strokeStyle = border; v.lineWidth = 1; v.stroke(); } };
const within = (v, { x, y, w, h }, paint) => { v.save(); v.beginPath(); v.rect(x, y, w, h); v.clip(); paint(); v.restore(); };
const steady = (v, one, on) => sign(v, one.icon, ...one.at, one.size ?? 17, on);

function timecode(second, fps) {
  const each = Math.round(fps), frames = Math.floor(second * fps + .01), whole = Math.floor(frames / each);
  return [Math.floor(whole / 3600), Math.floor(whole / 60) % 60, whole % 60, frames % each].map(n => String(n).padStart(2, '0')).join(':');
}
const shortTime = second => `${String(Math.floor(second / 60)).padStart(2, '0')}:${String(Math.floor(second % 60)).padStart(2, '0')}`;

// As many cells of 16:9 with a name below as asked for, as large as the space allows.
function cellsIn({ x, y, w, h }, many) {
  const gap = 10, name = 17, fits = range(7).map(i => i + 2).map(across => { const wide = Math.min(190, (w - (across - 1) * gap) / across); return { across, wide, tall: wide * 9 / 16 }; });
  const { across, wide, tall } = fits.find(one => Math.ceil(many / one.across) * (one.tall + name + 5) <= h + 5) ?? fits.at(-1);
  return range(many).map(i => ({ x: x + (i % across) * (wide + gap), y: y + Math.floor(i / across) * (tall + name + 5), w: wide, h: tall }));
}

// What a selected thing is: how it is placed, as far as the project states it, and its times as [name, value].
function propertiesOf(one) {
  const rounded = n => String(+n.toFixed(2));
  const kinds = { at: ['位置', (n, i) => `${'XY'[i]}  ${rounded(n)}`], scale: ['縮放', n => `${rounded(n)}%`], turn: ['旋轉', n => `${rounded(n)}°`], alpha: ['不透明度', n => `${rounded(n)}%`] };
  const place = Object.entries(kinds).filter(([key]) => one.place?.[key] !== undefined)
    .map(([key, [name, tell]]) => ({ key, name, value: one.place[key], told: one.place[key] === 'varies' ? ['關鍵影格'] : [one.place[key]].flat().map(tell) }));
  return { place, facts: [['名稱', one.name], ['長度', `${nearly(one.rough)}${one.long.toFixed(2)} 秒`], ...(one.from === undefined ? [['開始', `${one.at.toFixed(2)} 秒`]] : [...(one.open ? [] : [['來源起點', `${nearly(one.vague)}${clockOf(one.from)}`], ['速度', `${one.back ? '倒轉 ' : ''}${nearly(one.about)}${(one.rate * 100).toFixed(one.about ? 0 : 1).replace('.0', '')}%`]]), ['素材全長', clockOf(one.whole)]])] };
}

// A clip on the timeline: a band with its name and the pictures below it.
const BAND = 14;
function clipStrip(v, skin, at, title, frames, band = BAND) {
  const radius = Math.min(3, at.w / 4);
  v.save();
  v.beginPath();
  v.roundRect(at.x + .5, at.y, Math.max(.6, at.w - 1), at.h, radius);
  v.fillStyle = skin.clip;
  v.fill();
  v.clip();
  frames({ x: at.x, y: at.y + band, w: at.w, h: at.h - band - 1.5 });
  if (at.w > 30 && band) words(v, title, at.x + 5, at.y + band / 2 + .5, 10, skin.clipInk, 'left', { weight: 600 });
  v.restore();
}
function ruler(v, skin, axis, y, tall, span) {
  const step = [1 / 6, .5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800].find(one => axis.w / span * one >= 74) ?? 3600, right = axis.x + axis.w + axis.more;
  range(Math.floor((right - axis.x) * span / axis.w / step * 5) + 1).forEach(i => {
    const x = axis.x + axis.w * i * step / 5 / span, big = i % 5 === 0;
    rect(v, big ? skin.dim : skin.faint, x, y + tall - (big ? 8 : 4), 1, big ? 8 : 4);
    if (big && x < right - 36) digits(v, step < 1 ? `${(i / 5 * step).toFixed(1)}s` : shortTime(i / 5 * step), x + 4, y + tall / 2 - 2, 10, skin.dim);
  });
}

// The narration, the acts and the counts stand in the status bar.
function statusBar(v, skin, { line: told, acts, counts }, y, h) {
  const mid = y + h / 2;
  rect(v, skin.head, 0, y, 1280, h);
  rect(v, skin.line, 0, y, 1280, 1);
  sign(v, 'effect', 16, mid, 13, skin.accent, true);
  words(v, told, 29, mid + .5, 14, skin.ink, 'left', { weight: 700, fit: 556 });
  acts.forEach(({ name, share, now }, i) => {
    const x = 596 + i * 62;
    if (now) slab(v, { x: x - 5, y: y + 3, w: 60, h: h - 5 }, skin.lit, 3);
    words(v, name, x + 25, mid - 1, 12.5, now ? skin.accent : share ? skin.ink : skin.faint, 'center', { weight: now ? 700 : 500 });
    rect(v, skin.line, x, y + h - 4, 50, 2);
    rect(v, skin.accent, x, y + h - 4, 50 * share, 2);
  });
  counts.forEach(([name, n], i) => { const x = 1262 - (counts.length - 1 - i) * 82; words(v, name, x, mid + .5, 12, skin.dim, 'right'); digits(v, n.toLocaleString(), x - name.length * 12 - 5, mid + .5, 14, skin.ink, 'right', 700); });
}

const toolButton = (v, skin, one, on, pressed) => {
  const [x, y] = one.at;
  if (on || pressed) slab(v, { x: x - 12, y: y - 12, w: 24, h: 24 }, pressed ? skin.accent : skin.lit, 4);
  steady(v, one, pressed ? skin.panel : on ? skin.accent : skin.dim);
};

const EDITOR = (() => {
  const top = 36, media = { x: 4, y: top, w: 412, h: 374 }, details = { x: 996, y: top, w: 280, h: 374 }, small = { x: 420, y: top, w: 572, h: 374 }, large = { x: 4, y: top, w: 1272, h: 524 }, low = 414, end = 696, wide = 150;
  const tabs = [['媒體', 'media'], ['音訊', 'audio'], ['文字', 'text'], ['貼圖', 'sticker'], ['特效', 'effect'], ['轉場', 'transition'], ['字幕', 'caption'], ['濾鏡', 'filter'], ['調節', 'adjust']].map(([name, sign], i) => ({ name, icon: sign, at: [27 + i * 45.5, 52] }));
  const tool = (name, sign, x) => ({ name, icon: sign, at: [x, low + 16] });
  const tools = [['選取', 'arrow'], ['復原', 'undo'], ['重做', 'redo'], ['分割', 'split'], ['向左刪除', 'cutleft'], ['向右刪除', 'cutright'], ['刪除', 'bin'], ['定格', 'freeze'], ['倒轉', 'reverse'], ['鏡像', 'mirror'], ['旋轉', 'turn'], ['裁切', 'crop']].map(([name, sign], i) => tool(name, sign, 26 + i * 30 + (i > 0) * 12 + (i > 2) * 10));
  const right = [['錄音', 'mic'], ['磁吸', 'magnet'], ['自動吸附', 'inmark'], ['連結', 'link']].map(([name, sign], i) => tool(name, sign, 1012 + i * 30));
  const spot = name => [...tabs, ...tools].find(one => one.name === name).at;
  const heads = { x: 4, w: 104 };
  return {
    axis: { x: 114, w: 1070, more: 88 }, rows: { y: low + 56, h: end - low - 60 }, low, end, drop: wide, bin: { x: 88, y: 112, w: 320, h: 294 }, heads,
    player: u => mix(small, large, u), picture: ({ x, y, w, h }) => ({ x: x + 6, y: y + 27, w: w - 12, h: h - 27 - 35 }), playAt: ({ x, y, w, h }) => [x + w / 2, y + h - 17],
    steps: { media: { tab: '媒體' }, import: { button: '匯入' }, lay: { tab: '媒體', tool: '選取' }, mark: { tab: '媒體', tool: '選取' }, split: { tab: '媒體', tool: '分割' }, remove: { tab: '媒體', tool: '刪除' }, audio: { tab: '音訊' }, join: { tab: '媒體', tool: '選取' }, caption: { tab: '字幕' }, speed: { button: '速度' } },
    spot: name => ({ 匯入: [126, 94], 速度: [1130, 52], 匯出: [1081, 16] })[name] ?? spot(name), points: { x: small.x + 12, w: small.w - 24, y: small.y + small.h - 32 },
    zoomGrip: share => [1160 + 84 * share, low + 16],
    pigeon: u => [lerp(40, 70, u), lerp(404, 524, u)], cat: () => [41, 352],
    save: { x: 110, y: 7, w: 84, h: 18 }, times: ({ x, y, h }) => [{ x: x + 8, y: y + h - 28, w: 150, h: 22 }],
    zones: [{ name: 'title', x: 0, y: 0, w: 1280, h: 32 }, { name: 'tabs', x: 0, y: 32, w: 418, h: 48 }, { name: 'tools', x: 0, y: low, w: 1280, h: 32 }, { name: 'details', ...details }],
    factsTop: ({ text, place }) => top + (text ? 102 : 80) + (place.length ? 28 + place.length * 25 : 0),
    factRows(selected) {
      const row = y => ({ x: details.x + 8, y: y - 10, w: details.w - 16, h: 20 });
      if (!selected) return range(6).map(i => row(top + 54 + i * 27));
      const { place, facts } = propertiesOf(selected);
      return facts.map((_, i) => row(this.factsTop({ ...selected, place }) + 30 + i * 22));
    },
    upper(c, skin) {
      rect(c, skin.back, 0, 0, 1280, 720);
      rect(c, skin.panel, 0, 0, 1280, 32);
      slab(c, { x: 10, y: 6, w: 62, h: 20 }, skin.field, 4);
      words(c, '選單', 21, 16.5, 12, skin.ink);
      sign(c, 'down', 58, 16, 12, skin.dim);
      sign(c, 'turn', 118, 16, 13, skin.dim);
      words(c, '已自動儲存', 129, 16.5, 11.5, skin.dim);
      words(c, document.title, 640, 16.5, 13, skin.ink, 'center', { weight: 600 });
      ['grid', 'caption'].forEach((name, i) => sign(c, name, 990 + i * 28, 16, 15, skin.dim));
      slab(c, { x: 1044, y: 5, w: 74, h: 22 }, skin.button, 4);
      sign(c, 'lift', 1062, 15, 14, skin.buttonInk);
      words(c, '匯出', 1073, 16.5, 12.5, skin.buttonInk, 'left', { weight: 700 });
      windowButtons(c, skin, 1150, 16);
      [media, details].forEach(one => slab(c, one, skin.panel, 5));
      tabs.forEach(one => { steady(c, one, skin.dim); words(c, one.name, one.at[0], 70, 11.5, skin.dim, 'center'); });
      rect(c, skin.line, media.x, 80, media.w, 1);
      rect(c, skin.line, 80, 81, 1, 329);
      [['本機', 108], ['匯入', 134], ['子草稿', 160], ['雲端素材', 186]].forEach(([name, y], i) => { if (i === 1) slab(c, { x: 9, y: y - 11, w: 66, h: 22 }, skin.field, 4); words(c, name, 42, y, 11.5, i === 1 ? skin.accent : skin.dim, 'center', { weight: i === 1 ? 600 : 400 }); });
    },
    lower(c, skin) {
      slab(c, { x: 4, y: 0, w: 1272, h: end - low - 3 }, skin.panel, 5);
      c.translate(0, -low);
      [...tools, ...right].forEach(one => steady(c, one, one.name === '磁吸' || one.name === '連結' ? skin.accent : skin.dim));
      [48, 118].forEach(x => rect(c, skin.line, x, low + 9, 1, 14));
      sign(c, 'minus', 1146, low + 16, 14, skin.dim);
      sign(c, 'plus', 1258, low + 16, 14, skin.dim);
      rect(c, skin.line, 4, low + 32, 1272, 1);
      rect(c, skin.line, heads.x + heads.w, low + 33, 1, end - low - 38);
    },
    live(v, skin, s) {
      tabs.forEach(one => { if (one.name !== s.tab && one.name !== s.pressed) return; slab(v, { x: one.at[0] - 21, y: 39, w: 42, h: 39 }, one.name === s.pressed ? skin.lit : skin.panel, 5); steady(v, one, skin.accent); words(v, one.name, one.at[0], 70, 11.5, skin.accent, 'center', { weight: 600 }); });
      slab(v, { x: 88, y: 84, w: 76, h: 21 }, s.pressed === '匯入' ? skin.button : skin.field, 4);
      sign(v, 'plus', 102, 94.5, 13, s.pressed === '匯入' ? skin.buttonInk : skin.accent);
      words(v, s.tab === '媒體' ? '匯入' : s.tab === '音訊' ? '匯入音訊' : '匯入字幕', 111, 95, s.tab === '媒體' ? 12 : 11, s.pressed === '匯入' ? skin.buttonInk : skin.ink);
      slab(v, { x: 172, y: 84, w: 176, h: 21 }, skin.field, 4);
      sign(v, 'search', 184, 94.5, 12, skin.dim);
      words(v, '搜尋檔案名稱', 194, 95, 11, skin.faint);
      sign(v, 'grid', 372, 94.5, 14, skin.dim);
      sign(v, 'filter', 396, 94.5, 14, skin.dim);
      this.details(v, skin, s);
    },
    details(v, skin, { selected, pressed, film: about }) {
      const { x, w } = details, left = x + 14, end = x + w - 14;
      const row = (name, value, y) => { words(v, name, left, y, 12, skin.dim); words(v, value, end, y, 12, skin.ink, 'right', { fit: 170, weight: 500 }); };
      if (!selected) {
        words(v, '草稿參數', left, top + 16, 12.5, skin.accent, 'left', { weight: 600 });
        rect(v, skin.line, x, top + 30, w, 1);
        about.forEach(([name, value], i) => row(name, value, top + 54 + i * 27));
        return;
      }
      const tabNames = selected.text ? ['文字', '動畫', '追蹤', '朗讀'] : ['影片', '音訊', '速度', '動畫', '調節'], lit = !selected.text && (selected.about || Math.abs(selected.rate - 1) > .001 || pressed === '速度') ? 2 : 0;
      tabNames.forEach((name, i) => { words(v, name, left + 14 + i * 53, top + 16, 12.5, i === lit ? skin.accent : skin.dim, 'center', { weight: i === lit ? 600 : 400 }); if (i === lit) rect(v, skin.accent, left + i * 53, top + 28, 28, 2); });
      rect(v, skin.line, x, top + 30, w, 1);
      const { place, facts } = propertiesOf(selected);
      const y = this.factsTop({ ...selected, place }), high = y - (place.length ? 28 + place.length * 25 : 0);
      if (selected.text) { slab(v, { x: left, y: top + 40, w: w - 28, h: 46 }, skin.field, 4); words(v, selected.text, left + 9, top + 55, 12.5, skin.ink, 'left', { fit: w - 46 }); } else {
        slab(v, { x: left, y: top + 41, w: w - 28, h: 21 }, skin.field, 4);
        ['基礎', '摳像', '蒙版', '美化'].forEach((name, i) => { if (!i) slab(v, { x: left + 2, y: top + 43, w: 60, h: 17 }, skin.panel, 3); words(v, name, left + 32 + i * 63, top + 52, 11.5, i ? skin.dim : skin.ink, 'center'); });
      }
      if (place.length) words(v, '▾ 位置大小', left, high, 12, skin.ink, 'left', { weight: 600 });
      place.forEach(({ key, name, value, told }, i) => {
        const at = high + 25 + i * 25, full = { scale: 200, alpha: 100 }[key];
        words(v, name, left + 10, at, 12, skin.dim);
        if (full && Number.isFinite(value)) { const long = 104 * clamp(value / full); rect(v, skin.line, left + 74, at - 1, 104, 2); rect(v, skin.accent, left + 74, at - 1, long, 2); dot(v, [left + 74 + long, at], 4.5, skin.ink); }
        told.forEach((one, k) => { const wide = 58, fx = end - wide * (told.length - k) - 6 * (told.length - 1 - k); slab(v, { x: fx, y: at - 9, w: wide, h: 18 }, skin.field, 3); words(v, one, fx + wide / 2, at + .5, 11.5, skin.ink, 'center'); });
      });
      if (place.length) rect(v, skin.line, left, y - 8, w - 28, 1);
      words(v, '▾ 片段', left, y + 7, 12, skin.ink, 'left', { weight: 600 });
      facts.forEach(([name, value], i) => row(name, value, y + 30 + i * 22));
    },
    monitor(v, skin, s, at) {
      slab(v, at, skin.panel, 5);
      words(v, '播放器', at.x + 12, at.y + 14, 12, skin.ink);
      sign(v, 'menu', at.x + at.w - 16, at.y + 14, 14, skin.dim);
      const { x, y, w, h } = this.picture(at), foot = at.y + at.h - 17;
      rect(v, skin.stage, x - 6, y - 1, w + 12, h + 2);
      if (s.preview) pointsBar(v, skin, s.preview, { x: at.x + 12, w: at.w - 24 }, foot - 15);
      digits(v, timecode(s.shown.head, film.fps), at.x + 12, foot, 12, skin.accent);
      digits(v, `/  ${timecode(s.shown.end, film.fps)}`, at.x + 84, foot, 12, skin.dim);
      if (s.pressed === '播放') slab(v, { x: at.x + at.w / 2 - 14, y: foot - 14, w: 28, h: 28 }, skin.lit, 14);
      sign(v, s.playing ? 'pause' : 'play', at.x + at.w / 2, foot, 18, skin.ink, true);
      ['原畫質', about(film)].forEach((name, i) => { const fx = at.x + at.w - 146 + i * 58; slab(v, { x: fx, y: foot - 9, w: 52, h: 18 }, skin.panel, 3, skin.line); words(v, name, fx + 26, foot + .5, 11, skin.dim, 'center'); });
      sign(v, 'full', at.x + at.w - 16, foot, 15, skin.dim);
    },
    lowerLive(v, skin, s) {
      tools.forEach(one => (one.name === s.tool || one.name === s.pressed) && toolButton(v, skin, one, true, one.name === s.pressed));
      rect(v, skin.line, 1160, low + 15, 84, 2);
      rect(v, skin.dim, 1160, low + 15, 84 * s.zoom, 2);
      dot(v, [1160 + 84 * s.zoom, low + 16], 5, skin.ink);
      ruler(v, skin, this.axis, low + 34, 20, s.span);
    },
    trackHead(v, skin, { kind, main }, { y, h }) {
      const mid = y + h / 2;
      ['lock', 'eye', 'sound'].slice(0, kind === 'text' ? 2 : 3).forEach((name, i) => sign(v, kind === 'audio' && i === 1 ? 'sound' : kind === 'audio' && i === 2 ? 'menu' : name, 18 + i * 18, mid, 13, skin.dim));
      if (main) { slab(v, { x: 66, y: mid - 19, w: 37, h: 38 }, skin.field, 4); sign(v, 'pen', 84.5, mid - 6, 13, skin.dim); words(v, '封面', 84.5, mid + 10, 11, skin.dim, 'center'); }
    },
    playhead(v, skin, x, from, to) {
      rect(v, skin.head2, x - .75, from, 1.5, to - from);
      v.beginPath();
      [[-5, -12], [5, -12], [5, -4], [0, 1], [-5, -4]].forEach(([dx, dy]) => v.lineTo(x + dx, from + dy));
      v.closePath();
      v.fillStyle = skin.head2;
      v.fill();
    },
  };
})();
// The whole clip as a bar, with the parts between the in and out points set so far.
function pointsBar(v, skin, { at, whole, points }, { x, w }, y) {
  const place = second => x + w * clamp(second / whole);
  rect(v, skin.line, x, y - 2, w, 5);
  points.forEach(([from, to]) => { rect(v, skin.accent + '66', place(from), y - 4, Math.max(2, place(to) - place(from)), 9); sign(v, 'inmark', place(from), y, 12, skin.accent); sign(v, 'outmark', place(to), y, 12, skin.accent); });
  rect(v, skin.accent, place(at) - 1, y - 6, 2, 12);
}
const about = ({ w, h }) => [[16, 9], [9, 16], [4, 3], [3, 4], [1, 1], [21, 9]].find(([a, b]) => Math.abs(w / h / (a / b) - 1) < .02)?.join(':') ?? '自訂';
function windowButtons(c, skin, x, y) {
  rect(c, skin.dim, x + 10, y, 10, 1);
  c.strokeStyle = skin.dim;
  c.lineWidth = 1;
  c.strokeRect(x + 55.5, y - 4.5, 9, 9);
  c.beginPath();
  c.moveTo(x + 100.5, y - 4.5); c.lineTo(x + 109.5, y + 4.5); c.moveTo(x + 109.5, y - 4.5); c.lineTo(x + 100.5, y + 4.5);
  c.stroke();
}
