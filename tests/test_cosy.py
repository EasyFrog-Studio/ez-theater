import pytest

from conftest import HAIKU, OPUS, SONNET, crowd, finale_text, label_clashes, looks_of, row, shared_chairs, solo, together, tool, walk_through

TITLES = {"house": "貓咪的共享辦公室", "room": "貓店長的陽光客廳"}
CROWDS = {"solo": lambda: (solo(), []), "3": lambda: crowd(3, 25), "14": lambda: crowd(14), "35": lambda: crowd(35), "40 at once": lambda: together(40)}
EVERY_KIND = ["Read", "Edit", "Bash", "WebSearch", "Agent", "Skill", "mcp__a__b", "ToolSearch"]
WRITTEN = "t => { drawn.length = 0; show.seek(t); return drawn; }"
ALL_MOMENTS = "() => { const all = new Set(); for (let t = 0; t < show.total; t += .1) { drawn.length = 0; show.seek(t); drawn.forEach(x => all.add(x)); } return [...all]; }"

each_home = pytest.mark.parametrize("home", TITLES)
each_crowd = pytest.mark.parametrize("make", CROWDS.values(), ids=CROWDS)


@pytest.fixture
def visit(play):
    return lambda home, main, subs=(), light=None, **more: play(main, *subs, more=["--style", home, *(["--light", light] if light else [])], **more)


@each_home
def test_the_finale_shows_the_real_totals(visit, home):
    lead = [row(0, OPUS, tool("Agent"), tool("Agent")), row(9, OPUS, tool("Bash", command="pytest", error=True)),
            row(4000, OPUS, tool("Write", file_path="a.py", content="1\n2\n3"), tokens=(1000, 0, 500000, 7))]
    text = finale_text(visit(home, lead, [[row(2, HAIKU, tool("Read"))], [row(3, OPUS, tool("Bash", command="git log"))]]))
    for shown in ("大家一起完成了", "6|步驟", "2|AI 同事", "1 小時 7 分", "501,047 TOKEN", "寫入 3 行", "失敗 1 次", "HAIKU ×1", "OPUS ×1", "第一份"):
        assert shown in text
    assert "測試驗證" not in text and "TOKEN" not in text.split("|") and "・" not in text


@each_home
def test_a_solo_session_claims_no_sub_agents(visit, home):
    page = visit(home, [row(0, SONNET, tool("Read")), row(20, SONNET, tool("Bash", command="ls")), row(41, SONNET, tool("Bash", command="ls"))])
    text = finale_text(page)
    for shown in ("3|步驟", "2|種工具", "41 秒", "30 TOKEN"):
        assert shown in text
    assert not any(claimed in text for claimed in ("SONNET", "AI 同事", "失敗", "寫入"))
    assert TITLES[home] in page.evaluate(WRITTEN, 1) and page.title() == TITLES[home]


@each_home
def test_a_failure_is_told_at_once_with_who_and_what(visit, home):
    page = visit(home, [row(0, OPUS, tool("Agent"))], [[row(3 + i, HAIKU, tool("Bash", command="pytest", error=i == 6)) for i in range(12)]])
    fell = page.evaluate("EVENTS.find(e => e.failed).t")
    before, after = [page.evaluate(WRITTEN, fell + shift) for shift in (-.05, .02)]
    assert "HAIKU 01　執行測試　失敗了！" in after and "執行測試 失敗" in after
    assert not any("失敗了" in text or "執行測試 失敗" in text for text in before)


def test_the_room_identifies_claude_and_openai_during_mixed_work(visit):
    main = [row(0, OPUS, tool("Agent"), tool("Agent"), tool("Agent")), row(60, OPUS, tool("Read"))]
    subs = [[row(4, "gpt-6.2-sol", tool("Bash", command="pytest", error=True))],
            [row(12, "gpt-5.4", tool("Read"))], [row(20, SONNET, tool("Read"))]]
    page = visit("room", main, subs)
    written = page.evaluate(ALL_MOMENTS)
    assert "Claude 店長" in written
    assert any("CODEX 01" in text and "GPT-6.2 Sol" in text and "失敗了！" in text for text in written)
    assert any("GPT 02" in text and "GPT-5.4" in text for text in written)
    assert "SONNET 03" in written
    assert all(name in finale_text(page) for name in ("3|AI 同事", "CODEX ×1", "GPT ×1", "SONNET ×1", "失敗 1 次"))


@each_home
def test_someone_looks_like_failing_only_right_after_it_happened(visit, home):
    main = [row(0, OPUS, tool("Read")), row(70, OPUS, tool("WebSearch", error=True)), row(75, OPUS, tool("Read"))]
    page = visit(home, main, [[row(1 + 5 * i, SONNET, tool("Bash", command="pytest", error=i == 8)) for i in range(12)]])
    failed = page.evaluate("EVENTS.filter(e => e.failed).map(e => [ACTORS[e.who].name, e.t])")
    seen = page.evaluate("() => { const all = []; for (let t = 0; t < show.total; t += .05) for (const p of show.state(t).people) if (p.failing) all.push([p.name, t]); return all; }")
    assert {name for name, _ in seen} == {"店長", "SONNET 01"} == {name for name, _ in failed}
    assert all(any(name == who and 0 <= t - at <= 4 for who, at in failed) for name, t in seen)


@pytest.mark.parametrize("home", ["room"])
def test_what_happens_at_a_station_fades_away(visit, home):
    left = visit(home, solo(3)).evaluate("""() => KINDS.flatMap((_, kind) => [0, 1].map(failed => { const c = canvas(200, 200).getContext('2d');
      const strongest = t => { c.clearRect(0, 0, 200, 200); playEvent(c, { t: 0, kind, failed, second: 5 }, 100, 120, t);
        return Math.max(...c.getImageData(0, 0, 200, 200).data.filter((_, i) => i % 4 === 3)); };
      return [strongest(.7), strongest(1.48)]; }))""")
    assert len(left) == 16 and all(during > 200 and after < 40 for during, after in left)


@each_home
def test_without_failures_nothing_is_said_to_fail(visit, home):
    written = visit(home, solo(10)).evaluate(ALL_MOMENTS)
    assert {text.rpartition("　")[2] for text in written if "失敗" in text} == {"失敗"}


@each_home
@pytest.mark.parametrize("light", ["day", "dusk", "night"])
def test_every_kind_of_work_plays_done_and_failed(visit, home, light):
    main = [row(6 * i + 3 * failed, OPUS, tool(name, error=bool(failed))) for i, name in enumerate(EVERY_KIND) for failed in (0, 1)]
    written = set(visit(home, main, [[row(1, SONNET, tool("Read"))]], light=light).evaluate(ALL_MOMENTS))
    assert {"讀檔", "改檔", "指令", "上網", "同事", "技能", "外部", "其他"} <= written
    assert sum("失敗了" in text for text in written) == 8


@pytest.mark.parametrize("home", ["room"])
@each_crowd
def test_nobody_walks_through_a_desk(visit, home, make):
    page = visit(home, *make())
    assert {"command"} < set(page.evaluate("show.obstacles.map(r => r.owner)"))
    assert walk_through(page) == []


@each_home
@pytest.mark.parametrize("make", [lambda: crowd(3, 25), lambda: crowd(14), lambda: crowd(35), lambda: together(28, 1)], ids=["3", "14", "35", "rush"])
def test_nothing_written_in_the_scene_covers_anything_else_written(visit, home, make):
    seen = label_clashes(visit(home, *make()))
    assert seen["hits"] == [] and seen["most"] >= {"house": 3, "room": 9}[home]


@pytest.mark.parametrize("home", ["room"])
@pytest.mark.parametrize("size, gap", [(29, 0), (57, 0), (35, 1)])
def test_people_who_overlap_never_share_a_chair(visit, home, size, gap):
    page = visit(home, *together(size, gap))
    assert shared_chairs(page) == []
    assert f"{size}|AI 同事" in finale_text(page)


@pytest.mark.parametrize("home", ["room"])
def test_everyone_works_at_a_station_and_at_a_desk(visit, home):
    reached = visit(home, *crowd(14)).evaluate("""() => { const seen = {}; for (let t = 0; t < show.total; t += .1)
      for (const p of show.state(t).people) { const s = seen[p.name] ||= {}; if (p.working) s.station = 1; if (p.seated) s.seat = 1; } return seen; }""")
    assert len(reached) == 15 and all(seen == {"station": 1, "seat": 1} for name, seen in reached.items() if name != "店長")


@pytest.mark.parametrize("home, names", [("room", "繪本牆 縫紉桌 小烤箱 望遠鏡窗 魔法櫃 電話桌 點心車")])
def test_every_place_to_work_shows_its_name(visit, home, names):
    written = visit(home, solo(3)).evaluate(WRITTEN, 3.01)
    assert {text.split("・")[0] for text in written if "・" in text} == set(names.split())


@each_home
def test_the_pigeon_brings_letters_and_leaves_the_finale_to_the_card(visit, home):
    page = visit(home, *crowd(3))
    birds = page.evaluate("() => { const all = []; for (let t = 3; t < show.total - 6.6; t += .1) all.push(show.state(t).pigeon); return all; }")
    assert any(b["flying"] and b["letter"] for b in birds) and any(not b["flying"] for b in birds)
    assert page.evaluate("show.state(show.total - 1).pigeon") is None


@each_home
def test_the_light_can_be_switched_and_changes_only_the_look(visit, home):
    page = visit(home, solo(8), light="dusk")
    look = "() => { show.seek(6); return show.snapshot(); }"
    pressed = "[...document.querySelectorAll('button')].filter(b => b.ariaPressed === 'true').map(b => b.textContent)"
    seen, told = {}, page.evaluate("JSON.stringify(show.state(6))")
    for name in ("傍晚", "深夜", "白天", "傍晚"):
        assert page.evaluate(pressed) == [name]
        assert seen.setdefault(name, page.evaluate(look)) == page.evaluate(look)
        assert page.evaluate("JSON.stringify(show.state(6))") == told
        page.keyboard.press("l")
    assert len(set(seen.values())) == 3
    for keys in ("Control+l", "Meta+l"):
        page.keyboard.press(keys)
        assert page.evaluate(pressed) == ["深夜"]
    page.mouse.move(300, 300)
    page.get_by_role("button", name="白天").click()
    assert page.evaluate(pressed) == ["白天"] and page.evaluate("show.snapshot()") == seen["白天"]


@pytest.mark.parametrize("home, place", [("house", (0, 332, 120, 26)), ("house", (612, 338, 26, 20)), ("room", (200, 285, 80, 30)), ("room", (380, 300, 70, 25))])
def test_what_stands_still_never_shakes(visit, home, place):
    assert looks_of(visit(home, solo(8)), *place, finale={"house": 8.1, "room": 6.6}[home]) == 1


@pytest.mark.parametrize("home", ["room"])
def test_the_light_at_a_station_never_jumps(visit, home):
    jump = visit(home, *crowd(3, 25)).evaluate("""() => { let most = 0; for (let t = 3; t < show.total - 6.5; t += 1 / 30)
      KINDS.forEach((_, kind) => { most = Math.max(most, Math.abs(show.state(t).lamps[kind] - show.state(t - 1 / 30).lamps[kind])); }); return most; }""")
    assert 0 < jump < .2


@each_home
def test_day_is_the_light_when_none_is_named(visit, home):
    plain, named = [visit(home, solo(4), light=light).evaluate("() => { show.seek(6); return show.snapshot(); }") for light in (None, "day")]
    assert plain == named


@each_home
@pytest.mark.parametrize("name", ["<img src=x onerror=alert(1)>", "夜" * 60])
def test_any_name_is_shown_as_plain_text(visit, home, name):
    page = visit(home, solo(3), name=name)
    shown = [text for text in finale_text(page).split("|") if text == name or text.endswith("…")]
    assert shown and name.startswith(shown[0].rstrip("…")) and len(shown[0]) >= 28
    assert page.locator("img").count() == 0
