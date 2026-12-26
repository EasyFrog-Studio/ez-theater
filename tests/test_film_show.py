import base64
import collections
import io
import itertools
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse
import urllib.request

import numpy as np
import pytest
from PIL import Image

from conftest import RECORD_TEXT, ROOT, data_in
from test_cutlist import cafe, draft, item

sys.path.insert(0, str(ROOT / "scripts"))
from video import find_ffmpeg  # noqa: E402

FILM, SHOWN = ROOT / "examples" / "film", pathlib.Path(__file__).parent / "shown"
CLIPS = sorted(FILM.glob("clip*.mp4"))
FILES = {"cafe": ("--clips", *CLIPS, "--sounds", FILM / "music.m4a", FILM / "rain.m4a", "--subtitles", FILM / "cafe.srt"), "short": ()}


@pytest.fixture(scope="module")
def make(tmp_path_factory):
    def run(*args, cwd=None):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "film.py"), *map(str, args)], cwd=cwd or tmp_path_factory.mktemp("show"),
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


@pytest.fixture(scope="module", params=[(name, style) for name in FILES for style in ("tech", "cozy")], ids="-".join)
def shown(request, make, browser):
    """One finished page, opened once: its data, the edit the film was really made with, and the browser tab."""
    name, style = request.param
    done = make(FILM / f"{name}.mp4", *FILES[name], "--style", style)
    assert done.returncode == 0, done.stderr
    path = pathlib.Path(done.stdout.strip())
    tab, problems = opened(browser, path)
    yield name, data_in(path), json.loads((SHOWN / f"{name}.json").read_text(encoding="utf-8")), tab
    tab.evaluate("for (let t = 0; t < show.total; t += .25) show.seek(t)")
    tab.close()
    assert problems == []


def frame_of(film, second, w, h):
    raw = subprocess.run([find_ffmpeg(), "-loglevel", "error", "-ss", str(second), "-i", str(film), "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(float)


def test_the_monitor_plays_the_real_film_from_its_first_to_its_last_shot(shown):
    name, data, edit, tab = shown
    for start, end, *_ in edit:
        middle = (start + end) / 2
        told, picture = tab.evaluate("""second => { let t = show.finished; while (show.state(t).second < second) t += .01; show.seek(t);
            return [show.state(t).second, document.querySelector('#stage canvas').toDataURL()]; }""", middle)
        assert told == pytest.approx(middle, abs=.05)
        box = tab.evaluate("show.monitor")
        seen = Image.open(io.BytesIO(base64.b64decode(picture.partition(",")[2]))).convert("RGB").crop([round(n) for n in (box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"])])
        w, h = (32, 18) if box["w"] > box["h"] else (18, 32)
        near = [np.abs(np.asarray(seen.resize((w, h), Image.BOX), float) - frame_of(FILM / f"{name}.mp4", max(0, middle + shift), w, h)).mean() for shift in (-.1, 0, .1)]
        assert min(near) < 9, (start, near)
    assert tab.evaluate("show.state(show.total - 6).second") == pytest.approx(data["film"]["seconds"], abs=.05)


def test_every_shot_lands_on_the_timeline_where_the_film_was_really_cut(shown):
    _, data, edit, tab = shown
    landed = tab.evaluate("show.state(show.finished).landed")
    total, left, width = edit[-1][1], landed[0][0], sum(w for _, w in landed)
    missed = {round(start, 2) for start, *_ in edit} - {round(min((s for s, *_ in edit), key=lambda s: abs(s - (x - left) / width * total)), 2) for x, _ in landed}
    assert all(min(abs((x - left) / width * total - start) for start, *_ in edit) < .06 for x, _ in landed) and missed == set()
    counts = tab.evaluate("[show.open, ...show.steps.filter(one => one.kind === 'join' || one.kind === 'blade').map(one => one.t1).sort((a, b) => a - b), show.finished].map(t => show.state(t).landed.length)")
    assert counts[0] == 0 and counts == sorted(counts) and counts[-1] == len(edit) and len(set(counts)) > 5


def clock(second):
    return f"{int(second // 60)}:{second % 60:04.1f}"


TOLD = """from => { const all = new Set(); for (let t = from; t < show.total; t += .05) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(text)); } return [...all]; }"""


def clocks(second):
    """How a measured time may be told: a frame early or late."""
    return [clock(max(0, second) + slip) for slip in (0, -.04, .04)]


def scenes(edit):
    """The shots of a clip that follow each other in the film: [(clip, [(number, at, seconds in the clip, from, rate)])]; `at` before any speed is changed."""
    out, at = [], 0
    for n, (start, end, clip, first, rate) in enumerate(edit, 1):
        if not out or out[-1][0] != clip:
            out.append((clip, []))
        out[-1][1].append((n, at, (end - start) * rate, first, rate))
        at += (end - start) * rate
    return out


def steps_of(edit):
    """The operations an editor needs to cut the café film from its clips, in their order, each as (kind, all ways to tell it)."""
    out = [("import", ["匯入 9 段素材　共 1:30.0"])]
    for number, (_, shots) in enumerate(scenes(edit), 1):
        name, ranges = f"素材 {number}", [[f"{a} 到 {b}" for a in clocks(first) for b in clocks(first + long)] for *_, long, first, _ in shots]
        told = [f"{name}　取 {one}" for one in ranges[0]]
        for more in ranges[1:]:
            told = [f"{one}、{other}" for one in told for other in more]
        left = 10 - sum(long for *_, long, _, _ in shots)
        out += [("lay", [f"{name}　整段放上時間軸　長 0:10.0"]), ("mark", told), ("blade", [f"{name}　在入點、出點切 {2 * len(shots)} 刀"]), ("drop", [f"{name}　刪掉沒用到的 {left + slip:.1f} 秒，留下的靠攏" for slip in (0, -.1, .1)])]
    out.append(("zoom", [f"放大時間軸，留下的共 {one}" for one in clocks(29)]))
    for _, shots in scenes(edit):
        first, last = shots[0][0], shots[-1][0]
        which = f"第 {first} 到 {last} 個" if len(shots) > 2 else f"第 {'、'.join(str(n) for n, *_ in shots)} 個"
        out.append(("join", [f"{which}鏡頭　{sum(long for _, _, long, _, _ in shots) + slip:.2f} 秒　接到 {at}" for slip in (0, -.04, .04) for at in clocks(shots[0][1])]))
    return out


def test_the_operations_are_an_editors_and_tell_the_edit_the_film_was_made_with(shown):
    name, data, edit, tab = shown
    steps = tab.evaluate("show.steps")
    if name == "cafe":
        wanted, titles = steps_of(edit), {}
        for kind, told in wanted:
            fits = [step for step in steps if step["kind"] == kind and step["title"] in told]
            assert len(fits) == 1, (told[0], [step["title"] for step in steps if step["kind"] == kind])
            titles[fits[0]["title"]] = fits[0]
        rest = [step["title"] for step in steps if step["title"] not in titles]
        assert len(titles) == len(wanted) and [title[:4] for title in rest].count("聲音 1") == 1
        sounds, tuned, spoken = [title for title in rest if title.startswith("聲音")], [title for title in rest if title.startswith(("第", "16"))], [title for title in rest if title.startswith("字幕")]
        assert sounds[0].startswith("聲音 1　鋪在 0:00.0 到 ") and sounds[1].startswith("聲音 2　鋪在 0:1") and tuned == ["第 7 個鏡頭　調成 2 倍速　4.00 秒 → 2.00 秒", f"16 個切點裡，有 {len(data['beats'])} 個正好落在聲音的重音上"]
        assert spoken == [f"字幕　{cue['text']}" for cue in data["subtitles"]] and len(sounds + tuned + spoken) == len(rest)
    else:
        picture = [step for step in steps if step["kind"] != "sound"]
        assert [step["kind"] for step in picture] == ["import", "lay", "find", *["blade"] * 8] and len(steps) == 12 and picture[2]["title"] == "由畫面變化推算出 8 個切點"
        for n, (step, (at, *_)) in enumerate(zip(picture[3:], edit[1:]), 1):
            assert step["title"] in [f"第 {n} 個切點　切在 {one}" for one in clocks(at)], step["title"]


def of_kind(steps, *kinds):
    return [step for step in steps if step["kind"] in kinds]


def test_an_operation_starts_when_what_it_needs_is_there_and_others_go_on_beside_it(shown):
    """Imported before laid down, laid before marked, marked before cut, cut before joined, joined before its speed or its subtitle is touched."""
    name, data, edit, tab = shown
    steps = tab.evaluate("show.steps")
    begins, ends = (lambda kind: [step["a"] for step in of_kind(steps, kind)]), (lambda kind: [step["t1"] for step in of_kind(steps, kind)])
    landed = lambda kind: [step["land"] for step in of_kind(steps, kind)]
    before = lambda first, then: all(a <= b + 1e-6 for a, b in zip(first, then, strict=True))
    seen = [tab.evaluate("name => { for (let t = show.open; ; t += .02) { drawn.length = 0; show.seek(t); if (drawn.includes(name) && t > SOURCES.find(one => one.name === name).landed - .03) return t; } }", one) for one in (["整支影片"] if name == "short" else [f"素材 {n}" for n in range(1, 10)])]
    assert before(seen, [at + .03 for at in begins("lay")])
    if name == "cafe":
        assert before(landed("lay"), begins("mark")) and before(ends("mark"), begins("blade")) and before(ends("blade"), begins("drop")) and before(ends("drop"), begins("join"))
        # A speed pushes all that is behind it, so it waits for the last shot; a subtitle waits for its shots at their own times.
        (speed,), (beat,) = of_kind(steps, "speed"), of_kind(steps, "beat")
        assert max(landed("join")) <= speed["a"] and max(ends("sound") + [speed["t1"] - .8]) <= beat["a"]
        for cue, begin in zip(data["subtitles"], begins("caption"), strict=True):
            under = [n for n, (at, *_) in enumerate(edit) if at < cue["end"]]
            assert tab.evaluate("t => show.state(t).facts.shots", begin) > max(under) and (max(under) < 6 or begin > speed["a"] + .5), cue
    else:
        assert landed("lay")[0] <= begins("find")[0] and all(tab.evaluate("([n, t]) => shots[n].marked <= t", [n, at]) for n, at in enumerate(begins("blade"), 1))
    several = [sum(step["t0"] <= t < step["t1"] for step in steps) for t in np.arange(steps[0]["t0"], max(step["t1"] for step in steps), .1)]
    assert np.mean(np.array(several) > 1) > .34 and min(several) > 0


def test_clips_that_wait_for_the_blade_never_lie_on_each_other(shown):
    """A clip laid down while the one before it is still whole lies behind it, and moves up when the unused parts are gone."""
    tab = shown[-1]
    lying = tab.evaluate("""() => {
      const paint = clipStrip, turn = drawTurn, out = [];
      let at, who;
      clipStrip = (v, skin, box, ...rest) => { if (ROWS.raw && box.y === ROWS.raw.y) out.push([at, who, box.x, box.x + box.w]); return paint(v, skin, box, ...rest); };
      drawTurn = (v, one, t) => { who = turns.indexOf(one); turn(v, one, t); who = null; };
      for (at = show.open; at < show.worked; at += .1) show.seek(at);
      clipStrip = paint; drawTurn = turn;
      return out.filter(([, who]) => who !== null);
    }""")
    together = [(a, b) for a, b in itertools.combinations(lying, 2) if a[0] == b[0] and a[1] < b[1]]
    assert bool(together) == (shown[0] == "cafe")
    assert not [pair for pair in together if pair[0][3] > pair[1][2] + .6]


def test_the_status_line_names_the_operation_that_started_last(shown):
    tab = shown[-1]
    steps = tab.evaluate("show.steps")
    assert all(a["t0"] < b["t0"] and step["until"] - step["t0"] > .3 for a, b, step in zip(steps, steps[1:], steps))
    for step in steps:
        for part in (.2, .8):
            t = step["t0"] + part * (step["until"] - step["t0"])
            line = tab.evaluate("t => show.state(t).line", t)
            assert line == step["title"] and any(text[:12] == line[:12] for text in drawn_at(tab, t)), (t, line)


def test_what_moves_is_a_whole_clip_or_a_stated_part_of_one(shown):
    """A clip comes in whole; only what lies outside its in and out points falls away; the kept parts move whole, as long as they are."""
    name, data, _, tab = shown
    axis, moments = tab.evaluate("show.axis"), tab.evaluate("""() => { const out = []; for (let t = 0; t < show.total; t += .04) { const { moving, span } = show.state(t); if (moving.length) out.push({ t, moving, span }); } return out; }""")
    kinds = {}
    for moment in moments:
        for one in moment["moving"]:
            kinds.setdefault(one["kind"], set()).add(one["what"])
            long = one["to"] - one["from"]
            assert one["box"]["w"] == pytest.approx(long / moment["span"] * axis["w"], rel=.02, abs=.6), (moment["t"], one)
            if name == "short":
                assert (one["what"], one["from"], long) == ("clip", 0, data["film"]["seconds"])
                continue
            clip = data["clips"][one["clip"]]
            used, ends = [shot for shot in data["shots"] if shot["clip"] == one["clip"]], [0, *(end for part in clip["used"] for end in part), clip["seconds"]]
            if one["what"] == "clip":
                assert (one["from"], one["to"]) == (0, clip["seconds"])
            elif one["what"] == "shot":
                assert any((one["from"], one["to"]) == pytest.approx((shot["from"], shot["from"] + (shot["end"] - shot["at"]) * shot["rate"]), abs=.002) for shot in used)
            else:
                assert any((one["from"], one["to"]) == pytest.approx(gap, abs=.06) for gap in zip(ends[::2], ends[1::2]))
    assert kinds == ({"lay": {"clip"}, "drop": {"unused", "shot"}, "join": {"shot"}} if name == "cafe" else {"lay": {"clip"}})


def test_in_and_out_points_and_the_blade_are_where_they_were_measured(shown):
    name, data, _, tab = shown
    if name == "short":
        return
    for clip, end in enumerate(tab.evaluate("show.steps.filter(one => one.kind === 'mark').map(one => one.until - .02)")):
        state = tab.evaluate("t => show.state(t)", end)
        measured = sorted([shot["from"], shot["from"] + (shot["end"] - shot["at"]) * shot["rate"]] for shot in data["shots"] if shot["clip"] == clip)
        assert state["preview"]["name"] == f"素材 {clip + 1}" and [n for part in state["preview"]["points"] for n in part] == pytest.approx([n for part in measured for n in part], abs=.002)
        cuts = [n for part in measured for n in part if 0 < n < 10]
        assert tab.evaluate("clip => turns[clip].cuts.map(at => at - turns[clip].before)", clip) == pytest.approx(cuts, abs=.002)
        # Just above the clip, below the hooks of its brackets, a coloured line stands at every point and none over what is not used.
        before, y, accent = tab.evaluate("([clip, t]) => [turns[clip].before + shiftOf(turns[clip], t), ROWS.raw.y, THEME.accent]", [clip, end])
        colour, places = [int(accent[i:i + 2], 16) for i in (1, 3, 5)], tab.evaluate("([seconds, t]) => seconds.map(at => xOf(at, show.state(t).span))", [[before + n for n in (*cuts, cuts[0] / 2)], end])
        # The playhead or somebody of the crew may stand over a point.
        tab.evaluate("() => { window.unhidden = [EDITOR.playhead, drawPointers, drawNotes]; EDITOR.playhead = drawPointers = drawNotes = () => {}; }")
        near = [np.abs(cropped(tab, end, x - 2, y - 2, 4, 1.5) - colour).sum(2).min() for x in places]
        tab.evaluate("() => { [EDITOR.playhead, drawPointers, drawNotes] = unhidden; }")
        assert max(near[:-1]) < 90 < near[-1], (clip, near)


CROP = """({ t, box: [x, y, w, h] }) => { show.seek(t); const from = document.querySelector('#stage canvas'), c = document.createElement('canvas'), k = from.width / 1280;
    c.width = 32; c.height = 18; c.getContext('2d').drawImage(from, x * k, y * k, w * k, h * k, 0, 0, 32, 18); return c.toDataURL(); }"""


def cropped(tab, t, *box):
    data = tab.evaluate(CROP, {"t": t, "box": box})
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(data.partition(",")[2]))).convert("RGB"), float)


def test_the_timeline_shows_every_shot_with_its_own_picture_and_the_real_sound(shown):
    name, data, edit, tab = shown
    ready = tab.evaluate("show.joined")
    x, y, w, h = (tab.evaluate("show.axis")[key] for key in "xywh")
    # A note may stand on a picture for a moment.
    tab.evaluate("() => { window.notesKept = drawNotes; drawNotes = () => {}; }")
    for start, end, *_ in edit:
        left, wide = x + w * start / edit[-1][1], w * (end - start) / edit[-1][1]
        seen = cropped(tab, ready, left + 2, y + 2, wide - 4, h - 8).mean((0, 1))
        film = data["film"]["w"] / data["film"]["h"]
        # A shot is a row of pictures as wide as fits, each showing its middle.
        kept = min(1, wide / max(1, round(wide / (h * film))) / h / film)
        side = round(16 * (1 - kept))
        real = np.mean([frame_of(FILM / f"{name}.mp4", start + (end - start) * part, 32, 18)[:, side:32 - side].mean((0, 1)) for part in (.2, .5, .8)], 0)
        assert np.abs(seen - real).mean() < 45, (start, seen, real)
    tab.evaluate("() => { drawNotes = window.notesKept; }")
    boxes, lanes = tab.evaluate("show.tracks"), []
    for t in (tab.evaluate("show.open"), ready):
        tab.evaluate("t => show.seek(t)", t)
        lanes.append(Image.open(io.BytesIO(base64.b64decode(tab.evaluate("document.querySelector('#stage canvas').toDataURL()").partition(",")[2]))).convert("RGB").resize((1280, 720), Image.BOX))
    assert len(boxes) == len(data["tracks"])
    for track, box in zip(data["tracks"], boxes):
        empty, full = (np.asarray(lane.crop([round(n) for n in (box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"])]).resize((150, round(box["h"])), Image.BOX), float) for lane in lanes)
        colour = np.array([int(box["wave"][i:i + 2], 16) for i in (1, 3, 5)])
        high, before = ((np.abs(lane - colour).sum(2) < 160).sum(0) for lane in (full, empty))
        sounding = np.flatnonzero(track["wave"])
        level = np.repeat(track["wave"][sounding[0]:sounding[-1] + 1], 150).reshape(150, -1).mean(1)
        # A sound lies where it is heard, and nowhere else.
        assert (box["x"] - x) / w == pytest.approx(sounding[0] / 600, abs=.002) and box["w"] / w == pytest.approx((sounding[-1] + 1 - sounding[0]) / 600, abs=.002)
        assert before.max() == 0 and np.abs(full - empty).sum(2).mean() > 60
        assert np.corrcoef(level, high)[0, 1] > .8 if level.max() > .5 else high[level >= np.quantile(level, .7)].mean() > high[level <= np.quantile(level, .3)].mean() + .5


def test_the_counts_only_grow_and_end_at_the_real_totals(shown):
    """The length follows the film as it stands: it is shorter once a shot is played faster."""
    name, data, edit, tab = shown
    facts = tab.evaluate("Array.from({ length: 400 }, (_, i) => show.state(show.total * i / 399).facts)")
    for key, total in (("shots", len(edit)), ("subtitles", len(data["subtitles"]))):
        values = [f[key] for f in facts]
        assert values == sorted(values) and values[0] == 0 and values[-1] == total
    lengths = list(dict.fromkeys(round(f["seconds"], 1) for f in facts))
    true = [0, *(round(sum(long for _, shots in scenes(edit)[:n] for _, _, long, _, _ in shots), 1) for n in range(1, 10)), 27] if name == "cafe" else [0, round(edit[-1][1], 1)]
    assert lengths == pytest.approx(true, abs=.11)


def test_the_ending_tells_what_is_measured_and_what_is_a_guess(shown):
    name, data, edit, tab = shown
    said = " ".join(tab.evaluate("() => { drawn.length = 0; show.seek(show.total - 2); return [...drawn]; }"))
    assert f" {len(edit)} 鏡頭 " in said and f"最短的鏡頭 {min(b - a for a, b, *_ in edit):.1f} 秒" in said
    assert ("推算" in said) == (name == "short") and (" 9 素材 " in said) == ("素材共 1 分 30 秒" in said) == ("7 句字幕" in said) == ("2 條聲音" in said) == (name == "cafe")


HANDS = """() => { let jump = 0, idle = 0, longest = 0, rest = 0, most = 0, before = null; const since = [], loose = [];
    for (let t = 0; t < show.total; t += .02) { const { mice, held, playing } = show.state(t);
        rest = mice.some(c => c.pressed) || t < show.open || playing || t > show.total - 5.8 ? 0 : rest + .02; longest = Math.max(longest, rest); most = Math.max(most, mice.filter(c => c.pressed).length);
        mice.forEach((c, i) => { if (c.pressed || c.seen < .05) since[i] = t; idle = Math.max(idle, t - (since[i] ??= t));
            if (before && c.seen && before[i].seen) jump = Math.max(jump, Math.hypot(c.x - before[i].x, c.y - before[i].y));
            if (c.pressed && !held.some(b => c.x > b.x - 9 && c.x < b.x + b.w + 9 && c.y > b.y - 9 && c.y < b.y + b.h + 9)) loose.push([t, c.x, c.y]); });
        before = mice; }
    return { jump, idle, longest, most, loose }; }"""


def test_every_pointer_in_sight_has_hold_of_what_is_worked_on(shown):
    """At work its tip lies on what is lit, moved or pressed; before and after that it is gone within half a second, and none jumps. Work never rests longer than 1.5 seconds."""
    hands = shown[-1].evaluate(HANDS)
    assert hands["loose"][:3] == [] and hands["idle"] < .5 and hands["longest"] < 1.5 and hands["jump"] < 110 and hands["most"] >= 9
    assert all(not mouse["seen"] for t in ("1.5", "show.finished + 3") for mouse in shown[-1].evaluate(f"show.state({t}).mice"))


def test_every_clip_and_every_shot_is_carried_by_one_pointer(shown):
    """The tip of one pointer lies on it all the way; no two have hold of the same."""
    name, _, edit, tab = shown
    carried = tab.evaluate("""() => { const out = []; for (const s of show.steps.filter(one => one.kind === 'lay' || one.kind === 'join')) for (const u of [.1, .5, .9]) { const t = s.a + u * (s.land - s.a);
        out.push([s.title, s.kind, t, show.state(t).moving.filter(one => one.kind === s.kind).map(one => one.box), show.crew(t).filter(c => c.pressed)]); } return out; }""")
    assert len(carried) == (54 if name == "cafe" else 3)
    for title, kind, t, boxes, crew in carried:
        left, right, top, foot = min(b["x"] for b in boxes), max(b["x"] + b["w"] for b in boxes), min(b["y"] for b in boxes), max(b["y"] + b["h"] for b in boxes)
        holding = [c for c in crew if c["job"] == {"lay": "放素材", "join": "接鏡頭"}[kind] and left <= c["x"] <= right and top - 1 <= c["y"] <= foot + 1]
        assert len(holding) == 1, (title, t, holding)


def test_every_frame_depends_only_on_its_time_and_the_loop_closes(shown):
    tab = shown[-1]
    shots = tab.evaluate("""() => { const el = document.querySelector('#stage canvas'), shot = t => { show.seek(t); return el.toDataURL(); }, n = show.total;
        return [shot(n * .55), shot(n * .9), shot(n * .55), shot(0), shot(n)]; }""")
    assert shots[0] == shots[2] != shots[1] and shots[3] == shots[4]
    assert 25 < tab.evaluate("show.total") < 75


def small_film(path, *shots, sound=False, size="320x180"):
    """A film of moving test pictures: (ffmpeg source, seconds) for every shot."""
    pictures = [part for source, seconds in shots for part in ("-f", "lavfi", "-t", str(seconds), "-i", f"{source}=s={size}:r=20")]
    noise = ["-f", "lavfi", "-i", f"sine=f=300:d={sum(s for _, s in shots)}", "-c:a", "aac"] if sound else []
    joined = "".join(f"[{i}:v]format=yuv420p,setsar=1[p{i}];" for i in range(len(shots))) + "".join(f"[p{i}]" for i in range(len(shots))) + f"concat=n={len(shots)}[v]"
    subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", *pictures, *noise[:4], "-filter_complex", joined, "-map", "[v]",
                    *(["-map", f"{len(shots)}:a", *noise[4:]] if sound else []), "-c:v", "libx264", "-preset", "ultrafast", str(path)], check=True)
    return path


KINDS = ("testsrc", "mandelbrot", "smptebars", "rgbtestsrc", "testsrc2", "yuvtestsrc")
SHAPES = {"one long shot": ([("testsrc2", 4)], False, "320x180"), "a hundred cuts": ([(KINDS[i % 6], .4) for i in range(100)], True, "320x180"),
          "very wide": ([("testsrc", 2), ("smptebars", 2)], True, "640x160"), "square and short": ([("mandelbrot", 1.2)], False, "200x200")}


@pytest.mark.parametrize("style", ["tech", "cozy"])
@pytest.mark.parametrize("name", SHAPES)
def test_films_of_other_shapes_play_to_the_end(make, tmp_path, browser, name, style):
    shots, sound, size = SHAPES[name]
    done = make(small_film(tmp_path / "secret-name.mp4", *shots, sound=sound, size=size), "--style", style, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    path = pathlib.Path(done.stdout.strip())
    assert "secret" not in path.read_text(encoding="utf-8")
    tab, problems = opened(browser, path)
    lost = tab.evaluate("() => { let lost = 0; for (let t = 0; t < show.total; t += .25) { show.seek(t); lost += show.state(t).mice.filter(c => !Number.isFinite(c.x + c.y)).length; } return lost; }")
    facts, total, blades = tab.evaluate("[show.state(show.total).facts, show.total, show.steps.filter(one => one.kind === 'blade').length]")
    tab.close()
    assert problems == [] and lost == 0 and total < 75 and facts["shots"] == len(data_in(path)["shots"])
    if name == "a hundred cuts":
        assert facts["shots"] > 90 and blades == 10


def test_with_many_shots_every_clip_is_cut_and_every_shot_keeps_its_own_colour_and_picture(make, tmp_path, browser):
    """130 shots taken in turn from two clips, one reddish and one bluish."""
    clips = []
    for source, tint in ((CLIPS[2], "rr=1:gg=.2:bb=.2"), (CLIPS[7], "rr=.2:gg=.2:bb=1")):
        clips.append(tmp_path / f"{source.stem}.mp4")
        subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(source), "-vf", f"eq=brightness=.2,colorchannelmixer={tint}", "-pix_fmt", "yuv420p", str(clips[-1])], check=True)
    trims = "".join(f"[{i % 2}:v]trim={i * 1.3 % 9}:{i * 1.3 % 9 + .5},setpts=PTS-STARTPTS[s{i}];" for i in range(130)) + "".join(f"[s{i}]" for i in range(130)) + "concat=n=130[v]"
    subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(clips[0]), "-i", str(clips[1]), "-filter_complex", trims, "-map", "[v]", str(tmp_path / "film.mp4")], check=True)
    done = make(tmp_path / "film.mp4", "--clips", *clips, cwd=tmp_path)
    path = pathlib.Path(done.stdout.strip())
    data, (tab, problems) = data_in(path), opened(browser, path)
    assert len(data["shots"]) == 130 and [shot["clip"] for shot in data["shots"]] == [0, 1] * 65
    steps, ready, axis = tab.evaluate("show.steps"), tab.evaluate("show.joined"), tab.evaluate("show.axis")
    # A clip that serves the same seconds twice is laid down again; shots are joined in groups.
    assert [step["title"] for step in steps if step["kind"] == "lay"] == [f"素材 {n}　整段放上時間軸，共 2 份　長 0:20.0" for n in (1, 1, 1, 2, 2, 2)] and [step["title"].split("鏡頭")[0] for step in steps if step["kind"] == "join"][:2] == ["第 1 到 13 個", "第 14 到 26 個"]
    assert tab.evaluate("show.total") < 75 and tab.evaluate("lays.flatMap(lay => lay.shots.slice(1).map((shot, i) => [lay.shots[i].from, lay.shots[i].to, shot.from])).filter(([, to, from]) => to > from + .011)") == []
    for n, shot in enumerate(data["shots"]):
        left, wide = axis["x"] + axis["w"] * n / 130, axis["w"] / 130
        red, _, blue = cropped(tab, ready, left + 2, axis["y"] + 2, wide - 4, axis["h"] - 8).mean((0, 1))
        assert (red > blue) == (n % 2 == 0), n
    tab.close()
    assert problems == []


def test_with_more_shots_than_pictures_the_timeline_keeps_the_true_times(make, tmp_path, browser):
    """324 red shots of half a second, then two blue ones that fill the second half of the film."""
    draw, stills = np.random.default_rng(4), []
    for n in range(326):
        blocks = Image.fromarray(draw.integers(60, 200, (6, 8), np.uint8)).resize((96, 54), Image.NEAREST)
        tint = (1.2, .15, .15) if n < 324 else (.15, .15, 1.2)
        stills.append(np.repeat((np.asarray(blocks, float)[None, ..., None] * tint).clip(0, 255).astype(np.uint8), 6 if n < 324 else 972, 0))
    subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "96x54", "-r", "12", "-i", "-", "-pix_fmt", "yuv420p", str(tmp_path / "film.mp4")],
                   input=np.concatenate(stills).tobytes(), check=True)
    path = pathlib.Path(make(tmp_path / "film.mp4", cwd=tmp_path).stdout.strip())
    data, (tab, problems) = data_in(path), opened(browser, path)
    assert len(data["shots"]) == 326 > data["play"]["count"]
    ready, axis = tab.evaluate("show.joined"), tab.evaluate("show.axis")
    for part in (.02, .2, .4, .48, .53, .7, .97):
        red, _, blue = cropped(tab, ready, axis["x"] + axis["w"] * part, axis["y"] + 4, 8, axis["h"] - 12).mean((0, 1))
        assert (red > blue) == (part < .5) and max(red, blue) > 70, (part, red, blue)
    laid = tab.evaluate("show.steps.find(one => one.kind === 'lay').t1 + .01")
    for part in (.2, .8):
        red, _, blue = cropped(tab, laid, axis["x"] + axis["w"] * part, axis["y"] + 4, 20, axis["h"] - 12).mean((0, 1))
        assert (red > blue) == (part < .5), (part, red, blue)
    tab.close()
    assert problems == []


def test_an_uneven_speed_and_a_sound_without_a_file_are_told_as_such(make, tmp_path, browser):
    """One clip at 1.3 times its speed, music at half its level and a tone nobody gave a file for."""
    graph = "[0:v]trim=1:6,setpts=(PTS-STARTPTS)/1.3,fps=24[v];[1:a]atrim=0:3.8,volume=.5[m];sine=f=700:d=3.8,volume=2[s];[m][s]amix=2:normalize=0[a]"
    subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(CLIPS[7]), "-i", str(FILM / "music.m4a"), "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                    "-pix_fmt", "yuv420p", str(tmp_path / "film.mp4")], check=True)
    path = pathlib.Path(make(tmp_path / "film.mp4", "--clips", CLIPS[7], "--sounds", FILM / "music.m4a", cwd=tmp_path).stdout.strip())
    data, (tab, problems) = data_in(path), opened(browser, path)
    assert [track["file"] for track in data["tracks"]] == [True, False] and data["shots"][0]["about"] is True
    said = set(tab.evaluate(TOLD, 0))
    assert "縮放" not in said and "色彩空間" not in said
    assert any(re.match(r"聲音 1　鋪在 0:00\.\d 到 0:03\.\d　", line) for line in said) and any(line.startswith("影片裡的其他聲音　鋪在") for line in said), sorted(line for line in said if "整條" in line)
    assert any(re.fullmatch(r"第 1 個鏡頭　調成 約 1\.3 倍速　約 (4\.9|5\.0)\d 秒 → 3\.\d\d 秒", line) for line in said) and any(line.startswith("素材 1　取約 ") for line in said), sorted(line for line in said if "取" in line or "倍速" in line)
    assert any("1 條聲音" in line for line in said)
    tab.close()
    assert problems == []


@pytest.mark.parametrize("seconds, told", [(59.96, "1 分 0 秒"), (119.75, "2 分 0 秒"), (61.2, "1 分 1 秒")])
def test_a_length_is_told_without_sixty_seconds(shown, seconds, told):
    assert shown[-1].evaluate("seconds => show.minutes(seconds)", seconds) == told


def test_a_hidden_stretch_is_only_blocks_on_the_monitor(make, tmp_path, browser):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("testsrc2", 2))
    done = make(film, "--hide", "2-4", cwd=tmp_path)
    tab, _ = opened(browser, pathlib.Path(done.stdout.strip()))
    detail = tab.evaluate("""() => [1, 3].map(second => { let t = show.finished; while (show.state(t).second < second) t += .01; show.seek(t);
        const { x, y, w, h } = show.monitor, d = document.querySelector('#stage canvas').getContext('2d').getImageData(x + 10, y + 40, w - 20, h - 50).data; let edges = 0;
        for (let i = 4; i < d.length; i += 4) edges += Math.abs(d[i] - d[i - 4]) > 24; return edges; })""")
    said = " ".join(tab.evaluate("() => { drawn.length = 0; show.seek(show.total - 2); return [...drawn]; }"))
    tab.close()
    assert detail[1] < detail[0] / 2 and "1 個鏡頭有模糊" in said


@pytest.mark.parametrize("args, told", [(["nothing.mp4"], "nothing.mp4"), ([FILM / "cafe.srt"], "cafe.srt"), ([FILM / "short.mp4", "--hide", "40-50"], "40"), ([FILM / "short.mp4", "--hide", "0:02-0:04"], "12-15.5"),
                                        ([FILM / "short.mp4", "--clips", FILM / "cafe.srt"], "cafe.srt"), ([FILM / "short.mp4", "--project", "draft_info.json"], "draft_info.json"),
                                        ([FILM / "short.mp4", "--project", "draft_content.json", "--clips", FILM / "clip1.mp4"], "--clips")])
def test_a_refusal_names_the_reason_and_writes_nothing(make, tmp_path, args, told):
    done = make(*args, cwd=tmp_path)
    assert done.returncode != 0 and told in done.stderr and "Traceback" not in done.stderr and list(tmp_path.iterdir()) == []


def test_a_second_run_keeps_the_first_page_and_names_what_was_not_used(make, tmp_path):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2))
    first, second = (make(film, "--sounds", FILM / "rain.m4a", "--clips", FILM / "clip1.mp4", "--name", "a", cwd=tmp_path) for _ in range(2))
    pages = [pathlib.Path(done.stdout.strip()) for done in (first, second)]
    assert pages[0] != pages[1] and pages[0].read_bytes() == pages[1].read_bytes()
    assert "沒找到它用在哪裡" in first.stderr and "沒聽到它用在哪裡" in first.stderr and "rain" not in first.stderr


@pytest.fixture(scope="module", params=["cozy", "tech"])
def edited(request, make, browser, tmp_path_factory):
    """The example film opened with the project it was cut in: its page, data and browser tab."""
    folder = tmp_path_factory.mktemp("secret-folder")
    project = cafe(folder)
    done = make(FILM / "cafe.mp4", "--project", project, "--style", request.param)
    assert done.returncode == 0 and "1 個檔案" in done.stderr and "clip9" not in done.stderr and "secret" not in done.stderr
    path = pathlib.Path(done.stdout.strip())
    tab, problems = opened(browser, path)
    yield path, data_in(path), tab
    tab.evaluate("for (let t = 0; t < show.total; t += .25) show.seek(t)")
    tab.close()
    assert problems == []


def drawn_at(tab, t):
    return tab.evaluate("t => { drawn.length = 0; show.seek(t); return [...drawn]; }", t)


def test_a_draft_opens_the_film_editor(edited):
    tab = edited[-1]
    said = {text for t in (.5, 5) for text in drawn_at(tab, t)} | set(tab.evaluate("() => { drawn.length = 0; EDITOR.upper(canvas(1280, 720).getContext('2d'), THEME); EDITOR.lower(canvas(1280, 720).getContext('2d'), THEME); return [...drawn]; }"))
    assert {"播放器", "原畫質", "貼圖", "轉場", "濾鏡", "封面", "雲端素材"} <= said


def test_a_film_without_a_project_opens_in_the_film_editor(shown):
    assert "播放器" in drawn_at(shown[-1], 5)


def test_nothing_of_the_projects_files_is_in_the_page(edited):
    page = edited[0].read_text(encoding="utf-8")
    assert not any(word in page for word in ("secret", "clip9", "clip1", ".mp4", ".m4a", "draft_content.json", "0912", str(FILM), json.dumps(str(FILM))[1:-1]))


STEPS = {"import": ("媒體", None), "lay": ("媒體", "選取"), "mark": ("媒體", "選取"), "blade": ("媒體", "分割"), "drop": ("媒體", "刪除"), "join": ("媒體", "選取"), "sound": ("音訊", None), "caption": ("字幕", None)}


def test_the_lit_tab_and_tool_fit_the_operation_and_a_mouse_clicked_them(edited):
    tab = edited[-1]
    steps = tab.evaluate("show.steps")
    for step in steps:
        if step["kind"] in STEPS:
            panel, tool = STEPS[step["kind"]]
            for t in np.linspace(step["a"], step["until"] - .02, 4):
                state = tab.evaluate("t => show.state(t)", float(t))
                assert (state["act"], state["tab"]) == (step["act"], panel) and tool in (None, state["tool"]), (step["title"], state["tab"], state["tool"])
    pressed = tab.evaluate("presses.map(one => [(one.t0 + one.t1) / 2 - .02, one.button ?? one.tab ?? one.tool, ...one.at])")
    assert {"匯入", "播放", "匯出"} <= {told for _, told, *_ in pressed}
    for t, told, x, y in pressed:
        state = tab.evaluate("t => show.state(t)", t)
        assert state["pressed"] == told and any(mouse["pressed"] and mouse["seen"] == 1 and abs(mouse["x"] - x) + abs(mouse["y"] - y) < 2 for mouse in state["mice"]), (t, told)
    x, y = tab.evaluate("EDITOR.spot(EDITOR.steps.split.tool)")
    lit, unlit = (cropped(tab, t, x - 11, y - 11, 5, 5).mean((0, 1)) for t in tab.evaluate("['blade', 'sound'].map(kind => show.steps.find(one => one.kind === kind)).map(one => one.a + .7 * (one.until - one.a))"))
    assert np.abs(lit - unlit).sum() > 15


def test_the_pigeon_faces_the_way_it_flies(edited):
    tab = edited[-1]
    seen = tab.evaluate("""() => { const own = pigeon, seen = []; let t = 0; pigeon = (v, x, y, flaps, facing, size) => { seen.push([t, x, facing]); return own(v, x, y, flaps, facing, size); };
        for (t = 0; t < show.total; t += .05) show.seek(t); pigeon = own; return [seen, show.joined]; }""")
    places, opens = seen
    ways = {(b[0] > opens, b[2]) for a, b in zip(places, places[1:]) if abs(b[1] - a[1]) > .5 and abs(b[1] - a[1]) < 100}
    assert all((b[1] - a[1]) * b[2] > 0 for a, b in zip(places, places[1:]) if .5 < abs(b[1] - a[1]) < 100)
    assert (True, 1) in ways and (False, 1) in ways


def code(second, fps=24):
    n = int(second * fps + .01)
    return f"{n // fps // 3600:02}:{n // fps // 60 % 60:02}:{n // fps % 60:02}:{n % fps:02}"


def test_nothing_unset_is_ever_written(edited):
    said = edited[-1].evaluate("""() => { const all = new Set(); for (let t = 0; t < show.total; t += .05) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(String(text))); } return [...all]; }""")
    assert len(said) > 100 and not [text for text in said if re.search(r"undefined|NaN|null|Infinity|\[object", text)]


def test_the_first_tab_is_lit_from_the_start(edited):
    assert edited[-1].evaluate("show.state(2.2).tab") == "媒體"


@pytest.mark.parametrize("second, told", [(59.97, "1:00.0"), (119.96, "2:00.0"), (3599.996, "60:00.0"), (61.24, "1:01.2"), (0, "0:00.0"), (-.334, "-0:00.3")])
def test_a_time_is_told_without_sixty_seconds(shown, second, told):
    assert shown[-1].evaluate("second => clockOf(second)", second) == told


def test_the_numbers_in_the_window_are_the_real_ones(edited):
    """The panel tells of the whole clip until it is cut, then of the part, then of the shot; the speed only once it is changed."""
    _, data, tab = edited
    edit = json.loads((SHOWN / "cafe.json").read_text(encoding="utf-8"))
    kept = 0
    for number, (clip, shots) in enumerate(scenes(edit), 1):
        times = tab.evaluate("n => ['mark', 'drop', 'join'].map(kind => show.steps.filter(one => one.kind === kind)[n]).map(one => one.until - .04)", number - 1)
        whole, part, shot = (tab.evaluate("t => show.state(t)", t) for t in times)
        assert [one["selected"]["name"] for one in (whole, part, shot)] == [f"素材 {number}"] * 3 and (whole["selected"]["long"], whole["selected"]["from"]) == (10, 0)
        # The clip before it may still hold what is not used, and closes up meanwhile.
        room, now = tab.evaluate("t => [show.state(t).facts.seconds, t]", times[0])[0], times[0]
        drops = [step for step in tab.evaluate("show.steps") if step["kind"] == "drop"]
        whole_ones = [10 - sum(p[2] for p in parts) for step, (_, parts) in zip(drops, scenes(edit)[:number - 1]) if step["a"] + .88 * (step["t1"] - step["a"]) > now]
        closing = any(step["a"] < now < step["t1"] for step in drops)
        start = whole["head"] - whole["preview"]["at"]
        heard = max([0, *((np.flatnonzero(track["wave"])[-1] + 1) / 600 * 27 for track, step in zip(data["tracks"], of_kind(tab.evaluate("show.steps"), "sound")) if step["a"] <= now)])
        assert room <= kept and whole["end"] == pytest.approx(max(heard, kept + sum(whole_ones) + 10), abs=.01) and kept - .01 <= start <= kept + sum(whole_ones) + .01 and (closing or start == pytest.approx(kept, abs=.01))
        assert (part["selected"]["long"], part["selected"]["from"], part["selected"]["rate"]) == pytest.approx((shots[0][2], shots[0][3], 1), abs=.01)
        assert kept - .01 <= part["head"] <= kept + 10 and part["selected"]["at"] == pytest.approx(part["head"], abs=.01)
        n, at, long, first, _ = shots[-1]
        assert (shot["selected"]["n"], shot["selected"]["rate"]) == (n, 1) and (shot["selected"]["long"], shot["selected"]["from"], shot["selected"]["at"]) == pytest.approx((long, first, at), abs=.01)
        assert at <= shot["head"] <= at + long and {f"{long:.2f} 秒", clock(first), "100%", clock(10)} <= set(drawn_at(tab, times[2]))
        kept += sum(long for _, _, long, _, _ in shots)
    before, after = (tab.evaluate("t => show.state(t)", t) for t in tab.evaluate("show.steps.filter(one => one.kind === 'speed').flatMap(one => [one.t0 + .1, one.until - .05])"))
    assert (before["selected"]["n"], before["selected"]["rate"], before["selected"]["long"], before["end"]) == pytest.approx((7, 1, 4, 29), abs=.01)
    assert (after["selected"]["n"], after["selected"]["rate"], after["selected"]["long"], after["end"], after["span"]) == pytest.approx((7, 2, 2, 27, 27), abs=.01)
    assert tab.evaluate("[show.state(show.joined).end, show.state(show.total - 6).head]") == pytest.approx([27, 27], abs=.05)


def test_no_number_is_seen_that_is_not_true(edited):
    """Lengths, speeds and times in every frame are among those the edit has; only the playhead runs through all."""
    _, data, tab = edited
    edit = json.loads((SHOWN / "cafe.json").read_text(encoding="utf-8"))
    said, ends = tab.evaluate("""() => { const all = new Set(), ends = new Set(); for (let t = show.open; t < show.finished; t += .03) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(String(text))); ends.add(show.state(t).end); } return [[...all], [...ends]]; }""")
    parts, texts = [part for _, shots in scenes(edit) for part in shots], data["subtitles"]
    lengths = {f"{long + slip:.2f}" for long in [10, *(end - at for at, end, *_ in edit), *(p[2] for p in parts), *(sum(p[2] for p in shots) for _, shots in scenes(edit)), *(cue["end"] - cue["at"] for cue in texts), *(cue["at"] for cue in texts)] for slip in (0, -.01, .01)}
    told = {number for text in said for number in re.findall(r"(\d+\.\d\d) 秒", text)}
    assert told <= lengths and len(told) > 6, told - lengths
    assert {number for text in said for number in re.findall(r"(\d+)%", text)} <= {"100", "200", "16"}
    kept = [sum(p[2] for _, shots in scenes(edit)[:n] for p in shots) for n in range(10)]
    heard = [(np.flatnonzero(track["wave"])[-1] + 1) / 600 * 27 for track in data["tracks"]]
    true = [0, 27, *kept, *heard, *(kept[n] + 10 * more for n in range(10) for more in (1, 2))]
    assert all(min(abs(end - one) for one in true) < .01 for end in ends), ends
    named = {text.split("　")[1] for text in said if re.match(r"素材 \d( \[200%\])?　\d\d:", text)}
    assert named <= {code(long + slip) for long in [10, *(end - at for at, end, *_ in edit), *(p[2] for p in parts)] for slip in (0, -.04, .04)} and len(named) > 4


def test_the_narration_the_counts_and_the_acts_stand_in_the_window(edited):
    _, data, tab = edited
    ready, last = drawn_at(tab, tab.evaluate("show.joined")), tab.evaluate("show.steps.at(-1).title")
    assert {"素材", "粗剪", "拼接", "聲音", "調整", "字幕", "輸出", "鏡頭", "秒"} <= set(ready) and {"17", "27", "2"} <= set(ready) and last.startswith(("字幕　", "16 個切點")) and last in ready


def test_a_shot_of_an_upper_track_lies_there_and_offline_clips_show_the_film(make, tmp_path, browser):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2))
    project = draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4", 5)], [item(2, 4, "b.mp4", 700, 2, length=3600)]])
    path = pathlib.Path(make(film, "--project", project, cwd=tmp_path).stdout.strip())
    data, (tab, problems) = data_in(path), opened(browser, path)
    assert [shot["lane"] for shot in data["shots"]] == [0, 1] and data["clips"][1]["seconds"] == 3600
    rows = tab.evaluate("ROWS.lanes")
    below, above = (cropped(tab, tab.evaluate("show.joined"), tab.evaluate("xOf(3)"), row["y"] + 4, 60, row["h"] - 6).std() for row in rows)
    tab.close()
    assert problems == [] and above > 40 > below


styles = pytest.mark.parametrize("style", ["tech", "cozy"])


def made(make, browser, tmp_path, film, project, style="tech"):
    done = make(film, "--project", project, "--style", style, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    path = pathlib.Path(done.stdout.strip())
    return data_in(path), *opened(browser, path)


@styles
def test_the_panel_tells_how_the_project_placed_a_clip(make, tmp_path, browser, style):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2), ("mandelbrot", 2))
    items = [item(0, 2, "a.mp4", size=1.8, at_point=(.5, -.25), turn=15, alpha=.6), item(2, 4, "b.mp4", told=False), item(4, 6, "c.mp4", size=[1, 1.5])]
    _, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [items]), style)
    first, second, third = (drawn_at(tab, t) for t in tab.evaluate("shots.map(shot => shot.group.step.over(.97))"))
    tab.close()
    own = {"180%", "X  0.5", "Y  -0.25", "15°", "60%"}
    assert problems == [] and own <= set(first) and {"縮放", "位置", "旋轉", "不透明度"} <= set(first) and "關鍵影格" in third
    assert not {"縮放", "位置", "旋轉", "不透明度"} & set(second)


@styles
def test_a_changing_speed_is_never_told_as_one_exact_speed(make, tmp_path, browser, style):
    film, curve = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2)), [{"x": 0, "y": 5}]
    items = [item(0, 2, "a.mp4", 0, 2, curve=curve), item(2, 4, "b.mp4", curve=curve)]
    data, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [items]), style)
    said = set(tab.evaluate(TOLD, 3) + tab.evaluate("shots.map(nameOf)"))
    tab.close()
    assert problems == [] and [shot["rate"] for shot in data["shots"]] == [2, 1]
    speeds = [text for text in said if "倍速" in text or re.search(r"\d%", text) and "素材" in text]
    assert {"素材 1　取約 0:00.0 到 0:04.0", "素材 2　取約 0:00.0 到 0:02.0", "第 1 個鏡頭　調成 約 2 倍速　約 4.00 秒 → 2.00 秒", "第 2 個鏡頭　調成 約 1 倍速　2.00 秒"} <= set(said) and speeds and all("約 " in text for text in speeds)
    assert "約 200%" in said and "200%" not in said


@styles
def test_a_reversed_clip_runs_backwards_and_is_named_so(make, tmp_path, browser, style):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2))
    _, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4", 5, back=True), item(2, 4, "b.mp4", 5)]]), style)
    # The film shows the clip backwards; until the clip is reversed it runs forwards, so the film's last picture comes first.
    before, after = tab.evaluate("[shots[0].group.step.over(.85), show.steps.find(one => one.kind === 'speed').until - .1].map(t => [momentAt(t).f, secondAt(t)])")
    said, panel = [step["title"] for step in tab.evaluate("show.steps")], [drawn_at(tab, t) for t in tab.evaluate("[shots[0].group.step.over(.97), show.steps.find(one => one.kind === 'speed').until - .05]")]
    tab.close()
    assert problems == [] and before[1] == pytest.approx(2 - 2 * before[0], abs=.01) and after[1] == pytest.approx(2 * after[0], abs=.01) and 0 < before[0] < 1 and after[0] > .5
    assert "第 1 個鏡頭　調成 1 倍速、倒轉　2.00 秒" in said and "100%" in panel[0] and "倒轉 100%" in panel[1] and "倒轉 100%" not in panel[0]


def test_pictures_and_titles_over_the_film_lie_on_their_track(make, tmp_path, browser):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 4))
    _, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")], [item(1, 3, "logo.png")]]))
    ready, row = tab.evaluate("[show.joined, ROWS.lanes[1]]")
    inside, outside = (cropped(tab, ready, tab.evaluate("second => xOf(second)", second), row["y"] + 3, 40, row["h"] - 6).mean((0, 1)) for second in (2, 3.2))
    said, layers = drawn_at(tab, ready), tab.evaluate("show.steps.filter(one => one.kind === 'overlay')")
    tab.close()
    steps = [step["title"] for step in layers]
    assert problems == [] and steps == ["圖層　蓋在 0:01.0 到 0:03.0"] and "圖層" in said and np.abs(inside - outside).sum() > 100


def test_a_long_film_says_that_it_is_played_faster(edited):
    tab = edited[-1]
    assert "快轉 3.0 倍" in drawn_at(tab, tab.evaluate("show.finished + 1")) and not any("快轉" in text for text in drawn_at(tab, tab.evaluate("show.joined")))


def test_a_short_film_is_played_at_its_own_speed(make, tmp_path, browser):
    tab, _ = opened(browser, pathlib.Path(make(small_film(tmp_path / "film.mp4", ("testsrc", 2)), cwd=tmp_path).stdout.strip()))
    said = drawn_at(tab, tab.evaluate("show.finished + 1"))
    tab.close()
    assert not any("快轉" in text for text in said)


def test_the_kept_parts_close_up_in_the_order_they_lie_in_the_clips(edited):
    kept = edited[-1].evaluate("shots.map(shot => [shot.clip, shot.from, shot.packed, shot.wide])")
    kept.sort(key=lambda one: one[2])
    assert [one[:2] for one in kept] == sorted(one[:2] for one in kept) and [one[2] for one in kept] == pytest.approx([sum(one[3] for one in kept[:i]) for i in range(len(kept))])


LONG = "這是一句很長很長的字幕，" * 12


@styles
def test_a_long_subtitle_is_cut_with_dots_and_stays_readable(make, tmp_path, browser, style):
    film, lines = small_film(tmp_path / "film.mp4", ("testsrc", 4)), [item(0, 2, words=LONG), item(2, 4, words="短句")]
    project = draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")]], texts=[lines])
    _, tab, problems = made(make, browser, tmp_path, film, project, style)
    sizes = tab.evaluate("""() => { const found = [], fill = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (text, ...at) {
        if (String(text).includes('這是一句')) found.push([text, parseFloat(this.font.match(/([\\d.]+)px/)[1]), this.measureText(text).width]); return fill.call(this, text, ...at); };
        for (let t = show.steps.find(one => one.kind === 'caption').t0; t < show.finished + 1; t += .1) show.seek(t); CanvasRenderingContext2D.prototype.fillText = fill; return found; }""")
    said = drawn_at(tab, tab.evaluate("show.joined"))
    tab.close()
    assert problems == [] and len(sizes) > 20 and all(text.endswith(("…", "…）")) and size >= 9.9 and width < 760 for text, size, width in sizes), [one for one in sizes if one[1] < 9.9 or one[2] >= 760 or "…" not in one[0]][:3]
    assert "短句" in said


@styles
def test_every_track_with_a_shot_stays_in_sight_while_the_film_plays(make, tmp_path, browser, style):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2), ("mandelbrot", 2))
    _, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4")], [item(2, 4, "b.mp4")], [item(4, 6, "c.mp4")]]), style)
    places = {}
    for second in (1, 3, 5):
        t = tab.evaluate("second => PLAYED + second / SPEED", second)
        # Every colourful strip of the timeline between its ruler and the status bar, as rows of pixels.
        places[second] = np.array([cropped(tab, t, tab.evaluate("second => xOf(second) - 40", second), y, 80, 2).std() for y in range(int(tab.evaluate("EDITOR.rows.y + EDITOR.drop")), int(tab.evaluate("EDITOR.end")) - 5, 2)])
    tab.close()
    assert problems == [] and all((rows > 25).sum() >= 4 for rows in places.values()), {second: rows.round() for second, rows in places.items()}


def test_an_encrypted_draft_and_one_that_does_not_fit_are_refused(make, tmp_path):
    (tmp_path / "locked").mkdir()
    (tmp_path / "locked" / "draft_content.json").write_text("q83vASNFZ4mrze8=", encoding="utf-8")
    short = draft(tmp_path / "draft_content.json", [[item(0, 5, "a.mp4")]])
    other = draft(tmp_path / "draft_info.json", [[item(n * 1.8, (n + 1) * 1.8, f"{n}.mp4") for n in range(15)]])
    for args, told in (([FILM / "cafe.mp4", "--project", tmp_path / "locked"], "加密"), ([FILM / "cafe.mp4", "--project", short], "5.00 秒"), ([FILM / "cafe.mp4", "--project", other], "和畫面不合"), ([short], "匯出")):
        done = make(*args, cwd=tmp_path)
        assert done.returncode != 0 and told in done.stderr and "Traceback" not in done.stderr and not (tmp_path / "ez-theater-output").exists()


# ---- The crew, sampled ten times a second from 1.5 s after the first operation begins to 1.5 s before the last one ends.
SAMPLED = """() => { const out = [], from = show.steps[0].t0 + 1.5, till = Math.max(...show.steps.map(s => s.t1)) - 1.5;
    for (let i = 0, t; (t = from + i / 10) <= till; i++) out.push({ t, crew: show.crew(t), places: show.places(t) }); return out; }"""


def place_of(c, places):
    return next((p["name"] for p in places if p["x"] <= c["x"] < p["x"] + p["w"] and p["y"] <= c["y"] < p["y"] + p["h"]), "elsewhere")


def crowded(out, pointers, jobs, places):
    """The samples with too few pointers, jobs or places, and the least and the median of the three."""
    counts = [(round(one["t"], 1), len(one["crew"]), len({c["job"] for c in one["crew"]}), len({place_of(c, one["places"]) for c in one["crew"]} - {"elsewhere"})) for one in out]
    return [one for one in counts if one[1] < pointers or one[2] < jobs or one[3] < places], [min(one[i] for one in counts) for i in (1, 2, 3)], [float(np.median([one[i] for one in counts])) for i in (1, 2, 3)]


def tracks_of(out):
    """Where each pointer is at every sample, not a number while it is out of sight."""
    return {who: np.array([next(((c["x"], c["y"]) for c in one["crew"] if c["who"] == who), (np.nan, np.nan)) for one in out]) for who in {c["who"] for one in out for c in one["crew"]}}


def longest(flags):
    best = run = 0
    for one in flags:
        run = run + 1 if one else 0
        best = max(best, run)
    return best


def alike(out):
    """More than two of a job at one thing, pairs that move side by side for more than .4 s, three in a row at even distances on two samples on end."""
    many = [(one["t"], c["job"], c["thing"]) for one in out for c in one["crew"] if sum((d["job"], d["thing"]) == (c["job"], c["thing"]) for d in one["crew"]) > 2]
    paths, pairs, rows, before = tracks_of(out), [], [], set()
    names, jobs = sorted(paths), {c["who"]: c["job"] for one in out for c in one["crew"]}
    for i, a in enumerate(names):
        for b in names[:i]:
            one, other = np.diff(paths[a], axis=0), np.diff(paths[b], axis=0)
            fast, near = np.hypot(*one.T), np.hypot(*(paths[a] - paths[b]).T)[1:] < 60
            flags = near & (fast > 1.5) & (np.hypot(*(one - other).T) < .35 * fast)
            if longest(flags) > 4:
                pairs.append((jobs[a], jobs[b], out[int(np.argmax(flags))]["t"], longest(flags)))
    for one in out:
        now = set()
        for m in one["crew"]:
            for i, a in enumerate(one["crew"]):
                for b in one["crew"][:i]:
                    if m is not a and m is not b and np.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 420 and np.hypot((a["x"] + b["x"]) / 2 - m["x"], (a["y"] + b["y"]) / 2 - m["y"]) < 6:
                        now.add((m["who"], a["who"], b["who"]))
        rows += [(one["t"], *(jobs[who] for who in three)) for three in now & before]
        before = now
    return many + pairs + rows


def resting(out):
    found = []
    for who, path in tracks_of(out).items():
        for i in range(len(path) - 6):
            part = path[i:i + 7]
            if not np.isnan(part).any() and np.ptp(part, axis=0).max() < 3:
                found.append((next(c["job"] for c in out[i]["crew"] if c["who"] == who), out[i]["t"]))
    return found


def longest_calm(tab, out):
    """The longest time the edit stands as it is: the timeline and the media panel, without the pointers, what they light up and the playhead."""
    changed = tab.evaluate("""([from, to]) => { const kept = [drawPointers, drawMarks, drawNotes, during, EDITOR.playhead]; drawPointers = drawMarks = drawNotes = EDITOR.playhead = () => {}; during = () => [];
        const small = document.createElement('canvas'), c = small.getContext('2d', { willReadFrequently: true }), out = [], { bin, rows, end } = EDITOR, boxes = [[bin.x, bin.y, bin.w, bin.h], [EDITOR.axis.x, rows.y, EDITOR.axis.w, end - rows.y]]; small.width = 500; small.height = 300; let before = null;
        for (let t = from; t <= to; t += .1) { show.seek(t); const el = document.querySelector('#stage canvas'), k = el.width / 1280; boxes.forEach(([x, y, w, h], i) => c.drawImage(el, x * k, y * k, w * k, h * k, 0, i * 150, 500, 150));
            const now = c.getImageData(0, 0, 500, 300).data; if (before && now.some((one, i) => Math.abs(one - before[i]) > 12)) out.push(t); before = now; }
        [drawPointers, drawMarks, drawNotes, during, EDITOR.playhead] = kept; return out; }""", [out[0]["t"], out[-1]["t"]])
    ends = [out[0]["t"], *changed, out[-1]["t"]]
    return max((b - a, a) for a, b in zip(ends, ends[1:]))


def hits(a, b):
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def tags_in_the_way(tab, out):
    """Name tags over the pressed tab or tool, a time or the status line, beyond the edge, or narrower than their word."""
    wide = tab.evaluate("jobs => { const c = document.createElement('canvas').getContext('2d'); c.font = `800 11px ${FONT}`; return Object.fromEntries(jobs.map(job => [job, c.measureText(job).width])); }", sorted({c["job"] for one in out for c in one["crew"]}))
    taken = tab.evaluate("times => times.map(t => [...show.times(t), ...presses.filter(({ t0, t1 }) => t >= t0 && t < t1).map(({ at: [x, y] }) => ({ x: x - 12, y: y - 12, w: 24, h: 24 }))])", [one["t"] for one in out])
    foot = tab.evaluate("EDITOR.end")
    return [(one["t"], c["job"], c["tag"]) for one, boxes in zip(out, taken) for c in one["crew"] if any(hits(c["tag"], box) for box in [*boxes, {"x": 0, "y": foot, "w": 1280, "h": 24}])
            or c["tag"]["x"] < 0 or c["tag"]["x"] + c["tag"]["w"] > 1280 or c["tag"]["y"] < 0 or wide[c["job"]] + 6 > c["tag"]["w"]]


def told_wrongly(data, tab, out):
    """What the crew says of a length, a sound, an accent or a subtitle that is not in the files."""
    wrong, kinds, foot = [], {}, tab.evaluate("EDITOR.end")
    for one in out:
        for c in one["crew"]:
            told = c["told"]
            if not told:
                continue
            kinds.setdefault(told["kind"], set()).add(c["thing"])
            if told["kind"] == "length":
                if "clip" in told:
                    true = [data["clips"][told["clip"]]["seconds"] if told["clip"] < len(data["clips"]) else data["film"]["seconds"]]
                else:
                    shot = data["shots"][told["shot"] - 1]
                    true = [shot["end"] - shot["at"], (shot["end"] - shot["at"]) * shot.get("rate", 1)]
                right = min(abs(told["seconds"] - long) for long in true) < .005
            elif told["kind"] == "listen":
                box, wave = tab.evaluate("k => show.tracks[k]", told["track"]), data["tracks"][told["track"]]["wave"]
                level = wave[min(599, int(told["second"] / data["film"]["seconds"] * 600))]
                right = abs(c["y"] - min(foot - 38, box["y"] + box["h"] * (1 - level))) < 1
            elif told["kind"] == "skim":
                right = abs(tab.evaluate("([second, t]) => xOf(second, show.state(t).span)", [told["second"], one["t"]]) - c["x"]) < 1
            elif told["kind"] == "accent":
                right = told["at"] in data["beats"] and min(abs(shot["at"] - told["at"]) for shot in data["shots"]) < .01
            else:
                right = any((cue["at"], cue["end"]) == (told["at"], told["end"]) for cue in data["subtitles"])
            if not right:
                wrong.append((one["t"], told))
    return wrong, {kind: len(things) for kind, things in kinds.items()}


def faults(data, tab, *least):
    """Everything in which a show falls short of a busy crew of different people."""
    out = tab.evaluate(SAMPLED)
    few, lowest, usual = crowded(out, *least)
    calm, (wrong, kinds) = longest_calm(tab, out), told_wrongly(data, tab, out)
    return {"few": few, "alike": alike(out), "resting": resting(out), "calm": [calm] if calm[0] > 1.4 else [], "tags": tags_in_the_way(tab, out), "wrong": wrong}, lowest, usual, kinds


def test_a_whole_crew_works_on_the_film_at_any_moment(shown):
    name, data, _, tab = shown
    found, lowest, usual, kinds = faults(data, tab, *((6, 5, 4) if name == "cafe" else (4, 3, 3)))
    assert found == dict.fromkeys(found, []), {key: value[:5] for key, value in found.items() if value}
    assert all(a > b for a, b in zip(usual, (7, 6, 4) if name == "cafe" else (4, 3, 3))) and {"length", "listen"} <= set(kinds) and (name == "short" or {"accent", "spell"} <= set(kinds)), (lowest, usual, kinds)


def test_a_whole_crew_works_on_a_project_at_any_moment(edited):
    _, data, tab = edited
    found, lowest, usual, kinds = faults(data, tab, 6, 5, 4)
    assert found == dict.fromkeys(found, []), {key: value[:5] for key, value in found.items() if value}
    assert all(a > b for a, b in zip(usual, (7, 6, 4))) and {"length", "listen", "accent", "spell"} <= set(kinds), (lowest, usual, kinds)


def test_a_small_odd_film_is_worked_on_by_a_crew_as_well(make, tmp_path, browser):
    path = odd_film(make, tmp_path)
    data, (tab, problems) = data_in(path), opened(browser, path)
    found, lowest, usual, _ = faults(data, tab, 4, 3, 3)
    total = tab.evaluate("show.total")
    tab.close()
    assert problems == [] and found == dict.fromkeys(found, []) and all(a > b for a, b in zip(usual, (4, 3, 3))) and total < 37.9, (found, lowest, usual, total)


def lasts(tab):
    return tab.evaluate("[show.worked - show.steps[0].t0, show.total]")


def test_the_work_and_the_whole_show_are_no_longer_than_one_operation_after_the_other_would_be(shown):
    work, total = lasts(shown[-1])
    most = {"cafe": (48.96, 71.16), "short": (16.06, 38.26)}[shown[0]]
    assert work <= most[0] and total <= most[1]


def test_the_work_on_a_project_is_no_longer_than_one_operation_after_the_other_would_be(edited):
    work, total = lasts(edited[-1])
    assert work <= 48.96 and total <= 71.16


def test_only_pictures_of_the_page_data_are_drawn_on_the_way_as_well(edited):
    """The reader has pixelated what must not be seen in them, so a clip in the hand of a pointer shows no more than one that lies."""
    drawn = edited[-1].evaluate("""() => { const own = CanvasRenderingContext2D.prototype.drawImage, foreign = new Set(), sheets = new Set([...REEL.images, ...STILLS.images]); let some = 0;
        CanvasRenderingContext2D.prototype.drawImage = function (image, ...at) { if (image instanceof HTMLImageElement) { some++; if (!sheets.has(image)) foreign.add(image.src.slice(0, 60)); } return own.call(this, image, ...at); };
        for (let t = show.open; t < show.worked; t += .1) show.seek(t); CanvasRenderingContext2D.prototype.drawImage = own; return [some, [...foreign]]; }""")
    assert drawn[0] > 1000 and drawn[1] == []


# ---- What is really painted beside the pointers: every text, box, picture and line of a frame with its place, told apart by who paints it.
PAINTED = """([from, till, step]) => {
  const p = CanvasRenderingContext2D.prototype, own = {}, stage = document.querySelector('#stage canvas'), out = [], kept = drawNotes, people = drawPointers, cells = SOURCES.map(({ box }) => box), k = stage.width / 1280;
  let now = null, notes = false, start = null;
  const place = (c, x, y, w, h) => { const m = c.getTransform(); return [(m.a * x + m.e) / k, (m.d * y + m.f) / k, m.a * w / k, m.d * h / k]; };
  const on = (name, tell) => { own[name] = p[name]; p[name] = function (...a) { if (now && this.canvas === stage) { const told = tell(this, ...a); if (told && (notes || told.what !== 'line') && (notes || told.what !== 'rect')) now.push({ notes, alpha: this.globalAlpha, ...told }); } return own[name].apply(this, a); }; };
  on('fillText', (c, text, x, y) => { const w = c.measureText(text).width, size = +/([\\d.]+)px/.exec(c.font)[1]; return { what: 'text', text: String(text), box: place(c, c.textAlign === 'center' ? x - w / 2 : c.textAlign === 'right' ? x - w : x, y - size / 2, w, size) }; });
  on('drawImage', (c, image, ...a) => { const film = REEL.images.indexOf(image), clip = STILLS.images.indexOf(image); const [x, y, w, h] = place(c, ...a.slice(4)); return film + clip > -2 && cells.some(one => x >= one.x - 1 && x + w <= one.x + one.w + 1 && y >= one.y - 1 && y + h <= one.y + one.h + 1) && { what: 'image', film: film >= 0, sheet: Math.max(film, clip), from: a.slice(0, 4), box: [x, y, w, h] }; });
  on('fillRect', (c, x, y, w, h) => ({ what: 'rect', box: place(c, x, y, w, h) }));
  on('roundRect', (c, x, y, w, h) => { const box = place(c, x, y, w, h); return (notes || box[1] > EDITOR.low) && { what: 'slab', box }; });
  on('moveTo', (c, x, y) => { start = place(c, x, y, 0, 0); });
  on('lineTo', (c, x, y) => { const [a, b] = place(c, x, y, 0, 0); return start && { what: 'line', box: [start[0], start[1], a - start[0], b - start[1]] }; });
  drawNotes = (...a) => { notes = true; kept(...a); notes = false; };
  drawPointers = (...a) => { const all = now; now = null; people(...a); now = all; };
  for (let i = 0, t; (t = from + i * step) < till; i++) { now = []; show.seek(t); out.push({ t, span: show.state(t).span, crew: show.crew(t), marks: now }); now = null; }
  [drawNotes, drawPointers] = [kept, people];
  Object.assign(p, own);
  return out; }"""
SET_UP = """() => ({ cells: SOURCES.map(({ box, first, count, set, whole }) => ({ ...box, first, count, cols: set.cols, rows: set.rows, whole: !!whole })), rows: ROWS, low: EDITOR.low, end: EDITOR.end,
  settled: Math.max(...show.steps.filter(one => ['join', 'speed'].includes(one.kind)).map(one => one.t1), 0), times: REEL.times })"""


def painted(tab, step=.12):
    from_, till = tab.evaluate("[show.steps[0].t0, show.worked]")
    return tab.evaluate(SET_UP), tab.evaluate(PAINTED, [from_, till, step])


def seconds_in(text):
    minutes, rest = text.split(":")
    return int(minutes) * 60 + float(rest)


def swell(wave, at, seconds):
    """How much louder a sound gets around a moment."""
    level = lambda second: wave[min(599, max(0, int(second / seconds * 600)))]
    return max(level(at + late) for late in (0, .05, .1)) - min(level(at - early) for early in (.1, .15, .2))


def painted_falsely(data, tab, setting, frames):
    """What is painted beside a pointer that the film and its files do not say, and how often each kind was looked at."""
    axis, film, wrong, seen = tab.evaluate("show.axis"), data["film"]["seconds"], [], collections.Counter()
    runs = {}
    for one in frames:
        scale = axis["w"] / one["span"]
        x_of = lambda second: axis["x"] + scale * second
        notes, rest = [m for m in one["marks"] if m["notes"]], [m for m in one["marks"] if not m["notes"]]
        told, slabs = [m for m in notes if m["what"] == "text"], [m["box"] for m in notes if m["what"] == "slab"]
        at_work = collections.defaultdict(list)
        for c in one["crew"]:
            if c["pressed"]:
                at_work[c["job"]].append(c)
        blame = lambda kind, *more: wrong.append((kind, round(one["t"], 2), *more))
        # The ruler: every time stands beside a line, and is the second under it.
        for m in told:
            if re.fullmatch(r"\d+:\d\d\.\d", m["text"]):
                seen["ruler"] += 1
                beams = [c["x"] for c in at_work["看時間"] if any(n["what"] == "rect" and abs(n["box"][0] + .6 - c["x"]) < 1.2 and n["box"][3] > 60 for n in notes)]
                if not any(abs(seconds_in(m["text"]) - (x - axis["x"]) / scale) < .051 and max(m["box"][0] - x, x - m["box"][0] - m["box"][2]) < 30 for x in beams):
                    blame("ruler", m["text"], beams)
        for c in at_work["校字幕"]:
            cues = [cue for cue in data["subtitles"] if x_of(cue["at"]) - 1 <= c["x"] <= x_of(cue["end"]) + 1 and any(m["what"] == "slab" and abs(m["box"][0] - x_of(cue["at"])) < 1 and abs(m["box"][2] - scale * (cue["end"] - cue["at"])) < 1 and abs(m["box"][1] - setting["rows"]["text"]["y"]) < 13 for m in rest)]
            said = [m for m in told if " 到 " in m["text"]]
            seen["subtitle"] += len(said)
            if not cues:
                blame("subtitle", "checked where none lies")
            elif said and not any(m["text"] == f"{clock(cue['at'])} 到 {clock(cue['end'])}" and m["box"][0] < x_of(cue["end"]) + 60 and m["box"][0] + m["box"][2] > x_of(cue["at"]) - 60 for m in said for cue in cues):
                blame("subtitle", said[0]["text"], cues)
        for i, m in enumerate(notes):
            if m["what"] != "text":
                continue
            if m["text"] == "切在重音上":
                near = [n["box"] for n in notes[:i] if n["what"] == "line" and abs(n["box"][2]) < .1][-1:]
                beat = next((at for at in data["beats"] if near and abs(x_of(at) - near[0][0]) < 1), None)
                seen["accent"] += 1
                if beat is None or max(m["box"][0] - near[0][0], near[0][0] - m["box"][0] - m["box"][2]) > 30:
                    blame("accent", near, m["box"])
                else:
                    runs.setdefault(("accent", beat), []).append((one["t"], near[0][1] + near[0][3]))
            elif re.fullmatch(r"\d+\.\d\d 秒", m["text"]):
                line = [n["box"] for n in notes[:i] if n["what"] == "line" and abs(n["box"][3]) < .1][-1]
                long = float(m["text"][:-2]) * scale
                seen["length"] += 1
                edges = [(x_of(shot["at"]), scale * (shot["end"] - shot["at"])) for shot in data["shots"]] + [(n["box"][0] - .5, n["box"][2] + 1) for n in rest if n["what"] == "slab"]
                if line[2] > long + 1.5 or not any(abs(line[0] - 1 - x) < 1.5 and abs(w - long) < 1.5 for x, w in edges) or max(m["box"][0] - line[0] - long, line[0] - m["box"][0] - m["box"][2]) > 30:
                    blame("length", m["text"], line, long)
                runs.setdefault(("length", m["text"]), []).append((one["t"], line[2] - long))
        # A clip runs under the pointer: what is painted in its cell is its picture at that share of it, and before it has come nothing is.
        for c in at_work["看素材"]:
            cell, n = next(((cell, n) for n, cell in enumerate(setting["cells"]) if cell["x"] - 1 <= c["x"] <= cell["x"] + cell["w"] + 1 and cell["y"] <= c["y"] <= cell["y"] + cell["h"]), (None, None))
            pictures = [m for m in rest if cell and m["what"] == "image" and m["box"][0] >= cell["x"] - 1 and m["box"][0] + m["box"][2] <= cell["x"] + cell["w"] + 1 and m["box"][1] >= cell["y"] - 1 and m["box"][1] + m["box"][3] <= cell["y"] + cell["h"] + 1]
            seen["clip"] += 1
            if len(pictures) < 2:
                blame("clip", "nothing there yet")
                continue
            # The first is the still of the cell; one that is carried past is painted later.
            last, share = pictures[1], min(.999, max(0, (c["x"] - cell["x"]) / cell["w"]))
            x, y, w, h = last["from"]
            sheet = data["play" if cell["whole"] else "thumbs"]
            picture = last["sheet"] * sheet["cols"] * sheet["rows"] + int((y + h / 2) // sheet["h"]) * sheet["cols"] + int((x + w / 2) // sheet["w"])
            if cell["whole"]:
                right = last["film"] and abs(setting["times"][picture] - (int(share * cell["count"]) + .5) / cell["count"] * film) < 1
            else:
                right = not last["film"] and any(picture == cell["first"] + int(min(.999, max(0, share + slip)) * cell["count"]) for slip in (-.002, 0, .002))
            if not right:
                blame("clip", n, share, picture, cell["first"])
        # The row somebody reads is framed whole, and no other with it.
        for c in at_work["讀參數"]:
            seen["row"] += 1
            frame = next(([x, y, w, h] for x, y, w, h in slabs if w > 90 and x <= c["x"] <= x + w and abs(y + h / 2 - c["y"]) < 11), None)
            texts = [m["box"] for m in rest if m["what"] == "text" and frame and m["box"][0] < frame[0] + frame[2] and m["box"][0] + m["box"][2] > frame[0]]
            inside = [b for b in texts if b[1] >= frame[1] - 1 and b[1] + b[3] <= frame[1] + frame[3] + 1]
            if not inside or max(b[1] for b in inside) - min(b[1] for b in inside) > 4 or any(b not in inside and b[1] < frame[1] + frame[3] - 2 and b[1] + b[3] > frame[1] + 2 for b in texts):
                blame("row", frame, c["thing"])
        for c in at_work["聽聲音"]:
            runs.setdefault(("listen", c["thing"]), []).append((one["t"], data["tracks"][c["told"]["track"]]["wave"][min(599, int(c["told"]["second"] / film * 600))]))
    for (kind, what), all_of_it in runs.items():
        for many in np.split(np.array(all_of_it), np.flatnonzero(np.diff([t for t, _ in all_of_it]) > .35) + 1):
            if kind == "length" and len(many) > 5 and abs(many[:, 1].max()) > 2:
                wrong.append((kind, round(many[0, 0], 2), what, many[:, 1].max()))
            if kind == "accent":
                loudest = max(range(len(data["tracks"])), key=lambda k: swell(data["tracks"][k]["wave"], what, film))
                row = setting["rows"]["sounds"][loudest]
                if not row["y"] < many[:, 1].max() <= row["y"] + row["h"] + 1:
                    wrong.append((kind, round(many[0, 0], 2), what, "held against another sound"))
            if kind == "listen" and np.mean(many[:, 1] > .02) < .5:
                wrong.append((kind, round(many[0, 0], 2), what, "silence"))
            seen["runs"] += 1
    return wrong, seen


def covering(data, setting, frames):
    """The frames with a note, those in which one lies on a text, a name tag or a pointer, and every pair of notes on each other."""
    film, all_of_them, over, each_other = data["film"]["seconds"], 0, [], []
    on = lambda a, b, slack=1: a[0] < b[0] + b[2] - slack and b[0] < a[0] + a[2] - slack and a[1] < b[1] + b[3] - slack and b[1] < a[1] + a[3] - slack
    for one in frames:
        notes, panels = [m for m in one["marks"] if m["notes"]], []
        for i, m in enumerate(notes):
            if m["what"] == "text" and m["alpha"] > .5:
                x, y, w, h = m["box"]
                panels.append((m["text"], next((n["box"] for n in notes[:i][::-1][:1] if n["what"] == "slab"), [x, y, w, h])))
        if not panels:
            continue
        all_of_them += 1
        texts = [(m["text"], m["box"]) for m in one["marks"] if not m["notes"] and m["what"] == "text" and m["alpha"] > .5 and m["box"][1] < setting["end"]]
        if one["t"] > setting["settled"]:
            lanes, scale = setting["rows"]["lanes"], 1070
            texts += [("name", [114 + shot["at"] / film * scale, lanes[min(shot.get("lane") or 0, 2)]["y"] + 2, min(110, (shot["end"] - shot["at"]) / film * scale), 10]) for shot in data["shots"] if (shot["end"] - shot["at"]) / film * scale > 30 and not shot.get("lane")]
        texts += [(c["job"], [c["tag"][k] for k in "xywh"]) for c in one["crew"]] + [("pointer of " + c["job"], [c["x"], c["y"], 13, 19]) for c in one["crew"]]
        found = [(told, text) for told, panel in panels for text, box in texts if on(panel, box)]
        if found:
            over.append((round(one["t"], 1), *found[0]))
        each_other += [(round(one["t"], 1), a[0], b[0]) for a, b in itertools.combinations(panels, 2) if on(a[1], b[1])]
    return all_of_them, over, each_other


def what_is_painted_is_true(data, tab, *kinds):
    setting, frames = painted(tab)
    wrong, seen = painted_falsely(data, tab, setting, frames)
    assert wrong == [] and set(kinds) <= set(seen), (wrong[:6], len(wrong), seen)
    noted, over, each_other = covering(data, setting, frames)
    assert each_other == [] and noted > 10 and len(over) < .05 * noted, (len(over), noted, over[:12], each_other[:6])
    return setting, frames


def test_what_is_painted_beside_the_pointers_is_true_and_covers_nothing(shown):
    name, data, _, tab = shown
    what_is_painted_is_true(data, tab, "ruler", "length", "clip", "row", *(("subtitle", "accent") if name == "cafe" else ()))


def test_what_is_painted_beside_the_pointers_of_a_project_is_true_and_covers_nothing(edited):
    _, data, tab = edited
    what_is_painted_is_true(data, tab, "ruler", "length", "clip", "row", "subtitle", "accent")


def told_anew(browser, tab, folder, change):
    """The page of another film: the same one, with some of what was read from it changed."""
    text = pathlib.Path(urllib.request.url2pathname(urllib.parse.urlsplit(tab.url).path)).read_text(encoding="utf-8")
    head, rest = text.split('id="data">', 1)
    data, tail = rest.split("</script>", 1)
    data = json.loads(data)
    change(data)
    (folder / "other.html").write_text(f'{head}id="data">{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>{tail}', encoding="utf-8")
    return data, *opened(browser, folder / "other.html")


def titles(tab, kind):
    return [step["title"] for step in of_kind(tab.evaluate("show.steps"), kind)]


@pytest.mark.parametrize("silence", [(200, 400), (120, 500)])
def test_a_sound_that_stops_in_the_middle_is_told_by_its_stretches_and_heard_where_it_sounds(shown, browser, tmp_path, silence):
    if shown[0] != "cafe":
        return
    a, b = silence

    def change(data):
        loud, low = (track["wave"] for track in data["tracks"])
        low[a:b], loud[a:b] = loud[a:b], [0] * (b - a)
        low[:a] = [0] * a
        low[b:] = [0] * (600 - b)

    data, tab, problems = told_anew(browser, shown[-1], tmp_path, change)
    said = titles(tab, "sound")
    what_is_painted_is_true(data, tab, "accent")
    tab.close()
    ends = [clock(n * 27 / 600) for n in (a, b)]
    assert problems == [] and not [one for one in said if "整條" in one]
    assert said[0].startswith("聲音 1　鋪在 0:00.0 到 " + ends[0]) and f"、{ends[1]} 到 " in said[0] and said[1].startswith(f"聲音 2　鋪在 {ends[0]} 到 {ends[1]}"), said


def test_a_cut_is_held_against_the_sound_that_swells_there_and_nobody_listens_to_pauses(shown, browser, tmp_path):
    """The first sound only hums under the accents of the second; the third is mostly pauses, none of them long enough to end it."""
    if shown[0] != "cafe":
        return

    def change(data):
        loud = data["tracks"][0]["wave"]
        data["tracks"] = [{"file": True, "wave": [round(.2 + level * .15, 2) for level in loud]}, {"file": True, "wave": loud}, {"file": True, "wave": [.6 if i % 25 < 7 else 0 for i in range(600)]}]

    data, tab, problems = told_anew(browser, shown[-1], tmp_path, change)
    setting, frames = painted(tab)
    wrong, seen = painted_falsely(data, tab, setting, frames)
    heard = {c["told"]["track"] for one in frames for c in one["crew"] if c["job"] == "聽聲音" and c["pressed"]}
    tab.close()
    assert problems == [] and wrong == [] and seen["accent"] > 10 and heard == {0, 1}, (wrong[:5], seen, heard)


def odd_film(make, folder):
    """Three shots, the middle one from no known clip, and a sound without a file."""
    film = small_film(folder / "film.mp4", ("testsrc", 2), ("smptebars", 2.5), ("mandelbrot", 1.5), sound=True)
    clips = [small_film(folder / f"{source}.mp4", (source, long)) for source, long in (("testsrc", 5), ("mandelbrot", 4))]
    path = pathlib.Path(make(film, "--clips", *clips, cwd=folder).stdout.strip())
    assert [shot["clip"] for shot in data_in(path)["shots"]] == [0, None, 1]
    return path


@pytest.mark.parametrize("n, more", [(1, {"back": True, "rate": 1}), (3, {"about": True, "rate": 1})])
def test_a_shot_that_stays_as_long_when_its_speed_is_set_gives_the_pointer_something_to_do(make, browser, tmp_path, n, more):
    first, _ = opened(browser, odd_film(make, tmp_path))
    _, tab, problems = told_anew(browser, first, tmp_path, lambda data: data["shots"][n - 1].update(more))
    # The change of speed is the last operation here, so it is looked at to its end.
    out = tab.evaluate(SAMPLED.replace(") - 1.5", ")"))
    first.close()
    tab.close()
    assert problems == [] and sum(c["job"] == "調速度" and c["thing"] == f"shot {n}" for one in out for c in one["crew"]) > 8 and [one for one in resting(out) if one[0] == "調速度"] == []


def test_a_film_of_one_shot_is_no_longer_than_one_operation_after_the_other_would_be(make, tmp_path, browser):
    path = pathlib.Path(make(small_film(tmp_path / "film.mp4", ("smptebars", 5), sound=True), cwd=tmp_path).stdout.strip())
    tab, problems = opened(browser, path)
    work, total = lasts(tab)
    tab.close()
    assert problems == [] and work <= 5.46 and total <= 23.66


def test_a_film_of_three_tracks_is_no_longer_either(make, tmp_path, browser):
    film = small_film(tmp_path / "film.mp4", ("testsrc", 2), ("smptebars", 2), ("mandelbrot", 2))
    _, tab, problems = made(make, browser, tmp_path, film, draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4")], [item(2, 4, "b.mp4")], [item(4, 6, "c.mp4")]]))
    work, total = lasts(tab)
    tab.close()
    assert problems == [] and work <= 16.95 and total <= 36.15


def told_shots(title):
    first, *more = map(int, re.findall(r"\d+", title.split(" 個鏡頭")[0]))
    return range(first, more[-1] + 1) if " 到 " in title.split(" 個鏡頭")[0] else [first, *more]


@pytest.mark.parametrize("n", [2, 7])
def test_the_length_of_a_shot_of_uneven_speed_is_told_as_about_until_it_has_its_speed(edited, browser, tmp_path, n):
    def change(data):
        data["shots"][n - 1].update(about=True, rate=1.37)

    data, tab, problems = told_anew(browser, edited[-1], tmp_path, change)
    shot, steps = data["shots"][n - 1], tab.evaluate("show.steps")
    taken = tab.evaluate("n => shots[n - 1].wide", n)
    assert taken == pytest.approx((shot["end"] - shot["at"]) * 1.37, abs=.01)
    (join,), (pace,) = ([step for step in of_kind(steps, kind) if n in told_shots(step["title"])] for kind in ("join", "speed"))
    frames = tab.evaluate("([a, b]) => { const out = []; for (let t = a; t < b; t += .1) { drawn.length = 0; show.seek(t); out.push(...drawn.map(String)); } return [...new Set(out)]; }", [steps[0]["t0"], pace["a"]])
    tab.close()
    exact = {code(taken + slip) for slip in (0, -.04, .04)}
    told = [text for text in frames if any(one in text for one in exact) and "素材" in text or f"{taken:.2f} 秒" in text]
    assert problems == [] and "約" in join["title"] and len(told) > 1 and all("約" in text for text in told), (join["title"], told)


def test_what_matches_no_clip_is_neither_counted_as_one_nor_given_a_speed(make, tmp_path, browser):
    """Three shots of two clips; the film itself, from which the open shot is taken, is named beside them."""
    tab, problems = opened(browser, odd_film(make, tmp_path))
    said, panels = titles(tab, "import"), {}
    for step in tab.evaluate("show.steps"):
        state = tab.evaluate("t => show.state(t)", step["until"] - .05)
        if step["kind"] in ("drop", "join"):
            panels[state["selected"]["name"]] = drawn_at(tab, step["until"] - .05)
    counted = next(value for name, value in tab.evaluate("show.state(show.joined).film") if name == "素材")
    ending = drawn_at(tab, tab.evaluate("show.total - 1"))
    tab.close()
    assert problems == [] and said == ["匯入 2 段素材和成品影片　共 0:15.0"] and counted == "2 段" and ("2", "素材") in zip(ending, ending[1:])
    assert set(panels) == {"素材 1", "素材 2", "成品影片"} and "來源起點" not in panels["成品影片"] and "100%" not in panels["成品影片"], panels["成品影片"]
    assert {"來源起點", "100%"} <= set(panels["素材 1"])
