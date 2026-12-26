// What the page's data says, for every style.
const SHOW = JSON.parse(document.getElementById('data').textContent);
const INTRO = 3, KINDS = SHOW.kinds;

const two = n => String(n).padStart(2, '0');
const number = n => n.toLocaleString('en-US');
const clock = s => [s / 3600, s / 60 % 60, s % 60].map(n => two(Math.floor(n))).join(':');
function duration(s) {
  if (s < 1) return '不到 1 秒';
  if (s < 60) return `${s} 秒`;
  const minutes = Math.round(s / 60);
  return minutes < 60 ? `${minutes} 分鐘` : `${Math.floor(minutes / 60)} 小時 ${minutes % 60} 分`;
}
function ranked(names) {
  const counts = new Map();
  names.forEach(name => counts.set(name, (counts.get(name) || 0) + 1));
  return [...counts].sort((a, b) => b[1] - a[1]);
}
// Calls must be in the order they happened: of two equally frequent deeds the earlier one is named.
const dutiesOf = calls => SHOW.actors.map((_, i) => (i && ranked(calls.filter(c => c.who === i).map(c => c.deed))[0] || [null])[0]);
const featsOf = calls => SHOW.phases.map(phase => ranked(calls.filter(c => c.phase === phase).map(c => c.deed))[0]).filter(Boolean)
  .map(([deed, n]) => ({ deed, n, failed: calls.filter(c => c.deed === deed && c.failed).length }));
const factsLine = team => `${number(SHOW.events.length)} 個步驟　${SHOW.subagents ? `${SHOW.subagents} 位 AI 同事` : `${team.length} 種工具`}　${duration(SHOW.realSeconds)}`;
// What every ending tells: three big numbers, then the smaller facts, a line each. What is zero goes unsaid.
function endingOf({ calls, team, models, now }) {
  const failed = calls.filter(c => c.failed).length;
  return {
    figures: [[calls.length, '步驟'], SHOW.subagents ? [SHOW.subagents, 'AI 同事'] : [team.length, '種工具'], [duration(SHOW.realSeconds), '歷時']],
    notes: [
      featsOf(calls).map(f => `${f.deed} ${number(f.n)} 次${f.failed ? `，其中 ${number(f.failed)} 次失敗` : ''}`),
      [failed && `失敗 ${number(failed)} 次`, now.tokens && `處理 ${number(now.tokens)} TOKEN`, now.lines && `寫入 ${number(now.lines)} 行`],
      [...ranked(models).map(([name, n]) => `${name} ×${n}`), ...new Set(team.map(actor => actor.modelLabel))],
    ].map(told => told.filter(Boolean)).filter(told => told.length),
  };
}
const spot = (x, y) => ({ x, y });
