import pytest

from conftest import HAIKU, OPUS, SONNET, crowd, finale_text, looks_of, row, solo, tool


def test_finale_shows_the_real_totals_of_a_team(play):
    lead = [row(0, OPUS, tool("Agent"), tool("Agent")), row(4000, OPUS, tool("Write", file_path="a.py", content="1\n2\n3"), tokens=(1000, 0, 500000, 7))]
    text = finale_text(play(lead, [row(2, HAIKU, tool("Read"))], [row(3, OPUS, tool("Bash", command="git log"))]))
    for shown in ("5|步驟", "2|AI 同事", "1 小時 7 分", "501,037 TOKEN", "寫入 3 行", "HAIKU ×1", "OPUS ×1", "第一份"):
        assert shown in text


def test_finale_of_a_solo_session_claims_no_sub_agents(play):
    text = finale_text(play([row(0, SONNET, tool("Read")), row(20, SONNET, tool("Bash", command="ls")), row(41, SONNET, tool("Bash", command="ls"))]))
    for shown in ("3|步驟", "2|種工具", "41 秒", "30 TOKEN"):
        assert shown in text
    assert not any(claimed in text for claimed in ("SONNET", "AI 同事", "失敗", "寫入 0"))


FIX = [row(0, OPUS, tool("Read", file_path="a.py")), row(4, OPUS, tool("Grep", pattern="x")), row(8, OPUS, tool("Read", file_path="b.py")),
       row(12, OPUS, tool("Edit", file_path="a.py", old_string="a", new_string="b")), row(16, OPUS, tool("Edit", file_path="a.py", old_string="a", new_string="b")),
       row(20, OPUS, tool("Bash", command="pytest", error=True)), row(24, OPUS, tool("Bash", command="pytest")), row(28, OPUS, tool("Bash", command="pytest")),
       row(32, OPUS, tool("Bash", command="git commit -m x")), row(36, OPUS, tool("Bash", command="git push"))]


def test_the_screen_tells_what_was_done_and_how_it_went(play):
    page = play(FIX)
    shown = page.evaluate("() => { const all = new Set(); for (let t = 3; t < CURTAIN; t += .1) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(text)); } return [...all]; }")
    assert {"讀取程式", "搜尋內容", "修改程式", "執行測試", "提交版本", "推送版本", "+1行", "失敗", "T03　失敗"} <= set(shown)
    assert {text for text in shown if "失敗了" in text or "成功了" in text} == {"執行指令　執行測試　失敗了！", "執行指令　執行測試　這次成功了！"}
    assert not any("█" in text and len(text) > 1 for text in shown)
    assert "讀取程式 2 次　修改程式 2 次　執行測試 3 次，其中 1 次失敗　提交版本 1 次" in finale_text(page)


def test_the_phase_follows_the_work(play):
    phases = play(FIX + [row(40 + 4 * i, OPUS, tool("Bash", command="git push")) for i in range(2)]).evaluate("() => { const all = []; for (let t = 3.01; t < CURTAIN; t += .1) all.push(show.state(t).phase); return all; }")
    order = [p for i, p in enumerate(phases) if not i or phases[i - 1] != p]
    assert [p for p in order if p] == ["摸清狀況", "動手修改", "測試驗證", "提交成果"]


def test_an_old_phase_goes_out_when_other_work_takes_over(play):
    page = play([row(i, OPUS, tool("Read")) for i in range(3)] + [row(5 + i, OPUS, tool("Bash", command="docker ps")) for i in range(20)], more=["--style", "room"])
    assert [page.evaluate("t => show.state(t).phase", t) for t in (4, 3 + 9.2)] == ["摸清狀況", None]


def test_a_session_of_unphased_work_has_no_phase(play):
    page = play([row(i, OPUS, tool("TodoWrite")) for i in range(4)])
    assert page.evaluate("show.state(9).phase") is None
    assert "4|步驟" in finale_text(page)


def test_everyone_carries_their_main_duty(play):
    subs = [[row(3 + i, HAIKU, tool("Bash", command="pytest")) for i in range(3)] + [row(9, HAIKU, tool("Read"))], [row(4, SONNET, tool("WebSearch"))]]
    assert play([row(0, OPUS, tool("Agent"))], *subs).evaluate("show.state(CURTAIN - .1).people.map(p => p.duty)") == [None, "執行測試", "搜尋網路"]


def test_the_pigeon_delivers_to_new_people_and_then_perches(play):
    lead, subs = crowd(3)
    page = play(lead, *subs)
    birds = page.evaluate("() => { const all = []; for (let t = 3; t < CURTAIN; t += .1) all.push(show.state(t).pigeon); return all; }")
    assert any(b["flying"] and b["letter"] for b in birds) and any(not b["flying"] for b in birds)
    last = page.evaluate("show.state(show.total - 1).pigeon")
    assert last["flying"] and not last["letter"]


# Taken from what is really drawn; the one step in which it turns round belongs to both ways.
FLIGHTS = """() => { const real = pigeon, beak = frame => PIGEON[frame].map(sprite => { const d = sprite.getContext('2d').getImageData(0, 0, 32, 32).data; let sum = 0, n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i] === 255 && d[i + 1] === 179 && d[i + 2] === 71) { sum += i / 4 % 32; n++; } return Math.sign(sum / n - 15.5); });
  const backwards = [], jumps = [], ways = new Set(); let now = null, before = null;
  pigeon = (c, x, y, frame, facing = 1, scale = 1) => { if (scale === 1) now = { x, looks: beak(frame)[facing > 0 ? 0 : 1] }; };
  for (let t = INTRO; t < show.total; t += .02) { now = null; show.seek(t); const dx = now && before ? now.x - before.x : 0;
    if (Math.abs(dx) > 25) jumps.push([t, dx]); else if (Math.abs(dx) > .05 && now.looks === before.looks) { ways.add(Math.sign(dx)); if (Math.sign(dx) !== now.looks) backwards.push([+t.toFixed(2), dx, now.looks]); }
    before = now; }
  pigeon = real; return { backwards: backwards.slice(0, 3), jumps, ways: ways.size }; }"""


@pytest.mark.parametrize("home", ["hacker", "house", "room"])
@pytest.mark.parametrize("size", [1, 6])
def test_the_pigeon_always_looks_where_it_flies(play, home, size):
    main, subs = crowd(size)
    assert play(main, *subs, more=["--style", home]).evaluate(FLIGHTS) == {"backwards": [], "jumps": [], "ways": 2}


@pytest.mark.parametrize("place", [(0, 344, 60, 16), (560, 352, 80, 8)])
def test_what_stands_still_never_shakes(play, place):
    assert looks_of(play(solo(8)), *place, finale=9) == 1


def test_a_moment_always_looks_the_same(play):
    page = play(solo(8))
    a, other, b = page.evaluate("[6, 12, 6].map(t => { show.seek(t); return show.snapshot(); })")
    assert a == b != other and a.startswith("data:image/jpeg")


@pytest.mark.parametrize("name", ["<img src=x onerror=alert(1)>", "夜" * 60])
def test_any_name_is_shown_as_plain_text(play, name):
    page = play(solo(3), name=name)
    shown = [text for text in finale_text(page).split("|") if text == name or text.endswith("…")]
    assert shown and name.startswith(shown[0].rstrip("…")) and len(shown[0]) >= 28
    assert page.locator("img").count() == 0


def test_shared_cursor_draws_for_later_shows(play):
    painted = play(solo(3)).evaluate("""() => { const el = canvas(120, 80), c = el.getContext('2d'); cursor(c, 5, 5, '#ff0000', 'A');
      return c.getImageData(9, 15, 1, 1).data.join() + '|' + c.getImageData(119, 79, 1, 1).data.join(); }""")
    assert painted == "255,0,0,255|0,0,0,0"


@pytest.mark.parametrize("style", ["hacker", "house", "room"])
@pytest.mark.parametrize("size, calls", [(2, 6), (18, 60)])
def test_the_facts_of_the_ending_stay_readable_and_failures_stay_in(play, style, size, calls):
    main, subs = crowd(size, calls)
    subs = [[*one, *(row(20 * i + 9 * k + 5, OPUS, tool("Bash", command=command, error=True), msg=f"f{i}-{k}") for k, command in enumerate(("pytest", "git commit -m x", "ls")))] for i, one in enumerate(subs)]
    page = play(main, *subs, more=["--style", style])
    sizes = page.evaluate("""() => { const own = CanvasRenderingContext2D.prototype.fillText, found = {};
      CanvasRenderingContext2D.prototype.fillText = function (text, ...at) { found[text] = parseFloat(this.font.match(/([\\d.]+)px/)[1]); return own.call(this, text, ...at); };
      show.seek(show.total - 2); CanvasRenderingContext2D.prototype.fillText = own; return found; }""")
    # The big screen behind the card of the hacker style writes in letters of a size of their own, below 8.
    facts = {text: px for text, px in sizes.items() if px > 8 and any(word in text for word in (" TOKEN", " ×", " 次"))}
    assert len(facts) == 3 and min(facts.values()) >= 14.9, facts
    assert any(f"失敗 {3 * size} 次" in text for text in facts)
