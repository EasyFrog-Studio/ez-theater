import csv
import datetime
import json
import pathlib
import re
import subprocess
import sys
import zipfile
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import openpyxl
import pytest
from openpyxl.chart import AreaChart, BarChart, Reference
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from conftest import RECORD_TEXT, ROOT, data_in

EXCEL, SHOWN = ROOT / "examples" / "excel", pathlib.Path(__file__).parent / "shown"
SOURCES = [EXCEL / "source-orders.xlsx", EXCEL / "source-goods.xlsx"]
FILES = {"report": ("--from", *SOURCES), "budget": ()}


@pytest.fixture(scope="module")
def make(tmp_path_factory):
    def run(*args, cwd=None):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "excel.py"), *map(str, args)], cwd=cwd or tmp_path_factory.mktemp("show"),
                              capture_output=True, text=True, encoding="utf-8")
    return run


@pytest.fixture(scope="module", params=[(name, style) for name in FILES for style in ("tech", "cozy")], ids="-".join)
def shown(request, make, browser):
    """One finished page, opened once: its data, what Excel displays for the same file, and the browser tab."""
    name, style = request.param
    done = make(EXCEL / f"{name}.xlsx", *FILES[name], "--style", style)
    assert done.returncode == 0, done.stderr
    path, problems = pathlib.Path(done.stdout.strip()), []
    tab = browser.new_page(viewport={"width": 1280, "height": 720})
    tab.on("pageerror", lambda e: problems.append(str(e)))
    tab.on("console", lambda m: m.type == "error" and problems.append(m.text))
    tab.on("request", lambda r: r.url.startswith(("file:", "data:")) or problems.append(r.url))
    tab.add_init_script(RECORD_TEXT)
    tab.goto(path.as_uri())
    yield data_in(path), json.loads((SHOWN / f"{name}.json").read_text(encoding="utf-8")), tab
    tab.evaluate("for (let t = 0; t < show.total; t += .25) show.seek(t)")
    tab.close()
    assert problems == []


def test_the_finished_picture_has_every_colour_and_text_excel_shows(shown):
    data, excel, tab = shown
    cells = {(c["r"], c["c"]): c for c in data["cells"]}
    spots, colours = [], []
    for r, c, text, back, _, pattern in excel["cells"]:
        cell = cells.get((r - 1, c - 1))
        if not cell or cell.get("bar") or any(m[0] <= r - 1 <= m[2] and m[1] <= c - 1 <= m[3] for m in data["merges"]):
            continue
        spots.append([sum(data["cols"][:c - 1]) + 2, sum(data["rows"][:r - 1]) + 2])
        colours.append([255, 255, 255] if pattern == -4142 else [back & 255, back >> 8 & 255, back >> 16 & 255])
    seen = tab.evaluate("""spots => { show.seek(show.finished); const el = document.querySelector('#stage canvas'), c = el.getContext('2d'), k = el.width / 1280, { x, y, s } = show.place;
        return spots.map(p => [...c.getImageData(Math.round((x + p[0] * s) * k), Math.round((y + p[1] * s) * k), 1, 1).data].slice(0, 3)); }""", spots)
    wrong = [(spot, a, b) for spot, a, b in zip(spots, seen, colours) if max(abs(i - j) for i, j in zip(a, b)) > 14]
    assert len(spots) >= 60 and len(wrong) <= len(spots) * .02, wrong[:5]
    drawn = set(tab.evaluate("drawn"))
    missing = [text for r, c, text, *_ in excel["cells"] if text and not cells.get((r - 1, c - 1), {}).get("hidden") and text not in drawn]
    assert missing == []


def test_every_cell_with_content_has_ink_in_the_finished_picture(shown):
    data, _, tab = shown
    merged = {(m[0], m[1]) for m in data["merges"]}
    boxes = [[sum(data["cols"][:c["c"]]), sum(data["rows"][:c["r"]]), data["cols"][c["c"]], data["rows"][c["r"]]]
             for c in data["cells"] if (c["text"] if "text" in c else c["hidden"]) and (c["r"], c["c"]) not in merged]
    shades = tab.evaluate("""boxes => { show.seek(show.finished); const el = document.querySelector('#stage canvas'), g = el.getContext('2d'), k = el.width / 1280, { x, y, s } = show.place;
        return boxes.map(([l, t, w, h]) => { const d = g.getImageData((x + (l + 3) * s) * k, (y + (t + 3) * s) * k, (w - 6) * s * k, (h - 6) * s * k).data;
          let low = 765, high = 0; for (let i = 0; i < d.length; i += 4) { const sum = d[i] + d[i + 1] + d[i + 2]; low = Math.min(low, sum); high = Math.max(high, sum); } return high - low; }); }""", boxes)
    assert len(boxes) >= 60 and [box for box, shade in zip(boxes, shades) if shade < 150] == []


def test_a_snapshot_is_a_full_size_picture_of_the_moment(shown):
    _, _, tab = shown
    sizes = tab.evaluate("""async () => { const seen = []; for (const t of [show.total * .3, show.finished]) { show.seek(t); const picture = new Image(); picture.src = show.snapshot(); await picture.decode();
        seen.push([picture.naturalWidth, picture.naturalHeight, picture.src.length]); } return seen; }""")
    assert [size[:2] for size in sizes] == [[1920, 1080]] * 2 and sizes[0][2] != sizes[1][2] and min(size[2] for size in sizes) > 100_000


def test_counts_only_grow_and_end_at_the_files_true_totals(shown):
    data, _, tab = shown
    facts = tab.evaluate("Array.from({ length: 200 }, (_, i) => show.state(show.total * i / 199).facts)")
    for name in ("cells", "formulas", "charts"):
        values = [f[name] for f in facts]
        assert values == sorted(values) and (values[0] > 0) == (name == "cells") and values[-1] == data["total"][name]


def read_too_early(data, tab):
    """The formulas that appear before a cell they read."""
    order = {}
    for i, places in enumerate(tab.evaluate("Array.from({ length: 1800 }, (_, i) => show.state(show.total * i / 1799).filled)")):
        for place in places:
            order.setdefault(tuple(place), i)
    assert len(order) == len([cell for cell in data["cells"] if cell["kind"] != "blank"])
    return [cell["formula"] for cell in data["cells"] for r0, c0, r1, c1 in cell.get("refs", []) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)
            if (r, c) in order and (cell["r"], cell["c"]) in order and order[r, c] > order[cell["r"], cell["c"]]]


def test_the_sheet_is_white_paper_in_every_style(shown):
    """The sheet stays light while the work goes on, and the marks on it are seen against the white."""
    _, _, tab = shown
    light, marks = tab.evaluate("""() => { const el = document.querySelector('#stage canvas'), c = el.getContext('2d'), light = [], marks = [];
        show.steps.forEach(({ a, t1 }) => { show.seek((a + t1) / 2); const k = el.width / 1280;
          const { data } = c.getImageData(40 * k, 200 * k, 960 * k, 440 * k); let white = 0, loud = 0;
          for (let i = 0; i < data.length; i += 4) { const most = Math.max(data[i], data[i + 1], data[i + 2]), least = Math.min(data[i], data[i + 1], data[i + 2]); white += least > 225; loud += most - least > 60; }
          light.push(white / data.length * 4); marks.push(loud / data.length * 4); });
        return [light, marks]; }""")
    assert min(light) > .5 and sum(share > .001 for share in marks) >= len(marks) * .8, (light, marks)


def test_no_number_is_seen_that_is_not_true(shown):
    """While formulas are worked out, only numbers appear that stay in the sheet once a step is over."""
    _, _, tab = shown
    told = """times => { const seen = new Set(); times.forEach(t => { const before = drawn.length; show.seek(t); drawn.slice(before).forEach(text => /^-?\\d+(\\.\\d+)?$/.test(text) && seen.add(text)); }); return [...seen]; }"""
    ends = tab.evaluate("[show.open, ...show.steps.flatMap(({ a, t1 }) => [a, t1 + .2])]")
    work = tab.evaluate("show.steps.filter(({ act }) => act === '計算').flatMap(({ t0, t1 }) => Array.from({ length: Math.ceil((t1 - t0) * 20) }, (_, i) => t0 + i / 20))")
    # A table from outside is painted once and then kept as a picture, so the ends come first.
    stays = set(tab.evaluate(told, ends))
    assert len(work) > 40 and set(tab.evaluate(told, work)) - stays == set()


def test_a_formula_is_worked_out_only_after_everything_it_reads(shown):
    data, _, tab = shown
    assert read_too_early(data, tab) == []


def test_the_crew_moves_without_jumping_and_works_all_the_time(shown):
    _, _, tab = shown
    crowd = tab.evaluate("""() => { let jump = 0, shake = 0, busy = 0, before = null, moved = null; const step = 1 / 60;
        for (let t = 0; t < show.total; t += step) { const now = show.state(t).mice; busy += t > show.steps[0].a && t < show.worked && now.some(c => c.pressed);
          if (before) { const go = now.map((c, i) => c.seen > .02 && before[i].seen > .02 ? [c.x - before[i].x, c.y - before[i].y] : null);
            go.forEach((one, i) => { if (!one) return; jump = Math.max(jump, Math.hypot(...one)); if (moved && moved[i]) shake = Math.max(shake, Math.hypot(one[0] - moved[i][0], one[1] - moved[i][1])); }); moved = go; } before = now; }
        return { jump, shake, busy: busy * step / (show.worked - show.steps[0].a), size: before.length }; }""")
    pop = tab.evaluate("() => { let pop = 0, before = null; for (let t = 0; t < show.total; t += 1 / 60) { const now = show.state(t).mice.map(c => c.seen); if (before) now.forEach((seen, i) => { pop = Math.max(pop, Math.abs(seen - before[i])); }); before = now; } return pop; }")
    assert 0 < pop < .2
    assert 8 <= crowd["size"] and crowd["jump"] < 110 and crowd["shake"] < 60 and crowd["busy"] > .98, crowd


def test_every_pointer_in_sight_has_hold_of_something(shown):
    """At work its tip lies on what is lit, moved or pressed; before and after that it is gone within half a second."""
    _, _, tab = shown
    idle, loose, longest = tab.evaluate("""() => { let idle = 0, longest = 0, rest = 0; const since = [], loose = []; for (let t = 0; t < show.total; t += .04) { const { mice, held, window: { tab, icon } } = show.state(t);
        rest = mice.some(c => c.pressed) || t < show.open || t > show.worked ? 0 : rest + .04; longest = Math.max(longest, rest);
        mice.forEach((c, i) => { if (c.pressed || c.seen < .05) since[i] = t; idle = Math.max(idle, t - (since[i] ??= t));
          if (c.pressed && c.y > 165 && !held.some(b => c.x > b.x - 9 && c.x < b.x + b.w + 9 && c.y > b.y - 9 && c.y < b.y + b.h + 9)) loose.push([t, c.x, c.y]); }); } return [idle, loose, longest]; }""")
    assert idle < .5 and loose[:3] == [] and longest < 1.5
    assert tab.evaluate("show.state(1.5).mice.concat(show.state(show.finished).mice).filter(c => c.seen > 0).length") == 0


def test_the_window_works_as_excel_does(shown):
    """Each kind of work has its own tab open and button pressed, and the formula bar holds the file's own formula of the cell in the name box."""
    data, _, tab = shown
    formulas = {f"{get_column_letter(c['c'] + 1)}{c['r'] + 1}": c["formula"] for c in data["cells"] if c.get("formula")}
    seen = tab.evaluate("Array.from({ length: 900 }, (_, i) => { const { tab, icon, name, bar, act } = show.state(show.total * i / 900).window; return { tab, icon, name, bar, act }; })")
    tabs = {act: {w["tab"] for w in seen if w["act"] == act and w["icon"]} for act in {w["act"] for w in seen}}
    assert tabs["計算"] == {"公式"} and tabs["排版"] == {"常用"} and tabs["圖表"] == {"插入"}
    assert [tabs.get(act) for act in ("合併", "整理", "轉換")] == ([{"資料"}, {"常用"}, {"資料"}] if data["sources"] else [None] * 3)
    typed = [w for w in seen if w["bar"].startswith("=")]
    assert len({w["name"] for w in typed}) >= 3
    assert all(formulas[w["name"]].startswith(w["bar"]) for w in typed) and any(formulas[w["name"]] == w["bar"] for w in typed)
    assert {w["icon"] for w in typed if w["icon"]} == ({"fx", "sum", "math"} if data["sources"] else {"sum", "logic"})
    assert {w["icon"] for w in seen if w["act"] == "圖表" and w["icon"]} == {chart["type"] for chart in data["charts"]}
    assert {"檔案", "常用", "插入", "版面配置", "公式", "資料", "校閱", "檢視", "說明", data["name"]} <= set(tab.evaluate("drawn"))


def drawn_at(tab, t):
    return tab.evaluate("t => { show.seek(t); drawn.length = 0; show.seek(t); return drawn; }", t)


def test_the_show_starts_from_the_data_as_it_came_and_the_sheet_is_never_empty(shown):
    data, _, tab = shown
    main = data["sources"][0]["cells"] if data["sources"] else [c for c in data["cells"] if "formula" not in c and c["kind"] == "number"]
    raw = {c.get("raw", c["text"]) for c in main if c.get("text")}
    assert len(raw) >= 20
    for t in (0, 1.5, 3):
        assert raw - set(drawn_at(tab, t)) == set()
    standing = tab.evaluate("Array.from({ length: Math.ceil(show.painted / .1) }, (_, i) => show.items(i * .1).filter(c => c.w > 3).length)")
    assert min(standing) >= .8 * len(main)


def test_nothing_moves_as_a_single_cell(shown):
    """Whatever changes its place does so with the rest of its column or its row."""
    data, _, tab = shown
    alone, moves = tab.evaluate("""() => { const alone = []; let moves = 0; for (let t = 0; t < show.painted; t += .05) { const before = new Map(show.items(t).map(c => [c.id, c]));
        const went = show.items(t + .05).filter(c => before.has(c.id)).map(c => ({ ...c, dx: c.x - before.get(c.id).x, dy: c.y - before.get(c.id).y })).filter(c => Math.abs(c.dx) + Math.abs(c.dy) > .01); moves += went.length;
        went.forEach(c => { if (went.filter(o => (Math.abs(o.x - c.x) < .1 || Math.abs(o.y - c.y) < .1) && Math.abs(o.dx - c.dx) < .1 && Math.abs(o.dy - c.dy) < .1).length < 3) alone.push([t, c.text, c.dx, c.dy]); }); } return [alone, moves]; }""")
    assert alone[:3] == [] and (moves > 1000) == bool(data["sources"])


REPORT = [("read", "訂單", None, [24, 6]), ("join", "依 sku 併入「商品」", [24, 6], [24, 9]), ("drop", "sku", [24, 9], [24, 8]), ("order", "qty", [24, 8], [24, 8]),
          ("rename", "order_no → 訂單編號", [24, 8], [24, 8]), ("title", "咖啡店合併月報", [24, 8], [24, 8]), ("type", "「日期」由文字轉成日期", [24, 8], [24, 8]),
          ("calc", "小計", [24, 8], [24, 9]), ("calc", "毛利", [24, 9], [24, 10]), ("calc", "毛利率", [24, 10], [24, 11]), ("group", "依「分類」加總「小計」", [24, 11], [4, 2]),
          ("total", "合計", [24, 11], [25, 11]), ("calc", "占比", [4, 2], [4, 3]), ("heads", "欄名", None, None), ("columns", "14 欄", None, None),
          ("chart", "各分類營收", None, None), ("chart", "營收占比", None, None)]
BUDGET = [("read", "年度損益", None, [5, 7]), ("calc", "全期", [5, 7], [5, 8]), ("total", "淨利", [5, 8], [6, 8]), ("calc", "成長", [6, 8], [7, 8]),
          ("heads", "欄名", None, None), ("columns", "8 欄", None, None), ("chart", "收入與淨利", None, None)]


def told(tab, steps):
    seen = tab.evaluate("show.steps")
    assert [(s["kind"], s.get("from"), s.get("to")) for s in seen] == [(kind, a, b) for kind, _, a, b in steps]
    assert [(s["title"], words) for s, (_, words, *_) in zip(seen, steps) if words not in s["title"]] == []
    return seen


def test_the_steps_are_those_the_file_proves_each_under_way_when_the_list_says_so(shown):
    data, _, tab = shown
    steps = told(tab, REPORT if data["sources"] else BUDGET)
    assert all(a["t0"] < b["t0"] and b["t0"] - a["t1"] < 1 for a, b in zip(steps, steps[1:]))
    for s in steps:
        texts = set(drawn_at(tab, s["t1"] + .01))
        assert {one["title"] for one in steps if one["t0"] < s["t1"]} <= texts and not {one["title"] for one in steps if one["t0"] > s["t1"] + .02} & texts, s["title"]


def test_several_steps_are_under_way_but_only_one_moves_the_layout(shown):
    data, _, tab = shown
    steps = tab.evaluate("show.steps")
    times = np.arange(steps[0]["t0"] + 1.5, max(s["t1"] for s in steps) - 1.5, .1)
    many = [sum(s["t0"] <= t < s["t1"] for s in steps) for t in times]
    assert min(many) >= 1 and sum(n >= 2 for n in many) >= len(many) / 3, many
    moves = sorted((a, b, s["title"]) for s in steps for a, b in s["moves"])
    assert len(moves) >= (4 if data["sources"] else 0) and [(one, other) for one, other in zip(moves, moves[1:]) if other[0] < one[1] - .001] == []
    went = tab.evaluate("""() => { const out = []; for (let t = show.open; t < show.painted; t += .05) { const before = new Map(show.items(t).map(c => [c.id, c]));
        if (show.items(t + .05).some(c => before.has(c.id) && Math.abs(c.x - before.get(c.id).x) + Math.abs(c.y - before.get(c.id).y) > .01)) out.push(t); } return out; }""")
    assert bool(went) == bool(data["sources"]) and [t for t in went if not any(a - .051 <= t <= b for a, b, _ in moves)] == []


def test_the_list_of_steps_says_what_the_sheet_holds(shown):
    """The rows and columns that stand in a step's table when its line is ticked are the size the line tells."""
    data, _, tab = shown
    checked = 0
    for s in tab.evaluate("show.steps"):
        if not s["to"]:
            continue
        table = next((one for one in data["tables"] if one["top"] == s["table"][0] and one["left"] == s["table"][1]))
        others = [one for one in data["tables"] if one is not table]
        heads = {(r, at) for _, r, at in table["heads"]}
        inside = lambda at, one: one["left"] <= at[1] <= one["right"] and at[0] <= one["bottom"]
        cells = [c for c in tab.evaluate("t => show.items(t)", s["t1"] + .02) if c["w"] > 3 and not c["head"] and not (c["at"] and (tuple(c["at"]) in heads or c["at"][0] < table["top"] or any(inside(c["at"], one) for one in others)))]
        lines = {}
        for c in cells:
            lines.setdefault(round(c["y"]), set()).add(round(c["x"]))
        full = [xs for _, xs in sorted(lines.items()) if len(xs) > 1]
        assert [len(full), len(set().union(*full))] == s["to"], s["title"]
        checked += 1
    assert checked == (13 if data["sources"] else 4)


def test_a_line_is_ticked_when_its_step_is_done_and_not_before(shown):
    _, _, tab = shown
    steps = tab.evaluate("show.steps")
    for s in steps:
        for t in (s["t1"] - .1, s["t1"] + .02):
            done, words = sum(one["t1"] <= t for one in steps), drawn_at(tab, t)
            assert f"{done} / {len(steps)}" in words and words.count("✓") == done, (s["title"], t)


def test_what_the_steps_claim_holds_in_the_files_themselves():
    book, orders, goods = (openpyxl.load_workbook(path, data_only=True).active for path in (EXCEL / "report.xlsx", *SOURCES))
    prices = {row[0]: row for row in goods.iter_rows(min_row=2, values_only=True)}
    lines = list(orders.iter_rows(min_row=2, values_only=True))
    made = [[cell.value for cell in row] for row in book.iter_rows(min_row=3, max_row=26, max_col=11)]
    assert [[row[0], row[4], row[5], row[7]] for row in made] == [[line[0], *prices[line[4]][1:4]] for line in lines] and len(made) == 24
    assert [row[8] for row in made] == [line[5] * prices[line[4]][3] for line in lines]
    assert [book.cell(27, c).value for c in (7, 9, 10)] == [sum(row[c - 1] for row in made) for c in (7, 9, 10)]
    assert {book.cell(r, 13).value: book.cell(r, 14).value for r in range(3, 7)} == {kind: sum(row[8] for row in made if row[5] == kind) for kind in {row[5] for row in made}}


def test_a_file_alone_shows_no_table_from_outside(shown):
    data, _, tab = shown
    outside = tab.evaluate("() => { let seen = 0; const real = drawSourceWindow; drawSourceWindow = (...all) => { seen++; return real(...all); }; for (let t = 0; t < show.total; t += .25) show.seek(t); drawSourceWindow = real; return seen; }")
    assert (outside > 5) == bool(data["sources"])


def opened(browser, page):
    tab, problems = browser.new_page(), []
    tab.on("pageerror", lambda e: problems.append(str(e)))
    tab.add_init_script(RECORD_TEXT)
    tab.goto(page.as_uri())
    tab.evaluate("for (let t = 0; t < show.total; t += .25) show.seek(t)")
    assert problems == []
    return tab


def test_two_months_are_put_under_each_other_and_looked_up_in_a_third_file(make, tmp_path, browser):
    goods = {"P0": ("拿鐵", 120), "P1": ("美式", 95), "P2": ("紅茶", 80)}
    months = {name: [(f"{name}{n:02}", f"P{n % 3}", n + 2) for n in range(count)] for name, count in (("jan", 9), ("feb", 6))}
    for name, lines in months.items():
        (tmp_path / f"{name}.csv").write_text("\n".join(["no,item,qty", *(",".join(map(str, line)) for line in lines)]), encoding="utf-8")
    (tmp_path / "goods.csv").write_text("\n".join(["item,name,price", *(f"{key},{name},{price}" for key, (name, price) in goods.items())]), encoding="utf-8")
    book = openpyxl.Workbook()
    book.active.append(["no", "name", "qty", "price"])
    for no, item, qty in [*months["jan"], *months["feb"]]:
        book.active.append([no, goods[item][0], qty, goods[item][1]])
    book.save(tmp_path / "both.xlsx")
    tab = opened(browser, pathlib.Path(make(tmp_path / "both.xlsx", "--from", *(tmp_path / f"{name}.csv" for name in ("feb", "goods", "jan")), cwd=tmp_path).stdout.strip()))
    told(tab, [("read", "jan", None, [9, 3]), ("append", "feb", [9, 3], [15, 3]), ("join", "依 item 併入「goods」", [15, 3], [15, 5]), ("drop", "item", [15, 5], [15, 4]),
               ("order", "qty", [15, 4], [15, 4]), ("type", "qty", [15, 4], [15, 4])])
    drop = tab.evaluate("show.steps.find(s => s.kind === 'drop').t0")
    assert sum(c["text"] in goods for c in tab.evaluate("t => show.items(t)", drop)) == 15
    placed = {tuple(c["at"]): (c["x"], c["y"]) for c in tab.evaluate("show.items(show.worked)") if c["at"]}
    tab.close()
    assert len(placed) == 64 and all((placed[r, c][0], placed[r, c][1]) == (placed[0, c][0], placed[r, 0][1]) for r, c in placed)


def test_rows_left_out_and_sorted_are_a_step_of_their_own(make, tmp_path, browser):
    lines = [(f"K{n}", n * 7 % 10, 100 + n) for n in range(10)]
    for name, rows in (("all", lines), ("best", sorted(lines, key=lambda line: -line[1])[:6])):
        book = openpyxl.Workbook()
        for row in [("key", "score", "code"), *rows]:
            book.active.append(row)
        book.save(tmp_path / f"{name}.xlsx")
    tab = opened(browser, pathlib.Path(make(tmp_path / "best.xlsx", "--from", tmp_path / "all.xlsx", cwd=tmp_path).stdout.strip()))
    told(tab, [("read", "Sheet", None, [10, 3]), ("rows", "篩選並排序", [10, 3], [6, 3])])
    scores = [c["text"] for c in sorted(tab.evaluate("show.items(show.worked)"), key=lambda c: c["y"]) if c["at"] and c["at"][1] == 1]
    tab.close()
    assert scores == ["score", "9", "8", "7", "6", "5", "4"]


@pytest.mark.parametrize("rows, columns", [((), ()), ((4, 7, 8), ()), ((), ("B",)), ((5,), ("B",))])
def test_a_column_is_worked_out_once_although_rows_or_columns_are_hidden(make, tmp_path, browser, rows, columns):
    book = openpyxl.Workbook()
    book.active.append(["編號", "品項", "數量", "單價", "小計", "含稅"])
    for r in range(2, 14):
        book.active.append([f"A{r}", "茶", r, 10, f"=C{r}*D{r}", f"=E{r}*1.05"])
    for r in rows:
        book.active.row_dimensions[r].hidden = True
    for c in columns:
        book.active.column_dimensions[c].hidden = True
    book.save(tmp_path / "plain.xlsx")
    with zipfile.ZipFile(tmp_path / "plain.xlsx") as old, zipfile.ZipFile(tmp_path / "part.xlsx", "w") as new:
        for name in old.namelist():
            new.writestr(name, old.read(name).replace(b"<v></v>", b"<v>7</v>").replace(b"<v />", b"<v>7</v>").replace(b"<v/>", b"<v>7</v>"))
    tab = opened(browser, pathlib.Path(make(tmp_path / "part.xlsx", cwd=tmp_path).stdout.strip()))
    steps = tab.evaluate("show.steps")
    tab.close()
    assert [step["title"] for step in steps if step["title"].startswith("計算")] == ["計算「小計」欄", "計算「含稅」欄"]
    assert steps[-1]["to"] == [12, 6]


def test_a_button_is_pressed_by_a_mouse(shown):
    _, _, tab = shown
    pressed, missed = tab.evaluate("""() => { let before = null, pressed = 0; const missed = []; for (let t = 1; t < show.total; t += .02) { const now = show.state(t).window; if (now.icon && before && (now.icon !== before.icon || now.tab !== before.tab)) {
        const { x, y, w, h } = show.button(now.tab, now.icon); pressed++; if (!show.state(t).mice.some(c => c.pressed && c.x > x - 2 && c.x < x + w + 2 && c.y > y - 2 && c.y < y + h + 2)) missed.push([t, now.icon]); } before = now; } return [pressed, missed]; }""")
    assert pressed >= 6 and missed == []


def test_every_frame_depends_only_on_its_time_and_the_loop_closes(shown):
    data, _, tab = shown
    shots = tab.evaluate("""() => { const el = document.querySelector('#stage canvas'), shot = t => { show.seek(t); return el.toDataURL(); }, n = show.total;
        return [shot(n * .4), shot(n * .9), shot(n * .4), shot(0), shot(n)]; }""")
    assert shots[0] == shots[2] != shots[1] and shots[3] == shots[4]
    assert 30 < tab.evaluate("show.total") <= (48 if data["sources"] else 38)


# ---- The crew, sampled ten times a second from 1.5 s after the first step begins to 1.5 s before the last one ends.
SAMPLED = """() => { const out = [], from = show.steps[0].t0 + 1.5, till = Math.max(...show.steps.map(s => s.t1)) - 1.5;
    for (let i = 0, t; (t = from + i / 10) <= till; i++) out.push({ t, crew: show.crew ? show.crew(t) : [], places: show.places ? show.places(t) : [] }); return out; }"""


@pytest.fixture(scope="module")
def samples(shown):
    data, _, tab = shown
    return data, tab, tab.evaluate(SAMPLED)


def place_of(c, places):
    return next((p["name"] for p in places if p["x"] <= c["x"] < p["x"] + p["w"] and p["y"] <= c["y"] < p["y"] + p["h"]), "sheet")


def crowded(out, pointers, jobs, places):
    """The samples with too few pointers, jobs or places, and the medians of the three."""
    counts = [(one["t"], len(one["crew"]), len({c["job"] for c in one["crew"]}), len({place_of(c, one["places"]) for c in one["crew"]})) for one in out]
    return [one for one in counts if one[1] < pointers or one[2] < jobs or one[3] < places], [float(np.median([one[i] for one in counts])) for i in (1, 2, 3)]


def tracks(out):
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
    paths, pairs, rows, before = tracks(out), [], [], set()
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
    for who, path in tracks(out).items():
        for i in range(len(path) - 6):
            part = path[i:i + 7]
            if not np.isnan(part).any() and np.ptp(part, axis=0).max() < 3:
                found.append((next(c["job"] for c in out[i]["crew"] if c["who"] == who), out[i]["t"]))
    return found


def longest_calm(tab, out):
    """The longest time the sheet stands as it is, the pointers and their marks left out."""
    changed = tab.evaluate("""([from, to]) => { const kept = [drawCrew, drawMark]; drawCrew = drawMark = () => {}; const small = document.createElement('canvas'), c = small.getContext('2d', { willReadFrequently: true }), out = []; small.width = 500; small.height = 242; let before = null;
        for (let t = from; t <= to; t += .1) { show.seek(t); const el = document.querySelector('#stage canvas'), k = el.width / 1280; c.drawImage(el, 36 * k, 184 * k, 1000 * k, 484 * k, 0, 0, 500, 242);
            const now = c.getImageData(0, 0, 500, 242).data; if (before && now.some((one, i) => Math.abs(one - before[i]) > 12)) out.push(t); before = now; } [drawCrew, drawMark] = kept; return out; }""", [out[0]["t"], out[-1]["t"]])
    ends = [out[0]["t"], *changed, out[-1]["t"]]
    return max((b - a, a) for a, b in zip(ends, ends[1:]))


def test_many_pointers_with_many_jobs_work_in_many_places_at_any_moment(samples):
    data, _, out = samples
    least = (7, 5, 4) if data["sources"] else (5, 4, 3)
    few, usual = crowded(out, *least)
    assert few == [] and all(a > b for a, b in zip(usual, least)), usual


def test_no_two_pointers_do_the_same(samples):
    assert samples[2][0]["crew"] and alike(samples[2]) == []


def test_no_pointer_in_sight_rests_and_the_sheet_goes_on_changing(samples):
    _, tab, out = samples
    assert out[0]["crew"] and resting(out) == [] and longest_calm(tab, out) <= (1.4, 0)


def test_every_column_that_joins_is_carried_by_a_pointer_of_its_own(shown):
    data, _, tab = shown
    paths = tab.evaluate("""() => { const out = {}, join = show.steps.find(s => s.kind === 'join'); if (!join || !show.crew) return out;
        for (let t = join.t0; t < join.t1; t += .05) show.crew(t).filter(c => c.pressed && c.job === '搬欄位').forEach(c => (out[c.thing] ??= []).push([c.who, t, c.x, c.y])); return out; }""")
    assert len(paths) == (3 if data["sources"] else 0)
    assert all(len({who for who, *_ in path}) == 1 and max(p[2] for p in path) - min(p[2] for p in path) > 150 for path in paths.values())
    begins = sorted(path[0][1] for path in paths.values())
    assert all(b - a > .25 for a, b in zip(begins, begins[1:])) and len({round(path[0][3]) for path in paths.values()}) == len(paths)


def values_of(name, data):
    """What a cell of the finished file or of a source holds, read from the files without the show."""
    done = openpyxl.load_workbook(EXCEL / f"{name}.xlsx", data_only=True).active
    raw = [openpyxl.load_workbook(path, data_only=True).active for path in SOURCES] if data["sources"] else []
    return lambda spot: (raw[spot["from"][0]].cell(spot["from"][1] + 1, spot["from"][2] + 1) if spot.get("from") else done.cell(spot["at"][0] + 1, spot["at"][1] + 1)).value


def test_every_statistic_is_that_of_the_marked_range_and_none_is_private(samples):
    """The status bar and the notes, worked out again from the files."""
    data, tab, out = samples
    value, hidden, seen, notes = values_of("report" if data["sources"] else "budget", data), {(c["r"], c["c"]) for c in data["cells"] if c.get("hidden")}, set(), set()
    def say(n):
        near = Decimal(n).quantize(Decimal("1e-4") if abs(n) < 1 else Decimal(".01"), ROUND_HALF_UP)
        return f"{near:,f}".rstrip("0").rstrip(".")

    for t in np.arange(out[0]["t"], out[-1]["t"], .2):
        window, crew = tab.evaluate("t => [show.state(t).window, show.crew ? show.crew(t) : []]", float(t))
        for told in filter(None, [window.get("stat"), *(c.get("told") for c in crew)]):
            if "cells" not in told:
                continue
            spots = told["cells"]
            assert len(spots) >= 2 and not any(spot.get("at") and tuple(spot["at"]) in hidden for spot in spots)
            assert not any(spot.get("from") and spot["from"][0] == 0 and spot["from"][2] in (2, 3) for spot in spots)
            held = [value(spot) for spot in spots]
            numbers = [float(one) for one in held if isinstance(one, (int, float)) and not isinstance(one, bool)]
            assert None not in held
            if told["kind"] == "stat":
                words = ([f"平均值: {say(sum(numbers) / len(numbers))}"] if numbers else []) + [f"項目個數: {len(held)}"] + ([f"加總: {say(sum(numbers))}"] if numbers else [])
                seen.add(told["words"])
            else:
                texts = drawn_at(tab, float(t))
                if told["words"] not in texts:
                    continue
                bare = [c["r"] for c in data["cells"] if not data["sources"] and c["c"] == 0 and c["r"] > 1 and c["text"] in texts and spots[0].get("at") and value({"at": [c["r"], spots[0]["at"][1]]}) is None]
                words = [f"{len(held) + len(bare)} 筆", *([f"最小 {say(min(numbers))}", f"最大 {say(max(numbers))}"] if numbers else [f"{len(set(held))} 種"]), f"空白 {len(bare)}"]
                notes.add(told["words"])
            assert re.split("　+", told["words"]) == words, (t, told)
    assert len(seen) >= 3 and len(notes) >= 3


def test_what_is_checked_and_compared_is_in_the_files(samples):
    data, _, out = samples
    formulas, cells = {(c["r"], c["c"]): c["formula"] for c in data["cells"] if c.get("formula")}, {(c["r"], c["c"]): c for c in data["cells"]}
    worked, joined = set(), set()
    for told in (c["told"] for one in out for c in one["crew"] if c.get("told")):
        if told["kind"] == "check":
            left, right = told["words"].split(" → ")
            at = tuple(told["at"])
            assert not cells[at].get("hidden") and abs(float(right) - float(cells[at].get("raw", cells[at]["text"]))) < 1e-3, told
            if re.fullmatch(r"=[-+*/().\d]+", left):
                assert abs(eval(left[1:]) - float(right)) < 1e-3
            else:
                assert left == formulas[at]
            worked.add(at)
        if told["kind"] == "compare":
            source = next(c for c in data["sources"][told["from"][0]]["cells"] if [c["r"], c["c"]] == told["from"][1:])
            assert source["text"] == told["words"] and cells[tuple(told["at"])]["text"] == told["words"], told
            joined.add(tuple(told["at"]))
    assert len(worked) >= 3 and (len(joined) >= 3) == bool(data["sources"])


def test_an_arrow_starts_at_what_the_formula_really_reads(samples):
    data, _, out = samples
    refs = {(c["r"], c["c"]): c["refs"] for c in data["cells"] if c.get("refs")}
    traced = [c["told"] for one in out for c in one["crew"] if (c.get("told") or {}).get("kind") == "trace"]
    assert len({tuple(told["at"]) for told in traced}) >= 2 and all(told["refs"] == refs[tuple(told["at"])] for told in traced)


def test_name_tags_leave_the_pressed_button_and_both_bars_free(samples):
    _, tab, out = samples
    assert out[0]["crew"]
    hits = lambda a, b: a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
    wide = tab.evaluate("jobs => { const c = document.createElement('canvas').getContext('2d'); c.font = `800 11px ${FONT}`; return Object.fromEntries(jobs.map(job => [job, c.measureText(job).width])); }", sorted({c["job"] for one in out for c in one["crew"]}))
    for one in out:
        pressed = tab.evaluate("t => { const { tab, icon } = show.state(t).window; return icon ? show.button(tab, icon) : null; }", one["t"])
        taken = [{"x": 0, "y": 138, "w": 1280, "h": 26}, {"x": 0, "y": 692, "w": 1280, "h": 28}, *([pressed] if pressed else [])]
        for c in one["crew"]:
            tag = c["tag"]
            assert not any(hits(tag, box) for box in taken) and 0 <= tag["x"] and tag["x"] + tag["w"] <= 1280 and wide[c["job"]] + 6 <= tag["w"], (one["t"], c)


def test_a_small_odd_workbook_is_worked_on_by_a_crew_as_well(make, tmp_path, browser):
    fewer_categories_than_values().save(tmp_path / "odd.xlsx")
    tab = opened(browser, pathlib.Path(make(tmp_path / "odd.xlsx", cwd=tmp_path).stdout.strip()))
    out, total = tab.evaluate(SAMPLED), tab.evaluate("show.total")
    assert len(out) > 5 and total <= 60
    few, usual = crowded(out, 3, 3, 2)
    assert few == [] and alike(out) == [] and resting(out) == [] and longest_calm(tab, out) <= (1.4, 0), usual
    tab.close()


def test_a_hidden_value_is_nowhere_in_the_page(make, tmp_path):
    page = pathlib.Path(make(EXCEL / "report.xlsx", "--from", *SOURCES, cwd=tmp_path).stdout.strip()).read_text(encoding="utf-8")
    excel = json.loads((SHOWN / "report.json").read_text(encoding="utf-8"))
    secrets = {text for r, c, text, *_ in excel["cells"] if c in (3, 4) and 3 <= r <= 26}
    assert len(secrets) > 10 and [s for s in secrets if s in page] == []


@pytest.mark.parametrize("args, told", [(["nothing.xlsx"], "nothing.xlsx"), ([EXCEL / "report.xlsx", "--sheet", "沒有這頁"], "沒有這頁"),
                                        ([EXCEL / "report.xlsx", "--hide", "沒有這欄"], "沒有這欄")])
def test_a_refusal_names_the_reason_and_writes_nothing(make, tmp_path, args, told):
    done = make(*args, cwd=tmp_path)
    assert done.returncode == 1 and told in done.stderr and list(tmp_path.iterdir()) == []


def test_a_second_run_keeps_the_first_page(make, tmp_path):
    pages = [pathlib.Path(make(EXCEL / "budget.xlsx", "--name", "夜鴿", cwd=tmp_path).stdout.strip()) for _ in range(2)]
    assert pages[0] != pages[1] and all(p.exists() for p in pages) and len(list(pages[0].parent.iterdir())) == 2


@pytest.mark.parametrize("value, number_format", [(123456789012, "#,##0"), (datetime.date(2026, 1, 1), 'yyyy"年"m"月"d"日"')])
def test_a_number_too_wide_for_its_column_shows_signs_as_excel_does_and_never_a_part_of_itself(make, tmp_path, browser, value, number_format):
    book = openpyxl.Workbook()
    book.active.append(["編號", "金額"])
    book.active.append([1, value])
    book.active["B2"].number_format = number_format
    book.active.column_dimensions["B"].width = 6
    book.save(tmp_path / "narrow.xlsx")
    path = pathlib.Path(make(tmp_path / "narrow.xlsx", cwd=tmp_path).stdout.strip())
    tab = browser.new_page()
    tab.add_init_script(RECORD_TEXT)
    tab.goto(path.as_uri())
    drawn = tab.evaluate("() => { show.seek(show.finished); return drawn; }")
    tab.close()
    text = next(c["text"] for c in data_in(path)["cells"] if (c["r"], c["c"]) == (1, 1))
    assert text not in drawn and any(set(t) == {"#"} and len(t) > 2 for t in drawn)


def filled(columns, rows):
    book = openpyxl.Workbook()
    for r in range(rows):
        book.active.append([f"第{c + 1}欄" if r == 0 else r * 10 + c for c in range(columns)])
    return book, book.active


def chart_on(ws, kind, values, categories=None, at="E2"):
    chart = kind()
    chart.add_data(Reference(ws, range_string=f"Sheet!{values}"), titles_from_data=True)
    if categories:
        chart.set_categories(Reference(ws, range_string=f"Sheet!{categories}"))
    ws.add_chart(chart, at)


def one_cell():
    return filled(1, 1)[0]


def fewer_categories_than_values():
    book, ws = filled(3, 6)
    chart_on(ws, BarChart, "$B$1:$B$6", "$A$2:$A$4")
    return book


def area_without_a_single_value():
    book, ws = filled(3, 3)
    ws["D1"] = "預計"
    chart_on(ws, AreaChart, "$D$1:$D$3", "$A$2:$A$3", "F2")
    return book


def column_wider_than_the_stage():
    book, ws = filled(2, 4)
    ws.column_dimensions["A"].width = 250
    return book


def rows_of_the_greatest_height():
    book, ws = filled(3, 5)
    for r in range(1, 6):
        ws.row_dimensions[r].height = 409
    return book


def forty_columns_under_one_title():
    book, ws = filled(40, 9)
    ws.insert_rows(1)
    ws["A1"] = "一整年的大標題"
    ws.merge_cells("A1:AN1")
    return book


def hidden_first_column():
    book, ws = filled(4, 5)
    ws.column_dimensions["A"].hidden = True
    return book


ODD = [one_cell, fewer_categories_than_values, area_without_a_single_value, column_wider_than_the_stage, rows_of_the_greatest_height,
       forty_columns_under_one_title, hidden_first_column]


@pytest.mark.parametrize("style", ["tech", "cozy"])
@pytest.mark.parametrize("workbook", ODD, ids=lambda f: f.__name__)
def test_an_odd_workbook_still_plays_to_the_end(make, tmp_path, browser, workbook, style):
    workbook().save(tmp_path / "odd.xlsx")
    done, problems = make(tmp_path / "odd.xlsx", "--style", style, cwd=tmp_path), []
    assert done.returncode == 0, done.stderr
    tab = browser.new_page()
    tab.on("pageerror", lambda e: problems.append(str(e)))
    tab.goto(pathlib.Path(done.stdout.strip()).as_uri())
    lost = tab.evaluate("""() => { let lost = 0; for (let t = 0; t < show.total; t += .2) { show.seek(t);
        lost += show.state(t).mice.filter(c => !(Number.isFinite(c.x) && Number.isFinite(c.y))).length; } return lost; }""")
    total = tab.evaluate("show.total")
    tab.close()
    assert problems == [] and lost == 0 and total <= 60


def test_what_does_not_fit_the_finished_picture_is_named(make, tmp_path):
    forty_columns_under_one_title().save(tmp_path / "wide.xlsx")
    one_cell().save(tmp_path / "small.xlsx")
    assert "欄" in make(tmp_path / "wide.xlsx", cwd=tmp_path).stderr
    assert make(tmp_path / "small.xlsx", cwd=tmp_path).stderr == ""


def test_a_loan_table_is_worked_out_row_by_row(make, tmp_path, browser):
    """Each row reads the row above through two other columns, so no column can be filled as a whole."""
    rows = "".join(f'<row r="{r}"><c r="A{r}"><f>C{r - 1}*0.01</f><v>{r}</v></c><c r="B{r}"><f>500-A{r}</f><v>{r}</v></c>'
                   f'<c r="C{r}"><f>C{r - 1}-B{r}</f><v>{r}</v></c></row>' for r in range(3, 15))
    book = openpyxl.Workbook()
    book.active.append(["利息", "本金", "餘額"])
    book.active["C2"] = 9000
    book.save(tmp_path / "plain.xlsx")
    with zipfile.ZipFile(tmp_path / "plain.xlsx") as old, zipfile.ZipFile(tmp_path / "loan.xlsx", "w") as new:
        for name in old.namelist():
            new.writestr(name, old.read(name).replace(b"</sheetData>", rows.encode() + b"</sheetData>"))
    page = pathlib.Path(make(tmp_path / "loan.xlsx", cwd=tmp_path).stdout.strip())
    tab = browser.new_page()
    tab.goto(page.as_uri())
    assert len([c for c in data_in(page)["cells"] if "formula" in c]) == 36
    early = read_too_early(data_in(page), tab)
    tab.close()
    assert early == []


def test_a_worker_is_an_arrow_pointer_that_never_turns(shown):
    tab = shown[-1]
    looks = tab.evaluate("""() => [[-200, 0], [200, 0], [0, 200], [0, -200], [0, 0]].map(([dx, dy]) => {
      const el = document.createElement('canvas'), v = el.getContext('2d');
      el.width = el.height = 200;
      LOOK.mouse(v, { at: [100, 100], pressed: false }, k => (k < .05 ? [100, 100] : [100 + dx, 100 + dy]), 0, 1, 1);
      const { data } = v.getImageData(0, 0, 200, 200), solid = [];
      for (let i = 3; i < data.length; i += 4) if (data[i] > 200) solid.push([(i - 3) / 4 % 200, Math.floor((i - 3) / 800)]);
      return { top: Math.min(...solid.map(p => p[1])), left: Math.min(...solid.map(p => p[0])), right: Math.max(...solid.map(p => p[0])), bottom: Math.max(...solid.map(p => p[1])),
        tip: solid.filter(p => p[1] < 104).map(p => p[0]) };
    })""")
    for look in looks:
        assert 92 <= look["top"] <= 101 and look["left"] >= 80, look
        assert 94 <= min(look["tip"]) and max(look["tip"]) <= 112, look
        assert look["right"] - 100 > 100 - look["left"] and look["bottom"] - look["top"] < 70, look
        # The outline of a bare arrow: nothing stands out beside its two back corners.
        assert look["left"] >= 91 and look["right"] <= 137, look


# ---- Small workbooks with stored results, each for something that is easily told wrong.
def put(path, sheets, tweak=None):
    """A workbook with its results stored, as Excel saves it: a cell is a value or a formula with its value."""
    book, stored = openpyxl.Workbook(), []
    book.remove(book.active)
    for title, rows in sheets.items():
        ws, mine = book.create_sheet(title), {}
        for r, row in enumerate(rows, 1):
            for c, given in enumerate(row, 1):
                if given is not None:
                    ws.cell(r, c).value, *kept = given if isinstance(given, tuple) else (given,)
                    mine.update({ws.cell(r, c).coordinate: one for one in kept})
        for cell in ws[1]:
            cell.font = Font(bold=True)
        stored.append(mine)
    if tweak:
        tweak(book.worksheets[0])
    book.save(path.with_suffix(".plain"))
    with zipfile.ZipFile(path.with_suffix(".plain")) as old, zipfile.ZipFile(path, "w") as new:
        for name in old.namelist():
            data, sheet = old.read(name).decode("utf-8", "surrogateescape"), re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", name)
            for at, value in stored[int(sheet[1]) - 1].items() if sheet else ():
                kind = ' t="e"' if str(value).startswith("#") else ' t="str"' if isinstance(value, str) else ""
                data, n = re.subn(rf'<c r="{at}"([^>]*?)( t="\w+")?>(<f>.*?</f>)<v ?/?>(</v>)?', lambda m: f'<c r="{at}"{m[1]}{kind}>{m[3]}<v>{value}</v>', data)
                assert n == 1, (name, at)
            new.writestr(name, data.encode("utf-8", "surrogateescape"))
    return path


DAY = datetime.datetime(2026, 3, 1)


def till(to):
    lines = [("咖啡", 2, 90), ("蛋糕", 1, 120), ("咖啡", 2, 90), ("茶", 1, 60), ("蛋糕", 1, 120), ("茶", 3, 60), ("咖啡", 2, 90), ("水", 1, 20)]
    return put(to / "till.xlsx", {"收銀表": [["品項", "數量", "單價", "金額"], *[[*one, (f"=B{r}*C{r}", one[1] * one[2])] for r, one in enumerate(lines, 2)]]}), put(to / "lines.xlsx", {"收銀": [["品項", "數量", "單價"], *map(list, lines)]})


def used(to):
    stock, use = [("S1", "紅", 5), ("S2", "藍", 6), ("S2", "藍", 6), ("S3", "綠", 9)], [("S2", 3), ("S1", 1), ("S2", 3), ("S3", 2), ("S1", 1), ("S2", 8), ("S3", 2), ("S1", 4)]
    by = {one[0]: one for one in stock}
    made = put(to / "used.xlsx", {"領用表": [["料號", "數量", "顏色", "單價", "費用"], *[[k, q, *by[k][1:], (f"=B{r}*D{r}", q * by[k][2])] for r, (k, q) in enumerate(use, 2)]]})
    return made, put(to / "stock.xlsx", {"庫存": [["料號", "顏色", "單價"], *map(list, stock)]}), put(to / "use.xlsx", {"領用": [["料號", "數量"], *map(list, use)]})


def cut(to):
    """The first of two identical lines is left out: nothing is sorted."""
    lines = [("甲", 1), ("乙", 2), ("甲", 1), ("丙", 3), ("丁", 4), ("戊", 5)]
    return put(to / "cut.xlsx", {"單": [["名", "量"], *map(list, lines[1:])]}), put(to / "all.xlsx", {"全": [["名", "量"], *map(list, lines)]})


def cross(to):
    rate, lines = {"甲": 3.0, "乙": 5.5, "丙": 8.25}, [("A1", "甲", 10), ("A2", "乙", 4), ("A3", "丙", 7), ("A4", "甲", 3), ("A5", "乙", 9), ("A6", "丙", 2)]
    cost = [q * rate[k] for _, k, q in lines]
    rows = [["編號", "級別", "件數", "級距價", "成本", "稅額", "比重", None, "級別", "單位價", "小計", "佔比"]]
    for r, ((n, k, q), one) in enumerate(zip(lines, cost), 2):
        rows.append([n, k, q, (f"=VLOOKUP(B{r},$I$2:$J$4,2,FALSE)", rate[k]), (f"=C{r}*D{r}", one), (f"=E{r}*費率!$B$2", one * .05), (f"=E{r}/$K$5", one / sum(cost))])
        if r < 5:
            kind = list(rate)[r - 2]
            part = sum(one for (_, k, _), one in zip(lines, cost) if k == kind)
            rows[-1] += [None, kind, rate[kind], (f"=SUMIF($B$2:$B$7,I{r},$E$2:$E$7)", part), (f"=K{r}/$K$5", part / sum(cost))]
        if r == 5:
            rows[-1] += [None, "合計", None, ("=SUM(K2:K4)", sum(cost))]
    return [put(to / "cross.xlsx", {"成本": rows, "費率": [["項目", "率"], ["稅", .05]]})]


def gaps(to):
    """Empty inputs, results that are errors, yes and no, dates, and a column that ends early."""
    price, lines = {"P1": 30, "P2": 45, "P3": 12}, [("P1", 2, None), ("P9", 5, None), ("P2", 1, 3), ("P3", 7, None), ("P8", 4, None), ("P1", 6, None), ("P2", 3, 2), ("P3", 9, None)]
    rows = [["料號", "數量", "贈品", "出貨數", "單價", "備註", "到貨", "合格", None, "料號", "定價"]]
    for r, (k, q, more) in enumerate(lines, 2):
        rows.append([k, q, more, (f"=B{r}+C{r}", q + (more or 0)), (f"=VLOOKUP(A{r},$J$2:$K$4,2,FALSE)", price.get(k, "#N/A")), "急件" if r < 7 else None, DAY + datetime.timedelta(r), r % 3 > 0, *([None, *list(price.items())[r - 2]] if r < 5 else [])])
    return [put(to / "gaps.xlsx", {"出貨": rows})]


def lumps(to):
    """More kinds of formulas than get a step of their own, over two tables."""
    how = ["=B{0}+1", "=B{0}*2", "=B{0}-3", "=B{0}*B{0}", "=B{0}+C{0}", "=D{0}+4", "=E{0}*5", "=F{0}-G{0}", "=H{0}+I{0}"]
    rows = [["名", "量", *(f"算{n}" for n in range(1, 10)), None, "項", "值", "倍"]]
    for r in range(2, 8):
        at = {"B": r * 3}
        for n, one in enumerate(how):
            at["CDEFGHIJK"[n]] = eval(re.sub(r"([A-K])\d", r"at['\1']", one.format(r))[1:], {"at": at})
        rows.append([f"列{r}", r * 3, *((one.format(r), at["CDEFGHIJK"[n]]) for n, one in enumerate(how)), *([None, f"項{r}", r * 4, (f"=N{r}*7", r * 28)] if r < 5 else [])])
    return [put(to / "lumps.xlsx", {"算": rows})]


def ranked(to, hide=False):
    lines = [(f"H{n:02}", f"2026-0{n % 9 + 1}-1{n % 9}", n * 37 % 100, "內部" if n % 4 else "外部", n * 3) for n in range(20)]
    (to / "lines.csv").write_text("\n".join(["id,day,score,side,cost", *(",".join(map(str, one)) for one in lines)]), encoding="utf-8")
    best = sorted((one for one in lines if one[3] == "內部"), key=lambda one: -one[2])
    rows = [["編號", "日期", "分數", "費用", "含稅"], *[[n, datetime.datetime.strptime(day, "%Y-%m-%d"), score, cost, (f"=D{r}*1.05", cost * 1.05)] for r, (n, day, score, _, cost) in enumerate(best, 2)]]

    def away(ws):
        for r in (5, 9) if hide else ():
            ws.row_dimensions[r].hidden = True
        ws.column_dimensions["C"].hidden = hide
    return put(to / "ranked.xlsx", {"名單": rows}, away), to / "lines.csv"


def partly_hidden(to):
    return ranked(to, True)


def long(to):
    shops, sales = {f"E{n}": (["台北", "台中", "高雄"][n % 3], 10 + n) for n in range(9)}, [(f"L{n:03}", f"E{n * 7 % 9}", n * 53 % 400 + 1) for n in range(90)]
    rows = [["單", "店", "量", "城市", "坪數", "坪效"], *[[n, s, q, *shops[s], (f"=C{r}/E{r}", q / shops[s][1])] for r, (n, s, q) in enumerate(sales, 2)]]
    more = [[f"L{n}", "E1", 7, *shops["E1"], (f"=C{n}/E{n}", 7 / 11)] for n in range(92, 320)]
    rows += [*more, ["總計", None, ("=SUM(C2:C319)", sum(row[2] for row in [*rows[1:], *more]))]]
    return put(to / "long.xlsx", {"明細表": rows}), put(to / "sales.xlsx", {"明細": [["單", "店", "量"], *map(list, sales), *(row[:3] for row in more)]}), put(to / "shops.xlsx", {"門市": [["店", "城市", "坪數"], *([k, *v] for k, v in shops.items())]})


def tall(to):
    rows = [["流水號", "地區", "一月", "二月", "三月", "總分"], *[[f"N{r}", "東南西北"[r % 4], r * 7 % 90, r * 11 % 80, r * 13 % 70, (f"=SUM(C{r}:E{r})", r * 7 % 90 + r * 11 % 80 + r * 13 % 70)] for r in range(2, 322)]]
    return [put(to / "tall.xlsx", {"大表": rows})]


SMALL = [till, used, cut, cross, gaps, lumps, ranked, partly_hidden, long, tall]


@pytest.fixture(scope="module", params=SMALL, ids=lambda f: f.__name__)
def small(request, make, browser, tmp_path_factory):
    """One of the small workbooks at work: its name, its files, what the page holds and the browser tab."""
    files = request.param(tmp_path_factory.mktemp("small"))
    done = make(files[0], *(["--from", *files[1:]] if files[1:] else []))
    assert done.returncode == 0, done.stderr
    page = pathlib.Path(done.stdout.strip())
    tab = opened(browser, page)
    data, grids = data_in(page), {}
    for path in files:
        rows = list(csv.reader(path.open(encoding="utf-8"))) if path.suffix == ".csv" else [[cell.value for cell in row] for row in openpyxl.load_workbook(path, data_only=True).worksheets[0].iter_rows()]
        name = path.stem if path.suffix == ".csv" else openpyxl.load_workbook(path).sheetnames[0]
        grids[next((i for i, one in enumerate(data["sources"]) if path != files[0] and one["name"] == name), "made")] = rows
    yield request.param.__name__, grids, data, tab
    tab.close()


def test_every_line_of_a_source_finds_its_own_partner(small):
    """Identical lines are kept apart, and a step that sorts or leaves out is told only when the files prove it."""
    name, grids, data, tab = small
    if not data["sources"]:
        return
    sorts = [step["title"] for step in tab.evaluate("show.steps") if step["kind"] == "rows"]
    assert sorts == {"cut": ["只留下需要的列"], "ranked": ["篩選並排序列"], "partly_hidden": ["篩選並排序列"]}.get(name, [])
    seen = {tuple(c["at"]): c["text"] for c in tab.evaluate("show.items(show.worked - .02)") if c["at"]}
    held = [max(c["r"] for c in one["cells"]) for one in data["sources"]]
    assert [c["text"] for c in data["cells"] if c.get("src") and c["src"][1] <= held[c["src"][0]] and (c["r"], c["c"]) not in seen] == []


def test_a_shape_is_told_only_where_it_is_true_and_counts_the_same_in_every_line(small):
    name, _, data, tab = small
    steps, known = tab.evaluate("show.steps"), {}
    for s in steps:
        assert bool(s["to"]) == (s["kind"] not in ("heads", "columns", "chart") and not s["title"].startswith("算出其餘")), s["title"]
        if not s["to"]:
            continue
        table = next(one for one in data["tables"] if [one["top"], one["left"]] == s["table"])
        if s["kind"] != "group" and tuple(s["table"]) in known:
            assert s["from"] == known[tuple(s["table"])], s["title"]
        known[tuple(s["table"])] = s["to"]
        others, heads = [one for one in data["tables"] if one is not table], {(r, at) for _, r, at in table["heads"]}
        lines = {}
        for c in tab.evaluate("t => show.items(t)", s["t1"] + .02):
            r, at = c["at"] or (table["top"], table["left"])
            if c["w"] > 3 and not c["head"] and (r, at) not in heads and r >= table["top"] and not any(one["left"] <= at <= one["right"] and r <= one["bottom"] for one in others):
                lines.setdefault(round(c["y"]), set()).add(round(c["x"]))
        full = [xs for xs in lines.values() if len(xs) > 1]
        assert len(set().union(*full)) == s["to"][1] and (name in ("long", "tall") or len(full) == s["to"][0]), (s["title"], s["to"], len(full))
    if name in ("long", "tall"):
        assert {s["to"][0] for s in steps if s["to"]} == {len(data["sources"] and small[1][0] or small[1]["made"]) - 1}


def test_no_formula_stands_before_a_cell_it_reads(small):
    _, _, data, tab = small
    if small[0] not in ("long", "tall"):
        assert read_too_early(data, tab) == []


NUMBER = lambda one: isinstance(one, (int, float)) and not isinstance(one, bool)
ERROR = lambda one: isinstance(one, str) and one.startswith("#")
KIND_OF = lambda one: "數字" if NUMBER(one) else "是非" if isinstance(one, bool) else "日期" if isinstance(one, datetime.datetime) else "錯誤值" if ERROR(one) else "文字"


def spoken(n):
    near = Decimal(f"{n:.15g}").quantize(Decimal("1e-4") if abs(n) < 1 else Decimal(".01"), ROUND_HALF_UP)
    text = f"{near:,f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def status(held):
    """What Excel tells of marked cells: how many are filled, and average and sum of the numbers unless one of them is an error."""
    held = [one for one in held if one is not None]
    numbers = [] if any(map(ERROR, held)) else [one for one in held if NUMBER(one)]
    figures = [f"平均值: {spoken(sum(numbers) / len(numbers))}", f"加總: {spoken(sum(numbers))}"] if numbers else []
    return "　".join([*figures[:1], f"項目個數: {len(held)}", *figures[1:]])


def summed_up(held):
    rest = [one for one in held if one not in (None, "")]
    return "　".join([f"{len(held)} 筆", *([f"最小 {spoken(min(rest))}", f"最大 {spoken(max(rest))}"] if all(map(NUMBER, rest)) else [f"{len(set(rest))} 種"]), f"空白 {len(held) - len(rest)}"])


def tasks_of(tab, job):
    return tab.evaluate("job => CREW.filter(one => one.job === job).flatMap(({ tasks }) => tasks.map(({ t0, t1, told }) => ({ t0, t1, told })))", job)


def test_what_is_told_of_a_column_is_told_of_the_whole_column_and_drawn(small):
    """The notes as they are drawn, worked out again from the files; a column that the page holds in part is not spoken of."""
    name, grids, data, tab = small
    done = grids["made"]
    ends = {0: {"cross": 7, "gaps": 9, "lumps": 7, "till": 9, "used": 9, "cut": 6, "ranked": 16}.get(name, 0)}
    for table in data["tables"]:
        ends[table["left"]] = ends[0] if table["left"] == 0 else 4
    told = tasks_of(tab, "profile")
    assert bool(told) == (name not in ("long", "tall", "cut", "partly_hidden")) or name == "cut", name
    for task in told:
        spots = task["told"]["cells"]
        if all(spot.get("at") for spot in spots):
            column = {spot["at"][1] for spot in spots}
            assert len(column) == 1
            c, left = min(column), max(at for at in ends if at <= min(column))
            whole = [done[r][c] for r in range(1, ends[left])]
        else:
            whole = []
        wanted = {summed_up(whole), summed_up([one and f"{one} " for one in whole])} if whole else set()
        for i, table in grids.items():
            if i != "made":
                left = [row for row in table[1:] if row[0] in {row[0] for row in done}]
                wanted |= {summed_up([row[k] for row in rows]) for k in range(len(table[0])) for rows in ([table[1:], left] if name == "ranked" else [table[1:]])}
        assert task["told"]["words"] in wanted and task["told"]["words"] in drawn_at(tab, task["t1"]), (task, wanted)
    if name == "gaps":
        assert any(task["told"]["words"].endswith("空白 3") for task in told)


def value_at(grids, spot):
    i, r, c = spot["from"] if spot.get("from") else ("made", *spot["at"])
    return grids[i][r][c]


def test_a_kind_that_is_told_is_that_of_the_value(small):
    _, grids, data, tab = small
    csvs = {i for i, one in enumerate(data["sources"]) if one["name"] == "lines"}
    kinds = tasks_of(tab, "kind")
    assert kinds
    for task in kinds:
        spot = task["told"]
        value = value_at(grids, spot)
        if not csvs:
            assert spot["words"] == KIND_OF(value), (spot, value)
        assert spot["words"] in drawn_at(tab, task["t1"])


def test_the_status_bar_tells_what_excel_tells_of_the_marked_cells(small):
    name, grids, _, tab = small
    seen = tab.evaluate("""() => CREW.filter(one => one.job === 'stat').flatMap(({ tasks, tint }) => tasks.map(({ t0, t1, told }) => { const mark = marks.find(one => one.kind === 'pick' && one.t0 === t0 && one.tint === tint), box = mark.box(t1), place = placeAt(t1);
        return { t1, told, box: onto(place, box), marked: items.filter(item => t1 >= item.born && t1 < goneAt(item) && sayAt(item, t1).text).filter(item => { const [x, y] = middle(placeOf(item, t1)); return x > box.x && x < box.x + box.w && y > box.y && y < box.y + box.h; }).length }; }))""")
    assert seen or name in ("cut",)
    for one in seen:
        held = [value_at(grids, spot) for spot in one["told"]["cells"]]
        turns = next((step for step in tab.evaluate("steps.map(({ kind, a, t1 }) => ({ kind, a, t1 }))") if step["kind"] == "type"), None)
        typed = [held] if name not in ("ranked", "partly_hidden") or one["t1"] > turns["a"] else []
        if name in ("ranked", "partly_hidden") and one["t1"] < turns["t1"]:
            typed.append([f"text {value}" for value in held])
        assert one["told"]["words"] in map(status, typed) and one["marked"] == len(held), one
        assert one["box"]["y"] + one["box"]["h"] <= 668 + 14 and one["told"]["words"] in drawn_at(tab, one["t1"]), one
        assert not any(isinstance(value, datetime.datetime) for value in held) or len(typed) == 2 or typed[0] is not held


def test_a_reckoning_holds_with_the_values_put_in_or_stands_as_the_formula(small):
    name, grids, data, tab = small
    formulas = {(c["r"], c["c"]): c["formula"] for c in data["cells"] if c.get("formula")}
    for task in tasks_of(tab, "check"):
        (left, right), at = task["told"]["words"].split(" → "), tuple(task["told"]["at"])
        reads = [grids["made"][int(row) - 1][openpyxl.utils.column_index_from_string(col) - 1] for col, row in re.findall(r"\b([A-Z])\$?(\d+)", formulas[at])]
        assert abs(float(right) - grids["made"][at[0]][at[1]]) < 1e-3
        if re.search("[A-Za-z!]", re.sub(r"\$?[A-Z]\$?\d+", "", formulas[at])) or not all(map(NUMBER, reads)):
            assert left == formulas[at], task
        else:
            assert re.fullmatch(r"=[-+*/().\d]+", left) and abs(eval(left[1:]) - float(right)) < 1e-3, task
        assert task["told"]["words"] in drawn_at(tab, task["t1"])
    if name in ("cross", "gaps", "till", "used"):
        assert len(tasks_of(tab, "check")) >= 2


# How few pointers, jobs and places there may be where a file has little to work on.
FEW = {"cross": (3, 3, 2), "gaps": (3, 3, 2), "lumps": (3, 3, 2), "used": (3, 3, 2), "ranked": (2, 2, 2), "long": (3, 3, 2)}


def test_the_crew_of_a_small_workbook_moves_as_well_as_that_of_a_big_one(small):
    name, _, _, tab = small
    out = tab.evaluate(SAMPLED)
    few, usual = crowded(out, *FEW.get(name, (1, 1, 1)))
    assert few == [] and alike(out) == [] and resting(out) == [] and longest_calm(tab, out) <= (1.4, 0), usual


def test_nobody_flies_and_nobody_presses_on_what_is_out_of_sight(small):
    _, _, _, tab = small
    most, loose = tab.evaluate("""() => { let most = 0, before = null; const loose = []; for (let t = 0; t < show.total; t += 1 / 60) { const now = show.crew(t), all = show.state(t).mice;
        if (before) all.forEach((c, i) => { if (c.seen > .02 && before[i].seen > .02) most = Math.max(most, Math.hypot(c.x - before[i].x, c.y - before[i].y)); }); before = all;
        const { held } = show.state(t); now.forEach(c => { if (c.pressed && c.y > 165 && !held.some(b => c.x > b.x - 9 && c.x < b.x + b.w + 9 && c.y > b.y - 9 && c.y < b.y + b.h + 9)) loose.push([t, c.job]); }); }
        return [most, loose.slice(0, 5)]; }""")
    assert most < 110 and loose == []


def test_a_long_table_is_drawn_while_it_is_scrolled(small):
    name, grids, _, tab = small
    if name != "tall":
        return
    run = tab.evaluate("steps[0].scroll")
    seen = [set(drawn_at(tab, run["t0"] + (run["t1"] - run["t0"]) * u)) for u in (.25, .4, .5, .6)]
    named = [{row[0] for row in grids["made"][1:]} & one for one in seen]
    assert all(len(one) > 12 for one in named) and "N300" in named[2] and not named[0] & named[2], [sorted(one)[:3] for one in named]



@pytest.mark.parametrize("columns, rows", [(24, 80), (30, 60)])
def test_a_broad_table_fills_the_window_while_it_is_worked_on(make, tmp_path, browser, columns, rows):
    table = [["編號", *(f"指標{c}" for c in range(columns)), "總分"], *[[f"R{r:03}", *((r * c) % 97 for c in range(columns)), (f"=SUM(B{r + 1}:{openpyxl.utils.get_column_letter(columns + 1)}{r + 1})", sum((r * c) % 97 for c in range(columns)))] for r in range(1, rows)]]
    tab = opened(browser, pathlib.Path(make(put(tmp_path / "broad.xlsx", {"總表": table}), cwd=tmp_path).stdout.strip()))
    t, inside = tab.evaluate("(() => { const t = steps.find(one => one.kind === 'calc').t0 + .1, place = placeAt(t); return [t, items.filter(item => item.cell && !item.cell.c && item.cell.r && place.y + (placeOf(item, t).y + 10) * place.s < AREA.y + AREA.h).map(item => item.cell.text)]; })()")
    ends = tab.evaluate("t => { const rects = [], real = CanvasRenderingContext2D.prototype.rect; CanvasRenderingContext2D.prototype.rect = function (x, y, w, h) { rects.push([x, y, w, h]); real.call(this, x, y, w, h); }; const c = document.createElement('canvas').getContext('2d'); drawPaper(c, gridAt(t), placeAt(t), t, false); CanvasRenderingContext2D.prototype.rect = real; const [, y, , h] = rects[0]; return [y + h, AREA.y + AREA.h]; }", t)
    assert len(inside) > 25 and set(inside) <= set(drawn_at(tab, t)) and ends[0] == ends[1], (len(inside), ends)
    tab.close()

# ---- Where the notes stand.
COVERED = """() => { const c = document.createElement('canvas').getContext('2d'); c.font = `700 12px ${FONT}`;
    const boxOf = (n, t) => { const place = placeAt(t), [x, y] = n.at(t), w = c.measureText(n.words).width + 14; return { x: clamp(place.x + x * place.s - w / 2, AREA.x + 2, SIDE - w - 4), y: clamp(place.y + y * place.s - 10, AREA.y + 2, AREA.y + AREA.h - 22), w, h: 20 }; };
    const over = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
    let seen = 0, tagged = 0, crossed = 0, filled = 0; notes.forEach(n => { for (let t = n.t0 + .12; t < n.t1 - .12; t += .1) { const box = boxOf(n, t); seen++;
      tagged += crewAt(t).some(k => over(box, k.tag) > 60); crossed += notes.some(m => m !== n && t > m.t0 && t < m.t1 && over(box, boxOf(m, t)) > 60);
      filled += items.some(i => { if (t < i.born || t > goneAt(i) || !sayAt(i, t).text) return false; const o = onto(placeAt(t), placeOf(i, t)); return over(box, o) > .3 * Math.min(o.w * o.h, box.w * box.h); }); } });
    return { seen, tagged: tagged / seen, crossed: crossed / seen, filled: filled / seen }; }"""


def test_a_note_leaves_what_it_explains_and_the_name_tags_free(shown):
    told = shown[-1].evaluate(COVERED)
    assert told["seen"] > 100 and told["filled"] < .1 and told["tagged"] < .03 and told["crossed"] < .03, told


def test_a_note_of_a_small_workbook_stands_free_as_well(small):
    told = small[-1].evaluate(COVERED)
    assert told["seen"] > 5 and told["filled"] < .1 and told["tagged"] < .03 and told["crossed"] < .03, told



def test_no_note_lies_across_a_title_that_spans_columns(shown):
    data, _, tab = shown
    spans, crossed = tab.evaluate("""() => { const c = document.createElement('canvas').getContext('2d'); c.font = `700 12px ${FONT}`;
        const spans = items.filter(({ cell }) => cell && cell.box.w > SHEET.cols[cell.c] + 1);
        return [spans.length, notes.filter(note => spans.some(item => { const t = (note.t0 + note.t1) / 2, place = placeAt(t), [x, y] = note.at(t), w = c.measureText(note.words).width + 14, left = place.x + x * place.s - w / 2, top = place.y + y * place.s - 10, box = onto(place, item.cell.box);
            return item.born < t && Math.min(left + w, box.x + box.w) - Math.max(left, box.x) > 2 && Math.min(top + 20, box.y + box.h) - Math.max(top, box.y) > 3; })).map(({ words }) => words)]; }""")
    assert spans or not data["sources"]
    assert crossed == []

LINES = """t => { show.seek(t); const real = CanvasRenderingContext2D.prototype.fillText, out = []; CanvasRenderingContext2D.prototype.fillText = function (text, x, y, ...more) { const { width, actualBoundingBoxAscent: up, actualBoundingBoxDescent: down } = this.measureText(text);
    out.push({ text, x, y: y - up, w: width, h: up + down }); return real.call(this, text, x, y, ...more); }; drawPane(document.createElement('canvas').getContext('2d'), steps, { grid: gridAt(t) }, t); CanvasRenderingContext2D.prototype.fillText = real; return out.filter(one => one.x > 1050 && one.text !== '✓'); }"""


def test_title_and_shape_of_a_step_stand_apart_and_no_tag_covers_a_title(shown):
    _, _, tab = shown
    titles, checked = {step["title"] for step in tab.evaluate("show.steps")}, 0
    for t in tab.evaluate("Array.from({ length: 60 }, (_, i) => show.steps[0].t0 + .5 + (show.worked - show.steps[0].t0 - .6) * i / 59)"):
        texts = tab.evaluate(LINES, t)
        named = [one for one in texts if one["text"] in titles or one["text"].endswith("…")]
        shapes = [one for one in texts if "欄" in one["text"] and "×" in one["text"]]
        for one in named:
            below = [other["y"] - one["y"] - one["h"] for other in shapes if other["y"] > one["y"]]
            assert not below or min(below) >= 1.5, (t, one, min(below))
        for tag in (c["tag"] for c in tab.evaluate("t => show.crew(t)", t) if c["job"] == "勾進度"):
            hit = [one["text"] for one in named if tag["x"] < one["x"] + one["w"] and one["x"] < tag["x"] + tag["w"] and tag["y"] < one["y"] + one["h"] - 1 and one["y"] + 1 < tag["y"] + tag["h"]]
            assert hit == [], (t, tag, hit)
            checked += 1
    assert checked > 20


@pytest.mark.parametrize("name, told", [("月報", True), ("二〇二六年第一季", True), ("一二三四五六七八九十" * 3, False)])
def test_saved_is_told_beside_the_name_of_the_sheet_and_never_over_the_search_box(make, tmp_path, browser, name, told):
    book = openpyxl.Workbook()
    book.active.title = name
    [book.active.append(row) for row in (["項目", "量"], ["茶", 2], ["咖啡", 3])]
    book.save(tmp_path / "one.xlsx")
    tab = opened(browser, pathlib.Path(make(tmp_path / "one.xlsx").stdout.strip()))
    at = tab.evaluate("""() => { const all = {}, own = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function (text, x, ...more) { all[text] = [x, x + this.measureText(text).width]; return own.call(this, text, x, ...more); };
      for (let t = 0; t < show.total; t += .1) show.seek(t); CanvasRenderingContext2D.prototype.fillText = own; return all['已儲存'] ?? null; }""")
    wide = tab.evaluate("name => { const c = canvas(9, 9).getContext('2d'); c.font = `600 12px ${FONT}`; return c.measureText(name).width; }", name)
    tab.close()
    assert (at is not None) == told and (not told or 212 + wide < at[0] and at[1] < 475), (at, wide)
