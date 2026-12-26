// Names and colours of the command centre, and the small people who work in it.
const TOOLBOX = {
  read: { name: '讀取資料', color: '#ffd166', plain: '讀檔', station: '資料櫃' },
  write: { name: '修改檔案', color: '#ff7a59', plain: '改檔', station: '工作桌' },
  run: { name: '執行指令', color: '#4dffa6', plain: '指令', station: '主機' },
  web: { name: '上網查詢', color: '#52d6ff', plain: '上網', station: '天線' },
  agent: { name: '分派同事', color: '#c77dff', plain: '同事', station: '集合台' },
  skill: { name: '使用技能', color: '#ff70c8', plain: '技能', station: '工具櫃' },
  mcp: { name: '外部服務', color: '#8ea2ff', plain: '外部', station: '連線站' },
  other: { name: '其他工作', color: '#c9c9d9', plain: '其他', station: '雜物櫃' },
};
const TOOLS = KINDS.map(kind => TOOLBOX[kind]), COLORS = TOOLS.map(tool => tool.color);
const CYAN = '#5fe3ff', AMBER = '#ffb454', GREEN = '#4dffa6', NIGHT = '#02050b', OUTLINE = '#0b1422', ALARM = '#ff5c7a';
const LOOKS = {
  lead: { name: '主管', main: '#ffb454', grow: 2 },
  opus: { name: 'OPUS', main: '#a66bff', grow: 2 },
  sonnet: { name: 'SONNET', main: '#3fa9ff', grow: 0 },
  haiku: { name: 'HAIKU', main: '#ff9d3c', grow: -2 },
  fable: { name: 'FABLE', main: '#ff5f9e', grow: 2 },
  codex: { name: 'CODEX', main: '#46e8a7', grow: 0 },
  gpt: { name: 'GPT', main: '#e5e86c', grow: -1 },
  other: { name: 'AI', main: '#aab4cc', grow: 0 },
  tool: { name: '專員', main: '#e6ecfa', grow: 0 },
};
const SKIN = ['#ffd9b8', '#f0b98d', '#c98a5e', '#ffe3cb', '#8f5a3c'];
const HAIR = ['#2b2233', '#6b3f2a', '#c98a3c', '#1f2a44', '#8a3b2b', '#e8d6a8', '#4a4a58'];
const INK = '#101626';

function legs(c, x, y, height, stride) {
  [[-5, stride === 1], [1, stride === 3]].forEach(([dx, lifted]) => {
    const h = height - (lifted ? 3 : 0);
    rect(c, INK, x + dx, y - height, 4, h);
    rect(c, '#55618a', x + dx + 1, y - height, 2, h - 1);
  });
}

function torso(c, x, y, height, style) {
  rect(c, INK, x - 6, y - 1, 12, height + 2);
  rect(c, style.jacket, x - 5, y, 10, height);
  rect(c, style.light, x - 5, y, 2, height);
  rect(c, style.main, x - 5, y + height - 2, 10, 1);
  if (style.coat) {
    rect(c, INK, x - 7, y + 3, 14, height + 2);
    rect(c, style.light, x - 6, y + 3, 12, height + 1);
    rect(c, style.main, x - 6, y + height + 3, 12, 1);
  }
  if (style.back) {
    rect(c, style.main, x - 2, y + 2, 4, 1);
    rect(c, style.main, x - 1, y + 3, 2, 2);
  } else {
    rect(c, style.main, x - 1, y, 2, height + (style.coat ? 3 : 0));
    rect(c, style.badge, x + 2, y + 3, 2, 2);
  }
}

// An arm from the shoulder to wherever the hand is.
function limb(c, style, from, to) {
  const steps = range(7).map(i => [lerp(from[0], to[0], i / 6), lerp(from[1], to[1], i / 6)]);
  steps.forEach(([x, y]) => rect(c, INK, x - 2, y - 2, 4, 4));
  steps.forEach(([x, y]) => rect(c, style.jacket, x - 1, y - 1, 2, 2));
  rect(c, style.main, from[0] - 1, from[1] - 1, 2, 1);
  rect(c, INK, to[0] - 2, to[1] - 2, 5, 5);
  rect(c, style.skin, to[0] - 1, to[1] - 1, 3, 3);
}
function arms(c, x, y, pose, beat, style, facing, carry, hands) {
  const sleeve = (dx, dy, h) => {
    rect(c, INK, x + dx - 1, y + dy - 1, 4, h + 2);
    rect(c, style.jacket, x + dx, y + dy, 2, h);
    rect(c, style.main, x + dx, y + dy, 2, 1);
  };
  const hand = (dx, dy, h = 2) => rect(c, style.skin, x + dx, y + dy, 2, h);
  if (hands) {
    hands.forEach((to, i) => limb(c, style, [x + (i ? 6 : -6), y + 3], to));
  } else if (pose === 'cheer') {
    [-8, 6].forEach(dx => { sleeve(dx, -5, 7); hand(dx, -6, 3); });
  } else if (pose === 'walk' && carry) {
    const left = facing > 0 ? 3 : -12;
    rect(c, INK, x + left, y - 1, 11, 9);
    rect(c, '#fff', x + left + 1, y, 9, 7);
    rect(c, carry, x + left + 1, y, 9, 2);
    rect(c, '#b8c2d6', x + left + 3, y + 3, 5, 1);
    rect(c, '#b8c2d6', x + left + 3, y + 5, 4, 1);
    hand(left + (facing > 0 ? 0 : 9), 4);
  } else if (pose === 'walk') {
    const swing = beat < 2 ? 1 : -1;
    sleeve(-8, 2 + swing, 4);
    hand(-8, 6 + swing);
    sleeve(6, 2 - swing, 4);
    hand(6, 6 - swing);
  } else if (pose === 'wait') {
    [-7, 5].forEach(dx => { sleeve(dx, 2, 4); hand(dx, 6); });
  } else {
    sleeve(-7, 2, 3);
    hand(-7, 5 - beat % 2);
    sleeve(5, 2, 3);
    hand(5, 4 + beat % 2);
  }
}

function head(c, x, y, style, facing, scan) {
  const long = style.long ? 9 : 7;
  rect(c, INK, x - 6, y - 1, 12, 12);
  rect(c, INK, x - 7, y, 14, 10);
  rect(c, style.skin, x - 5, y, 10, 10);
  rect(c, style.skin, x - 6, y + 1, 12, 8);
  rect(c, shade(style.skin, .84), x - 5, y + 9, 10, 1);
  if (style.back) {
    rect(c, style.hair, x - 6, y + 1, 12, long);
    rect(c, style.hair, x - 5, y, 10, 9);
  } else {
    rect(c, style.hair, x - 6, y + 1, 12, 2);
    rect(c, style.hair, x - 5, y, 10, 2);
    rect(c, style.hair, x - 6, y + 2, 2, long - 2);
    rect(c, style.hair, x + 4, y + 2, 2, long - 2);
  }
  rect(c, shade(style.hair, 1.4), x - 3, y, 4, 1);
  if (style.hood) {
    rect(c, INK, x - 8, y - 2, 16, 3);
    rect(c, style.jacket, x - 7, y - 1, 14, 3);
    rect(c, style.light, x - 5, y - 2, 9, 1);
    rect(c, style.jacket, x - 7, y + 1, 2, 10);
    rect(c, style.jacket, x + 5, y + 1, 2, 10);
    if (style.back) {
      rect(c, style.jacket, x - 7, y, 14, 11);
      rect(c, style.main, x - 1, y + 2, 2, 6);
    }
  }
  rect(c, '#8fdcff', x - 4, y - (style.hood ? 2 : 0), 8, 1);
  if (style.back) return;
  const turn = facing > 0 ? 1 : -1;
  rect(c, INK, x - 6 + turn, y + 3, 11, 5);
  rect(c, style.main, x - 5 + turn, y + 4, 9, 3);
  rect(c, '#fff', x - 5 + turn + scan, y + 4, 2, 1);
}

// x and y are the feet; hands, when given, are the two points the hands are at: left, right.
function person(c, x, y, index, look, { pose, t, facing = 1, back = false, carry = null, hands = null }) {
  const phase = t + noise(index) * 7, beat = Math.floor(phase * 11) % 4, uniform = look === LOOKS.tool;
  const jump = pose === 'cheer' ? Math.round(Math.abs(Math.sin(phase * 6.5)) * (PLATED ? 2 : 8)) : pose === 'walk' ? beat % 2 : 0;
  const style = {
    main: look.main, badge: '#fff', back, coat: look === LOOKS.lead, long: index % 3 === 1,
    hood: look === LOOKS.lead || (!uniform && index % 3 !== 1),
    jacket: uniform ? '#6f7a92' : '#1b2233', light: uniform ? '#98a3bc' : '#2c3650',
    skin: SKIN[index % 5], hair: HAIR[index * 3 % 7],
  };
  x = Math.round(x);
  y = Math.round(y);
  rect(c, '#0005', x - 7, y - 2, 14, 4);
  rect(c, '#0005', x - 5, y - 3, 10, 6);
  y -= jump;
  const leg = look.grow > 0 ? 6 : 5, body = 8 + look.grow, chest = y - leg - body;
  legs(c, x, y, leg, pose === 'walk' ? beat : -1);
  torso(c, x, chest, body, style);
  arms(c, x, chest, pose, beat, style, facing, carry, hands);
  head(c, x, chest - 11, style, facing, Math.floor(phase * 9 % 8));
}

// Every kind of work: where the hands are, and what is in them. `x` and `y` are the feet, `s` the seconds at it, `u` the part done, `d` the side it is played on, `low` leaves out what would hide the row in front.
const heightOf = look => (look.grow > 0 ? 6 : 5) + 8 + look.grow;
function holo(c, color, x, y, w, h) {
  rect(c, INK, x - 1, y - 1, w + 2, h + 2);
  rect(c, color, x, y, w, h);
  rect(c, shade(color, .18), x + 1, y + 1, w - 2, h - 2);
}
const LEVER = 18, pullOf = s => { const k = s % 1.5; return k < .22 ? ease(k / .22) : k < .75 ? 1 : 1 - ease((k - .75) / .75); };
const knobOf = (x, y, s, d) => { const a = lerp(1.75, .25, pullOf(s)); return [x + d * (15 + Math.cos(a) * LEVER * .8), y - 5 - Math.sin(a) * LEVER]; };
const penOf = (x, y, s, d, low) => { const row = Math.floor(s * 1.6), k = s * 1.6 % 1, rows = low ? 4 : 6; return [x + d * 21 - 9 + k * 18, y - (low ? 21 : 34) + 4 + Math.min(row, rows - 1) * 4]; }, tiltOf = low => (low ? 6 : 12);
const WORKS = {
  read: {
    hands: (x, y, look) => [[x - 13, y - heightOf(look) + 8], [x + 13, y - heightOf(look) + 8]],
    paint(c, x, y, look, { s, low }) {
      const top = y - heightOf(look) + 1, turn = s * .9 % 1, wide = Math.cos(Math.PI * turn) * 13, rise = Math.sin(Math.PI * turn) * 6;
      rect(c, INK, x - 16, top - 1, 32, 15);
      rect(c, '#ffd166', x - 15, top, 30, 13);
      [-14, 1].forEach(dx => {
        rect(c, '#fff6dd', x + dx, top, 13, 11);
        range(4).forEach(i => rect(c, '#b98a2c', x + dx + 2, top + 2 + i * 2, 5 + noise(i + dx + Math.floor(s * .9)) * 5, 1));
      });
      rect(c, '#b98a2c', x - 1, top, 2, 12);
      range(Math.round(Math.abs(wide))).forEach(i => rect(c, i % 5 ? '#ffffff' : '#ffe9b0', x + Math.sign(wide) * i - (wide < 0 ? 1 : 0), top - rise * i / 13, 1, 11));
      [-15, 12].forEach(dx => rect(c, SKIN[1], x + dx, top + 6, 3, 4));
      if (low) return;
      range(6).forEach(i => {
        const k = (i + turn) / 6, a = Math.PI * (1 + k), cx = x + Math.cos(a) * 25, cy = top - 3 + Math.sin(a) * 21;
        c.globalAlpha = Math.min(1, Math.sin(Math.PI * k) * 2.2);
        rect(c, INK, cx - 4, cy - 5, 8, 10);
        rect(c, COLORS[i % 3], cx - 3, cy - 4, 6, 8);
        rect(c, '#fff6dd', cx - 3, cy - 2, 6, 6);
        rect(c, '#b98a2c', cx - 2, cy, 4, 1);
        rect(c, '#b98a2c', cx - 2, cy + 2, 3, 1);
        c.globalAlpha = 1;
      });
    },
  },
  write: {
    hands(x, y, look, { s, d, low }) {
      const [px, py] = penOf(x, y, s, d, low), at = k => [px - d * 11 * k, py - tiltOf(low) * k];
      return d < 0 ? [at(.42), at(.7)] : [at(.7), at(.42)];
    },
    paint(c, x, y, look, { s, d, low }) {
      const [px, py] = penOf(x, y, s, d, low), high = low ? 19 : 28, left = x + d * 21 - 13, top = y - (low ? 21 : 34), tilt = tiltOf(low), rows = low ? 4 : 6, row = Math.floor(s * 1.6), first = Math.max(0, row - rows + 1);
      holo(c, '#ff7a59', left, top, 26, high);
      range(rows).map(i => first + i).filter(i => i <= row).forEach(i => {
        const dx = [0, 3, 6, 3][i % 4], long = Math.round((8 + noise(i) * 9) * (i === row ? s * 1.6 % 1 : 1));
        rect(c, i === row ? '#ffffff' : i % 3 ? '#ffb199' : '#ffd166', left + 3 + dx, top + 4 + (i - first) * 4, Math.min(long, 20 - dx), 2);
      });
      glow(c, px, py, 11, '#ff7a59', .9);
      range(17).forEach(i => { const k = i / 16; rect(c, INK, px - d * 11 * k * 1.25 - 2, py - tilt * k * 1.25 - 2, 5, 5); });
      range(17).forEach(i => { const k = i / 16; rect(c, i < 3 ? '#ffffff' : i > 13 ? '#ffe2a8' : '#ff7a59', px - d * 11 * k * 1.25 - 1, py - tilt * k * 1.25 - 1, 3, 3); });
      [.42, .7].forEach(k => { rect(c, INK, px - d * 11 * k - 2, py - tilt * k - 1, 5, 4); rect(c, SKIN[1], px - d * 11 * k - 1, py - tilt * k, 3, 3); });
    },
  },
  run: {
    hands(x, y, look, { s, d }) { const knob = knobOf(x, y, s, d), hip = [x - d * 9, y - heightOf(look) + 8]; return d < 0 ? [knob, hip] : [hip, knob]; },
    paint(c, x, y, look, { s, d, u, low, failed }) {
      const [kx, ky] = knobOf(x, y, s, d), foot = x + d * 15, pull = pullOf(s), tint = failed ? ALARM : '#4dffa6', left = x - d * 21 - 12, top = y - (low ? 23 : 36), high = low ? 13 : 20;
      rect(c, INK, foot - 7, y - 7, 14, 8);
      rect(c, '#3b5674', foot - 6, y - 6, 12, 6);
      rect(c, pull > .5 ? tint : '#18463a', foot - 4, y - 4, 8, 2);
      range(15).forEach(i => { const k = i / 14; rect(c, INK, lerp(foot, kx, k) - 2, lerp(y - 6, ky, k) - 2, 4, 4); });
      range(15).forEach(i => { const k = i / 14; rect(c, '#dfe9f5', lerp(foot, kx, k) - 1, lerp(y - 6, ky, k) - 1, 2, 2); });
      rect(c, INK, kx - 4, ky - 4, 8, 8);
      rect(c, tint, kx - 3, ky - 3, 6, 6);
      rect(c, '#ffffff', kx - 2, ky - 2, 2, 2);
      glow(c, kx, ky, 13, tint, .3 + pull * .7);
      holo(c, tint, left, top, 24, high);
      const line = Math.floor(s / 1.5), rows = low ? 2 : 4;
      range(rows).forEach(i => { const n = line - rows + 1 + i; if (n < 0) return; rect(c, '#ffffff', left + 3, top + 3 + i * 3, 1, 1); rect(c, i === rows - 1 ? tint : shade(tint, .6), left + 5, top + 3 + i * 3, (5 + noise(n) * 11) * (i === rows - 1 ? clamp(s % 1.5 * 3) : 1), 1); });
      rect(c, shade(tint, .35), left + 2, top + high - 4, 20, 2);
      rect(c, tint, left + 2, top + high - 4, Math.round(20 * u), 2);
    },
  },
  web: {
    hands: (x, y, look, { d, low }) => { const at = [[x + d * 13, y - (low ? 12 : 15)], [x + d * 13, y - (low ? 7 : 8)]]; return d < 0 ? at : at.reverse(); },
    paint(c, x, y, look, { s, d, low }) {
      const size = low ? 8 : 15, mx = x + d * 15, my = y - (low ? 15 : 28), a = -Math.PI / 2 + d * (.55 + Math.sin(s * 1.5) * .5), out = [Math.cos(a), Math.sin(a)], side = [-out[1], out[0]];
      const at = (across, along) => [mx + side[0] * across + out[0] * along, my + side[1] * across + out[1] * along];
      rect(c, INK, mx - 7, y - 4, 14, 5);
      rect(c, '#4d6484', mx - 6, y - 3, 12, 3);
      rect(c, INK, mx - 2, my, 5, y - my);
      rect(c, '#c4d3ec', mx - 1, my, 3, y - my - 3);
      range(3).forEach(wave => {
        const k = 1 - (s * .9 + wave / 3) % 1, far = size * (.8 + k * (low ? .9 : 1.5));
        c.globalAlpha = Math.min(1, (1 - k) * 3) * (.35 + .65 * (1 - k));
        range(13).forEach(i => { const b = (i - 6) / 6 * .75, [px, py] = at(Math.sin(b) * far, Math.cos(b) * far + size * .3); if (py > y - 44) rect(c, '#52d6ff', px - 1, py - 1, 2, 2); });
        c.globalAlpha = 1;
      });
      const bowl = (color, grow) => range(size * 4 + 1).forEach(i => { const across = (i / (size * 2) - 1) * (size + grow), dip = across * across / size * .5; range(Math.ceil((size * .5 - dip + grow) * 2) + 1).forEach(n => { const [px, py] = at(across, dip - grow * .5 + n / 2); rect(c, color, px - .5, py - .5, 1, 1); }); });
      bowl(INK, 1.6);
      bowl('#e4f6ff', 0);
      range(size * 2 - 5).forEach(i => { const [px, py] = at(i - size + 3, size * .5 - 1.5); rect(c, '#2a86b8', px - 1, py - 1, 2, 2); });
      range(size).forEach(i => { const [px, py] = at(0, i); rect(c, INK, px - 1, py - 1, 2, 2); });
      const tip = at(0, size);
      rect(c, INK, tip[0] - 3, tip[1] - 3, 6, 6);
      rect(c, '#ffffff', tip[0] - 2, tip[1] - 2, 4, 4);
      glow(c, ...tip, 12, '#52d6ff', .5 + .5 * Math.abs(Math.sin(s * 5)));
    },
  },
  agent: {
    hands: (x, y, look, { low }) => { const lift = y - heightOf(look) - (low ? 1 : 7); return [[x - 14, lift], [x + 14, lift]]; },
    paint(c, x, y, look, { s, d, low, stage }) {
      const lift = y - heightOf(look) - (low ? 1 : 7);
      [-14, 14].forEach((dx, i) => { rect(c, INK, x + dx - 4, lift - 6, 8, 4); rect(c, '#c77dff', x + dx - 3, lift - 5, 6, 2); glow(c, x + dx, lift - 5, 11, '#c77dff', .5 + .4 * Math.sin(s * 9 + i * 2)); });
      range(2).forEach(n => {
        const k = (s * .75 + n / 2) % 1, up = clamp(k * 3), off = ease(clamp((k - .33) / .67)), size = stage ? 1.6 : low ? 1 : 1.6;
        const from = stage ? [320, 160] : low ? [x + d * 14, y - 6] : [x, y - 38], to = stage ? [586, 160] : [x + d * (low ? 26 : 40), y - (low ? 8 : 52)];
        const px = lerp(from[0], to[0], off), py = lerp(from[1], to[1], off) - Math.sin(off * Math.PI) * 4;
        if (off > 0) range(7).forEach(i => { const back = Math.max(0, off - i * .025); rect(c, i % 2 ? '#f0dcff' : '#a66bff', lerp(from[0], to[0], back), lerp(from[1], to[1], back) - Math.sin(back * Math.PI) * 4 - 4 * size, 2, 1); });
        c.globalAlpha = clamp((1 - k) * 6);
        mini(c, px, py, size, up);
        c.globalAlpha = 1;
      });
    },
  },
  skill: {
    hands: (x, y, look, { d, low }) => { const by = y - (low ? 12 : 20), at = [[x + d * 4, by + 1], [x + d * 9, by + 2]]; return d < 0 ? at.reverse() : at; },
    paint(c, x, y, look, { s, d, low }) {
      const k = s / 1.7 % 1, turned = ease(clamp((k - .2) / .2)), open = ease(clamp((k - .42) / .1)) * (1 - ease(clamp((k - .9) / .1))), by = y - (low ? 12 : 20), w = low ? 15 : 21, h = low ? 11 : 15, lx = x + d * (low ? 21 : 25), jump = open * (low ? 3 : 6);
      const box = (color, bx, top, wide, high) => rect(c, color, d > 0 ? bx : bx - wide, top, wide, high);
      if (open > .1) range(10).forEach(i => { const a = i * .628 + .3, near = w * .62, far = near + open * (low ? 5 : 11) * (i % 2 ? .6 : 1); range(6).forEach(n => { const r = lerp(near, far, n / 5); rect(c, i % 2 ? '#ffd166' : '#ffffff', lx + Math.cos(a) * r - 1, by + Math.sin(a) * r * .9 - 1, 2, 2); }); });
      const legs = [[-w * .3 - 1, 0], [w * .3 - 2, jump]], arch = by - h * .5 - (low ? 6 : 9) - jump;
      rect(c, INK, lx - w * .3 - 2, arch - 1, w * .6 + 4, 5);
      legs.forEach(([dx, off]) => rect(c, INK, lx + dx - 1, arch, 5, by - h * .5 - arch - off + 1));
      rect(c, '#dfe6f5', lx - w * .3 - 1, arch, w * .6 + 2, 3);
      legs.forEach(([dx, off]) => rect(c, '#dfe6f5', lx + dx, arch, 3, by - h * .5 - arch - off + 1));
      rect(c, INK, lx - w / 2 - 1, by - h / 2 - 1, w + 2, h + 2);
      rect(c, open > .3 ? '#ffb3e2' : '#ff70c8', lx - w / 2, by - h / 2, w, h);
      rect(c, '#ffffff', lx - w / 2 + 1, by - h / 2 + 1, w - 2, 1);
      rect(c, '#8a2c66', lx - w / 2, by + h / 2 - 2, w, 2);
      rect(c, INK, lx - 2, by - 2, 4, 5);
      glow(c, lx, by, 24, '#ff70c8', .25 + open * .75);
      const bow = x + d * 4, tip = lx - d * 2;
      box(INK, bx0(bow, d), by - 5, 10, 10);
      box('#ffd166', bx0(bow, d) + d, by - 4, 8, 8);
      box(INK, bx0(bow, d) + d * 3, by - 2, 4, 4);
      rect(c, INK, Math.min(bow + d * 5, tip), by - 2, Math.abs(tip - bow - d * 5), 5);
      rect(c, '#ffd166', Math.min(bow + d * 5, tip), by - 1, Math.abs(tip - bow - d * 5), 3);
      const teeth = Math.cos(turned * Math.PI);
      [4, 8].forEach(back => rect(c, '#ffd166', lx - d * (w / 2 + back) + (d > 0 ? 3 : -5), teeth > 0 ? by + 2 : by + 2 + teeth * 7, 2, Math.max(1, Math.abs(teeth) * 4)));
    },
  },
  mcp: {
    hands: (x, y, look, how) => { const [gap, hy] = plugOut(x, y, look, how); return [[x - gap - 7, hy], [x + gap + 7, hy]]; },
    paint(c, x, y, look, how) {
      const { s, low } = how, [gap, hy, joined] = plugOut(x, y, look, how), wide = low ? 24 : 30;
      [-1, 1].forEach(side => {
        const cable = i => { const u = i / 24, a = [x + side * (wide - 8), y], b = [x + side * (wide + 6), lerp(y, hy, .55)], e = [x + side * (gap + 8), hy]; return [0, 1].map(n => (1 - u) ** 2 * a[n] + 2 * u * (1 - u) * b[n] + u * u * e[n]); };
        range(25).forEach(i => { const [px, py] = cable(i); rect(c, INK, px - 3, py - 3, 6, 6); });
        range(25).forEach(i => { const [px, py] = cable(i); rect(c, (i - Math.floor(s * 22)) % 8 === 0 && joined ? '#ffffff' : side < 0 ? '#8ea2ff' : '#ffd166', px - 2, py - 2, 4, 4); });
        const left = side < 0 ? x - gap - 10 : x + gap;
        rect(c, INK, left - 1, hy - 6, 12, 12);
        rect(c, side < 0 ? '#8ea2ff' : '#ffd166', left, hy - 5, 10, 10);
        rect(c, '#ffffff', left + 1, hy - 4, 8, 1);
        if (side < 0) [-3, 2].forEach(dy => { rect(c, INK, x - gap, hy + dy - 1, 6, 4); rect(c, '#e6ecfa', x - gap, hy + dy, 5, 2); });
      });
      if (!joined) return;
      const burst = s % 1.6 - .55;
      range(8).forEach(i => { const a = i * .785 + .4, r = 7 + clamp(burst * 4) * (low ? 5 : 9); range(3).forEach(n => rect(c, i % 2 ? '#ffffff' : '#ffe27a', x + Math.cos(a) * (r + n * 2) - 1, hy + Math.sin(a) * (r + n * 2) * .45 - 1, 2, 2)); });
      glow(c, x, hy, low ? 18 : 30, '#8ea2ff', .9);
    },
  },
  other: {
    hands: (x, y, look, how) => { const [cx, cy] = crateAt(x, y, look, how), half = how.low ? 5 : 7; return [[cx - half, cy + half - 1], [cx + half, cy + half - 1]]; },
    paint(c, x, y, look, how) {
      const { d, low } = how, size = low ? 10 : 14, [cx, cy, piled] = crateAt(x, y, look, how);
      range(piled).forEach(n => crate(c, x + d * (low ? 20 : 25), y - size / 2 - n * (size - 1), size, n));
      crate(c, x - d * (low ? 20 : 24), y - size / 2, size, piled + 1);
      crate(c, cx, cy, size, piled);
    },
  },
};
const bx0 = (bow, d) => bow - d * 5;
// A see-through helper on their way: x and y are the feet, `up` is how much of them is there yet.
function mini(c, x, y, size, up) {
  const part = (color, dx, dy, w, h) => rect(c, color, x + dx * size, y + dy * size, w * size, h * size), top = -13 * up;
  c.save();
  c.beginPath();
  c.rect(x - 8 * size, y + top * size, 16 * size, 14 * up * size);
  c.clip();
  part(INK, -4, -13, 8, 7);
  part('#f0dcff', -3, -12, 6, 5);
  part('#6a2fb0', -3, -10, 6, 2);
  part(INK, -3, -7, 6, 6);
  part('#c77dff', -2, -6, 4, 4);
  part(INK, -3, -2, 2, 2);
  part(INK, 1, -2, 2, 2);
  c.restore();
  glow(c, x, y - 6 * size, 13 * size, '#a66bff', .6);
}
// Two plugs that meet and part again: how far apart, how high, and whether they touch.
function plugOut(x, y, look, { s, low }) {
  const k = s / 1.6 % 1, near = ease(clamp(k / .33)) * (1 - ease(clamp((k - .86) / .14)));
  return [lerp(low ? 9 : 13, 1, near), y - (low ? 11 : 34), near > .97];
}
// The box in hand goes from one pile to the other; the new pile starts over after three.
function crateAt(x, y, look, { s, d, low }) {
  const k = s / 1.3 % 1, piled = Math.floor(s / 1.3) % (low ? 2 : 3), size = low ? 10 : 14, u = ease(clamp((k - .1) / .8)), far = low ? 20 : 24;
  return [lerp(x - d * far, x + d * (far + 1), u), lerp(y - size / 2, y - size / 2 - piled * (size - 1), u) - Math.sin(u * Math.PI) * (low ? 9 : 34 - piled * 4), piled];
}
function crate(c, x, y, size, n) {
  const left = Math.round(x - size / 2), top = Math.round(y - size / 2), color = ['#c98f62', '#d64f45', '#5b7fb0'][n % 3];
  rect(c, INK, left - 1, top - 1, size + 2, size + 2);
  rect(c, color, left, top, size, size);
  rect(c, shade(color, 1.35), left, top, size, 2);
  rect(c, shade(color, .6), left, top + size - 2, size, 2);
  rect(c, '#fff', left + size / 2 - 2, top + size / 2 - 2, 4, 4);
}
// How a failure and a success are taken: a warning over the head, a tick with a shower of sparks. In a crowd they stand beside the head.
function warning(c, x, y, s, low) {
  const grow = Math.min(1, s * 7), rows = Math.round((low ? 13 : 23) * grow), half = low ? 8 : 12, top = y - rows;
  range(rows + 2).forEach(i => rect(c, INK, x - half * i / rows - 2, top - 2 + i, half * 2 * i / rows + 4, 2));
  range(rows).forEach(i => rect(c, i > rows - 3 ? shade(ALARM, .7) : ALARM, x - half * i / rows, top + i, half * 2 * i / rows, 1));
  if (grow < 1) return;
  const [w, high] = low ? [2, 5] : [4, 9];
  rect(c, '#ffffff', x - w / 2, top + (low ? 4 : 7), w, high);
  rect(c, '#ffffff', x - w / 2, y - (low ? 3 : 5), w, low ? 2 : 3);
}
function approval(c, x, y, s, low) {
  const size = (low ? 6 : 11) * Math.min(1, s * 6), step = low ? 1.5 : 2.5;
  range(26).forEach(i => rect(c, [...COLORS, '#fff'][i % 9], x + Math.cos(i * 2.4) * s * (low ? 20 : 42) * (.5 + noise(i)), y + Math.sin(i * 2.4) * s * (low ? 12 : 26) * (.5 + noise(i)) + s * s * 12, 2, 2));
  range(Math.ceil(size * 2) + 3).forEach(i => { const dy = i - size - 1, wide = Math.sqrt(Math.max(0, (size + 1.5) ** 2 - dy * dy)); rect(c, INK, x - wide, y + dy, wide * 2, 1); });
  range(Math.ceil(size * 2)).forEach(i => { const dy = i - size + .5, wide = Math.sqrt(Math.max(0, size * size - dy * dy)); rect(c, '#1fae6c', x - wide, y + dy, wide * 2, 1); });
  if (s < .16) return;
  range(4).forEach(i => rect(c, '#ffffff', x + (i - 3) * step * .8, y + (i - .5) * step * .8, step, step));
  range(7).forEach(i => rect(c, '#ffffff', x + (i - .2) * step * .75, y + (2.2 - i) * step * .75, step, step));
}

const MIXED_MODELS = TEAM.some(a => a.model === 'codex' || a.model === 'gpt');

ACTORS.forEach(actor => {
  const { i } = actor, look = LOOKS[actor.role === 'lead' ? 'lead' : actor.model];
  const name = { lead: MIXED_MODELS ? `${SHOW.leader} 主管` : look.name, tool: TOOLS[actor.kind]?.name, agent: `${look.name} ${two(i)}` }[actor.role];
  const short = { lead: '主管', tool: `T${two(i)}`, agent: look.name[0] + two(i) }[actor.role];
  Object.assign(actor, { look, name, short });
});
// How often a deed had been done by then, and what came of the call.
const DONE = {}, NTH = CALLS.map(({ deed }) => (DONE[deed] = (DONE[deed] || 0) + 1));
const TOLD = CALLS.map((call, n) => (call.failed ? '失敗' : call.lines ? `+${call.lines}行` : SHOW.events[n][3].toUpperCase()));
