import re

import pytest

from conftest import HAIKU, OPUS, SONNET, crowd, finale_text, label_clashes, row, solo, team, together, tool, two_shifts, walk_through
from test_house import CROWDS, busy_pair, each_crowd, slow_team, started_by_another

EVERY_KIND = ["Read", "Edit", "Bash", "WebSearch", "Agent", "Skill", "mcp__a__b", "ToolSearch"]
WORKS = ("code", "video", "document", "slides", "data")
each_work = pytest.mark.parametrize("work", WORKS)
ALL_TEXT = """() => { const all = new Set(); for (let t = 0; t < show.total; t += .1) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(text)); } return [...all]; }"""
# Painted on a sheet of its own, so that nothing around it gets in the way.
TOOLS = """window.sheet = paint => { const c = canvas(1280, 720).getContext('2d', { willReadFrequently: true }); c.scale(2, 2); paint(c); return c; };
window.seenIn = (c, x = 0, y = 0, w = 640, h = 360) => c.getImageData(x * 2, y * 2, w * 2, h * 2).data;
window.solid = data => { for (let i = 3; i < data.length; i += 4) if (data[i] > 200) return true; return false; };
window.print = data => { let sum = 7; for (let i = 0; i < data.length; i++) sum = (Math.imul(sum, 31) + data[i]) | 0; return sum; };
window.picture = t => sheet(c => drawPicture(c, t, PICTURE));
window.lookAt = t => print(seenIn(picture(t)));
window.bigScreen = t => sheet(c => drawScreen(c, nowAt(t), t, peopleAt(t)));
window.unbroken = () => undefined;"""
MENDED = [("Edit", False), ("Bash", True), ("Edit", False), ("Bash", False), ("Edit", False)]
NEVER_MENDED = [("Edit", False), ("Bash", True), ("Edit", False), ("Read", False)]


@pytest.fixture
def visit(play):
    def open_page(main, subs=(), work=None):
        page = play(main, *subs, more=["--style", "hacker", *(["--work", work] if work else [])])
        page.evaluate(TOOLS)
        return page
    return open_page


def shift(*calls, every=12):
    """One helper after another call of the lead; a call is (tool name, does it fail)."""
    return [row(0, OPUS, tool("Agent"))], [[row(5 + every * i, HAIKU, tool(name, file_path="a.py", command="pytest", error=bad, took=4)) for i, (name, bad) in enumerate(calls)]]


@each_crowd
def test_people_are_in_place_while_they_work_and_seldom_walk(visit, make):
    seen = visit(*make()).evaluate("""() => { const moved = []; let walking = 0, all = 0;
      for (let t = 3.3; t < show.total - 12; t += .1) { const later = Object.fromEntries(show.state(t + .05).people.map(p => [p.name, p]));
        for (const p of show.state(t).people) { const q = later[p.name]; all++; if (p.pose === 'walk') walking++;
          if (p.doing && q && q.doing === p.doing && (p.x !== q.x || p.y !== q.y)) moved.push([t, p.name]); } }
      return { moved: moved.slice(0, 3), walking: walking / all }; }""")
    assert seen["moved"] == [] and seen["walking"] <= .3


@pytest.mark.parametrize("make", [*CROWDS.values(), lambda: slow_team(1), lambda: slow_team(6), lambda: started_by_another(0, 90)], ids=[*CROWDS, "failing 1", "failing 6", "sent late"])
def test_every_job_starts_with_its_person_already_there(visit, make):
    assert visit(*make()).evaluate("""() => JOBS.filter(j => { const p = show.state(j.t0 + .03).people.find(p => p.name === ACTORS[j.who].name);
      return !p || p.doing !== j.deed || p.x !== j.seat.x || p.y !== j.seat.y; }).map(j => [j.t0, j.who, j.deed])""") == []


@each_crowd
def test_nobody_jumps_or_walks_through_the_furniture(visit, make):
    page = visit(*make())
    assert walk_through(page) == []
    assert page.evaluate("""() => { const jumps = []; let before = {}; for (let t = 0; t < show.total; t += .05) { const now = {};
      for (const p of show.state(t).people) { now[p.name] = p; const q = before[p.name]; if (q && Math.hypot(p.x - q.x, p.y - q.y) > 14) jumps.push([t, p.name]); } before = now; } return jumps.slice(0, 3); }""") == []


@pytest.mark.parametrize("make, size", [(lambda: together(8), 8), (lambda: together(14), 14), (lambda: together(35, 1), 35), (lambda: together(57), 57), (lambda: team(36, "ToolSearch"), 36), (lambda: team(40, "Edit"), 40)], ids=["8", "14", "35", "57", "36 alike", "40 alike"])
def test_two_people_never_work_on_the_same_spot(visit, make, size):
    page = visit(*make())
    assert page.evaluate("""() => { const shared = []; for (let t = 3; t < show.total; t += .1) { const taken = {};
      for (const p of show.state(t).people) if (p.doing) (taken[p.x + ' ' + p.y] ||= []).push(p.name);
      for (const names of Object.values(taken)) if (names.length > 1) shared.push([t, names]); } return shared.slice(0, 3); }""") == []
    assert f"{size}|AI 同事" in finale_text(page)


@pytest.mark.parametrize("make", [lambda: team(36, "Edit"), lambda: crowd(36, 90), lambda: together(34)], ids=["alike", "one by one", "at once"])
def test_nobody_works_on_the_open_floor_while_a_station_is_free(visit, make):
    seen = visit(*make()).evaluate("""() => { const wrong = []; let latecomers = 0; const kept = place => JOBS.filter(j => j.seat.key === place.key);
      for (const job of JOBS) { if (job.seat.key.startsWith('post')) latecomers++; if (!job.seat.key.startsWith('floor')) continue;
        const free = KINDS.flatMap(postsOf).filter(post => !kept(post).some(j => j.t0 < job.t1 + 3 && j.t1 > job.t0 - 3)); if (free.length) wrong.push([job.t0, job.who, free[0].key]); }
      return { wrong: wrong.slice(0, 2), latecomers }; }""")
    assert seen["wrong"] == [] and seen["latecomers"]


@pytest.mark.parametrize("helpers, longest", [(1, 66), (3, 66), (6, 98), (20, 128)])
def test_the_show_keeps_its_length(visit, helpers, longest):
    assert visit(*slow_team(helpers)).evaluate("show.total") <= longest


@pytest.mark.parametrize("calls, longest", [(1, 30), (40, 80), (900, 90)])
def test_a_long_session_is_folded_but_counted_in_full(visit, calls, longest):
    page = visit(solo(calls))
    assert page.evaluate("show.total") <= longest
    assert f"{calls}|步驟" in finale_text(page)


@pytest.mark.parametrize("make", [lambda: crowd(3), two_shifts, lambda: slow_team(6), lambda: team(36, "Edit"), lambda: (solo(40), [])], ids=["3", "two shifts", "failing 6", "36", "solo"])
def test_clock_and_list_tell_the_session_in_its_own_order(visit, make):
    seen = visit(*make()).evaluate("""() => { const ahead = [], late = [], stretch = new Map(JOBS.flatMap(j => j.calls.map(c => [c.id, j]))); let last = 0, back = 0;
      for (let t = 0; t < show.total; t += .1) { const { second } = tally(t); if (second < last) back++; last = second;
        const next = Math.min(...EVENTS.map(e => (stretch.get(e.id).t0 > t ? e.s : e.t > t ? e.e : Infinity))); if (second > next) ahead.push([t, second, next]); }
      const swapped = EVENTS.flatMap((told, i) => EVENTS.slice(i + 1).filter(later => told.s > later.e)).length;
      return { ahead: ahead.slice(0, 2), back, swapped, end: tally(show.total).second === SHOW.realSeconds }; }""")
    assert seen == {"ahead": [], "back": 0, "swapped": 0, "end": True}


@pytest.mark.parametrize("make", [lambda: team(6, "Bash"), two_shifts, lambda: crowd(3), lambda: (solo(40), [])], ids=["6 long", "two shifts", "3", "solo"])
def test_there_is_hardly_a_moment_without_anybody_at_work(visit, make):
    longest = visit(*make()).evaluate("""() => { let quiet = 0, most = 0; for (let t = 3.3; t < WORK_END; t += .05) { quiet = show.state(t).people.some(p => p.doing || p.failing) ? 0 : quiet + .05; most = Math.max(most, quiet); } return most; }""")
    assert longest <= 3.1


def test_every_failed_call_of_a_long_session_is_told_and_counted(visit):
    names = ["Read", "Edit", "Bash", "Grep", "WebSearch"]
    subs = [[row(5 + 4 * i, SONNET, tool(names[(i * i + k) % 5], error=i % 50 == 49), msg=f"p{k}-{i}") for i in range(200)] for k in range(3)]
    page = visit([row(0, OPUS, *[tool("Agent")] * 3)], subs)
    told = page.evaluate("""() => EVENTS.filter(e => e.failed).map(e => { const want = `${ACTORS[e.who].name}　${e.deed}　失敗了！`;
      return range(40).some(n => { drawn.length = 0; show.seek(e.t + .02 + n / 10); return drawn.includes(want); }); })""")
    assert told == [True] * 12
    assert "603|步驟" in finale_text(page)
    assert "完成　失敗 12 次" in "|".join(page.evaluate("() => { drawn.length = 0; show.seek(CURTAIN + 1); return drawn; }"))


@pytest.mark.parametrize("size, every", [(36, 6), (12, 4)])
def test_many_failures_are_all_told_before_the_finale(visit, size, every):
    subs = [[row(3 + i + 25 * k, SONNET, tool(["Bash", "Edit", "Read"][(i + k) % 3], took=12, error=(i + k) % every == 0), msg=f"m{i}-{k}") for k in range(18)] for i in range(size)]
    told, failed, last = visit([row(0, OPUS, *[tool("Agent")] * size)], subs).evaluate("[NEWS.filter(n => n.job.failed).length, CALLS.filter(c => c.failed).length, NEWS.at(-1).t < CURTAIN - .8]")
    assert told == failed >= 50 and last


@pytest.mark.parametrize("fails", [1, 4])
def test_failures_folded_into_one_stretch_are_still_counted_one_by_one(visit, fails):
    page = visit(*busy_pair([("Bash", {"command": "pytest"})] * 90, lambda i: {"error": 40 <= i < 40 + fails}))
    rows = page.evaluate("() => { const told = EVENTS.filter(e => e.failed).at(-1).t; drawn.length = 0; show.seek(told + .01); return drawn.filter(text => text === '失敗').length; }")
    assert rows >= fails


@pytest.mark.parametrize("breaks, mended", [((3,), True), ((3, 5), True), ((7,), False)])
def test_only_a_later_success_of_the_same_work_is_celebrated(visit, breaks, mended):
    page = visit(*busy_pair([("Edit", {"file_path": "a.py"}), ("Bash", {"command": "pytest"})] * 4, lambda i: {"error": i in breaks}))
    fell = page.evaluate("EVENTS.find(e => e.failed).t")
    cheers = page.evaluate("() => { const all = []; for (let t = 0; t < CURTAIN; t += .05) if (show.state(t).people.some(p => p.pose === 'cheer')) all.push(t); return all; }")
    assert bool(cheers) is mended and all(t > fell for t in cheers)
    assert page.evaluate("show.state(CURTAIN - .1).cracked") is not mended


@pytest.mark.parametrize("same, celebrated", [(True, True), (False, False)])
def test_only_the_same_person_repairs_what_broke(visit, same, celebrated):
    failing = [row(5, HAIKU, tool("Bash", command="pytest", error=True, took=4)), row(40, HAIKU, tool("Read"))]
    success = row(60, HAIKU if same else SONNET, tool("Bash", command="pytest", took=4), msg="later")
    page = visit([row(0, OPUS, tool("Agent"), tool("Agent"))], [[*failing, success], [row(6, SONNET, tool("Read"), msg="b")]] if same else [failing, [row(6, SONNET, tool("Read"), msg="b"), success]])
    text = "|".join(page.evaluate(ALL_TEXT))
    assert "失敗了！" in text and ("這次成功了！" in text) is celebrated
    assert page.evaluate("show.state(CURTAIN - .1).cracked") is not celebrated


@pytest.mark.parametrize("told", ["nothing", "an older success"])
def test_only_a_later_call_known_to_have_worked_repairs(visit, told):
    first, second = tool("Bash", command="pytest", error=True, took=60), tool("Bash", command="pytest", took=1)
    if told == "nothing":
        del second["result"]
    page = visit([row(0, OPUS, tool("Read")), row(10, OPUS, first), row(80 if told == "nothing" else 12, OPUS, second), row(100, OPUS, tool("Read"))])
    text = "|".join(page.evaluate(ALL_TEXT))
    assert "失敗了" in text and "這次成功了" not in text


@pytest.mark.parametrize("name", ["Bash", "Edit"])
def test_a_call_nobody_heard_back_from_is_never_told_as_a_failure(visit, name):
    silent = tool(name, command="pytest", file_path="a.py")
    del silent["result"]
    page = visit([row(0, OPUS, tool("Read")), row(20, OPUS, silent), row(60, OPUS, tool("Read"))])
    assert not [text for text in page.evaluate(ALL_TEXT) if "失敗" in text]
    assert page.evaluate("() => { for (let t = 0; t < CURTAIN; t += .1) { const { people, cracked } = show.state(t); if (cracked || people.some(p => p.failing || p.pose === 'cheer')) return t; } return null; }") is None


def test_the_commander_helps_and_celebrates_beside_the_right_person(visit):
    calls = [("Bash", {"command": "pytest"}), ("Edit", {"file_path": "a.py"}), ("Edit", {"file_path": "a.py"}), ("Bash", {"command": "pytest"})]
    near = visit(*busy_pair(calls, lambda i: {"error": i == 0})).evaluate("""() => { const seen = {}; for (let t = 0; t < CURTAIN; t += .05) {
      const [boss, mate] = show.state(t).people; if (mate && ['pat', 'cheer'].includes(boss.pose)) (seen[boss.pose] ||= []).push(Math.hypot(boss.x - mate.x, boss.y - mate.y)); } return seen; }""")
    assert set(near) == {"pat", "cheer"} and all(15 <= gap <= 27 for gaps in near.values() for gap in gaps)


@pytest.mark.parametrize("name", EVERY_KIND)
def test_every_kind_of_work_is_acted_by_someone_in_motion(visit, name):
    page = visit([row(0, OPUS, tool("Agent"))], [[row(5, HAIKU, tool(name, took=9)), row(30, HAIKU, tool(name, error=True, took=9))]])
    looks = page.evaluate("""() => { const job = JOBS.find(j => j.who === 1), looks = new Set(); for (let u = .1; u < .95; u += .1) { const t = lerp(job.t0, job.t1, u), p = personAt(ACTORS[1], t); looks.add(print(seenIn(sheet(gestureOf(p, t).prop), 0, 0))); } return looks.size; }""")
    assert looks >= 5


SHAPES = """low => { const often = name => { const seen = new Float32Array(200 * 160), { hands, paint } = WORKS[name], look = LOOKS.sonnet;
    for (let s = .1; s < 4; s += .1) { const c = canvas(200, 160).getContext('2d', { willReadFrequently: true }), how = { s, u: s / 4, d: -1, low, failed: false };
      person(c, 100, 120, 1, look, { pose: 'type', t: s, facing: -1, hands: hands(100, 120, look, how) }); paint(c, 100, 120, look, how);
      const d = c.getImageData(0, 0, 200, 160).data; seen.forEach((_, i) => { if (d[i * 4 + 3] > 200) seen[i]++; }); } return seen; };
  const names = Object.keys(WORKS), all = names.map(often), pairs = [];
  all.forEach((a, i) => all.slice(i + 1).forEach((b, k) => { let both = 0, any = 0; a.forEach((n, at) => { both += Math.min(n, b[at]); any += Math.max(n, b[at]); }); pairs.push([both / any, names[i], names[i + 1 + k]]); }));
  const edges = all.map((a, n) => { let top = 160, left = 200, right = 0; a.forEach((v, i) => { if (v) { top = Math.min(top, Math.floor(i / 200)); left = Math.min(left, i % 200); right = Math.max(right, i % 200); } }); return { name: names[n], top: 120 - top, wide: Math.max(100 - left, right - 100) }; });
  return { kinds: names.length, closest: pairs.sort((a, b) => b[0] - a[0])[0], edges }; }"""


@pytest.mark.parametrize("low", [False, True], ids=["few", "crowd"])
def test_the_eight_kinds_of_work_have_eight_outlines(visit, low):
    shapes = visit(solo(3)).evaluate(SHAPES, low)
    assert shapes["kinds"] == 8 and shapes["closest"][0] < .8, shapes["closest"]


def test_in_a_crowd_nothing_anyone_holds_reaches_the_row_in_front_or_a_neighbours_face(visit):
    shapes = visit(solo(3)).evaluate(SHAPES, True)
    assert not [edge for edge in shapes["edges"] if edge["top"] > 31 or edge["wide"] > 45]


@pytest.mark.parametrize("make", [lambda: slow_team(6), lambda: (solo(40), []), lambda: crowd(36)], ids=["6", "solo", "36"])
def test_no_work_failure_or_repair_hides_the_name_of_a_station(visit, make):
    assert visit(*make()).evaluate("""() => JOBS.flatMap(job => [lerp(job.t0, job.t1, .5), job.t1 - .1, job.t1 + .5].map(t => [t, personAt(ACTORS[job.who], t)]).filter(([, p]) => p && p.pose !== 'walk'))
      .filter(([t, p]) => { const { prop } = gestureOf(p, t); return prop && p.y > 200 && SIGNS.some(({ x, y, w, h }) => solid(seenIn(sheet(prop), x, y, w, h))); }).map(([t, p]) => [t, p.actor.name, p.pose, p.x, p.y]).slice(0, 3)""") == []


@pytest.mark.parametrize("make", [lambda: busy_pair([("Read", {}), ("Bash", {})], lambda i: {"error": i == 1}), lambda: slow_team(3), lambda: crowd(20), lambda: crowd(36), lambda: (solo(9), [])], ids=["last one fails", "3", "20", "36", "solo"])
def test_everyone_is_at_their_place_and_still_before_the_finale(visit, make):
    assert visit(*make()).evaluate("""() => { const [boss, ...rest] = show.state(CURTAIN - .5).people; return { boss: [boss.x, boss.y], restless: rest.filter(p => p.pose !== 'wait' || !p.seated).length, there: rest.length === TEAM.filter(a => !leaves(a.i)).length }; }""") == {"boss": [320, 210], "restless": 0, "there": True}


@pytest.mark.parametrize("calls, rests", [(9, True), (0, False)])
def test_whoever_has_nothing_to_do_for_long_rests(visit, calls, rests):
    main = [row(0, OPUS, tool("Agent"), tool("Agent"))] + [row(9 + 30 * i, OPUS, tool("Read")) for i in range(calls)]
    longest = visit(main, [[row(3, HAIKU, tool("Grep"))], [row(3, SONNET, tool("Bash"))]]).evaluate(
        "() => { let rest = 0; for (let t = 0; t < CURTAIN; t += .2) if (show.state(t).people.some(p => p.name === 'HAIKU 01' && p.pose === 'rest')) rest += .2; return rest; }")
    assert (longest > 8) is rests


@pytest.mark.parametrize("make", [lambda: crowd(3), lambda: slow_team(6), lambda: crowd(35), lambda: together(28, 1)], ids=["3", "failing 6", "steady", "rush"])
def test_labels_never_cover_each_other_or_the_screen(visit, make):
    page = visit(*make())
    seen = label_clashes(page)
    assert seen["hits"] == [] and seen["most"] >= 11
    assert page.evaluate("""() => { const out = []; for (let t = 3; t < CURTAIN; t += .1) show.state(t).labels.forEach(a => { if (a.x < 0 || a.x + a.w > 640 || a.y < 134 || a.y + a.h > 360) out.push([t, a]); }); return out.slice(0, 2); }""") == []


@pytest.mark.parametrize("make", [lambda: crowd(3), lambda: crowd(20), lambda: slow_team(6), lambda: (solo(12), [])], ids=["3", "20", "failing 6", "solo"])
def test_no_writing_is_cut_off_or_runs_out_of_its_plate(visit, make):
    assert visit(*make()).evaluate("""() => { const out = [], real = label; label = (v, text, x, y, size, color, how = {}) => { real(v, text, x, y, size, color, how);
        const wide = v.measureText(text).width, left = x - ({ center: wide / 2, right: wide }[how.align] || 0); if (how.fit && wide > how.fit + 1 || left < 0) out.push([text, wide]); };
      for (let t = 3; t < CURTAIN; t += .5) show.seek(t); label = real; return out.slice(0, 3); }""") == []


def test_the_panels_show_the_true_numbers(visit):
    main = [row(0, OPUS, tool("Read", file_path="a.py")), row(4, OPUS, tool("Read", file_path="b.py")), row(8, OPUS, tool("Write", file_path="c.py", content="1\n2\n3\n4")),
            row(70, OPUS, tool("Bash", command="pytest", error=True), tokens=(5000, 0, 0, 0))]
    shown = visit(main).evaluate("() => { drawn.length = 0; show.seek(CURTAIN - .3); return drawn; }")
    after = lambda name: shown[shown.index(name) + 1]
    assert [after(name) for name in ("處理 TOKEN", "寫入行數", "即時動態", "時間軸")] == ["5,030", "4", "T+00:01:10", "4"]
    assert [after(plain) for plain in ("讀取資料", "修改檔案", "執行指令", "上網查詢")] == ["2", "1", "1", "0"]
    pairs = [shown[i:i + 2] for i in range(len(shown))]
    assert ["執行測試", "失敗"] in pairs and ["撰寫程式", "+4行"] in pairs


@pytest.mark.parametrize("make", [lambda: (solo(6), []), lambda: (solo(60), []), lambda: slow_team(6)], ids=["6", "60", "failing 6"])
def test_the_live_list_holds_the_latest_actions_with_the_time_they_were_told(visit, make):
    assert visit(*make()).evaluate("""() => { const wrong = [], told = e => (e.failed ? '失敗' : e.lines ? `+${e.lines}行` : SHOW.events[e.id][3].toUpperCase()); for (let t = 3; t < CURTAIN; t += .7) { drawn.length = 0; show.seek(t);
      const want = EVENTS.filter(e => e.t <= t).slice(-14).flatMap(e => [clock(tally(e.t).second).slice(3), ACTORS[e.who].short, e.deed, told(e)]), at = drawn.indexOf('即時動態') + 2, got = drawn.slice(at, at + want.length);
      const times = got.filter((_, i) => i % 4 === 0); if (got.join() !== want.join() || times.join() !== [...times].sort().join() || times.at(-1) > drawn[at - 1].slice(5)) wrong.push([t, want, got]); } return wrong.slice(0, 1); }""") == []


def test_what_someone_does_is_counted_in_plain_words(visit):
    text = "|".join(visit(*slow_team(3)).evaluate(ALL_TEXT))
    assert re.search(r"S01　共 \d+ 個動作", text) and "連續" not in text


@pytest.mark.parametrize("make", [lambda: crowd(3), lambda: crowd(36)], ids=["3", "36"])
def test_the_timeline_names_everybody_in_full(visit, make):
    names = visit(*make()).evaluate("() => { drawn.length = 0; show.seek(CURTAIN - .3); const at = drawn.indexOf('時間軸') + 2; return drawn.slice(at, at + 1 + Math.min(14, TEAM.length)); }")
    assert names[0] == "主管" and all(re.fullmatch(r"(OPUS|SONNET|HAIKU) \d\d", name) for name in names[1:])


@pytest.mark.parametrize("per_model", [1, 6], ids=["team", "crowd"])
def test_mixed_commanders_distinguish_worker_models_and_count_them(visit, per_model):
    unknown = "gpt-unknown-private"
    models = (SONNET, "gpt-6.2-sol", "gpt-5.4", unknown)
    main = [row(18 * i, OPUS, tool("Agent")) for i in range(per_model * len(models))]
    subs = [[row(18 * i + 2, model, tool("Read", took=9))] for i, model in enumerate(models * per_model)]
    page = visit(main, subs)
    colors = page.evaluate("""() => {
      const painted = {}, fill = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function (text, ...at) {
        const name = text.match(/^(SONNET|CODEX|GPT) \\d+$/)?.[1];
        if (name) painted[name] ||= this.fillStyle;
        return fill.call(this, text, ...at);
      };
      try { if (window.show) show.seek(show.total - 7); }
      finally { CanvasRenderingContext2D.prototype.fillText = fill; }
      return painted;
    }""")
    assert set(colors) == {"SONNET", "CODEX", "GPT"}
    assert len(set(colors.values())) == 3
    seen = "|".join(page.evaluate(ALL_TEXT))
    assert all(text in seen for text in ("Claude 主管", "GPT-6.2 Sol", "GPT-5.4", "AI 04"))
    assert unknown not in seen
    assert label_clashes(page)["hits"] == []
    end = finale_text(page)
    assert all(f"{name} ×{per_model}" in end for name in ("SONNET", "CODEX", "GPT", "AI"))
    assert f"{len(subs)}|AI 同事" in end


def test_the_camera_and_the_room_stand_still(visit):
    page = visit(solo(12))
    assert page.evaluate("""() => { const p = document.querySelector('#stage canvas').getContext('2d'), look = at => { const seen = new Set();
        for (let t = 3; t < CURTAIN; t += .1) { show.seek(t); seen.add([...p.getImageData(...at).data].join()); } return seen.size; };
      return [[0, 0, 12, 4], [1268, 0, 12, 4], [0, 700, 60, 20], [1220, 700, 60, 20]].map(look); }""") == [1, 1, 1, 1]


@pytest.mark.parametrize("make", [lambda: ([row(0, OPUS, tool("Read"))], []), *[lambda n=n: crowd(n) for n in (1, 3, 6, 14, 36)]], ids=["0", "1", "3", "6", "14", "36"])
def test_a_moment_is_a_pure_function_of_time_for_every_size(visit, make):
    page = visit(*make())
    assert page.evaluate("""() => { const times = [3.5, 9, show.total * .4, show.total * .6, WORK_END, CURTAIN, CURTAIN + .5, show.total - 3], shot = t => { show.seek(t); return show.snapshot(); };
      const first = times.map(shot); return times.map((_, i) => times.length - 1 - i).every(i => shot(times[i]) === first[i]); }""")


@pytest.mark.parametrize("secret", ["zq-geheim-77", "機密甲乙丙"])
def test_private_words_are_neither_on_the_page_nor_in_its_file(visit, session, build, page_of, secret):
    calls = [tool("Read", file_path=f"D:/{secret}/{secret}.py"), tool("Bash", command=f"pytest {secret}"), tool("WebSearch", query=secret), tool("Agent", prompt=secret), tool("Skill", skill=secret), tool(f"mcp__{secret}__x"),
             tool("Edit", file_path=f"{secret}.md", old_string=secret, new_string=secret + "\nx")]
    main = [row(5 * i, OPUS, call) for i, call in enumerate(calls)]
    assert secret not in page_of(build(session(main, name=secret), "--style", "hacker")).read_text(encoding="utf-8")
    text = visit(main).evaluate(ALL_TEXT)
    assert text and not any(secret in one for one in text)


def test_the_centre_keeps_its_wording_from_opening_to_finale(visit):
    page = visit(*crowd(3))
    opening = page.evaluate("() => { drawn.length = 0; show.seek(2.4); return drawn; }")
    assert {"AI 工作現場", "第一份"} <= set(opening) and any(text.startswith("22 個步驟　3 位 AI 同事　") for text in opening), opening
    text = finale_text(page)
    assert all(shown in text for shown in ("工作完成", "第一份", "3|AI 同事", "SONNET ×1")) and "寫入 0 行" not in text


def test_each_kind_of_task_has_its_own_picture_from_empty_to_done(visit):
    looks = {}
    for work in WORKS:
        page = visit(solo(12), work=work)
        assert page.evaluate("SHOW.work") == work
        looks[work] = page.evaluate("(() => { const when = goal => range(900).map(n => n / 10).find(t => shareAt(t) >= goal); return [3.2, when(.2), when(.6), CURTAIN - .5, CURTAIN + 3].map(lookAt); })()")
    assert [len(set(one)) for one in looks.values()] == [5] * 5
    assert [len({one[moment] for one in looks.values()}) for moment in range(5)] == [5] * 5


@each_work
@pytest.mark.parametrize("calls", [MENDED, [("Edit", False)] * 9], ids=["with a failure", "all well"])
def test_the_percent_is_the_true_share_and_only_grows(visit, work, calls):
    told = visit(*shift(*calls), work=work).evaluate("""() => range(120).map(n => { const t = TOTAL * n / 120; drawn.length = 0; bigScreen(t);
      return [parseInt(drawn.filter(text => /^\\d+%$/.test(text)).join()), Math.floor(shareAt(t) * 100)]; })""")
    shown = [percent for percent, _ in told]
    assert shown == [true for _, true in told]
    assert shown == sorted(shown) and shown[0] == 0 and shown[-1] == 100 and len(set(shown)) > 5


@each_work
@pytest.mark.parametrize("calls, mended", [(MENDED, True), (NEVER_MENDED, False)], ids=["mended", "never mended"])
def test_the_screen_is_cracked_exactly_while_something_is_broken(visit, work, calls, mended):
    seen = visit(*shift(*calls), work=work).evaluate("""() => { const real = brokenAt, fell = EVENTS.find(e => e.failed), heal = EVENTS.find(e => repairs(fell, e)), healed = heal ? heal.t + .7 : CURTAIN, all = [];
      for (let t = 3; t < CURTAIN - .05; t += .11) { const now = lookAt(t); brokenAt = unbroken; const without = lookAt(t); brokenAt = real; if (Math.abs(t - healed) > .04) all.push([t, now !== without]); }
      return { all, fell: fell.t, healed }; }""")
    assert seen["fell"] < seen["healed"] and (seen["healed"] < seen["all"][-1][0] - .3) is mended
    assert [cracked for _, cracked in seen["all"]] == [seen["fell"] <= t < seen["healed"] for t, _ in seen["all"]]


@pytest.mark.parametrize("calls, word", [(MENDED, "完成"), (NEVER_MENDED, "完成　失敗 1 次"), ([*NEVER_MENDED, ("WebSearch", True)], "完成　失敗 2 次")], ids=["mended", "one left", "two left"])
def test_a_failure_left_open_stands_beside_the_word_done(visit, calls, word):
    said = visit(*shift(*calls), work="slides").evaluate("() => { drawn.length = 0; show.seek(CURTAIN + 1); return drawn.filter(text => text.startsWith('簡報')); }")
    assert said == [f"簡報 {word}"]


@each_work
def test_a_repair_lights_up_green_and_is_over_soon(visit, work):
    green = visit(*shift(*MENDED), work=work).evaluate("""() => { const real = brokenAt, heal = EVENTS.find(e => e.isRepair).t, light = t => { const d = seenIn(picture(t)); let n = 0; for (let i = 0; i < d.length; i += 4) n += d[i + 1] - d[i]; return n; };
      const extra = t => { const now = light(t); brokenAt = unbroken; const without = light(t); brokenAt = real; return now - without; }; return [extra(heal - .1), extra(heal + .42), extra(heal + .72)]; }""")
    assert green[0] < 0 < green[1] and green[2] == 0


@each_work
def test_the_picture_stays_in_its_frame_and_leaves_the_canvas_as_it_was(visit, work):
    assert visit(*shift(*MENDED), work=work).evaluate("""() => { const { x, y, w, h } = PICTURE, out = [], fell = EVENTS.find(e => e.failed).t, heal = EVENTS.find(e => e.isRepair).t;
      const state = c => [c.globalAlpha, c.globalCompositeOperation, c.shadowBlur, c.getLineDash().length, ...['a', 'b', 'c', 'd', 'e', 'f'].map(k => c.getTransform()[k])].join();
      for (const t of [...range(20).map(n => TOTAL * n / 20), fell + .1, fell + 1, heal + .2, heal + .5, CURTAIN + .6]) { const c = picture(t), after = state(c);
        if (!solid(seenIn(c, x, y, w, h))) out.push(['nothing', t]);
        if (after !== '1,source-over,0,0,2,0,0,2,0,0') out.push(['state', t, after]);
        c.clearRect(x - 1, y - 1, w + 2, h + 2);
        if (seenIn(c).some(n => n)) out.push(['outside', t]); }
      return out; }""") == []


@each_work
def test_only_plain_words_from_a_closed_list_stand_under_the_picture(visit, work):
    said = visit(*shift(*MENDED), work=work).evaluate("""() => { drawn.length = 0; const name = screenNames[SHOW.work]; [...range(60).map(n => 3 + (TOTAL - 3) * n / 60), EVENTS.find(e => e.isRepair).t + .3].forEach(bigScreen); return [...new Set(drawn.filter(text => text.startsWith(name + ' ')).map(text => text.slice(name.length + 1)))]; }""")
    assert set(said) == {"待命", "建構中", "受損", "修復", "完成"}


@each_work
@pytest.mark.parametrize("main, end", [
    ([row(0, OPUS, tool("Edit", error=True)), row(40, OPUS, tool("Bash", error=True))], 0),
    ([row(9 * i, OPUS, tool("Read")) for i in range(9)], 100),
    ([row(0, OPUS, tool("Edit"))], 100),
    ([row(0, OPUS, tool("Bash", error=True))], 0),
], ids=["nothing worked", "no writes", "one call", "one failure"])
def test_sessions_with_hardly_anything_in_them(visit, work, main, end):
    texts = visit(main, work=work).evaluate("() => { for (let t = 0; t < TOTAL; t += .5) show.seek(t); drawn.length = 0; bigScreen(TOTAL - 2); return drawn; }")
    assert f"{end}%" in texts and any("完成" in text for text in texts) is (end == 100)


@pytest.mark.parametrize("work", ["video", "slides"])
def test_only_a_product_that_was_made_comes_alive(visit, work):
    silent = tool("Edit")
    del silent["result"]
    before, after = visit([row(0, OPUS, silent)], work=work).evaluate("[CURTAIN - .2, CURTAIN + 3].map(lookAt)")
    assert before == after
    before, after = visit([row(0, OPUS, tool("Edit"))], work=work).evaluate("[CURTAIN - .2, CURTAIN + 3].map(lookAt)")
    assert before != after


@each_work
@pytest.mark.parametrize("make", [lambda: (solo(40), []), lambda: crowd(3, 25), lambda: crowd(36)], ids=["0", "3", "36"])
def test_no_page_errors_with_any_number_of_helpers(visit, work, make):
    page = visit(*make(), work=work)
    assert page.evaluate("() => { for (let t = 0; t < show.total; t += .8) show.seek(t); return shareAt(show.total); }") == 1
