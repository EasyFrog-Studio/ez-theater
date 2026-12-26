// What both cosy homes share: words, light, small effects, paper cards and the opening. World units are 640x360.
const TOOLBOX = {
  read: { name: '圖書館員', plain: '讀檔', color: '#e8a21c', deep: '#8a5a00' }, write: { name: '裁縫師', plain: '改檔', color: '#f0705c', deep: '#b03a28' },
  run: { name: '烘焙師', plain: '指令', color: '#4cae6c', deep: '#1f6f3c' }, web: { name: '飛行員', plain: '上網', color: '#3f9fd8', deep: '#1c6596' },
  agent: { name: '招募員', plain: '同事', color: '#9b6be0', deep: '#6638b0' }, skill: { name: '魔法師', plain: '技能', color: '#ee6fae', deep: '#ae2d70' },
  mcp: { name: '接線員', plain: '外部', color: '#6b7fe6', deep: '#3b4cb0' }, other: { name: '點心師', plain: '其他', color: '#a58a78', deep: '#6d5344' },
};
const TOOLS = KINDS.map(kind => TOOLBOX[kind]), COLORS = TOOLS.map(tool => tool.color);
const MODELS = {
  codex: ['CODEX', '#008779'], gpt: ['GPT', '#4756b8'],
  opus: ['OPUS', '#9b6be0'], sonnet: ['SONNET', '#3f9fd8'], haiku: ['HAIKU', '#f0912c'], fable: ['FABLE', '#ee6fae'], other: ['AI', '#8f9bb0'],
};
const PAPER = '#fffaf0', CREAM = '#fff1dc', DARK = '#4a2b2a', OOPS = '#b3203a', AMBER = '#ffb454';
const PASTELS = ['#ffd977', '#ffb3a3', '#a9dbb0', '#c9b8f5'];
const SMALL_TEAM = TEAM.length <= 14;

ACTORS.forEach(actor => {
  const [model, tint] = MODELS[actor.model] || [];
  if (actor.role === 'lead') Object.assign(actor, { name: '店長', tint: AMBER });
  else if (actor.role === 'tool') Object.assign(actor, { name: TOOLS[actor.kind].name, tint: COLORS[actor.kind] });
  else Object.assign(actor, { name: `${model} ${two(actor.i)}`, tint });
});

const LIGHTS = {
  day: { name: '白天', sky: ['#8fd0ee', '#cdebf5', '#fff3d6'], cloud: '#ffffff', hills: ['#b9dfa8', '#a5d39a'], grass: '#9ccf86', beam: '#fff2a8' },
  dusk: {
    name: '傍晚', sky: ['#6d5a96', '#e88f86', '#ffd09a'], cloud: '#ffc6b8', hills: ['#a97a8c', '#b98a8c'], grass: '#8f8a6a', beam: '#ffb070',
    wash: ['#c98f9e', .6], lamps: 1,
  },
  night: {
    name: '深夜', sky: ['#121a42', '#27306b', '#4c4a8c'], cloud: '#5a62a0', hills: ['#2c3a66', '#26325c'], grass: '#2f4a55', beam: '#cfe0ff',
    wash: ['#7680c4', .72], lamps: 1.25,
  },
};
let light = LIGHTS[document.getElementById('stage').dataset.light];
// A background is painted once per light.
function backdrop(paint) {
  const kept = new Map();
  return () => {
    if (!kept.has(light)) {
      const el = canvas(640, 360);
      paint(el.getContext('2d'));
      kept.set(light, el);
    }
    return kept.get(light);
  };
}
function sky(c, x, y, w, h) {
  const fill = c.createLinearGradient(0, y, 0, y + h);
  light.sky.forEach((color, i) => fill.addColorStop(i / 2, color));
  c.fillStyle = fill;
  c.fillRect(x, y, w, h);
  if (light === LIGHTS.night) range(Math.round(w * h / 900) + 2).forEach(i => rect(c, i % 3 ? '#cfd8ff' : '#fff3c4', x + noise(i + x) * (w - 1), y + noise(i * 3 + y) * h * .8, 1, 1));
}
function sunOrMoon(c, x, y, r) {
  if (light !== LIGHTS.night) return blob(c, light === LIGHTS.dusk ? '#ffe3a8' : '#fff7cf', x, y, r, r);
  blob(c, '#fff3c4', x, y, r, r);
  blob(c, light.sky[0], x + Math.round(r * .5), y - Math.round(r * .3), Math.round(r * .8), Math.round(r * .8));
}
function cloud(c, x, y, size) {
  [[0, 0, 9, 4], [9, 2, 8, 3], [-9, 2, 7, 3]].forEach(([dx, dy, rx, ry]) =>
    blob(c, light.cloud, Math.round(x + dx * size), y + dy, Math.round(rx * size), Math.round(ry * size)));
}
function lightTheRoom(c, lamps) {
  if (!light.wash) return;
  const [color, alpha] = light.wash;
  c.save();
  c.globalCompositeOperation = 'multiply';
  c.globalAlpha = alpha;
  c.fillStyle = color;
  c.fillRect(0, 0, 640, 360);
  c.restore();
  lamps.forEach(([x, y, radius, strength = .5]) => glow(c, x, y, radius, '#ffb45c', strength * light.lamps));
}

function puff(c, color, x, y, radius, alpha) {
  const before = c.globalAlpha;
  c.globalAlpha = clamp(alpha);
  blob(c, color, Math.round(x), Math.round(y), Math.round(radius), Math.round(radius * .8));
  c.globalAlpha = before;
}
function spark(c, color, x, y, big) {
  const arm = big ? 2 : 1;
  rect(c, color, x - arm, y, arm * 2 + 1, 1);
  rect(c, color, x, y - arm, 1, arm * 2 + 1);
  rect(c, '#fff', x, y, 1, 1);
}
const headOf = p => p.y - (p.actor.i ? 38 : 46);

function drawPigeon(c, t) {
  if (t > CURTAIN) return;
  const p = pigeonAt(t);
  pigeon(c, p.x, p.y + (p.flying ? 6 : Math.floor(t * 2.5) % 5 ? 0 : 1), p.flying ? flap(t) : 0, p.facing);
  if (!p.letter) return;
  const x = p.x + p.facing * 15 - 5;
  rect(c, INK, x - 1, p.y - 1, 13, 10);
  rect(c, '#fff', x, p.y, 11, 8);
  rect(c, '#ff5f7a', x + 4, p.y + 2, 3, 3);
}

function cute(v, text, x, y, size, color, { align = 'center', edge = null, thick = .28, fit = 0, weight = 800 } = {}) {
  label(v, text, x, y, size, color, { align, weight, fit });
  if (!edge) return;
  v.strokeStyle = edge;
  v.lineWidth = size * thick;
  v.strokeText(text, x, y);
  v.fillText(text, x, y);
}
function card(v, x, y, w, h, tape) {
  v.save();
  v.shadowColor = '#5a353055';
  v.shadowBlur = 8;
  v.shadowOffsetY = 3;
  v.beginPath();
  v.roundRect(x, y, w, h, 4);
  v.fillStyle = PAPER;
  v.fill();
  v.restore();
  rect(v, tape, x + w / 2 - 15, y - 4, 30, 8);
  range(5).forEach(i => rect(v, '#ffffff88', x + w / 2 - 13 + i * 6, y - 4, 2, 8));
}
function pixelIcon(v, kind, x, y, size, failed) {
  v.imageSmoothingEnabled = false;
  v.drawImage(icon(kind, failed), x, y, size, size);
  v.imageSmoothingEnabled = true;
}
function countRows(v, now, { x, y, w, step, size }) {
  now.counts.forEach((n, kind) => {
    const hot = now.heat[kind], middle = y + kind * step;
    v.globalAlpha = hot * .45;
    rect(v, COLORS[kind], x - 2, middle - step / 2 + .5, w + 4, step - 1);
    v.globalAlpha = 1;
    pixelIcon(v, kind, x, middle - size * .75 - hot * 1.5, size * 1.5);
    cute(v, TOOLS[kind].plain, x + size * 2, middle, size, DARK, { align: 'left', weight: 700 });
    cute(v, number(n), x + w, middle, size * 1.15, TOOLS[kind].deep, { align: 'right' });
  });
}
function totalRows(v, now, { x, y, w, step, size }) {
  const failed = now.past.filter(e => e.failed).length;
  [['TOKEN', number(now.tokens), '#b0530a'], ['寫入行數', number(now.lines), '#1f6f3c'], ['經過時間', clock(now.second), '#1c6596'], ['失敗', number(failed), OOPS]]
    .forEach(([name, value, color], i) => {
      cute(v, name, x, y + i * step, size * .82, DARK, { align: 'left', weight: 700 });
      cute(v, value, x + w, y + i * step, size * 1.2, color, { align: 'right', fit: w - 30 });
    });
}
const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const grown = ({ x, y, w, h }, by) => ({ x: x - by, y: y - by, w: w + by * 2, h: h + by * 2 });
// Everything written on the scene. What does not fit is left out rather than laid over something else; failures get their place first.
function placeLabels({ people, t, signs, welcome, keepOut }) {
  const newcomer = TEAM.filter(a => t >= a.start && t < a.start + 1.5).at(-1), taken = [...keepOut, ...(newcomer ? [welcome] : [])];
  const free = spot => !taken.some(other => overlaps(grown(spot, 1), other));
  const bubbles = people.filter(p => p.job && p.pose !== 'cheer').sort((a, b) => b.job.failed - a.job.failed || b.job.t - a.job.t).slice(0, 9).flatMap(p => {
    const head = headOf(p), at = { x: clamp(p.x - 23.5 + (p.nudge || 0), 3, 590), y: head - 15, w: 47, h: 13 };
    while (!free(at) && at.y > 4) at.y -= 1;
    if (at.y <= 4 || head - at.y > 62) return [];
    taken.push(at);
    return [{ ...at, head, tip: p.x, job: p.job }];
  });
  const tags = !SMALL_TEAM ? [] : people.flatMap(p => {
    const at = { x: p.x - 18, y: p.y + 1.5 + (p.tagDrop || 0), w: 36, h: 7 };
    const onSomeone = people.some(q => q.y > p.y && overlaps(at, { x: q.x - 9, y: headOf(q), w: 18, h: q.y - headOf(q) }));
    if (onSomeone || !free(at)) return [];
    taken.push(at);
    return [{ ...at, name: p.actor.name }];
  });
  return { signs: t > CURTAIN ? [] : signs.filter(free), welcome: newcomer ? [{ ...welcome, actor: newcomer }] : [], bubbles, tags };
}
function drawLabels(v, { signs, welcome, bubbles, tags }, now, t) {
  signs.forEach(({ x, y, w, h, kind, name }) => {
    const hot = now.heat[kind] > .05, { plain, deep } = TOOLS[kind];
    cute(v, `${name}・${plain}`, x + w / 2, y + h / 2, 7.2, hot ? '#fff' : deep, { edge: hot ? deep : '#fffdf6', fit: w });
  });
  tags.forEach(({ x, y, w, h, name }) => cute(v, name, x + w / 2, y + h / 2, 6.4, DARK, { edge: '#fffdf6', fit: w }));
  bubbles.forEach(({ x, y, w, h, tip, head, job }) => {
    const color = job.failed ? OOPS : COLORS[job.kind];
    line(v, [clamp(tip, x + 6, x + w - 6), y + h], [tip, head], color, 1, .8);
    panel(v, x, y, w, h, 5, job.failed ? '#ffe3e3' : '#fffdf6', color, 1.2);
    pixelIcon(v, job.kind, x + 2, y + 1.6, 10, job.failed);
    cute(v, job.deed + (job.failed ? ' 失敗' : ''), x + 12.5 + (w - 14) / 2, y + h / 2 + .4, 7.6, job.failed ? OOPS : TOOLS[job.kind].deep, { fit: w - 15 });
  });
  welcome.forEach(({ x, y, w, h, actor }) => {
    const duty = DUTIES[actor.i];
    v.globalAlpha = clamp((actor.start + 1.5 - t) * 3);
    panel(v, x, y, w, h, 7, '#fff0f6', actor.tint, 1.4);
    cute(v, `歡迎 ${actor.name}${duty ? `　主要負責：${duty}` : ''}`, x + w / 2, y + h / 2 + .4, 7.6, DARK, { fit: w - 10 });
    v.globalAlpha = 1;
  });
}

function pawPrints(v, t) {
  range(12).filter(i => t * 5 > i).forEach(i => {
    const x = 170 + i * 85, y = 610 + i % 2 * 26;
    blob(v, '#f0705c', x, y, 9, 7);
    [[-10, -10], [-3, -14], [5, -14], [12, -10]].forEach(([dx, dy]) => blob(v, '#f0705c', x + dx, y + dy, 3, 4));
  });
}
function drawOpening(v, t, title) {
  const alpha = clamp((INTRO - t) * 2.2), size = .85 + ease(clamp((t - .2) * 3)) * .15;
  if (!alpha) return;
  v.globalAlpha = alpha;
  rect(v, CREAM, 0, 0, 1280, 720);
  v.globalAlpha = alpha * .4;
  range(153).forEach(i => blob(v, PASTELS[i % 4], i % 17 * 80 + Math.floor(i / 17) % 2 * 40, Math.floor(i / 17) * 86 + 20, 9, 9));
  v.globalAlpha = alpha;
  pawPrints(v, t);
  pigeon(v, 640, 262 - Math.abs(Math.sin(t * 4)) * 5, flap(t * .8), 1, 5);
  cute(v, title, 640, 372, 76 * size, '#d9553f', { edge: '#fffdf6' });
  cute(v, factsLine(TEAM), 640, 446, 30, DARK);
  if (SHOW.name) cute(v, shortened(v, SHOW.name, 20, 800), 640, 496, 26, '#6638b0', { fit: 800 });
  v.globalAlpha = 1;
}
const teamEnding = now => endingOf({ calls: EVENTS, team: TEAM, now, models: TEAM.filter(a => a.role === 'agent').map(a => MODELS[a.model][0]) });
const endingHigh = ({ notes }) => 168 + (SHOW.name ? 24 : 0) + notes.length * 24;
function endingCard(v, { figures, notes }, { x, w, u }) {
  const shown = ease(clamp(u * 2)), lower = SHOW.name ? 24 : 0;
  cute(v, '大家一起完成了', x, 38, 40, '#c0432f', { edge: '#ffe9b8', thick: .16 });
  if (SHOW.name) cute(v, shortened(v, SHOW.name, 16, w), x, 74, 20, '#6638b0', { fit: w });
  bigNumbers(v, figures, { x: x - w / 2, y: 96 + lower, w, size: 46, share: ease(clamp(u / 1.2)), colors: ['#b0530a', '#1f6f3c', '#155d8c'], ink: '#6d5344' });
  rect(v, '#e2c3a4', x - w / 2 * shown, 154 + lower, w * shown, 1.5);
  notes.forEach((facts, i) => cute(v, fitting(v, facts, 15, w), x, 176 + lower + i * 24, i ? 18 : 20, i ? '#6d5344' : DARK, { fit: w, weight: i ? 700 : 800 }));
}
function petals(v, u) {
  range(120).forEach(i => {
    v.save();
    v.translate(noise(i + 9) * 1280 + Math.sin(u * 2 + i) * 30, -30 - noise(i) * 500 + u * (150 + noise(i + 5) * 170));
    v.rotate(u * 3 + i);
    v.fillStyle = [...PASTELS, '#ffffff'][i % 5];
    v.beginPath();
    v.ellipse(0, 0, 8, 5, 0, 0, 7);
    v.fill();
    v.restore();
  });
}
function lightSwitch(redraw) {
  const bar = document.createElement('div');
  bar.style.cssText = 'position:fixed;right:12px;bottom:12px;display:flex;gap:6px;opacity:0;transition:opacity .2s';
  const buttons = Object.values(LIGHTS).map(choice => {
    const button = document.createElement('button');
    button.textContent = choice.name;
    button.onclick = () => choose(choice);
    bar.append(button);
    return button;
  });
  function choose(choice) {
    light = choice;
    buttons.forEach((button, i) => {
      const on = Object.values(LIGHTS)[i] === light;
      button.style.cssText = `font:700 16px ${FONT};padding:8px 14px;border:2px solid ${INK};border-radius:8px;cursor:pointer;color:${DARK};background:${on ? '#ffd977' : PAPER}`;
      button.setAttribute('aria-pressed', on);
    });
    redraw();
  }
  let hide;
  const reveal = () => {
    bar.style.opacity = 1;
    document.body.style.cursor = 'default';
    clearTimeout(hide);
    hide = setTimeout(() => { bar.style.opacity = 0; document.body.style.cursor = 'none'; }, 2500);
  };
  addEventListener('mousemove', reveal);
  bar.addEventListener('focusin', reveal);
  addEventListener('keydown', e => {
    if (e.key.toLowerCase() !== 'l' || e.ctrlKey || e.metaKey || e.repeat) return;
    const all = Object.values(LIGHTS);
    choose(all[(all.indexOf(light) + 1) % all.length]);
  });
  document.body.append(bar);
  choose(light);
}
