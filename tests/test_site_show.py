import base64
import io
import json
import pathlib
import re
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

from conftest import RECORD_TEXT, ROOT, data_in
from test_webpage import parts, source, states

SITES = ROOT / "examples" / "website"
SMALL = "<!DOCTYPE html><html><head><meta charset='utf-8'><title>x</title></head><body>{}</body></html>"
ONE_PART = """<meta name="viewport" content="width=device-width"><style>body { margin: 0; }
section { display: grid; grid-template-columns: 1fr 1fr; gap: 40px; padding: 60px; background: #fdf3e1; color: #33415c; }
h1 { font-size: 64px; color: #b3402a; }
p { margin: 20px 0 30px; font-size: 21px; }
.go { display: inline-block; padding: 14px 30px; background: #33415c; color: #fff; border-radius: 10px; }
svg { width: 100%; }</style>
<section><div><h1>小島郵局</h1>
<p>船一天來兩次，信都送得到。</p>
<a class="go">寄一封信</a></div>
<svg viewBox="0 0 400 300"><rect width="400" height="300" fill="#7fb8c9"/><path d="M60 220 L200 90 L340 220 Z" fill="#b3402a"/><circle cx="330" cy="60" r="28" fill="#f6b04a"/></svg></section>"""


@pytest.fixture(scope="module")
def make(tmp_path_factory):
    def run(*args, cwd=None):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "website.py"), *map(str, args)], cwd=cwd or tmp_path_factory.mktemp("show"),
                              capture_output=True, text=True, encoding="utf-8")
    return run


def opened(browser, path):
    problems, tab = [], browser.new_page(viewport={"width": 1280, "height": 720})
    tab.on("pageerror", lambda e: problems.append(str(e)))
    tab.on("console", lambda m: m.type == "error" and problems.append(m.text))
    tab.on("request", lambda r: r.url.startswith(("file:", "data:")) or problems.append(r.url))
    tab.add_init_script(RECORD_TEXT)
    tab.goto(path.as_uri())
    return tab, problems


@pytest.fixture(scope="module")
def page_at(tmp_path_factory):
    single = tmp_path_factory.mktemp("page") / "single.html"
    single.write_text(SMALL.format(ONE_PART), encoding="utf-8")
    return lambda name: single if name == "single" else SITES / f"{name}.html"


@pytest.fixture(scope="module", params=[("cafe", "tech"), ("cafe", "cozy"), ("launch", "tech"), ("launch", "cozy"), ("single", "tech")], ids="-".join)
def shown(request, make, browser, page_at):
    """One finished show, opened once: which page, its data, the browser tab."""
    name, style = request.param
    done = make(page_at(name), "--style", style)
    assert done.returncode == 0 and done.stderr == "", done.stderr
    path = pathlib.Path(done.stdout.strip())
    tab, problems = opened(browser, path)
    # The still parts of the editor are painted once and kept.
    tab.evaluate("show.seek(show.built - 1); window.painted = [...drawn]")
    yield name, data_in(path), tab
    tab.evaluate("for (let t = 0; t < show.total; t += .25) show.seek(t)")
    tab.close()
    assert problems == []


def stage(tab, t):
    tab.evaluate("t => show.seek(t)", t)
    data = tab.evaluate("document.querySelector('#stage canvas').toDataURL()")
    return Image.open(io.BytesIO(base64.b64decode(data.partition(",")[2]))).convert("RGB").resize((1280, 720), Image.BOX)


def real(browser, path, **screen):
    """The page itself, photographed whole by a browser that knows nothing of the show."""
    context = browser.new_context(**screen)
    tab = context.new_page()
    tab.goto(path.as_uri())
    tab.evaluate("document.fonts.ready")
    image = Image.open(io.BytesIO(tab.screenshot(full_page=True, animations="disabled"))).convert("RGB")
    context.close()
    return image


def steps_of(tab):
    steps = tab.evaluate("show.steps ?? []")
    assert steps, "the show is not told in steps"
    return steps


def preview(tab, t):
    """What the window beside the source shows, and how far down the page it stands."""
    x, y, w, h = window_of(tab)
    return stage(tab, t).crop((x + 2, y + 2, x + w - 4, y + h - 4)), tab.evaluate("t => show.state(t).scrolled", t)


def window_of(tab):
    return [tab.evaluate("side => show.window[side]", side) for side in "xywh"]


def window_on(tab, image, ground, top, wide=1280):
    """The same window on a picture of the page, which goes on in its ground colour past its end."""
    *_, w, h = window_of(tab)
    scale = w / wide
    canvas = Image.new("RGB", (wide, round(h / scale) + 4), ground)
    canvas.paste(image.crop((0, round(top), wide, min(image.height, round(top) + canvas.height))), (0, 0))
    return canvas.crop((round(2 / scale), round(2 / scale), round((w - 4) / scale), round((h - 4) / scale))).resize((w - 6, h - 6), Image.BOX)


@pytest.fixture
def bare(shown):
    """The show without its pointers and their marks."""
    *_, tab = shown
    tab.evaluate("window.dressed = [drawCrew, drawMarks]; drawCrew = drawMarks = () => {}")
    yield shown
    tab.evaluate("[drawCrew, drawMarks] = dressed")


def far(seen, true):
    return np.abs(np.asarray(seen, float) - np.asarray(true, float)).mean()


@pytest.mark.parametrize("which, screen", [("desktop", {"viewport": {"width": 1280, "height": 800}}),
                                           ("phone", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True})])
def test_both_screens_run_down_the_real_page(shown, browser, page_at, which, screen):
    name, data, tab = shown
    whole, box = real(browser, page_at(name), **screen), tab.evaluate(f"show.{which}")
    scale, places = box["w"] / whole.width, []
    for part in (.05, .5, .95):
        t = tab.evaluate("part => show.finished + part * (FINISH - show.finished)", part)
        top = tab.evaluate("([t, which]) => show.state(t)[which === 'phone' ? 'down' : 'top']", [t, which])
        # Mice may stand on the edges, so the middle of the screen is compared.
        x, y, w, h = box["x"] + box["w"] * .1, box["y"] + box["h"] * .15, box["w"] * .8, box["h"] * .7
        seen = stage(tab, t).crop([round(n) for n in (x, y, x + w, y + h)]).resize((64, 36), Image.BOX)
        true, wrong = (whole.crop([round(n) for n in (whole.width * .1, at, whole.width * .9, at + h / scale)]).resize((64, 36), Image.BOX) for at in (top + box["h"] * .15 / scale, (top + 900) % (whole.height - 700)))
        assert far(seen, true) < 9 and far(seen, true) < .5 * far(seen, wrong), (part, far(seen, true), far(seen, wrong))
        places.append(top)
    assert places[0] < 40 and places == sorted(places) and places[2] > .9 * (whole.height - box["h"] / scale)


def test_the_preview_after_every_step_is_the_page_as_the_browser_rendered_it(bare):
    """Coarsely, as edges of letters differ with the way a picture is made smaller. Where the window does not see a difference, none is asked for."""
    def apart(one, other):
        return far(*(image.resize((153, 156), Image.BOX) for image in (one, other)))

    _, data, tab = bare
    rendered = [(Image.new("RGB", (1280, 800), "white"), "#ffffff"), *((Image.fromarray(one.astype(np.uint8)), told["ground"]) for (*_, one), told in zip(states(data), data["states"]))]
    steps, seen_to_change = steps_of(tab), 0
    assert len(steps) == len(rendered) - 1
    for n, step in enumerate(steps, 1):
        seen, top = preview(tab, step["hit"] + .16)
        now, before = (apart(seen, window_on(tab, *one, top)) for one in (rendered[n], rendered[n - 1]))
        assert now < 1.5, (step["title"], now, before)
        if apart(window_on(tab, *rendered[n], top), window_on(tab, *rendered[n - 1], top)) > .2:
            seen_to_change += 1
            assert now < .7 * before, (step["title"], now, before)
    assert seen_to_change >= .8 * len(steps)


def test_a_step_lands_when_a_pointer_lets_go_at_its_part_or_its_lines(shown):
    _, data, tab = shown
    lead = {"markup": {"寫內容"}, "layout": {"拉版面"}, "look": {"上色"}, "pictures": {"放圖"}}
    for n, step in enumerate(steps_of(tab)):
        before, after = (tab.evaluate("t => ({ page: show.state(t).page, crew: show.crew(t) })", step["hit"] + by) for by in (-.02, .02))
        assert (before["page"], after["page"]) == (n, n + 1)
        still = {one["who"] for one in after["crew"] if one["pressed"]}
        let_go = [one for one in before["crew"] if one["pressed"] and one["who"] not in still and one["job"] in lead[step["stage"]]]
        assert let_go, step["title"]
        if step["stage"] == "markup":
            assert let_go[0]["place"] == "html"
            continue
        top, (left, up, w, _) = tab.evaluate("t => show.state(t).scrolled", step["hit"]), window_of(tab)
        x, y, wide, tall = (side * w / 1280 for side in data["states"][n]["boxes"][step["k"]])
        assert any(left + x - 12 <= one["x"] <= left + x + wide + 12 and up + y - top * w / 1280 - 12 <= one["y"] <= up + y - top * w / 1280 + tall + 12 for one in let_go), (step["title"], let_go)


def test_the_steps_are_the_states_of_the_page_in_order(shown):
    _, data, tab = shown
    steps = steps_of(tab)
    assert [(step["k"], step["stage"]) for step in steps] == [(one["part"], one["stage"]) for one in data["states"]]
    level = {"layout": 1, "look": 2}
    for step, told in zip(steps, data["states"]):
        part = parts(data)[step["k"]]
        fitting = sum(any(at == level.get(step["stage"]) for *_, at in data["rules"][i]) for i in part["rules"])
        count = {"markup": f"標記 {part['lines'][1] - part['lines'][0] + 1} 行", "pictures": f"圖片 {part['count']['pictures']} 張"}.get(step["stage"], "條規則" if fitting else "")
        assert count in step["title"] and (step["stage"] not in level or not fitting or f" {fitting} 條規則" in step["title"])
    listed = tab.evaluate("""() => show.steps.map(({ hit }) => { drawn.length = 0; show.seek(hit + .35); return [...drawn]; })""")
    assert all(step["title"] in words for step, words in zip(steps, listed))


def test_the_page_starts_empty_and_is_whole_before_it_goes_online(shown):
    _, data, tab = shown
    steps = steps_of(tab)
    facts = [tab.evaluate("t => show.state(t).facts", t) for t in [3, *(step["hit"] + .01 for step in steps)]]
    assert tab.evaluate("show.state(3).page") == 0 and tab.evaluate("show.state(show.built).page") == len(steps)
    for key in ("elements", "letters", "pictures"):
        counted = [one[key] for one in facts]
        assert counted == sorted(counted) and counted[0] == 0 and counted[-1] == data["total"][key]


def test_a_small_picture_of_the_whole_page_fills_up_beside_the_preview(bare, browser, page_at):
    name, _, tab = bare
    box = tab.evaluate("show.map ?? null")
    assert box, "there is no small picture of the whole page"
    whole = real(browser, page_at(name), viewport={"width": 1280, "height": 800}).resize((40, 40), Image.BOX)
    inner = [round(n) for n in (box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"])]
    left = [far(stage(tab, tab.evaluate(f"show.began + {share} * (show.built - show.began) + .01")).crop(inner).resize((40, 40), Image.BOX), whole) for share in (0, .35, .7, 1)]
    # Bare words on white may be as far from the finished page as nothing at all.
    assert left[1] < left[0] + 1 and left[0] > left[2] > left[3] and left[3] < 6, left


def test_the_editor_tells_the_truth_and_a_pointer_puts_the_page_online(shown):
    _, data, tab = shown
    told = tab.evaluate("Array.from({ length: 500 }, (_, i) => { const t = 3 + (show.finished - 3) * i / 500, { editor, goLive } = show.state(t); return { ...editor, pressed: show.crew(t).some(c => c.pressed && c.x > goLive.x && c.x < goLive.x + goLive.w && c.y > goLive.y) }; })")
    assert {name for w in told for name in w["unsaved"]} <= {"HTML", "CSS"} and any(w["unsaved"] for w in told) and told[-1]["unsaved"] == []
    assert [w["share"] for w in told] == sorted(w["share"] for w in told) and told[-1]["share"] == 1
    assert dict(told[-1]["counts"])["元素"] == data["total"]["elements"] and dict(told[-1]["counts"])["字"] == data["total"]["letters"]
    first = next(i for i, w in enumerate(told) if w["live"])
    assert any(w["pressed"] for w in told[first - 2:first + 3]) and told[first]["share"] == 1
    assert {"檔案", "編輯", "步驟", "HTML", "CSS", "即時預覽", "整頁", "◉ Go Live"} <= set(tab.evaluate("painted"))


# ---- The crew, sampled ten times a second from 1.5 s after the start of the build to 1.5 s before its end.
SAMPLED = """() => { const out = []; if (!show.crew) return Array.from({ length: 9 }, (_, i) => ({ t: i, crew: [] }));
    for (let i = 0, t; (t = show.began + 1.5 + i / 10) <= show.built - 1.5; i++) out.push({ t, crew: show.crew(t) }); return out; }"""


@pytest.fixture(scope="module")
def samples(shown):
    name, data, tab = shown
    out = tab.evaluate(SAMPLED)
    assert len(out) >= 9
    return name, data, tab, out


def test_the_show_is_quick(shown):
    name, data, tab = shown
    assert tab.evaluate("show.built - show.began") <= 24 and tab.evaluate("show.total") <= (50 if name == "single" else 45)
    assert tab.evaluate("show.narrow.t1 - show.built") <= 3 and tab.evaluate("show.total - show.online") <= 9


def test_many_pointers_with_many_jobs_work_in_many_places_at_any_moment(samples):
    name, data, _, out = samples
    least = 8 if len(parts(data)) >= 3 else 5
    assert name != "single" or len(parts(data)) == 1
    assert [(one["t"], len(one["crew"])) for one in out if len(one["crew"]) < least] == []
    assert [one["t"] for one in out if len({c["job"] for c in one["crew"]}) < 5] == []
    assert [one["t"] for one in out if len({c["place"] for c in one["crew"]}) < 4] == []


def test_every_pointer_at_work_stands_where_it_says(samples):
    _, _, tab, out = samples
    places = tab.evaluate("show.places ?? {}")
    off = [(one["t"], c) for one in out for c in one["crew"] if c["pressed"] and not c["carries"] and not (lambda p: p["x"] <= c["x"] <= p["x"] + p["w"] and p["y"] <= c["y"] <= p["y"] + p["h"])(places[c["place"]])]
    assert out[0]["crew"] and off == []


def test_no_two_pointers_do_the_same(samples):
    *_, out = samples
    twice = [(one["t"], c["job"], c["thing"]) for one in out for i, c in enumerate(one["crew"]) if (c["job"], c["thing"]) in [(d["job"], d["thing"]) for d in one["crew"][:i]]]
    assert out[0]["crew"] and twice == []


def tracks(out):
    """Where each pointer is at every sample, None while it is not in sight."""
    return {who: np.array([next(((c["x"], c["y"]) for c in one["crew"] if c["who"] == who), (np.nan, np.nan)) for one in out]) for who in {c["who"] for one in out for c in one["crew"]}}


def longest(flags):
    best = run = 0
    for one in flags:
        run = run + 1 if one else 0
        best = max(best, run)
    return best


def test_no_two_pointers_move_side_by_side(samples):
    *_, out = samples
    paths, bad = tracks(out), []
    names = sorted(paths)
    assert names
    for i, a in enumerate(names):
        for b in names[:i]:
            one, other = np.diff(paths[a], axis=0), np.diff(paths[b], axis=0)
            fast, near = np.hypot(*one.T), np.hypot(*(paths[a] - paths[b]).T)[1:] < 60
            alike = near & (fast > 1.5) & (np.hypot(*(one - other).T) < .35 * fast)
            if longest(alike) > 4:
                bad.append((a, b, longest(alike)))
    assert bad == []


def test_no_three_pointers_stand_in_a_row_at_even_distances(samples):
    """A row is something the eye can catch: three within reach of each other, the middle one within 6 points of the exact middle, for two samples on end."""
    *_, out = samples
    assert out[0]["crew"]
    before, rows = set(), []
    for one in out:
        now = set()
        for m in one["crew"]:
            for i, a in enumerate(one["crew"]):
                for b in one["crew"][:i]:
                    if m is not a and m is not b and np.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 420 and np.hypot((a["x"] + b["x"]) / 2 - m["x"], (a["y"] + b["y"]) / 2 - m["y"]) < 6:
                        now.add((m["who"], a["who"], b["who"]))
        rows += [(one["t"], *three) for three in now & before]
        before = now
    assert rows == []


def test_no_pointer_in_sight_rests(samples):
    *_, out = samples
    paths, resting = tracks(out), []
    assert paths
    for who, path in paths.items():
        for i in range(len(path) - 6):
            part = path[i:i + 7]
            if not np.isnan(part).any() and np.ptp(part, axis=0).max() < 3:
                resting.append((who, out[i]["t"], next(c["job"] for c in out[i]["crew"] if c["who"] == who)))
    assert resting == []


def test_the_preview_never_stands_still_for_long(samples, bare):
    """Without the pointers and their marks: what changes is the page itself, or how far down it is seen."""
    *_, tab, out = samples
    x, y, w, h = window_of(tab)
    moved = tab.evaluate("""([from, to, x, y, w, h]) => { const small = document.createElement('canvas'), c = small.getContext('2d', { willReadFrequently: true }), out = []; small.width = 306; small.height = 315; let before = null;
        for (let t = from; t <= to; t += .1) { show.seek(t); const el = document.querySelector('#stage canvas'), k = el.width / 1280; c.drawImage(el, x * k, y * k, w * k, h * k, 0, 0, 306, 315);
            const now = c.getImageData(0, 0, 306, 315).data; if (before && now.some((one, i) => Math.abs(one - before[i]) > 12)) out.push(t); before = now; } return out; }""", [out[0]["t"], out[-1]["t"], x, y, w, h])
    ends = [out[0]["t"], *moved, out[-1]["t"]]
    assert len(moved) > 3 and max((b - a, a) for a, b in zip(ends, ends[1:])) <= (1.4, 0)


def whole_words(css):
    """The colours of a style as they are written, none cut short."""
    return set(re.findall(r"#[0-9a-f]+\b|var\([^)]*\)|(?:rgb|hsl)a?\([^)]*\)|\b[a-z]+\b", css))


def test_what_is_carried_and_measured_is_the_page_s_own(samples):
    _, data, tab, out = samples
    colours, sizes = set(), set()
    own = [[" ".join(text for _, text, _ in data["rules"][i]) for i in part["rules"]] for part in parts(data)]
    every = " ".join(text for rule in data["rules"] for _, text, _ in rule)
    for c in (c for one in out for c in one["crew"] if c["pressed"]):
        if c["job"] in ("上色", "收色票"):
            assert c["carries"]["said"] in whole_words(every), c
            if c["carries"]["said"].startswith("var("):
                assert f"{c['carries']['said'][4:-1]}: {c['carries']['colour']}" in every
            else:
                assert c["carries"]["said"] == c["carries"]["colour"]
        if c["job"] == "上色":
            colours.add(c["carries"]["colour"])
            assert any(c["carries"]["said"] in whole_words(rule) for rule in own[int(c["thing"].split()[-1])])
        if c["job"] == "量間距":
            state = data["states"][tab.evaluate("t => show.state(t).page", next(one["t"] for one in out if c in one["crew"])) - 1]
            rooms = [(kind, side) for told in data["states"] if told["part"] == c["size"]["part"] for kind, *box in told["room"] for side in box[2:]]
            boxes = [("part", side) for box in [state["boxes"][c["size"]["part"]]] for side in box[2:]]
            assert (c["size"]["kind"], c["size"]["px"]) in rooms + boxes, c
            sizes.add((c["size"]["kind"], c["size"]["px"]))
    many = min(3, len({one["part"] for one in data["states"] if one["stage"] == "look"}))
    assert len(colours) >= many and len(sizes) >= 3
    drawn, strange, notes = tab.evaluate("""() => { const all = new Set(), strange = [], recent = []; let notes = 0; for (let t = show.began; t < show.built; t += .1) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(text));
        recent.push(show.crew(t).filter(c => c.size).map(c => `${c.size.px} px`)); const told = drawn.filter(text => /^\\d+ px$/.test(text)), known = ['1280 px', ...recent.slice(-9).flat()]; notes += told.length - 1; strange.push(...told.filter(text => !known.includes(text))); } return [[...all], strange, notes]; }""")
    assert strange == [] and notes >= 10 and colours <= set(drawn)


def test_the_edges_that_things_are_aligned_to_are_true(samples):
    _, data, tab, out = samples
    edges = {"x": set(), "y": set()}
    for told in data["states"]:
        for x, y, w, h in filter(None, told["boxes"]):
            edges["x"] |= {x, x + w}
            edges["y"] |= {y, y + h}
        edges["x"] |= {side for _, x, _, w, _ in told["room"] for side in (x, x + w)}
    edges["x"] |= {side for part in parts(data) for x, _, w, _ in part["shots"] for side in (x, x + w)}
    things = {c["thing"] for one in out for c in one["crew"] if c["job"] == "對齊"}
    assert len(things) >= 3 and all(int(at) in edges[side] for side, at in map(str.split, things))
    drawn = tab.evaluate("() => { drawn.length = 0; for (let t = show.began + 1.5; t < show.built - 1.5; t += .1) show.seek(t); return [...new Set(drawn)].filter(text => /^[xy] \\d+$/.test(text)); }")
    assert len(drawn) >= 3 and all(int(at) in edges[side] for side, at in map(str.split, drawn))


def test_every_picture_is_carried_by_a_pointer_of_its_own(shown):
    _, data, tab = shown
    carried = tab.evaluate("() => { const out = {}; for (let t = show.began; t < show.built; t += .05) show.crew(t).filter(c => c.pressed && c.job === '放圖').forEach(c => (out[c.thing] ??= []).push([c.who, t, c.x, c.y])); return out; }")
    pictured = sum(len(parts(data)[one["part"]]["shots"]) for one in data["states"] if one["stage"] == "pictures")
    assert len(carried) == pictured
    assert all(len({who for who, *_ in path}) == 1 for path in carried.values())
    ends = [round(path[-1][1], 2) for path in carried.values()]
    assert len(set(ends)) == len(ends)


def test_name_tags_stay_clear_of_the_status_bar_and_the_headline(samples, browser, page_at):
    name, _, tab, out = samples
    other = browser.new_page(viewport={"width": 1280, "height": 800})
    other.goto(page_at(name).as_uri())
    head = other.evaluate("() => { const range = document.createRange(); range.selectNodeContents(document.querySelector('h1')); const { x, y, width, height } = range.getBoundingClientRect(); return [x, y, width, height]; }")
    other.close()
    left, up, w, _ = window_of(tab)
    looks = next(step["hit"] for step in steps_of(tab) if parts(data := samples[1])[step["k"]]["kind"] in ("title", "part") and step["stage"] == "look")
    covered = {c["who"]: [False] * len(out) for one in out for c in one["crew"]}
    for i, one in enumerate(out):
        top = tab.evaluate("t => show.state(t).scrolled", one["t"])
        x, y, wide, tall = left + head[0] * w / 1280, up + (head[1] - top) * w / 1280, head[2] * w / 1280, head[3] * w / 1280
        for c in one["crew"]:
            tag = c["tag"]
            assert 0 <= tag["x"] and tag["x"] + tag["w"] <= 1280 and 30 <= tag["y"] and tag["y"] + tag["h"] <= 696, (one["t"], c)
            covered[c["who"]][i] = one["t"] > looks and tag["x"] < x + wide and tag["x"] + tag["w"] > x and tag["y"] < y + tall and tag["y"] + tag["h"] > y
    jobs = {c["who"]: c["job"] for one in out for c in one["crew"]}
    assert covered and [(jobs[who], longest(flags)) for who, flags in covered.items() if longest(flags) > 5] == []
    assert data["states"]


def test_one_pointer_tries_the_narrow_screen_while_others_check_things(shown):
    tab = shown[-1]
    crews = [tab.evaluate("t => show.crew(t)", float(t)) for t in np.linspace(tab.evaluate("show.narrow.t0") + .3, tab.evaluate("show.narrow.t1") - .1, 12)]
    assert [sorted({c["job"] for c in crew}) for crew in crews if sum(c["job"] == "試寬度" for c in crew) != 1 or len({c["job"] for c in crew}) < 3] == []


def test_the_page_is_tried_at_the_width_of_a_phone_and_answers_with_its_own_layout(shown, browser, page_at):
    name, data, tab = shown
    narrow = tab.evaluate("show.narrow ?? null")
    assert narrow, "no narrow screen is tried"
    widths = [tab.evaluate("t => show.state(t).preview.wide", float(t)) for t in np.linspace(narrow["t0"] - .1, narrow["t1"], 30)]
    assert widths[0] == 1280 and widths[-1] == 390 and widths == sorted(widths, reverse=True) and len(set(widths)) > 15
    box = tab.evaluate("t => show.state(t).preview", narrow["t1"])
    whole, edge = real(browser, page_at(name), viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True), 1 / box["scale"]
    end = min(box["h"], whole.height / edge) - 4
    seen = stage(tab, narrow["t1"]).crop([round(n) for n in (box["x"] + 22, box["y"] + 4, box["x"] + box["w"] - 22, box["y"] + end)]).resize((64, 100), Image.BOX)
    true = whole.crop([round(n) for n in (22 * edge, 4 * edge, 390 - 22 * edge, end * edge)]).resize((64, 100), Image.BOX)
    assert far(seen, true) < 4
    tab.evaluate("t => { drawn.length = 0; show.seek(t); }", narrow["t1"])
    assert "390 px" in tab.evaluate("drawn") and (not data["phone"]["rules"] or any(f"{data['phone']['rules']} 條規則" in text for text in tab.evaluate("drawn")))


def test_the_pigeon_is_never_sent_sideways(shown):
    places = shown[-1].evaluate("""() => { const out = new Set(), own = LOOK.pigeon; LOOK.pigeon = (v, t, told) => { out.add(told.bird[0]); return own.call(LOOK, v, t, told); };
        for (let t = 0; t < show.total; t += .25) show.seek(t); LOOK.pigeon = own; return [...out]; }""")
    assert len(places) == 1


def test_the_source_and_the_ending_are_the_page_s_own(shown, page_at):
    name, data, tab = shown
    said, frames = map(set, tab.evaluate("""() => { const all = new Set(), frames = new Set(); for (let t = 0; t < show.total; t += t > show.began && t < show.built ? .02 : .1) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(text)); frames.add(drawn.join('').replace(/\\s/g, '')); } return [[...all], [...frames]]; }"""))
    written = "\n".join(frames)
    lines = page_at(name).read_text(encoding="utf-8").splitlines()
    assert all(f"<{text[1:].split()[0].rstrip('>').split('>')[0]}" in lines[line - 1] for line, text in source(data) if text.startswith("<") and text[1] != "/")
    # A long line runs over several rows, so its beginning is looked for.
    assert all("".join(text.split())[:60] in written for _, text in source(data))
    assert [text for part in parts(data) for i in part["rules"] for _, text, _ in data["rules"][i] if "".join(text.split())[:40].rstrip(";") not in written] == []
    total, size = data["total"], page_at(name).stat().st_size
    assert {f"{total['sections']} 個區塊　{len(lines)} 行程式碼", f"{total['elements']:,}", "元素"} <= said
    assert any(f"{total['letters']:,} 個字" in one and f"{max(1, round(size / 1024))} KB" in one for one in said) and any(f"{total['rules']} 條樣式規則" in one for one in said)
    assert ("1 處個資已模糊" in "".join(said)) == (name == "cafe") and "0900-000-000" not in written + json.dumps(source(data))


def test_the_same_moment_always_looks_the_same(shown):
    tab = shown[-1]
    first = [stage(tab, t).tobytes() for t in (6, 14, 24)]
    assert [stage(tab, t).tobytes() for t in (24, 14, 6)] == first[::-1]


@pytest.mark.parametrize("body", ["<h1>只有一句話</h1>", "".join(f"<div style='border:1px solid;margin:4px'><p>第 {n} 段</p></div>" for n in range(420)), "<div style='height:1200px;background:#246'></div>"])
def test_very_small_and_very_large_pages_play_through(make, browser, tmp_path, body):
    (tmp_path / "p.html").write_text(SMALL.format(body), encoding="utf-8")
    done = make(tmp_path / "p.html", cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    path = pathlib.Path(done.stdout.strip())
    tab, problems = opened(browser, path)
    finite = tab.evaluate("""() => { for (let t = 0; t < show.total; t += .3) { show.seek(t); if (!show.crew(t).every(one => Number.isFinite(one.x) && Number.isFinite(one.y))) return t; } return true; }""")
    data = data_in(path)
    assert finite is True and 14 < tab.evaluate("show.total") <= 50 and tab.evaluate("show.built - show.began") <= 24 and 1 <= len(parts(data)) <= 8
    assert tab.evaluate("show.state(show.built).page") == len(data["states"])
    tab.close()
    assert problems == []


TALL = "".join(f"<section style='height:700px;border:1px solid'><h2>第 {n} 章</h2><p>內文 {n}</p></section>" for n in range(13))
GROUND = "<section style='height:600px;background:linear-gradient(#a33,#a33),url(data:image/gif;base64,R0lGODlhAQABAAAAACw=)'><h1 style='color:#fff;font-size:120px'>大標題</h1><p style='color:#fff;font-size:60px'>一段話</p></section>"


def test_every_step_of_a_tall_page_is_in_the_window_when_it_lands(make, browser, tmp_path):
    (tmp_path / "p.html").write_text(SMALL.format(TALL), encoding="utf-8")
    path = pathlib.Path(make(tmp_path / "p.html", cwd=tmp_path).stdout.strip())
    tab, problems = opened(browser, path)
    data, high = data_in(path), window_of(tab)[3] * 1280 / window_of(tab)[2]
    for step, told in zip(steps_of(tab), data["states"]):
        _, y, _, h = told["boxes"][step["k"]]
        top = tab.evaluate("t => show.state(t).scrolled", step["hit"])
        assert min(y + h, top + high) - max(y, top) >= .7 * min(h, high), step["title"]
    assert data["page"]["h"] > 9000 and max(tab.evaluate("t => show.state(t).scrolled", step["hit"]) for step in steps_of(tab)) + high >= data["page"]["h"] - 40
    assert problems == [] and tab.evaluate("show.total") <= 50
    tab.close()


def test_no_word_shows_before_its_part_is_written(make, browser, tmp_path):
    (tmp_path / "p.html").write_text(SMALL.format(GROUND), encoding="utf-8")
    tab, problems = opened(browser, pathlib.Path(make(tmp_path / "p.html", cwd=tmp_path).stdout.strip()))
    steps = steps_of(tab)
    tab.evaluate("drawCrew = drawMarks = () => {}")
    before, after = (np.asarray(preview(tab, t)[0], float) for t in (steps[0]["hit"] - .02, steps[-1]["hit"] + .3))
    assert np.ptp(before) == 0 and np.ptp(after) > 200 and problems == []
    tab.close()


def test_a_page_built_by_a_script_is_shown_honestly(make, browser, tmp_path):
    """Its parts and stages are rendered like any other's; lines and rules that no file holds are not made up, and the user is told. The page and its frame count with the first part."""
    script = "<div id='root'></div><script>const css = document.createElement('style'); css.textContent = 'section { padding: 60px; background: #cde }'; document.head.append(css); document.getElementById('root').innerHTML = '<header>頭</header>' + '<section><h2>段</h2><p>話</p></section>'.repeat(3);</script>"
    (tmp_path / "p.html").write_text(SMALL.format(script), encoding="utf-8")
    done = make(tmp_path / "p.html", cwd=tmp_path)
    assert done.returncode == 0 and "個區塊的原始碼（檔案裡找不到對應的標記）" in done.stderr and "由程式加上的樣式規則" in done.stderr
    tab, problems = opened(browser, pathlib.Path(done.stdout.strip()))
    steps = steps_of(tab)
    assert {"markup", "layout", "look"} == {step["stage"] for step in steps}
    assert all("行" not in step["title"] and "條規則" not in step["title"] for step in steps) and steps[0]["title"] == "頁首　標記 3 個元素"
    typed = tab.evaluate("() => { const jobs = new Set(); for (let t = show.began; t < show.built; t += .1) show.crew(t).forEach(c => jobs.add(c.job)); return [...jobs]; }")
    assert typed and not {"寫內容", "寫排版", "寫樣式", "上色", "校對"} & set(typed) and "拉版面" in typed and problems == []
    tab.close()


def test_the_words_to_hide_and_what_is_missing_reach_the_user(make, tmp_path):
    (tmp_path / "p.html").write_text(SMALL.format("<h1>星河計畫</h1><img src='gone.png' width='50' height='50'>"), encoding="utf-8")
    done = make("p.html", "--hide", "星河", cwd=tmp_path)
    assert done.returncode == 0 and "1 張讀不到的圖片" in done.stderr
    text = pathlib.Path(tmp_path, done.stdout.strip()).read_text(encoding="utf-8")
    assert "星河" not in text and "••計畫" in text and str(tmp_path.name) not in text and "gone.png" not in text


def test_a_second_run_leaves_the_first_page_alone(make, tmp_path):
    first, second = (make(SITES / "launch.html", "--name", "x-1", cwd=tmp_path).stdout.strip() for _ in range(2))
    assert first != second and pathlib.Path(first).read_bytes() == pathlib.Path(second).read_bytes()


def test_a_file_that_is_no_page_is_refused_without_a_trace(make, tmp_path):
    done = make("gone.html", cwd=tmp_path)
    assert done.returncode != 0 and "找不到檔案：gone.html" in done.stderr and "Traceback" not in done.stderr and list(tmp_path.iterdir()) == []


DENSE = "<style>td{border:1px solid;width:26px}</style><table>" + "".join("<tr>" + "".join(f"<td>{r * c % 97}</td>" for c in range(9)) + "</tr>" for r in range(40)) + "</table>" + "<p style='margin-top:900px'>結尾</p>" * 6
LINKS = "<div style='width:1100px'>" + "".join(f"<a style='display:inline-block;width:70px;height:20px'>項{n}</a>" for n in range(340)) + "</div>"


def test_a_dense_page_is_still_told_in_whole_parts(make, browser, tmp_path):
    (tmp_path / "p.html").write_text(SMALL.format(DENSE + LINKS), encoding="utf-8")
    path = pathlib.Path(make(tmp_path / "p.html", "--style", "cozy", cwd=tmp_path).stdout.strip())
    tab, problems = opened(browser, path)
    data = data_in(path)
    assert data["total"]["elements"] > 700 and len(steps_of(tab)) <= 32 and problems == []
    assert all(len(crew) >= (8 if len(parts(data)) >= 3 else 5) for crew in (one["crew"] for one in tab.evaluate(SAMPLED)))
    tab.close()


def test_a_colour_with_a_name_is_followed_to_what_it_is_and_a_doubtful_one_is_left_out(make, browser, tmp_path):
    body = """<style>:root { --blue: #2563eb; --main: var(--blue); --mark: #dd1111; } header { background: var(--main); color: white; padding: 40px; }
.hot { --mark: #11aa11; } section { padding: 40px; border-top: 3px solid var(--main); } section h2 { color: var(--mark); }</style>
<header><h1>店</h1></header><section><h2>一</h2></section><section class="hot"><h2>二</h2></section>"""
    (tmp_path / "p.html").write_text(SMALL.format(body), encoding="utf-8")
    tab, problems = opened(browser, pathlib.Path(make(tmp_path / "p.html", cwd=tmp_path).stdout.strip()))
    named = tab.evaluate("['header { background: var(--main); }', 'h2 { color: var(--mark); }', 'h2 { color: var(--none); }', 'h2 { color: #dd1111; }'].map(text => coloursIn(text).map(one => one.colour))")
    tab.close()
    assert named == [["#2563eb"], [], [], ["#dd1111"]] and problems == []


def test_the_small_picture_of_a_very_tall_page_keeps_its_frames_to_itself(make, browser, tmp_path):
    (tmp_path / "p.html").write_text(SMALL.format("<header><h1>頂</h1></header>" + "<section><h2>章</h2><p style='height:9000px'>長</p></section>" * 3 + "<footer>底</footer>"), encoding="utf-8")
    tab, problems = opened(browser, pathlib.Path(make(tmp_path / "p.html", cwd=tmp_path).stdout.strip()))
    low = tab.evaluate("""() => { const away = []; for (let t = show.began; t < show.built; t += .1) show.crew(t).filter(one => one.place === 'map' && one.pressed).forEach(one => away.push(one.y)); return [Math.max(...away), MAP.y + MAP.h]; }""")
    tab.close()
    assert low[0] <= low[1] + 4 and problems == []


def typed_of(said, pieces):
    """Whether this is each piece of a line in its order, as far as each of them is typed."""
    if not said:
        return True
    return bool(pieces) and any(said[:n] == pieces[0][:n] and typed_of(said[n:], pieces[1:]) for n in range(min(len(said), len(pieces[0])), -1, -1))


def test_the_lines_in_the_panes_are_the_page_s_own_with_their_numbers(shown):
    """Read from what is drawn: every row with a number is the beginning of that line of the file, as far as it is typed; in the styles, of its pieces."""
    _, data, tab = shown
    views = tab.evaluate("show.views ?? []")
    assert views, "there are no panes with lines"
    frames = tab.evaluate("""() => Array.from({ length: 60 }, (_, i) => { const spots = [], fill = CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText = function (text, x, y) { spots.push([text, x, y]); return fill.call(this, text, x, y); };
        const crew = [drawCrew, drawMarks]; drawCrew = drawMarks = () => {}; show.seek(show.began + (show.built - show.began) * (i + 1) / 60); [drawCrew, drawMarks] = crew; CanvasRenderingContext2D.prototype.fillText = fill; return spots; })""")
    plain = lambda text: "".join(text.split())  # noqa: E731
    markup, styles, rows, at_once = {}, {}, 0, 0
    for line, text in source(data):
        markup.setdefault(line, []).append(plain(text))
    for rule in data["rules"]:
        for line in {line for line, *_ in rule}:
            styles.setdefault(line, []).append([plain(text) for at, text, _ in rule if at == line])
    for spots in frames:
        filled = 0
        for view in views:
            drawn = {}
            for text, x, y in spots:
                if view["x"] <= x < view["x"] + view["w"] and view["y"] <= y < view["y"] + view["h"]:
                    drawn.setdefault(round(y, 1), []).append((x, text))
            filled += bool(drawn)
            for (x, number), *said in map(sorted, drawn.values()):
                # A row without a number goes on with the line above.
                if x != 26 or not said:
                    continue
                rows, said = rows + 1, plain("".join(text for _, text in said))
                if view["kind"] == "html":
                    assert any(text.startswith(said) for text in markup[int(number)]), (number, said)
                else:
                    assert any(typed_of(said, pieces) for pieces in styles[int(number)]), (number, said)
        at_once = max(at_once, filled)
    assert rows > (60 if len(parts(data)) < 3 else 400) and at_once == min(4, 2 + len(parts(data)))


@pytest.mark.parametrize("width", [1366, 1536])
def test_a_moment_looks_the_same_at_every_size_whatever_came_before(make, browser, width):
    path = pathlib.Path(make(SITES / "cafe.html", "--style", "cozy").stdout.strip())
    tab = browser.new_page(viewport={"width": width, "height": width * 9 // 16})
    tab.goto(path.as_uri())
    one, other = (tab.evaluate("before => { show.seek(before); show.seek(9.3); return document.querySelector('#stage canvas').toDataURL(); }", before) for before in (6, 13))
    tab.close()
    assert one == other


@pytest.mark.parametrize("many, cut", [(20, False), (140, True)])
def test_a_page_too_long_to_show_says_that_it_counts_the_first_part(make, tmp_path, browser, many, cut):
    blocks = "\n".join(f"<section><h2>第 {n} 段</h2><p style='height:90px'>內容</p></section>" for n in range(many))
    (tmp_path / "long.html").write_text(f"<!DOCTYPE html><html><body>\n{blocks}\n</body></html>", encoding="utf-8")
    done = make(tmp_path / "long.html")
    tab, problems = opened(browser, pathlib.Path(done.stdout.strip()))
    first, last = (" ".join(map(str, tab.evaluate("t => { drawn.length = 0; show.seek(t); return drawn; }", t))) for t in (1.6, tab.evaluate("show.total - 1.5")))
    tab.close()
    assert problems == [] and ("前段" in first) == ("前段區塊" in last) == ("只算前段" in last) == ("以下的頁面" in done.stderr) == cut
