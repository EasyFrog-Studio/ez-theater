// The Excel window around the sheet, in the 1280x720 units of a full screen.
// The program's own colourful theme.
const tone = { title: '#107c41', titleInk: '#ffffff', search: '#ffffff', tabs: '#107c41', tabInk: '#ffffff', tabOn: '#107c41', ribbon: '#f5f4f2', ink: '#262626', soft: '#6f6f6f', tint: '#d6d6d6', line: '#d2d0ce', bar: '#eeedeb', field: '#ffffff', head: '#e9e8e6', headInk: '#444444', headOn: '#cfe3d6', accent: '#107c41', lit: '#cde8d8', paper: '#ffffff', grid: '#d9d9d9', thumb: '#b5b3b1', sheetTab: '#ffffff', status: '#107c41', statusInk: '#ffffff', source: '#107c41', sourceInk: '#ffffff', shadow: '#8a5028' };
const HEAD = { title: 30, tabs: 56, ribbon: 138, bar: 164 };
const BOOK_TITLE = { x: 212, size: 12, weight: 600, fit: 250 };
// The steps pane stands right of the sheet and its scroll bar.
const AREA = { x: 36, y: 184, w: 1228, h: 484 }, FOOT = 692, PANE = 244;
const lettersOf = c => (c < 26 ? '' : lettersOf(Math.floor(c / 26) - 1)) + String.fromCharCode(65 + c % 26);

// Icons on a 16x16 field: r rectangle, f frame, l line, o ring, d dot, p filled shape, t letter; then a colour and its numbers.
const BUTTON_ICONS = {
  paste: 'r a 2 2 10 12;r w 4 3.5 6 9;r k 5 1 4 3;r w 7 6 7 9;f k 7 6 7 9;l s 1 8.5 9 12.5 9;l s 1 8.5 11.5 12.5 11.5', cut: 'l k 1.3 4 1.5 10.5 11;l k 1.3 12 1.5 5.5 11;o b 4 12.5 2;o b 12 12.5 2', copy: 'f k 2 2 8 9;r w 6 5 8 10;f b 6 5 8 10', brush: 'l k 2 14 2 9 7;p o 10 6 6 5 2 10 3 14 8 13 11 9',
  bold: 't k B 13 8 8 900', italic: 't k I 13 8 8 500', under: 't k U 11 8 7 600;l k 1 4 14 12 14', border: 'f k 2 2 12 12;l s 1 8 2 8 14;l s 1 2 8 14 8', fill: 'p k 8 1.5 13.5 7 7.5 12 2.5 7;p w 8 3.6 11.4 7 7.6 7;p b 14 8 15.4 11 12.8 11;r y 1.5 13.2 13 2.6', ink: 't k A 11 8 6 700;r r 1.5 13.2 13 2.6',
  top: 'l k 1.3 2 3 14 3;l s 1.3 4 6 12 6;l s 1.3 4 9 12 9', mid: 'l s 1.3 2 5 14 5;l k 1.3 4 8 12 8;l s 1.3 2 11 14 11', low: 'l s 1.3 4 7 12 7;l s 1.3 4 10 12 10;l k 1.3 2 13 14 13', left: 'l k 1.3 2 4 14 4;l k 1.3 2 8 9 8;l k 1.3 2 12 12 12', center: 'l k 1.3 2 4 14 4;l k 1.3 5 8 11 8;l k 1.3 3 12 13 12', right: 'l k 1.3 2 4 14 4;l k 1.3 7 8 14 8;l k 1.3 4 12 14 12',
  wrap: 't k ab 7 5 4 600;t k c 7 4 11 600;l b 1.3 13 4 13 11 8 11;p b 8 8.6 5.4 11 8 13.4', join: 'f k 1.5 4 13 8;l b 1.3 4 8 12 8;p b 5.4 6 3 8 5.4 10;p b 10.6 6 13 8 10.6 10', money: 't g $ 13 8 8 700', percent: 't k % 12 8 8 700', comma: 't k , 16 8 5 900', more: 't k .00 8 9 6 700;l b 1.2 3 12 11 12;p b 5 10.4 2 12 5 13.6', less: 't k .0 8 8 6 700;l b 1.2 4 12 12 12;p b 11 10.4 14 12 11 13.6',
  rules: 'f k 2 2 12 12;r r 3 3.4 7 2.4;r b 3 6.8 10 2.4;r y 3 10.2 5 2.4', table: 'r a 2 2 12 3.6;f k 2 2 12 12;l s 1 2 9.4 14 9.4;l s 1 6 5 6 14;l s 1 10 5 10 14;p o 9 14 14 8 15.4 9.4 10.6 15', styles: 'f k 2 2 12 12;r g 3 3 5 4.6;r y 8.4 3 4.8 4.6;r r 3 8.4 5 4.8;r b 8.4 8.4 4.8 4.8', insert: 'f k 2 3 12 10;r a 2 6.4 12 3.4;p b 5 8 8 5.6 8 10.4', remove: 'f k 2 3 12 10;l r 1.8 5.4 5.4 10.6 10.6;l r 1.8 10.6 5.4 5.4 10.6', format: 'f k 2 3 12 10;r a 2 3 12 3;l b 1.4 4.5 9.6 11.5 9.6;p b 6 8 3.6 9.6 6 11.2;p b 10 8 12.4 9.6 10 11.2',
  sum: 't k Σ 14 8 8 700', down: 'r a 3 2 10 4;l b 1.6 8 7 8 13;p b 5 10.6 11 10.6 8 14.4', clear: 'p c 7 3 13.4 8 8.4 13.4 2.4 8.6;l k 1 6 14.4 14 14.4', sort: 't b A 7 4 4.6 800;t p Z 7 4 11.6 800;l k 1.4 11 2.6 11 12.6;p k 8.4 10.4 13.6 10.4 11 14', find: 'o k 6.8 6.8 4.2;l k 2 10 10 14 14', filter: 'p k 2 3 14 3 9.4 8.6 9.4 14 6.6 12 6.6 8.6',
  pivot: 'f k 2 2 12 12;r a 2 2 12 3.4;r a 2 2 3.6 12;l o 1.5 8 11.4 11.4 11.4 11.4 8;p o 9.6 8.6 13.2 8.6 11.4 6', picture: 'r w 2 3 12 10;f k 2 3 12 10;p g 3 12 6.6 7 9 10 11 8.4 13 12;d y 10.8 5.8 1.3', shapes: 'o b 5.6 5.6 3.4;r a 7 7 7 7;f k 7 7 7 7', link: 'o k 5.4 9.4 3;o k 10.6 6.6 3', text: 'f k 2 3 12 10;t k A 9 8 8.2 700', page: 'f k 3 1.6 10 13;r a 3 1.6 10 3;l s 1 5 7.6 11 7.6;l s 1 5 10 11 10', box: 'r w 3 2 10 12;f k 3 2 10 12;r b 4.6 4 6.8 2;r a 4.6 7 6.8 2;r a 4.6 10 6.8 2', clock: 'o k 8 8 6;l k 1.4 8 4.4 8 8 11 9.6',
  column: 'r b 2 8 3 6;r o 6.5 3 3 11;r g 11 6 3 8', bar: 'r b 2 2 7 3;r o 2 6.5 12 3;r g 2 11 9 3', line: 'l b 1.8 1.6 11.6 5.6 6 9.6 9 14.4 3;l o 1.4 1.6 13 6 10.6 14.4 11', area: 'p b 2 14 2 8 6 4 10 9 14 5 14 14;p o 2 14 2 11.6 7 9 14 11 14 14', pie: 'd b 8 8 6;p o 8 8 8 2 12.6 4 14 8;l w 1 8 2 8 8 14 8', doughnut: 'o b 8 8 4.6;o o 8 8 4.6', scatter: 'l k 1 2 2 2 14 14 14;d b 5 10 1.4;d o 8 6 1.4;d b 11.4 8.6 1.4;d o 12 3.8 1.4', advise: 'r b 2 8 2.6 6;r o 5.8 4.6 2.6 9.4;p y 10 2 13.6 2 12.6 6 15 6 10.6 13 11.4 8 9.4 8',
  fx: 't k fx 11 8 8 500', recent: 'r y 3 2 10 12;t w ★ 8 8.4 8.4 700', cash: 'r g 3 2 10 12;t w $ 9 8.4 8.4 800', logic: 'r p 3 2 10 12;t w ? 9 8.4 8.4 800', words: 'r c 3 2 10 12;t w A 9 8.4 8.4 800', date: 'r r 3 2 10 12;t w 日 7 8.4 8.4 800', look: 'r b 3 2 10 12;o w 7.6 7.6 2;l w 1.4 9 9 11 11', math: 'r o 3 2 10 12;t w θ 9 8.4 8.4 800', other: 'r k 3 2 10 12;t w … 9 8.4 6.4 800', name: 'p b 2 4 9.6 4 14 8 9.6 12 2 12;d w 5 8 1.2', trace: 'd b 3.6 12 2;l b 1.4 3.6 12 12 4;p b 9 3 13.6 2.4 12.6 7', trail: 'd b 3.6 4 2;l b 1.4 3.6 4 12 12;p b 9 13 13.6 13.6 13 9', wipe: 'l b 1.4 2 13 9 6;l r 1.8 8 8 13 13;l r 1.8 13 8 8 13', judge: 'o k 7 7 4.6;t b fx 6 7 7 700;l k 2 10.4 10.4 14 14', calc: 'f k 3 1.6 10 13;r a 4.6 3.4 6.8 2.6;d k 5.6 8.4 .9;d k 8 8.4 .9;d k 10.4 8.4 .9;d k 5.6 11.6 .9;d k 8 11.6 .9;d o 10.4 11.6 .9',
  data: 'r g 3 3 10 10;d g 8 3.4 5;l w 1 3 7 13 7;l w 1 3 10.4 13 10.4;p b 11 8 15 11 11 14', csv: 'f k 3 1.6 10 13;t g CSV 5 8 8.4 800', web: 'o b 8 8 5.8;l b 1 2.4 8 13.6 8;l b 1 8 2.2 5.6 8 8 13.8;l b 1 8 2.2 10.4 8 8 13.8', sheet: 'r a 2 2 12 4;f k 2 2 12 12;l s 1 2 9.6 14 9.6;l s 1 8 2 8 14', again: 'o g 8 8 5;r w 10.4 3 4 4;p g 9.6 1.4 14.4 4 9.8 7', split: 'r a 1.6 3 4.4 10;f k 1.6 3 4.4 10;f k 10 3 4.4 10;l b 1.6 8 2 8 14;p b 9.6 6 12.6 8 9.6 10', flash: 'f k 2 2 12 12;p y 9 2.6 5 9 8 9 6.6 14 11.6 7 8.6 7', unique: 'r b 2 2.6 7 3;r b 2 6.6 7 3;r a 2 10.6 7 3;l r 1.8 10.6 5 14.4 9;l r 1.8 14.4 5 10.6 9', valid: 'f k 2 2 12 12;l g 2 5 8 7.4 10.6 11.6 5', merge: 'r b 1.6 2 4.4 4.4;r o 1.6 9.6 4.4 4.4;r g 10 5.8 4.6 4.6;l k 1.2 6 4 8.4 8 6 12;p k 7.6 6.4 10 8 7.6 9.6', guess: 'l b 1.6 2 12 6 8 9 9.6;l o 1.6 9 9.6 14 3;f k 1.6 1.6 13 13', group: 'f k 6 2 8 12;l b 1.4 4 3 2 3 2 13 4 13;t k + 8 10 8 700',
};
const RIBBON = {
  常用: [['剪貼簿', 'paste|貼上', ['cut|剪下', 'copy|複製', 'brush|複製格式']], ['字型', { rows: [['=Calibri:78', '=11:30'], ['bold', 'italic', 'under', 'border', 'fill', 'ink']] }], ['對齊方式', { rows: [['top', 'mid', 'low'], ['left', 'center', 'right']] }, ['wrap|自動換行', 'join|跨欄置中']], ['數值', { rows: [['=通用格式:92'], ['money', 'percent', 'comma', 'more', 'less']] }],
    ['樣式', 'rules|條件式格式', 'table|格式化為表格', 'styles|儲存格樣式'], ['儲存格', 'insert|插入', 'remove|刪除', 'format|格式'], ['編輯', ['sum|自動加總', 'down|填滿', 'clear|清除'], 'sort|排序與篩選', 'find|尋找與選取']],
  插入: [['表格', 'pivot|樞紐分析表', 'table|表格'], ['圖例', 'picture|圖片', 'shapes|圖案'], ['圖表', 'advise|建議圖表', { rows: [['column', 'line', 'pie', 'doughnut'], ['bar', 'area', 'scatter']] }], ['走勢圖', ['line|折線', 'column|直條', 'bar|輸贏分析']], ['篩選', 'box|交叉分析篩選器', 'clock|時間表'], ['連結', 'link|連結'], ['文字', 'text|文字方塊', 'page|頁首及頁尾'], ['符號', 'sum|方程式']],
  公式: [['函數庫', 'fx|插入函數', 'sum|自動加總', 'recent|最近使用', 'cash|財務', 'logic|邏輯', 'words|文字', 'date|日期及時間', 'look|查閱與參照', 'math|數學與三角', 'other|其他函數'], ['已定義之名稱', 'name|名稱管理員', ['name|定義名稱', 'fx|用於公式', 'sheet|從範圍建立']], ['公式稽核', ['trace|追蹤前導參照', 'trail|追蹤從屬參照', 'wipe|移除箭號'], 'judge|評估值公式'], ['計算', 'calc|計算選項']],
  資料: [['取得及轉換資料', 'data|取得資料', ['csv|從文字/CSV', 'web|從 Web', 'sheet|從表格/範圍']], ['查詢與連線', 'again|全部重新整理'], ['排序與篩選', 'sort|排序', 'filter|篩選'], ['資料工具', 'split|資料剖析', 'flash|快速填入', 'unique|移除重複項', 'valid|資料驗證', 'merge|合併彙算'], ['預測', 'guess|預測工作表'], ['大綱', 'group|組成群組', 'sum|小計']],
};
const TABS = ['檔案', '常用', '插入', '版面配置', '公式', '資料', '校閱', '檢視', '說明'];
const TAB_AT = Object.fromEntries(TABS.map((name, i) => [name, { x: 10 + TABS.slice(0, i).reduce((x, one) => x + one.length * 13 + 22, 0), y: HEAD.title, w: name.length * 13 + 22, h: HEAD.tabs - HEAD.title }]));

// Where every button of a tab lies; painting and the mice share it.
const BUTTONS = Object.fromEntries(Object.entries(RIBBON).map(([tab, groups]) => {
  let x = 8;
  const buttons = [], titles = [], top = HEAD.tabs + 5;
  groups.forEach(([title, ...items]) => {
    const from = x;
    items.forEach(item => {
      if (typeof item === 'string') {
        const [icon, name] = item.split('|'), lines = name.length > 4 ? [name.slice(0, Math.ceil(name.length / 2)), name.slice(Math.ceil(name.length / 2))] : [name], w = Math.max(42, lines[0].length * 10.5 + 8);
        buttons.push({ icon, lines, x, y: top, w, h: 60 });
        x += w;
      } else if (Array.isArray(item)) {
        const w = Math.max(...item.map(one => one.split('|')[1].length)) * 10.5 + 26;
        item.forEach((one, i) => { const [icon, name] = one.split('|'); buttons.push({ icon, name, x, y: top + i * 20, w, h: 20 }); });
        x += w;
      } else {
        const wide = item.rows.map((row, i) => row.reduce((at, one) => {
          const field = one[0] === '=' && one.slice(1).split(':'), w = field ? +field[1] : 23;
          buttons.push({ icon: field ? null : one, field: field && field[0], x: at + 2, y: top + 5 + i * 27, w: w - 2, h: 22 });
          return at + w;
        }, x) - x);
        x += Math.max(...wide) + 4;
      }
    });
    titles.push({ title, x: (from + x) / 2, end: x + 3 });
    x += 7;
  });
  return [tab, { buttons, titles }];
}));
const buttonOf = (tab, icon) => BUTTONS[tab].buttons.find(button => button.icon === icon);

function drawIcon(c, icon, x, y, size) {
  const colors = { k: tone.ink, s: tone.soft, a: tone.tint, w: tone.paper, g: '#21a366', b: '#3d8fe0', o: '#ee8a3c', y: '#f5c242', r: '#e0504a', p: '#9166c9', c: '#e58aa8' };
  c.save();
  c.translate(x, y);
  c.scale(size / 16, size / 16);
  c.lineCap = c.lineJoin = 'round';
  BUTTON_ICONS[icon].split(';').forEach(step => {
    const [kind, color, ...rest] = step.split(' '), n = rest.map(Number);
    c.fillStyle = c.strokeStyle = colors[color];
    c.lineWidth = kind === 'l' ? n[0] : kind === 'o' ? 1.7 : 1.1;
    if (kind === 't') return label(c, rest[0], n[2], n[3], n[1], colors[color], { align: 'center', weight: rest[4] || 700, font: `"Segoe UI", ${FONT}` });
    c.beginPath();
    if (kind === 'r') return c.fillRect(...n);
    if (kind === 'f') return c.strokeRect(...n);
    if (kind === 'o' || kind === 'd') c.arc(n[0], n[1], n[2], 0, 7);
    if (kind === 'l') for (let i = 1; i < n.length; i += 2) c.lineTo(n[i], n[i + 1]);
    if (kind === 'p') for (let i = 0; i < n.length; i += 2) c.lineTo(n[i], n[i + 1]);
    if (kind === 'p' || kind === 'd') c.fill(); else c.stroke();
  });
  c.restore();
}
const BAR_FONT = `500 13px Calibri, ${FONT}`;
const say11 = (c, text, x, y, color, more) => label(c, text, x, y, 11, color, { weight: 500, ...more });

function drawButton(c, { icon, lines, name, field, x, y, w, h }) {
  if (field) { panel(c, x, y, w, h, 2, tone.field, tone.line, 1); say11(c, field, x + 6, y + h / 2, tone.ink); return say11(c, '⌄', x + w - 9, y + h / 2 - 2, tone.soft, { align: 'center' }); }
  if (lines) { drawIcon(c, icon, x + w / 2 - 13, y + 4, 26); return lines.forEach((text, i) => label(c, text, x + w / 2, y + 39 + i * 12, 10, tone.ink, { align: 'center', weight: 500 })); }
  drawIcon(c, icon, name ? x + 3 : x + w / 2 - 8, y + h / 2 - 8, 16);
  if (name) label(c, name, x + 23, y + h / 2 + .5, 10, tone.ink, { weight: 500 });
}

const frames = new Map();
function frameOf(tab) {
  if (!frames.has(tab)) frames.set(tab, picture(1280, 720, 1, c => {
    const { buttons, titles } = BUTTONS[tab];
    rect(c, tone.title, 0, 0, 1280, HEAD.title);
    rect(c, tone.tabs, 0, HEAD.title, 1280, HEAD.tabs - HEAD.title);
    say11(c, '自動儲存', 10, 15.5, tone.titleInk);
    panel(c, 60, 9, 28, 13, 6.5, '#ffffff30', tone.titleInk, 1);
    dot(c, [67, 15.5], 4, tone.titleInk);
    [[134, [[-5, -5], [5, -5], [5, 5], [-5, 5], [-5, -5]]], [160, [[5, 4], [2, -2], [-5, -2], [-2, -5], [-5, -2], [-2, 1]]], [184, [[-5, 4], [-2, -2], [5, -2], [2, -5], [5, -2], [2, 1]]]].forEach(([x, points]) => { c.beginPath(); points.forEach(([dx, dy]) => c.lineTo(x + dx, 15 + dy)); c.strokeStyle = tone.titleInk; c.lineWidth = 1.4; c.stroke(); });
    rect(c, tone.titleInk, 131, 10.5, 6, 3);
    label(c, SHEET.name, BOOK_TITLE.x, 15.5, BOOK_TITLE.size, tone.titleInk, BOOK_TITLE);
    panel(c, 476, 5, 330, 20, 4, tone.search, '#ffffff30', 1);
    drawIcon(c, 'find', 484, 8, 13);
    say11(c, '搜尋', 504, 15.5, tone.soft);
    [1166, 1212, 1258].forEach((x, i) => { c.strokeStyle = tone.titleInk; c.lineWidth = 1.1; c.beginPath(); if (i === 1) c.rect(x - 4.5, 10.5, 9, 9); else { c.moveTo(x - 5, i ? 10 : 15.5); c.lineTo(x + 5, i ? 20 : 15.5); } if (i === 2) { c.moveTo(x + 5, 10); c.lineTo(x - 5, 20); } c.stroke(); });
    TABS.forEach(name => {
      const { x, y, w, h } = TAB_AT[name], on = name === tab;
      if (on) { c.fillStyle = tone.ribbon; c.beginPath(); c.roundRect(x, y + 3, w, h - 3, [4, 4, 0, 0]); c.fill(); rect(c, tone.accent, x + 8, y + h - 3, w - 16, 2); }
      label(c, name, x + w / 2, y + h / 2 + 1, 12.5, on ? tone.tabOn : tone.tabInk, { align: 'center', weight: on ? 700 : 500 });
    });
    rect(c, tone.ribbon, 0, HEAD.tabs, 1280, HEAD.ribbon - HEAD.tabs);
    buttons.forEach(button => drawButton(c, button));
    titles.forEach(({ title, x, end }) => { label(c, title, x, HEAD.ribbon - 8, 9.5, tone.soft, { align: 'center', weight: 500 }); rect(c, tone.line, end, HEAD.tabs + 7, 1, 68); });
    rect(c, tone.line, 0, HEAD.ribbon - 1, 1280, 1);
    rect(c, tone.bar, 0, HEAD.ribbon, 1280, HEAD.bar - HEAD.ribbon);
    [[6, 92], [178, 1094]].forEach(([x, w]) => panel(c, x, HEAD.ribbon + 3, w, 20, 2, tone.field, tone.line, 1));
    say11(c, '⌄', 88, HEAD.ribbon + 11, tone.soft, { align: 'center' });
    [['✕', 116], ['✓', 137]].forEach(([mark, x]) => say11(c, mark, x, HEAD.ribbon + 13, tone.soft, { align: 'center' }));
    label(c, 'fx', 160, HEAD.ribbon + 13, 13, tone.ink, { align: 'center', font: 'Georgia, serif', weight: 'italic 600' });
    rect(c, tone.head, 0, HEAD.bar, 1280, AREA.y - HEAD.bar);
    rect(c, tone.head, 0, AREA.y, AREA.x, AREA.h);
    c.fillStyle = tone.soft;
    c.beginPath(); c.moveTo(AREA.x - 5, AREA.y - 14); c.lineTo(AREA.x - 5, AREA.y - 4); c.lineTo(AREA.x - 15, AREA.y - 4); c.fill();
    const foot = AREA.y + AREA.h;
    rect(c, tone.head, AREA.x + AREA.w, AREA.y - 20, 16, AREA.h + 20);
    rect(c, tone.head, 0, foot, 1280, FOOT - foot);
    rect(c, tone.line, 0, foot, 1280, 1);
    say11(c, '◂', 14, foot + 12, tone.soft);
    say11(c, '▸', 32, foot + 12, tone.soft);
    c.font = `700 12px ${FONT}`;
    const wide = Math.min(260, c.measureText(SHEET.name).width + 34);
    rect(c, tone.sheetTab, 54, foot, wide, FOOT - foot - 2);
    rect(c, tone.accent, 54, FOOT - 3, wide, 2);
    label(c, SHEET.name, 54 + wide / 2, foot + 12, 12, tone.tabOn, { align: 'center', fit: wide - 16 });
    c.strokeStyle = tone.soft; c.lineWidth = 1.2; c.beginPath(); c.arc(54 + wide + 18, foot + 12, 7, 0, 7); c.moveTo(54 + wide + 14, foot + 12); c.lineTo(54 + wide + 22, foot + 12); c.moveTo(54 + wide + 18, foot + 8); c.lineTo(54 + wide + 18, foot + 16); c.stroke();
    rect(c, tone.status, 0, FOOT, 1280, 720 - FOOT);
    range(3).forEach(i => { const x = 1022 + i * 22; c.strokeStyle = tone.statusInk; c.globalAlpha = i ? .6 : 1; c.lineWidth = 1; c.strokeRect(x, FOOT + 9.5, 11, 9); rect(c, tone.statusInk, x, FOOT + (i === 2 ? 14 : 12), 11, 1); c.globalAlpha = 1; });
    say11(c, '－', 1100, FOOT + 14, tone.statusInk, { align: 'center' });
    rect(c, tone.statusInk + '80', 1112, FOOT + 14, 100, 1);
    say11(c, '＋', 1224, FOOT + 14, tone.statusInk, { align: 'center' });
  }));
  return frames.get(tab)();
}

// The handles of both scroll bars.
function thumbs({ w, s, scroll: [right, down] }) {
  const thumb = (whole, seen, at, length) => { const size = Math.max(30, length * Math.min(1, seen / whole)); return [at / Math.max(1, whole - seen) * (length - size), size]; };
  const [ty, th] = thumb(TABLE.H, AREA.h / s, down, AREA.h - 8), [tx, tw] = thumb(TABLE.W, w / s, right, 300);
  return { down: { x: AREA.x + w + 4, y: AREA.y + 4 + ty, w: 8, h: th }, across: { x: AREA.x + w - 324 + tx, y: AREA.y + AREA.h + 8, w: tw, h: 8 } };
}
function drawHeads(v, { x: across, y: along, s, w, scroll: [right, down] }, chosen) {
  const { x, y } = AREA;
  rect(v, tone.head, x + w, y - 20, 16, AREA.h + 20);
  const head = (from, to, limit, size, paint) => { const a = Math.max(0, from), b = Math.min(limit, to); if (b - a > 1) paint(a, b, b - a > size); };
  across.slice(0, -1).forEach((at, c) => head((at - right) * s, (across[c + 1] - right) * s, w, 9, (a, b, fits) => {
    const on = chosen && c >= chosen.c && c <= chosen.c1;
    if (on) { rect(v, tone.headOn, x + a, y - 20, b - a, 20); rect(v, tone.accent, x + a, y - 2, b - a, 2); }
    rect(v, tone.line, x + b, y - 20, 1, 20);
    if (fits) label(v, lettersOf(c), x + (a + b) / 2, y - 10, 11, on ? tone.tabOn : tone.headInk, { align: 'center', weight: on ? 700 : 500 });
  }));
  along.slice(0, -1).forEach((at, r) => head((at - down) * s, (along[r + 1] - down) * s, AREA.h, 8, (a, b, fits) => {
    const on = chosen && r >= chosen.r && r <= chosen.r1;
    if (on) { rect(v, tone.headOn, 0, y + a, x, b - a); rect(v, tone.accent, x - 2, y + a, 2, b - a); }
    rect(v, tone.line, 0, y + b, x, 1);
    if (fits) label(v, String(r + 1), x / 2, y + (a + b) / 2, Math.min(11, (b - a) * .8), on ? tone.tabOn : tone.headInk, { align: 'center', weight: on ? 700 : 500 });
  }));
  Object.values(thumbs({ w, s, scroll: [right, down] })).forEach(bar => panel(v, bar.x, bar.y, bar.w, bar.h, 4, tone.thumb, '#00000000', 0));
}

// The list of applied steps, as the program's query pane keeps it: what is done, those under way lit, with the size of the table before and after.
const sizeText = ([rows, cols]) => `${rows.toLocaleString()} 列 × ${cols} 欄`;
const shapeText = ({ from, to }) => (from ? `${sizeText(from)} → ${sizeText(to)}` : sizeText(to)), shapeWide = one => { const pen = canvas(8, 8).getContext('2d'); pen.font = `600 9px ${FONT}`; return pen.measureText(shapeText(one)).width; };
function lineAt(steps, i, t) {
  const tall = AREA.y + AREA.h - HEAD.bar - 34, high = clamp(tall / steps.length, 32, 40), over = steps.reduce((sum, { t0 }, n) => sum + (n * high + high > tall ? Math.min(high, n * high + high - tall) * ease(between(t, t0, t0 + .3)) : 0), 0);
  return { x: 1280 - PANE + 5, y: HEAD.bar + 32 + i * high - over, w: PANE - 10, h: high - 2 };
}
function drawPane(v, steps, { grid: { pane } }, t) {
  const left = 1280 - PANE * pane, top = HEAD.bar, tall = AREA.y + AREA.h - top, done = steps.filter(({ t1 }) => t >= t1);
  v.save();
  rect(v, tone.ribbon, left, top, PANE, tall);
  rect(v, tone.line, left, top, 1, tall);
  label(v, '套用的步驟', left + 12, top + 16, 13, tone.ink, { weight: 800 });
  label(v, `${done.length} / ${steps.length}`, left + PANE - 12, top + 16, 11, tone.soft, { align: 'right', weight: 600 });
  rect(v, tone.line, left + 8, top + 29, PANE - 16, 1);
  v.beginPath();
  v.rect(left, top + 30, PANE, tall - 30);
  v.clip();
  steps.forEach((one, i) => {
    if (t < one.t0) return;
    const come = easeOut(between(t, one.t0, one.t0 + .25)), { y, w, h } = lineAt(steps, i, t), x = left + 8 + (1 - come) * 30, now = t < one.t1, part = between(t, one.t0, one.t1), size = one.to && shapeText(one);
    v.globalAlpha = come;
    if (now) { panel(v, left + 5, y, w, h, 4, tone.lit, tone.accent, 1.2); rect(v, tone.accent, left + 5, y, 3, h); rect(v, tone.accent, left + 15, y + h - 2.5, (w - 20) * part, 2.5); }
    if (now) { v.strokeStyle = tone.tabOn; v.lineWidth = 2; v.beginPath(); v.arc(x + 9, y + h / 2, 5, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * part); v.stroke(); }
    else label(v, '✓', x + 9, y + h / 2 + .5, 11, tone.accent, { align: 'center', weight: 900 });
    label(v, one.title, x + 21, y + h * .29, 11.5, tone.ink, { weight: now ? 800 : 600, fit: PANE - 42 });
    if (size) label(v, size, x + 21, y + h * .72, 9, now ? tone.ink : tone.soft, { weight: 600, fit: PANE - 42 });
  });
  v.restore();
}

// Everything of the window that changes, on top of its frame. `now` is told by the show.
function drawExcel(v, now, t) {
  const lit = now.icon && buttonOf(now.tab, now.icon);
  v.drawImage(frameOf(now.tab), 0, 0, 1280, 720);
  if (now.saved) { v.font = `${BOOK_TITLE.weight} ${BOOK_TITLE.size}px ${FONT}`; const x = BOOK_TITLE.x + Math.min(BOOK_TITLE.fit, v.measureText(SHEET.name).width) + 14; panel(v, 125, 4, 19, 22, 3, '#ffffff40', '#ffffff90', 1); if (x < 420) say11(v, '已儲存', x, 15.5, tone.titleInk); }
  if (lit) { panel(v, lit.x, lit.y, lit.w, lit.h, 4, tone.lit, tone.accent, 1.2); drawButton(v, lit); }
  drawHeads(v, now.grid, now.chosen);
  const zoom = Math.round(now.grid.s * 100);
  rect(v, tone.statusInk, 1110 + clamp(zoom / 200) * 100, FOOT + 8, 4, 12);
  say11(v, `${zoom}%`, 1270, FOOT + 14, tone.statusInk, { align: 'right' });
  label(v, now.name, 12, HEAD.ribbon + 13.5, 12, tone.ink, { weight: 500, fit: 70 });
  if (now.hidden) mosaic(v, now.hidden, { x: 184, y: HEAD.ribbon + 3, w: 160, h: 20 }, tone.ink);
  else label(v, now.bar + (now.typing && Math.floor(t * 6) % 2 ? '▏' : ''), 186, HEAD.ribbon + 13.5, 13, tone.ink, { font: `Calibri, ${FONT}`, weight: 500, fit: 1080 });
  const { act, told, stat, counts } = now;
  if (act) label(v, act, 12, FOOT + 14.5, 12.5, tone.statusInk, { weight: 800 });
  label(v, told || '就緒', act ? 46 : 12, FOOT + 14.5, 12.5, tone.statusInk, { weight: 600, fit: 280 });
  // Where the program tells the figures of what is marked.
  if (stat) label(v, stat.words, 344, FOOT + 14.5, 12.5, tone.statusInk, { weight: 700, fit: 320 });
  label(v, counts.map(([name, n, whole]) => `${name}: ${n.toLocaleString()}${n < whole ? ` / ${whole.toLocaleString()}` : ''}`).join('　　'), 1004, FOOT + 14.5, 12.5, tone.statusInk, { align: 'right', weight: 600, fit: 330 });
}

// A source file in a small window of its own.
function drawSourceWindow(v, { name, note }, { x, y, w, h }, columns) {
  const wide = Math.max(w, 150);
  v.save();
  v.shadowColor = '#00000080';
  v.shadowBlur = 16 * DENSITY;
  rect(v, tone.head, x - 1, y - 38, wide + 2, h + 39);
  v.restore();
  rect(v, tone.source, x - 1, y - 38, wide + 2, 22);
  label(v, name, x + 6, y - 26.5, 12, tone.sourceInk, { fit: wide - 75 });
  label(v, note, x + wide - 5, y - 26.5, 10.5, tone.sourceInk, { align: 'right', weight: 500 });
  rect(v, tone.paper, x, y, wide, h);
  columns.slice(0, -1).forEach((at, c) => { const to = columns[c + 1]; if (to <= w + 1) { rect(v, tone.line, x + to, y - 16, 1, h + 16); if (to - at > 9) label(v, lettersOf(c), x + (at + to) / 2, y - 7.5, 9.5, tone.headInk, { align: 'center', weight: 500 }); } });
}
