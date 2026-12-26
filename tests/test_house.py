import pytest

from conftest import HAIKU, OPUS, SONNET, crowd, finale_text, row, solo, team, together, tool, two_shifts

CROWDS = {"solo": lambda: (solo(), []), "busy solo": lambda: (solo(400), []), "3": lambda: crowd(3, 25), "14": lambda: crowd(14), "35": lambda: crowd(35), "40 at once": lambda: together(40)}
each_crowd = pytest.mark.parametrize("make", CROWDS.values(), ids=CROWDS)


@pytest.fixture
def visit(play):
    return lambda main, subs=(), work=None: play(main, *subs, more=["--style", "house", *(["--work", work] if work else [])])


def busy_pair(calls, every):
    """One helper; `every` picks the seconds a call takes and whether it fails."""
    return [row(0, OPUS, tool("Agent"))], [[row(5 + 10 * i, HAIKU, tool(name, **given, **every(i))) for i, (name, given) in enumerate(calls)]]


@pytest.mark.parametrize("size", [4, 16])
def test_a_mixed_house_shows_who_is_working_and_counts_the_whole_crew(visit, size):
    models = ["gpt-6.2-sol", "gpt-5.4", SONNET, "unlisted-model"] + [SONNET] * (size - 4)
    main = [row(0, OPUS, *[tool("Agent")] * size), row(90, OPUS, tool("Read"))]
    subs = [[row(9 + 2 * i, model, tool("Bash", took=3, error=i == 1), msg=f"mixed-{i}")] for i, model in enumerate(models)]
    page = visit(main, subs)
    heard = page.evaluate("""() => { drawn.length = 0; for (let t = 3; t < show.total - 9; t += .2) show.seek(t);
      return [...new Set(drawn)]; }""")
    assert any("Claude 店長" in line for line in heard)
    assert any("GPT 02" in line and "失敗了" in line for line in heard)
    text = finale_text(page)
    assert f"{2 * size + 1}|步驟" in text and f"{size}|AI 同事" in text and "失敗 1 次" in text
    assert all(label in text for label in ("CODEX ×1", "GPT-6.2 Sol", "GPT ×1", "GPT-5.4", f"SONNET ×{size - 3}", "AI ×1"))


@each_crowd
def test_people_are_in_place_while_they_work_and_seldom_walk(visit, make):
    seen = visit(*make()).evaluate("""() => { const moved = []; let walking = 0, all = 0;
      for (let t = 3.3; t < show.total - 12; t += .1) { const later = Object.fromEntries(show.state(t + .05).people.map(p => [p.name, p]));
        for (const p of show.state(t).people) { const q = later[p.name]; all++; if (p.pose === 'walk' || p.pose === 'lift') walking++;
          if (p.doing && q.doing === p.doing && (p.x !== q.x || p.y !== q.y)) moved.push([t, p.name]); } }
      return { moved: moved.slice(0, 3), walking: walking / all }; }""")
    assert seen["moved"] == [] and seen["walking"] <= .3


@pytest.mark.parametrize("make", [*CROWDS.values(), lambda: slow_team(1), lambda: slow_team(6)], ids=[*CROWDS, "failing 1", "failing 6"])
def test_every_job_starts_with_its_person_already_there(visit, make):
    assert visit(*make()).evaluate("""() => JOBS.filter(j => { const p = show.state(j.t0 + .03).people.find(p => p.name === ACTORS[j.who].name);
      return !p || p.doing !== j.deed || p.x !== j.seat.x || p.y !== j.seat.y; }).map(j => [j.t0, j.who, j.deed])""") == []


@pytest.mark.parametrize("size", [8, 14])
@pytest.mark.parametrize("name", ["Edit", "WebSearch"])
def test_nothing_anyone_holds_up_leaves_the_house(visit, name, size):
    main, subs = [row(0, OPUS, *[tool("Agent")] * size)], [[row(3, HAIKU, tool(name, took=60), msg=f"w{i}")] for i in range(size)]
    page = visit(main, subs)
    edges = page.evaluate("""() => { const real = pane; let left = 999, right = 0; pane = (c, x, y, w, ...rest) => { left = Math.min(left, x); right = Math.max(right, x + w); return real(c, x, y, w, ...rest); };
      for (let t = 4; t < show.total - 11; t += .1) show.seek(t); return [left, right]; }""")
    assert 131 <= edges[0] < edges[1] <= 637


@each_crowd
def test_everyone_stays_on_a_floor_or_in_a_lift_and_never_jumps(visit, make):
    seen = visit(*make()).evaluate("""() => { const lost = [], jumps = [], used = new Set(); let before = {};
      for (let t = 0; t < show.total; t += .05) { const now = {};
        for (const p of show.state(t).people) { now[p.name] = p; const q = before[p.name];
          if (show.floors.includes(p.y)) used.add(p.y); else if (!show.lifts.includes(p.x)) lost.push([t, p]);
          if (p.x < 134 || p.x > 634) lost.push([t, p]);
          if (q && Math.hypot(p.x - q.x, p.y - q.y) > 14) jumps.push([t, p.name]); }
        before = now; }
      return { lost: lost.slice(0, 3), jumps: jumps.slice(0, 3), floors: used.size }; }""")
    assert seen == {"lost": [], "jumps": [], "floors": 3}


@pytest.mark.parametrize("size, gap", [(14, 0), (35, 1), (57, 0)])
def test_two_people_never_work_on_the_same_spot(visit, size, gap):
    page = visit(*together(size, gap))
    assert page.evaluate("""() => { const shared = []; for (let t = 3; t < show.total; t += .1) { const taken = {};
      for (const p of show.state(t).people) if (p.doing) (taken[p.x + ' ' + p.y] ||= []).push(p.name);
      for (const names of Object.values(taken)) if (names.length > 1) shared.push([t, names]); } return shared.slice(0, 3); }""") == []
    assert f"{size}|AI 同事" in finale_text(page)


def slow_team(helpers, calls=40, every=9):
    """Real sessions look like this: calls bunch up, then a long think, and now and then something fails."""
    names = ["Read", "Bash", "Bash", "Edit", "Grep"]
    lead = [row(20 * i, OPUS, tool("Agent"), msg=f"send-{i}") for i in range(helpers)]
    return lead, [[row(20 * k + 10 + 60 * (i // 5) + 2 * (i % 5), SONNET, tool(names[(i + i // 5 + k) % 5], took=i % 4, error=i % every == 5), msg=f"q{k}-{i}") for i in range(calls)] for k in range(helpers)]


@pytest.mark.parametrize("helpers, longest", [(1, 66), (3, 66), (6, 98), (20, 128)])
def test_the_show_keeps_its_length_and_helpers_seldom_stand_idle(visit, helpers, longest):
    page = visit(*slow_team(helpers))
    assert page.evaluate("show.total") <= longest
    idle = page.evaluate("""() => { const poses = {}; for (let t = 3; t < show.total - 9; t += .2) for (const p of show.state(t).people.slice(1)) (poses[p.name] ||= []).push(p.doing ? 'work' : p.pose);
      const all = Object.values(poses).flatMap(one => one.slice(one.indexOf('work'), one.lastIndexOf('work') + 1));
      return all.filter(pose => pose === 'wait').length / all.length; }""")
    assert idle <= .2


@pytest.mark.parametrize("quick, slow", [(1, 40), (2, 300)])
def test_work_that_took_longer_is_played_longer(visit, quick, slow):
    calls = [("Bash", {"command": "pytest"}), ("Edit", {"file_path": "a.md"}), ("Bash", {"command": "ls"})]
    main, subs = [row(0, OPUS, tool("Agent"))], [[row(second, HAIKU, tool(name, took=took, **given)) for (name, given), took, second in zip(calls, (slow, quick, quick), (5, 9 + slow, 13 + slow + quick))]]
    played = visit(main, subs).evaluate("""() => { const spent = {}; for (let t = 0; t < show.total; t += .05) for (const p of show.state(t).people) if (p.doing && p.name !== '店長') spent[p.doing] = (spent[p.doing] || 0) + .05; return spent; }""")
    assert played["執行測試"] > 1.4 * played["修改文件"]


@pytest.mark.parametrize("calls, longest", [(1, 30), (40, 80), (900, 90)])
def test_a_long_session_is_folded_but_counted_in_full(visit, calls, longest):
    page = visit(solo(calls))
    assert page.evaluate("show.total") <= longest
    assert f"{calls}|步驟" in finale_text(page)


def test_a_team_session_with_hundreds_of_calls_stays_short_and_true(visit):
    names = ["Read", "Edit", "Bash", "Grep", "WebSearch"]
    subs = [[row(5 + 4 * i, SONNET, tool(names[(i * i + k) % 5], error=i % 50 == 49), msg=f"p{k}-{i}") for i in range(200)] for k in range(3)]
    page = visit([row(0, OPUS, *[tool("Agent")] * 3)], subs)
    assert page.evaluate("show.total") <= 90
    text = finale_text(page)
    assert "603|步驟" in text and "失敗 12 次" in text
    told = page.evaluate("() => { const all = new Set(); for (const e of EVENTS.filter(e => e.failed)) { drawn.length = 0; show.seek(e.t + .02); all.add(drawn.some(x => x.includes('失敗了'))); } return [...all]; }")
    assert told == [True]


@pytest.mark.parametrize("breaks, mended", [((3,), True), ((3, 5), True), ((7,), False)])
def test_a_failure_cracks_the_screen_until_the_same_work_succeeds(visit, breaks, mended):
    calls = [("Edit", {"file_path": "a.py"}), ("Bash", {"command": "pytest"})] * 4
    page = visit(*busy_pair(calls, lambda i: {"error": i in breaks}))
    seen = page.evaluate("""() => { const at = []; for (let t = 0; t < show.total - 9; t += .05) at.push([show.state(t).cracked, t]);
      return { first: at.find(([on]) => on)[1], fell: EVENTS.filter(e => e.failed)[0].t, last: at.filter(([on]) => on).at(-1)[1], end: at.at(-1)[1] }; }""")
    assert 0 <= seen["first"] - seen["fell"] < .1
    assert (seen["last"] < seen["end"] - .5) is mended
    cheers = page.evaluate("() => { const all = []; for (let t = 0; t < show.total - 9; t += .05) if (show.state(t).people.some(p => p.pose === 'cheer')) all.push(t); return all; }")
    assert bool(cheers) is mended and all(t > seen["fell"] for t in cheers)


def test_a_repair_is_acted_even_when_many_calls_are_folded(visit):
    main = [row(3 * i, OPUS, tool("Bash", command="pytest", error=i % 12 in (4, 5))) for i in range(151)]
    page = visit([row(0, OPUS, tool("Agent"))], [main])
    seen = page.evaluate("""() => FIXES.map(f => { const heal = f.heal && f.heal.t; return [f.broken.t1, heal, heal && show.state(heal - .1).cracked, heal && show.state(heal + 1).people.some(p => p.pose === 'cheer'), f.heal && f.heal.failed]; })""")
    assert seen and all(heal and heal > broken and cracked for broken, heal, cracked, *_ in seen)
    assert any(cheered for *_, cheered, _ in seen) and not any(failed for *_, failed in seen)


@pytest.mark.parametrize("reads", [60, 200])
def test_a_session_that_wrote_almost_nothing_still_fills_the_screen_bit_by_bit(visit, reads):
    page = visit([row(3 * i, OPUS, tool("Edit" if i == reads - 1 else "Read")) for i in range(reads)])
    assert .2 < page.evaluate("show.state(3 + (show.total - 15) / 2).made") < .8


def test_a_check_that_will_fail_never_shows_a_tick(visit):
    green = """failed => { const c = canvas(200, 200).getContext('2d'); ACTS.run(c, 80, 150, .97, 2, 1, failed);
      const d = c.getImageData(0, 0, 200, 200).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] === 47 && d[i + 1] === 143 && d[i + 2] === 82) n++; return n; }"""
    page = visit(solo(3))
    assert page.evaluate(green, True) == 0 < page.evaluate(green, False)


@pytest.mark.parametrize("main, made", [
    ([row(0, OPUS, tool("Edit", file_path="a.py")), row(60, OPUS, tool("Read"))], [0, 1]),
    ([row(0, OPUS, tool("WebSearch")), row(60, OPUS, tool("WebFetch"))], [0, 1]),
    ([row(0, OPUS, tool("Edit", error=True)), row(60, OPUS, tool("Bash", error=True))], [0, 0]),
], ids=["writes", "nothing written", "nothing worked"])
def test_the_big_screen_fills_with_what_was_really_made(visit, main, made):
    shares = visit(main).evaluate("() => { const all = []; for (let t = 0; t < show.total; t += .1) all.push(show.state(t).made); return all; }")
    assert [round(shares[0], 6), round(shares[-1], 6)] == made and shares == sorted(shares)


def test_each_kind_of_task_has_its_own_picture_from_empty_to_done(visit):
    look = "t => { show.seek(t); const s = SCREEN; return [...document.querySelector('#stage canvas').getContext('2d').getImageData(s.x * 2, s.y * 2, s.w * 2, s.h * 2).data].join(); }"
    done = {}
    for work in ("code", "video", "document", "slides", "data"):
        page = visit(solo(12), work=work)
        end = page.evaluate("show.total")
        looks = [page.evaluate(look, t) for t in (3.2, end - 14, end - 6)]
        assert len(set(looks)) == 3
        done[work] = looks[2]
        page.close()
    assert len(set(done.values())) == 5


@pytest.mark.parametrize("name", ["Read", "Edit", "Bash", "WebSearch", "Skill", "mcp__a__b", "ToolSearch", "Agent"])
def test_every_kind_of_work_has_someone_doing_it(visit, name):
    page = visit([row(0, OPUS, tool("Agent"))], [[row(5, HAIKU, tool(name)), row(30, HAIKU, tool(name, error=True))]])
    assert page.evaluate("() => { for (let t = 0; t < show.total; t += .1) { show.seek(t); if (show.state(t).people.some(p => p.name === 'HAIKU 01' && p.doing)) return true; } return false; }")


def test_the_boss_comforts_and_celebrates_beside_the_right_person(visit):
    calls = [("Bash", {"command": "pytest"}), ("Edit", {"file_path": "a.py"}), ("Edit", {"file_path": "a.py"}), ("Bash", {"command": "pytest"})]
    near = visit(*busy_pair(calls, lambda i: {"error": i == 0})).evaluate("""() => { const seen = {}; for (let t = 0; t < show.total - 9; t += .05) {
      const [boss, mate] = show.state(t).people; if (mate && ['pat', 'cheer'].includes(boss.pose)) (seen[boss.pose] ||= []).push(Math.hypot(boss.x - mate.x, boss.y - mate.y)); } return seen; }""")
    assert set(near) == {"pat", "cheer"} and all(gap <= 27 for gaps in near.values() for gap in gaps)


@pytest.mark.parametrize("calls, sits", [(9, True), (0, False)])
def test_whoever_has_nothing_to_do_for_long_sits_down(visit, calls, sits):
    main = [row(0, OPUS, tool("Agent"), tool("Agent"))] + [row(9 + 30 * i, OPUS, tool("Read")) for i in range(calls)]
    poses = visit(main, [[row(3, HAIKU, tool("Grep"))], [row(3, SONNET, tool("Bash"))]]).evaluate(
        "() => { const all = new Set(); for (let t = 0; t < show.total; t += .2) show.state(t).people.forEach(p => all.add(p.name + p.pose)); return [...all]; }")
    assert ("HAIKU 01rest" in poses) is sits and "店長rest" not in poses


def test_the_house_stays_in_full_view(visit):
    page = visit(solo(12))
    assert page.evaluate("() => { const seen = new Set(), p = document.querySelector('#stage canvas').getContext('2d'); for (let t = 3; t < show.total - 9; t += .1) { show.seek(t); seen.add([...p.getImageData(400, 678, 480, 4).data].join()); } return seen.size; }") == 1


def started_by_another(first_sent, second_sent):
    """The first two sub agents were not started by a call of the lead that went well."""
    lead = [row(first_sent, OPUS, tool("Agent", error=True)), row(second_sent, OPUS, tool("Agent"))]
    return lead, [[row(begun + 4 * i, SONNET, tool(name), msg=f"n{begun}-{i}") for i, name in enumerate(["Read", "Bash", "Edit", "Bash"])] for begun in (6, 20, second_sent + 3)]


@pytest.mark.parametrize("first_sent, second_sent", [(0, 90), (2, 300)])
def test_nobody_works_before_arriving_however_they_were_started(visit, first_sent, second_sent):
    seen = visit(*started_by_another(first_sent, second_sent)).evaluate("""() => JOBS.map(j => { const p = show.state(j.t0 + .03).people.find(p => p.name === ACTORS[j.who].name); return Boolean(p && p.doing === j.deed); })""")
    assert seen and all(seen)


@pytest.mark.parametrize("sent", [90, 300])
def test_a_helper_who_was_there_first_does_not_wait_for_a_later_send(visit, sent):
    early = [{**row(20, SONNET), "message": {**row(20, SONNET)["message"], "content": []}}, row(sent + 40, SONNET, tool("Bash"))]
    main = [row(0, OPUS, tool("Read")), row(sent, OPUS, tool("Agent"))]
    seen = visit(main, [early]).evaluate("() => { const first = is => { for (let t = 0; t < show.total; t += .02) if (is(t)) return t; }; return [first(t => show.state(t).people.length > 1), first(t => secondAt(t) >= 20), JOBS.find(j => j.name === 'agent').t0]; }")
    assert abs(seen[0] - seen[1]) < .1 and seen[0] < seen[2]


@pytest.mark.parametrize("told", ["nothing", "an older success"])
def test_only_a_later_call_known_to_have_worked_repairs(visit, told):
    first = tool("Bash", command="pytest", error=True, took=60)
    second = tool("Bash", command="pytest", took=1)
    if told == "nothing":
        del second["result"]
    page = visit([row(0, OPUS, tool("Read")), row(10, OPUS, first), row(80 if told == "nothing" else 12, OPUS, second), row(100, OPUS, tool("Read"))])
    assert page.evaluate("show.state(show.total - 13).cracked")
    text = page.evaluate("() => { drawn.length = 0; for (let t = 3; t < show.total - 9; t += .2) show.seek(t); return drawn.join('|'); }")
    assert "失敗了" in text and "這次成功了" not in text


def test_a_call_nobody_heard_back_from_never_gets_a_tick(visit):
    silent = tool("Bash", command="pytest")
    del silent["result"]
    page = visit([row(0, OPUS, tool("Read")), row(30, OPUS, silent)])
    assert page.evaluate("""() => { const all = []; const real = ACTS.run; ACTS.run = (c, x, y, u, ...rest) => { all.push(u); return real(c, x, y, u, ...rest); };
      for (let t = 3; t < show.total - 9; t += .05) show.seek(t); return Math.max(...all); }""") < .86
    assert page.evaluate("show.state(show.total - 1).made") == 1


@pytest.mark.parametrize("make", [lambda: busy_pair([("Read", {}), ("Bash", {})], lambda i: {"error": i == 1}), lambda: slow_team(3), lambda: crowd(20), lambda: (solo(9), [])], ids=["last one fails", "3", "20", "solo"])
def test_everyone_is_gathered_when_the_boss_presses_the_button(visit, make):
    seen = visit(*make()).evaluate("() => { const all = show.state(CURTAIN - .5).people; return { floor: [...new Set(all.map(p => p.y))], boss: all[0].x, still: all.every(p => p.pose === 'wait') }; }")
    assert seen == {"floor": [230], "boss": 366, "still": True}


def test_two_calls_are_enough_for_a_crack_and_its_repair(visit):
    page = visit([row(0, OPUS, tool("Bash", command="pytest", error=True)), row(20, OPUS, tool("Bash", command="pytest"))])
    seen = page.evaluate("() => { const all = []; for (let t = 0; t < show.total - 9; t += .05) all.push(show.state(t).cracked); return all; }")
    assert True in seen and seen[-1] is False


def test_a_helper_that_did_nothing_sits_down_too(visit):
    idle = {**row(4, HAIKU), "message": {**row(4, HAIKU)["message"], "content": []}}
    page = visit([row(0, OPUS, tool("Agent"))] + [row(20 * i, OPUS, tool("Read")) for i in range(1, 9)], [[idle]])
    assert page.evaluate("show.state(show.total / 2).people.find(p => p.name === 'HAIKU 01').pose") == "rest"


def test_a_session_of_nothing_but_sending_helpers_still_fills_the_screen(visit):
    assert visit([row(9 * i, OPUS, tool("Agent")) for i in range(3)]).evaluate("show.state(show.total - 1).made") == 1


def test_the_office_has_no_tailor_and_no_baker(visit):
    names = visit([row(5 * i, OPUS, tool(name)) for i, name in enumerate(["Read", "Edit", "Bash", "WebSearch", "Agent", "Skill", "mcp__a__b", "ToolSearch"])]).evaluate("ACTORS.map(a => a.name)")
    assert len(set(names)) == 9 and not {"裁縫師", "烘焙師", "點心師"} & set(names)


TRUE_TO_TIME = {"3": lambda: crowd(3), "two shifts": two_shifts, "failing 6": lambda: slow_team(6), "36": lambda: team(36, "Edit"), "solo": lambda: (solo(40), [])}


@pytest.mark.parametrize("make", TRUE_TO_TIME.values(), ids=TRUE_TO_TIME)
def test_the_elapsed_time_never_runs_ahead_of_the_work(visit, make):
    seen = visit(*make()).evaluate("""() => { const ahead = []; let last = 0, back = 0; const stretch = new Map(JOBS.flatMap(j => j.calls.map(c => [c.id, j])));
      for (let t = 0; t < show.total; t += .1) { const { second } = tally(t); if (second < last) back++; last = second;
        const next = Math.min(...EVENTS.map(e => (stretch.get(e.id).t0 > t ? e.s : e.t > t ? e.e : Infinity)));
        if (second > next) ahead.push([+t.toFixed(1), second, next]); }
      return { ahead: ahead.slice(0, 2), back, end: tally(show.total).second === SHOW.realSeconds }; }""")
    assert seen == {"ahead": [], "back": 0, "end": True}


@pytest.mark.parametrize("make", TRUE_TO_TIME.values(), ids=TRUE_TO_TIME)
def test_nothing_is_told_before_what_had_ended_when_it_began(visit, make):
    assert visit(*make()).evaluate("""() => EVENTS.flatMap((told, i) => EVENTS.slice(i + 1).filter(later => told.s > later.e).map(later => [told.s, later.e])).slice(0, 3)""") == []


@pytest.mark.parametrize("make", [lambda: team(6, "Bash"), lambda: team(3, "Edit", took=9), two_shifts, lambda: crowd(3), lambda: (solo(40), [])], ids=["6 long", "3 long", "two shifts", "3", "solo"])
def test_there_is_hardly_a_moment_without_anybody_at_work(visit, make):
    longest = visit(*make()).evaluate("""() => { let quiet = 0, most = 0; for (let t = 3.3; t < WORK_END; t += .05) { quiet = show.state(t).people.some(p => p.doing || p.failing) ? 0 : quiet + .05; most = Math.max(most, quiet); } return most; }""")
    assert longest <= 3.1


@pytest.mark.parametrize("size, name", [(24, "ToolSearch"), (36, "mcp__a__b"), (60, "Edit"), (30, "Skill")])
def test_many_people_at_the_same_kind_of_work_each_have_a_place(visit, size, name):
    assert visit(*team(size, name)).evaluate("""() => { const shared = []; for (let t = 0; t < WORK_END; t += .5) { const taken = {};
      for (const p of show.state(t).people) if (p.doing) (taken[p.x + ' ' + p.y] ||= []).push(p.name);
      for (const names of Object.values(taken)) if (names.length > 1) shared.push([t, names]); } return shared.slice(0, 2); }""") == []


def in_turn(helpers, calls, pause, lead_calls):
    """The lead goes on writing at the machine where the helpers have just been."""
    main = [row(5 * k, OPUS, tool("Agent"), msg=f"send-{k}") for k in range(helpers)] + [row(60 + 25 * n, OPUS, tool(["Read", "Write"][n % 2]), msg=f"lead-{n}") for n in range(lead_calls)]
    return main, [[row(10 + 7 * k + pause * n, SONNET, tool(["WebSearch", "Write", "Bash"][(n + k) % 3]), msg=f"h{k}-{n}") for n in range(calls)] for k in range(helpers)]


@pytest.mark.parametrize("make", [lambda: in_turn(2, 5, 12, 6), lambda: in_turn(6, 6, 30, 12), lambda: in_turn(20, 5, 45, 8), lambda: in_turn(40, 4, 60, 8), lambda: slow_team(12), lambda: slow_team(20)], ids=["2", "6", "20", "40", "slow 12", "slow 20"])
def test_two_people_never_stand_or_rest_in_one_place(visit, make):
    assert visit(*make()).evaluate("""() => { const shared = []; for (let t = INTRO; t < GATHERED; t += .1) { const taken = {};
      for (const p of peopleAt(t)) if (p.pose !== 'walk' && p.pose !== 'lift' && Math.hypot(p.x - DOOR.x, p.y - DOOR.y) > 1) (taken[p.x + ' ' + p.y] ||= []).push(p.actor.name);
      for (const [place, names] of Object.entries(taken)) if (names.length > 1) shared.push([+t.toFixed(1), place, names]); } return shared.slice(0, 2); }""") == []


@pytest.mark.parametrize("second, told", [(0, "不到 1 秒"), (59, "59 秒"), (357, "6 分鐘"), (330, "6 分鐘"), (329, "5 分鐘"), (3590, "1 小時 0 分"), (5370, "1 小時 30 分")])
def test_a_length_is_told_in_the_nearest_minute(visit, second, told):
    page = visit([row(0, OPUS, tool("Read")), row(second, OPUS, tool("Bash"))])
    assert f"|{told}|歷時" in finale_text(page)
