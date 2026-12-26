import base64
import io
import json
import pathlib
import sys

import numpy as np
import pytest
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent.parent / "skills" / "ez-showtime"
sys.path.insert(0, str(ROOT / "scripts"))
from readers import webpage  # noqa: E402

HEAD = "<!DOCTYPE html>\n<html>\n<head>\n<meta charset='utf-8'>\n<style>body { margin: 0; font: 20px sans-serif }</style>\n</head>\n"


@pytest.fixture
def written(tmp_path):
    def write(body, name="page.html", head=HEAD):
        path = tmp_path / name
        path.write_text(head + body, encoding="utf-8")
        return path
    return write


@pytest.fixture(autouse=True)
def short_rest(request, monkeypatch):
    """Pages that come to rest at once need no patience."""
    if "takes_its_time" not in request.node.name:
        monkeypatch.setattr(webpage, "REST", 250)


def image_in(uri):
    return Image.open(io.BytesIO(base64.b64decode(uri.partition(",")[2]))).convert("RGB")


def picture(data, name):
    return np.concatenate([np.asarray(image_in(tile), float) for tile in data[name]["tiles"]])


def parts(data):
    assert data.get("sections"), "the page is not told in parts"
    return data["sections"]


def states(data):
    """The page after every step, put together from what each one changed, on its ground colour: (part, stage, picture)."""
    out, laid = [], []
    assert data.get("states"), "the page is not told in states"
    for state in data["states"]:
        laid += [(image_in(uri), (x, y)) for x, y, _, _, uri in state["patches"]]
        now = Image.new("RGB", (1280, 9600), state["ground"])
        for one, place in laid:
            now.paste(one, place)
        out.append((parts(data)[state["part"]]["name"], state["stage"], np.asarray(now.crop((0, 0, 1280, max(800, state["h"]))), int)))
    return out


def stages(data, k):
    return [state for state in data["states"] if state["part"] == k]


@pytest.fixture
def exact(monkeypatch):
    """Pictures without the losses of JPEG, so that they can be compared point by point."""
    def encoded(image):
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    monkeypatch.setattr(webpage, "encoded", encoded, raising=False)


def source(data):
    return [row for part in parts(data) for row in part["source"]]


def rules(data, part=0):
    """The rules of a part as (line, text)."""
    return [(rule[0][0], " ".join(text for _, text, _ in rule)) for rule in (data["rules"][i] for i in parts(data)[part]["rules"])]


def fine(part):
    """What a pixelated picture no longer has: everything smaller than blocks of ten points."""
    image = Image.fromarray(part.astype(np.uint8)).convert("L")
    small = image.resize((max(1, image.width // 10), max(1, image.height // 10)), Image.BOX).resize(image.size, Image.BILINEAR)
    return (np.asarray(image, float) - np.asarray(small, float)).ravel()


def asked(path, script, wide=1280):
    """What a plain browser says about the page, and its picture; closed again, as the reader opens one of its own."""
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-gpu", "--disable-lcd-text"])
        tab = browser.new_page(viewport={"width": wide, "height": 800})
        tab.goto(path.as_uri())
        tab.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        said = tab.evaluate(script), np.asarray(Image.open(io.BytesIO(tab.screenshot(full_page=True))).convert("RGB"), float)
        browser.close()
    return said


def words_in(data):
    bare = [{**state, "patches": None} for state in data["states"]]
    return json.dumps({key: value for key, value in data.items() if key not in ("full", "phone", "narrower", "states")} | {"told": bare}, ensure_ascii=False)


SHOP = """<body>
<nav class="bar"><a href="#a">家</a><a href="#b">貨</a></nav>
<main>
<section class="top big"><h1>早安</h1>
<p>一段話</p></section>
<section id="goods"><div class="row"><b>一</b><b>二</b></div></section>
<div class="card">甲</div>
<div class="card">乙</div>
<div class="card">丙</div>
</main>
<footer>尾</footer>
</body></html>"""
SHOP_HEAD = """<!DOCTYPE html>
<html>
<head>
<meta charset='utf-8'><meta name='viewport' content='width=device-width'>
<style>
:root { --room: 24px; }
body { margin: 0; background: #fff8ee; font: 20px sans-serif }
.bar { display: flex; gap: var(--room); padding: 12px; background: #113355; }
.bar a:hover { color: red; }
.top {
  padding: 40px var(--room);
  color: #ffffff;
  background: #aa3311;
}
.row { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
.row b::before { content: "+"; }
.card { padding: 10px; border: 1px solid #ccc; }
.gone { display: flex; color: red; }
@media (max-width: 600px) { .row { grid-template-columns: 1fr; } }
@media (min-width: 700px) { footer { padding: 50px; } }
</style>
</head>
"""


def test_the_parts_are_the_page_s_own_with_their_lines_and_sizes(written):
    path = written(SHOP, head=SHOP_HEAD)
    data, missing = webpage.read_page(path)
    told, file = parts(data), path.read_text(encoding="utf-8").splitlines()
    assert missing == [] and [(one["kind"], one["name"], one["many"]) for one in told] == [("nav", "nav.bar", 1), ("title", "section.top.big", 1), ("part", "section#goods", 1), ("part", "div.card", 3), ("footer", "footer", 1)]
    assert [one["lines"] for one in told] == [[24, 24], [26, 27], [28, 28], [29, 31], [33, 33]]
    boxes, _ = asked(path, """() => ['nav', '.top', '#goods', '.card', 'footer'].map(name => { const all = [...document.querySelectorAll(name)].map(el => el.getBoundingClientRect()); return [all[0].x, all[0].y, all[0].width, all.at(-1).bottom - all[0].y].map(Math.round); })""")
    assert data["states"][-1]["boxes"] == boxes
    assert source(data) == [[n, file[n - 1]] for n in (24, 26, 27, 28, 29, 30, 31, 33)]
    assert np.abs(picture(data, "full")[boxes[1][1] + 5, 600] - [0xaa, 0x33, 0x11]).max() < 6


def test_the_rules_of_a_part_are_those_that_style_something_in_it(written):
    data, _ = webpage.read_page(written(SHOP, head=SHOP_HEAD))
    assert [[line for line, _ in rules(data, k)] for k in range(5)] == [[6, 7, 8], [10], [15, 16], [17], [20]]
    assert data["phone"]["rules"] == 1
    pieces = data["rules"][parts(data)[1]["rules"][0]]
    assert pieces == [[10, ".top {", 0], [11, "padding: 40px var(--room);", 1], [12, "color: #ffffff;", 2], [13, "background: #aa3311;", 2], [14, "}", 0]]
    assert [stage for *_, stage in data["rules"][parts(data)[0]["rules"][2]]] == [0, 1, 1, 1, 2, 0]


@pytest.mark.parametrize("name", ["cafe", "launch"])
def test_every_listed_rule_matches_its_part_in_a_plain_browser(name):
    path = ROOT / "examples" / "website" / f"{name}.html"
    data, _ = webpage.read_page(path)
    file, told = path.read_text(encoding="utf-8").splitlines(), []
    for k, part in enumerate(parts(data)):
        for i in part["rules"]:
            line, selector, _ = data["rules"][i][0]
            assert selector == "element.style {" and "style=" in file[line - 1] or file[line - 1].strip().startswith(selector), selector
            if selector != "element.style {":
                told.append([part["name"], selector.removesuffix(" {").replace("::before", ""), k == 0])
        tag = part["name"].partition(".")[0].partition("#")[0]
        assert f"<{tag}" in file[part["lines"][0] - 1] and f"</{tag}>" in file[part["lines"][1] - 1]
    wrong, _ = asked(path, f"""() => {json.dumps(told)}.filter(([part, rule, first]) => {{ const home = document.querySelector(part); return !home.matches(rule) && !home.querySelector(rule) && !(first && ['html', 'body'].some(one => document.querySelector(one).matches(rule))); }})""")
    assert wrong == [] and len(told) > 40


# A page that asks much of whoever takes its styles apart: layers, imports, media, shorthands, properties of its own, important and inline ones.
LAID = """@media (min-width: 600px) {{ .grid {{ display: grid; grid-template-columns: 2fr 1fr; gap: var(--gap); }} }}
@media (max-width: 600px) {{ .grid {{ padding: 90px; }} }}
@layer low {{ h1 {{ margin: 10px 60px !important; }} }}
:root {{ --gap: 36px; }}
.grid {{ padding: 20px 5%; {0} }}
.note {{ position: absolute; right: 30px; top: 300px; width: 240px; {1} }}
p {{ margin: 6px 0 0 25px; {2} }}
.dot::before {{ content: "=="; display: inline-block; width: 50px; {3} }}
"""
LOOKS = ("background: linear-gradient(#fee, #cdf); font: italic 26px/1.8 serif; border: 7px solid #357", "color: #fff !important; background: #803; box-shadow: 0 0 20px #000", "letter-spacing: 3px; text-align: right", "background: #0a0; border-radius: 9px")
KNOTTY = """<body><h1>標題</h1><div class="grid"><p style="{0}padding-left: 30px !important">甲段</p><p class="dot">乙段</p><b class="note">邊註</b><table><tr><td>一</td><td>二</td></tr></table>
<svg width="200" height="90"><rect width="200" height="90" fill="#c00"/></svg></div></body></html>"""


def knotty(folder, name, looks, inline, body=KNOTTY):
    (folder / f"{name}.css").write_text("h1 { padding: 15px; " + ("color: #b0c" if any(looks) else "") + " }", encoding="utf-8")
    path = folder / f"{name}.html"
    path.write_text(f"<!DOCTYPE html>\n<html><head><meta charset='utf-8'><style>@import '{name}.css';\n{LAID.format(*looks)}</style></head>{body.format(inline)}", encoding="utf-8")
    return path


def test_every_stage_is_the_page_rendered_with_just_the_styles_so_far(tmp_path, exact):
    """Each stage against a page of its own, written with only those styles, in a browser that knows nothing of the reader."""
    data, _ = webpage.read_page(knotty(tmp_path, "whole", LOOKS, "background: #ff0 !important; color: #06c; "))
    seen = states(data)
    assert [stage for _, stage, _ in seen] == ["markup", "layout", "look", "pictures"]
    no_picture, unseen = KNOTTY.replace("<svg ", "<svg style='display:none' "), KNOTTY.replace("<svg ", "<svg visibility='hidden' ")
    naked = tmp_path / "naked.html"
    naked.write_text("<!DOCTYPE html><html><head><meta charset='utf-8'></head>" + no_picture.replace(' style="{0}padding-left: 30px !important"', ""), encoding="utf-8")
    alone = [naked, knotty(tmp_path, "laid", [""] * 4, "", unseen), knotty(tmp_path, "looks", LOOKS, "background: #ff0 !important; color: #06c; ", unseen), tmp_path / "whole.html"]
    for (_, stage, picture_then), path in zip(seen, alone):
        _, plain = asked(path, "0")
        assert picture_then.shape == plain.shape and (picture_then != plain).sum() == 0, stage


@pytest.mark.parametrize("name", ["cafe", "launch"])
def test_the_last_stage_is_the_page_itself_point_by_point(name, exact):
    path = ROOT / "examples" / "website" / f"{name}.html"
    data, _ = webpage.read_page(path, show=["0900-000-000"])
    _, plain = asked(path, "0")
    done = states(data)
    assert (done[-1][2] != plain).sum() == 0 and (picture(data, "full") != plain).sum() == 0


@pytest.mark.parametrize("name", ["cafe", "launch"])
def test_the_stages_of_a_part_come_in_order_and_each_is_another_picture(name):
    data, _ = webpage.read_page(ROOT / "examples" / "website" / f"{name}.html")
    for k, part in enumerate(parts(data)):
        order = [stage["stage"] for stage in stages(data, k)]
        assert order == [stage for stage in ("markup", "layout", "look", "pictures") if stage in order] and len(order) >= 3
        assert ("pictures" in order) == (part["count"]["pictures"] > 0)
        assert all(one["patches"] for one in stages(data, k))
    tops = [box[1] for box in data["states"][-1]["boxes"]]
    assert tops == sorted(tops)


@pytest.mark.parametrize("name", ["cafe", "launch"])
def test_several_parts_are_under_way_at_once(name):
    """The next part begins before the one above it is done; a part that has not begun stands nowhere."""
    data, _ = webpage.read_page(ROOT / "examples" / "website" / f"{name}.html")
    order, many = [state["part"] for state in data["states"]], len(parts(data))
    under_way = [sum(order.index(k) <= i < len(order) - 1 - order[::-1].index(k) for k in range(many)) for i in range(len(order))]
    assert max(under_way) >= 3 and sum(one >= 2 for one in under_way) > len(order) * .6
    assert [order.index(k) for k in range(many)] == sorted(order.index(k) for k in range(many))
    for i, state in enumerate(data["states"]):
        assert [box is not None for box in state["boxes"]] == [order.index(k) <= i for k in range(many)]


def test_a_part_below_is_bare_while_the_one_above_gets_its_look(tmp_path, exact):
    """Against pages written with only the styles of that moment."""
    page = """<!DOCTYPE html><html><head><meta charset='utf-8'><style>body {{ margin: 0 }}
{}</style></head><body><header{}><h1>店</h1></header><section{}><h2>貨</h2><p>一段話</p></section></body></html>"""
    rules = {"a1": ".a { padding: 40px 90px; }", "a2": ".a { background: #135; color: #fff; }", "b1": ".b { display: flex; gap: 60px; margin: 30px; }", "b2": ".b { background: #fc0; }"}
    whole = tmp_path / "whole.html"
    whole.write_text(page.format("\n".join(rules.values()), " class='a'", " class='b'"), encoding="utf-8")
    seen = states(webpage.read_page(whole)[0])
    assert [(part, stage) for part, stage, _ in seen] == [("header.a", "markup"), ("section.b", "markup"), ("header.a", "layout"), ("section.b", "layout"), ("header.a", "look"), ("section.b", "look")]
    for (_, _, now), told in zip(seen[2:], (("a1",), ("a1", "b1"), ("a1", "a2", "b1"), ("a1", "a2", "b1", "b2"))):
        alone = tmp_path / "alone.html"
        alone.write_text(page.format("\n".join(rules[one] for one in told), " class='a'", " class='b'"), encoding="utf-8")
        _, plain = asked(alone, "0")
        assert now.shape == plain.shape and (now != plain).sum() == 0, told


def test_the_rules_for_phones_are_counted_whatever_order_the_browser_tells_of_the_styles(written):
    head = HEAD.replace("<style>", "<meta name='viewport' content='width=device-width'><style>")
    path = written("<body><h1>字</h1><style>h1 { color: red }</style><style>@media (max-width: 600px) { h1 { color: blue } p { color: green } }</style><p>話</p><style>.no { color: red }</style></body></html>", head=head)
    told = [webpage.read_page(path)[0] for _ in range(5)]
    assert [one["phone"].get("rules") for one in told] == [2] * 5 and all(one == told[0] for one in told)


def test_a_page_without_rules_has_no_stage_for_them(written):
    data, missing = webpage.read_page(written("<body><h1>字</h1><p>話</p><img src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22300%22 height=%22200%22%3E%3Crect width=%22300%22 height=%22200%22/%3E%3C/svg%3E'></body></html>", head="<!DOCTYPE html><meta charset='utf-8'>"))
    assert [state["stage"] for state in data["states"]] == ["markup", "pictures"] and data["rules"] == [] == missing


@pytest.mark.parametrize("hidden", ["<div hidden>{}</div>", "<style>.m {{ display: none }}</style><div class='m'>{}</div>", "<p style='position:absolute;visibility:hidden'>{}</p>", "<p style='position:absolute;opacity:0'>{}</p>", "<details style='position:absolute;left:-999px'><summary>x</summary>{}</details>", "<div style='max-height:0;overflow:hidden'><p>{}</p></div>"])
def test_what_the_finished_page_hides_is_seen_in_no_stage_and_no_line(written, hidden):
    """Without its styles a page would show it."""
    said = webpage.read_page(written("<body><h1>店</h1>" + hidden.format("密技一二三") + "<p style='color:red'>字</p></body></html>"))[0]
    other = webpage.read_page(written("<body><h1>店</h1>" + hidden.format("別的四五六") + "<p style='color:red'>字</p></body></html>"))[0]
    assert "密技" not in words_in(said) and said == other


NAMED = {
    "under its heading": "<table><thead><tr><th>編號</th><th>姓名</th></tr></thead><tbody><tr><td>第一筆</td><td>{}</td></tr></tbody></table>",
    "beside a wide cell": "<table><tr><th colspan='2'>訂單</th><th>聯絡人</th></tr><tr><td>第一筆</td><td>茶</td><td><b>{}</b></td></tr></table>",
    "beside its heading": "<table><tr><th>姓名</th><td>{}</td></tr><tr><th>編號</th><td>第一筆</td></tr></table>",
    "after a cell over two rows": "<table><tr><th>部門</th><th>姓名</th></tr><tr><td rowspan='2'>業一</td><td>第一筆</td></tr><tr><td>{}</td></tr></table>",
    "under a heading over two rows": "<table><tr><th rowspan='2'>姓名</th><th colspan='2'>成績</th></tr><tr><th>國文</th><th>數學</th></tr><tr><td>{}</td><td>第一筆</td><td>90</td></tr></table>",
    "below a title over the whole table": "<table><tr><th colspan='2'>聯絡資料</th></tr><tr><th>姓名</th><td>{}</td></tr><tr><th>備註</th><td>第一筆</td></tr></table>",
    "as the heading of its row": "<table><thead><tr><th>姓名</th><th>分數</th></tr></thead><tbody><tr><th scope='row'>{}</th><td>第一筆</td></tr></tbody></table>",
    "under plain cells": "<table><tr><td>姓名</td><td>電話</td><td>品項</td></tr><tr><td>{}</td><td></td><td>第一筆</td></tr></table>",
    "in a table within the cell": "<table><tr><th>姓名</th><th>品項</th></tr><tr><td><table><tr><td>{}</td></tr></table></td><td>第一筆</td></tr></table>",
    "below a line between groups": "<table><tr><th>姓名</th><th>品項</th></tr><tr><th colspan='2'>第二組</th></tr><tr><td>{}</td><td>第一筆</td></tr></table>",
    "in a box beside its label": "<div style='display:flex'><div>姓名</div><div>{}</div></div><p>第一筆</p>",
    "in a box after its label": "<div>品項：</div><div>第一筆</div><div>姓名：</div><div><b>{}</b></div>",
    "in a list of terms": "<dl><dt>編號</dt><dd>第一筆</dd><dt>收件人</dt><dd>{}</dd></dl>",
}


@pytest.mark.parametrize("place", NAMED)
def test_what_a_table_calls_a_name_is_covered_and_its_neighbours_are_not(written, place):
    """第一筆 stands where nothing private is told, but for the cell over two rows, where it is a name itself."""
    said, other = (webpage.read_page(written("<body><h1>店</h1>" + NAMED[place].format(word) + "</body></html>"))[0] for word in ("歐陽小明", "司徒大同"))
    assert said == other and said["total"]["hidden"] == (2 if place == "after a cell over two rows" else 1)
    assert "歐陽" not in words_in(said) and ("第一筆" in words_in(said)) == (place != "after a cell over two rows")


@pytest.mark.parametrize("words", ["<nav><a>會員</a><a>登入去</a></nav>", "<h3>會員</h3><p>加入就送一杯咖啡，生日當月再送一塊蛋糕</p>", "<div><span>客戶</span><b>1200</b></div>", "<div><label>電話</label><button>送出去</button></div>"])
def test_a_heading_on_an_ordinary_page_hides_nothing(written, words):
    assert webpage.read_page(written("<body><h1>店</h1>" + words + "</body></html>"))[0]["total"]["hidden"] == 0


def test_a_drawn_chart_stays_on_the_finished_page(written):
    data, _ = webpage.read_page(written("<body><h1>圖</h1><canvas id='a' width='300' height='100'></canvas><canvas id='b' width='300' height='100' style='display:block'></canvas><script>for (const [id, ink] of [['a', '#2563eb'], ['b', '#dc2626']]) { const c = document.getElementById(id).getContext('2d'); c.fillStyle = ink; c.fillRect(0, 0, 300, 100); }</script></body></html>"))
    full = picture(data, "full")
    assert data["total"]["pictures"] == 2
    assert all((np.abs(full - ink).max(2) < 12).sum() > 28000 for ink in ((37, 99, 235), (220, 38, 38)))


def test_a_page_that_looks_empty_is_refused(written):
    white = "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='200'><rect width='300' height='200' fill='%23fff'/></svg>"
    with pytest.raises(webpage.Refused, match="網頁是空的"):
        webpage.read_page(written(f'<body style="margin:0"><img src="{white}"></body></html>'))


def test_a_column_of_counts_stays_readable_and_a_covered_one_can_be_shown(written):
    path = written("<body><h1>店</h1><table><tr><th>客戶數</th><th>窗口</th></tr><tr><td>七十二位</td><td>歐陽小明</td></tr></table></body></html>")
    assert "七十二位" in words_in(webpage.read_page(path)[0]) and "歐陽小明" not in words_in(webpage.read_page(path)[0])
    assert "歐陽小明" in words_in(webpage.read_page(path, show=["歐陽小明"])[0])


UNSEEN = {
    "behind a clamp": "<p style='display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden;width:200px;height:28px'>看得到的一行字在這裡就滿了 換行以後的都被切掉了啦 {}</p>",
    "behind an ellipsis": "<p style='width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap'>開頭看得到後面接著很長很長的 {}</p>",
    "below a fixed height": "<p style='height:26px;overflow:hidden;width:200px'>看得到的一行字在這裡就滿了 換行以後的都被切掉了啦 {}</p>",
    "in no colour": "<p style='color:transparent'>{}</p>", "white on white": "<p style='color:#fff;background:#fff'>{}</p>", "cut away": "<p style='clip-path:inset(100%)'>{}</p>",
    "cut off beside other words": "<div style='display:flex;width:600px'><div style='width:120px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis'>開頭看得到後面很長 {}</div><div>旁邊那一格看得到的一行字</div></div>",
    "for readers of the screen only": "<p>買<span style='position:absolute;width:1px;height:1px;overflow:hidden;white-space:nowrap'>{}</span>後面看得到的字</p>",
    "in no colour under other words": "<p style='position:relative'><i style='position:absolute;left:0;top:0;color:transparent'>{}</i>蓋在上面看得到的字</p>",
    "under another sheet": "<div style='position:relative;height:60px'><p style='position:absolute;inset:0;margin:0'>{}</p><p style='position:absolute;inset:0;margin:0;background:#fff'>上面這張的字</p></div>",
}
OBSCURED = {
    "blurred": "<div style='filter:blur(6px)'><p>{}</p></div>", "as a blurred shadow": "<p style='color:transparent;text-shadow:0 0 12px #000'>{}</p>", "as dots": "<p style='-webkit-text-security:disc'>{}</p>",
    "behind frosted glass": "<style>.g{{position:relative}}.g::after{{content:'';position:absolute;inset:0;backdrop-filter:blur(9px)}}</style><p class='g'>{}</p>",
    "under a frosted sheet": "<div style='position:relative'><p>{}</p><div style='position:absolute;inset:0;backdrop-filter:blur(9px)'></div></div>",
    "in a hint not yet shown": "<style>.t::after{{content:'{}';opacity:0;margin-left:9px}}</style><p class='t'>提示</p>",
}


@pytest.mark.parametrize("place", [*UNSEEN, *OBSCURED])
def test_what_the_finished_page_cuts_off_is_readable_in_no_stage(written, place):
    said, other = (webpage.read_page(written("<body><h1>店</h1>" + (UNSEEN | OBSCURED)[place].format(word) + "<p style='color:red'>字</p></body></html>"))[0] for word in ("密技一二三", "別的四五六"))
    # The phone shows what is blurred as the visitor sees it: blurred.
    same = [key for key in said if place in UNSEEN or key not in ("phone", "narrower")]
    assert "密技" not in words_in(said) and [key for key in same if said[key] != other[key]] == []
    assert said["total"]["hidden"] == 0


def test_covering_the_unseen_changes_nothing_on_the_finished_page(written, exact):
    path = written("<body><h1>店</h1>" + "".join(one.format("密技一二三") for one in UNSEEN.values()) + "<p style='background:linear-gradient(red,blue);background-clip:text;color:transparent'>漸層字</p><p style='color:transparent;text-shadow:0 60px 0 #000'>影子字</p><p style='margin-top:90px'>尾</p></body></html>")
    data, _ = webpage.read_page(path)
    _, plain = asked(path, "0")
    assert (states(data)[-1][2] != plain).sum() == 0
    assert "上面這張的字" in words_in(data) and "旁邊那一格" in words_in(data) and "漸層字" in words_in(data) and "影子字" in words_in(data) and "看得到的一行字" in words_in(data)


@pytest.mark.parametrize("hidden", ["<style>@media (max-width: 600px) {{ .m {{ display: none }} }}</style><p class='m'>電話 {}</p>", "<style>@media (max-width: 1000px) and (min-width: 700px) {{ .m::before {{ content: '電話 {}' }} }}</style><p class='m'>來電</p>"])
def test_what_only_shows_at_a_middle_width_is_covered_there_too(written, hidden):
    head = HEAD.replace("<style>", "<meta name='viewport' content='width=device-width'><style>")
    first, second = (webpage.read_page(written("<body><h1>店</h1>" + hidden.format(phone) + "</body></html>", head=head))[0] for phone in PHONES)
    assert first["narrower"] == second["narrower"] and first == second


def test_a_rule_that_hides_something_on_the_phone_counts(written):
    head = HEAD.replace("<style>", "<meta name='viewport' content='width=device-width'><style>@media (max-width: 600px) { .m { display: none } } .never { display: none } ")
    data, _ = webpage.read_page(written("<body><h1>店</h1><p class='m'>桌機才有</p><p class='never'>從來沒有</p></body></html>", head=head))
    assert data["phone"]["rules"] == 1


def test_the_lines_tell_no_more_than_a_visitor_sees(written):
    image = "data:image/gif;base64,R0lGODlhAQABAIAAAP8AAP///ywAAAAAAQABAAACAkQBADs="
    data, _ = webpage.read_page(written(f"<style>:root {{ --owner: 王小明; --line: tel(0911-000-005); --t2: 0911000006s; --rust: #c4472b; --ease: cubic-bezier(.2, 0, 0, 1); --room: calc(100% - 24px); --api-key: sk-live-abcd1234efgh; --owner2: ming-wang-taipei; }} h1 {{ color: var(--rust); }}</style><body><h1 data-林大同='x'>店</h1><img alt='王小明的身分證' width='60' height='40' src='{image}'></body></html>"))
    told = words_in(data)
    assert [word for word in ("王小明", "身分證", "0911", "林大同", "sk-live", "ming-wang") if word in told] == []
    assert "--rust: #c4472b;" in told and "--ease: cubic-bezier(.2, 0, 0, 1);" in told and "--room: calc(100% - 24px);" in told


def test_a_page_of_many_like_parts_takes_several_at_once(written):
    data, _ = webpage.read_page(written("<body>" + "".join(f"<section style='height:500px'><h2>第 {n} 章</h2></section>\n" for n in range(14)) + "</body></html>"))
    told = parts(data)
    assert len(told) <= 8 and sum(one["many"] for one in told) == 14 == data["total"]["sections"] and [row[1] for row in source(data)] == [f'<section style="…"><h2>第 {n} 章</h2></section>' for n in range(14)]
    assert [line for one in told for line in range(one["lines"][0], one["lines"][1] + 1)] == list(range(7, 21))


@pytest.mark.parametrize("name, sections, pictures, links", [("cafe", 8, 5, 9), ("launch", 6, 0, 3)])
def test_the_totals_are_the_page_s_own(name, sections, pictures, links):
    path = ROOT / "examples" / "website" / f"{name}.html"
    data, missing = webpage.read_page(path)
    assert all(sum(part["count"][key] for part in parts(data)) == data["total"][key] for key in ("elements", "letters", "pictures", "links"))
    (letters, high), _ = asked(path, """() => { let sum = 0; const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (walk.nextNode()) if (walk.currentNode.parentElement.checkVisibility() && !walk.currentNode.parentElement.closest('style, script')) sum += walk.currentNode.data.replace(/\\s/g, '').length;
      return [sum, document.documentElement.scrollHeight]; }""")
    total = data["total"]
    assert missing == [] and (total["sections"], total["pictures"], total["links"], total["letters"]) == (sections, pictures, links, letters)
    assert data["page"] == {"w": 1280, "h": high, "lines": len(path.read_text(encoding="utf-8").splitlines()), "bytes": path.stat().st_size, "cut": False}
    assert picture(data, "full").shape == (high, 1280, 3) and picture(data, "phone").shape == (data["phone"]["h"], 390, 3)
    assert all(part["lines"] for part in parts(data)) and total["rules"] == {"cafe": 57, "launch": 44}[name]


def test_a_page_that_keeps_changing_stands_still_in_all_its_stages(written):
    data, _ = webpage.read_page(written("<body><h1 id='n' style='font-size:90px;margin:40px;color:#111'>0</h1>"
                                        "<script>let n = 0; setInterval(() => { document.getElementById('n').textContent = ++n * 7; }, 15);</script></body></html>"))
    full = picture(data, "full")
    assert (full.min(2) < 128).sum() > 500 and np.abs(states(data)[-1][2] - full).max() < 90 and (np.abs(states(data)[-1][2] - full) > 40).mean() < .001


LEAKY = """<body data-owner="amy.lin@example.com"><!-- commentpw1 --><h1>咖啡店</h1><p id="call">電話 <b>0912</b>-<i>345</i>-678 歡迎來電</p>
<table><tr><td>密碼</td><td id="pw">hunter22</td></tr></table><form><input id="who" value="Amy Lin"><input type="password" value="pw123456"><select><option>0977-888-999</option></select></form>
<svg width="300" height="60"><text x="0" y="40" font-size="30">0955-123-456</text></svg><iframe srcdoc="<p>0966-123-456</p>" width="300" height="100"></iframe>
<a href="https://example.com/?token=abc">連結</a><div id="host"></div><p id="plan">星河計畫是我們的新案子</p><p>店址：台北市<span id="where">信義區松仁路100號</span></p>
<script>document.getElementById('host').attachShadow({ mode: 'open' }).innerHTML = '<p>影子 0988-777-666</p>'; const API = 'sk-scriptsecret';</script></body></html>"""
SECRET_STYLE = "<style>/* note 0933-111-222 */ h1 { background: url('C:/Users/amy/x.png'); color: #07080f }\n#call::before { content: '0944-555-666' }</style>\n"


def test_nothing_private_gets_out(written):
    # A part after it, so that the private one is photographed while the page is taken back, too.
    path = written(LEAKY.replace("</body>", "<section style='height:700px;background:#eee'><h2>尾</h2></section></body>"), "secret-shop.html", HEAD + SECRET_STYLE)
    data, missing = webpage.read_page(path, hide=["星河計畫"])
    told = words_in(data)
    leaks = [word for word in ("commentpw1", "0933", "amy", "0944", "0912", "345", "678", "hunter22", "Amy", "pw123", "0977", "token", "0955", "0966", "星河", "0988", "松仁路", "Users", "sk-", "secret") if word in told + str(missing)]
    assert leaks == [] and "#07080f" in told and "歡迎來電" in told and "是我們的新案子" in told
    assert data["total"]["hidden"] >= 8 and "1 個內嵌的頁面（已模糊）" in missing
    for name, wide in (("full", 1280), ("phone", 980)):
        spots, bare = asked(path, """() => ['#call b', '#pw', '#who', 'svg text', 'iframe', '#where'].map(name => { const box = document.querySelector(name).getBoundingClientRect(); return [box.x, box.y + scrollY, box.width, box.height]; })""", wide)
        whole = np.asarray(Image.fromarray(picture(data, name).astype(np.uint8)).resize((wide, round(picture(data, name).shape[0] * wide / picture(data, name).shape[1]))), float)
        for x, y, w, h in spots:
            part, clear = (one[round(y) + 2:round(y + h) - 2, round(x) + 2:round(x + w) - 2] for one in (whole, bare))
            assert part.shape == clear.shape and np.corrcoef(fine(part), fine(clear))[0, 1] < .5, (name, x, y)
            # Every stage has pictures of its own, and nothing readable may be in any of them.
            for _, stage, now in states(data) if name == "full" else ():
                there = now[round(y) + 2:round(y + h) - 2, round(x) + 2:round(x + w) - 2]
                assert there.shape != clear.shape or np.ptp(there) < 12 or np.corrcoef(fine(there.astype(float)), fine(clear))[0, 1] < .5, (stage, x, y)
        if name == "full":
            assert len(parts(data)) >= 2 and all(np.abs(states(data)[-1][2][round(y):round(y + h), round(x):round(x + w)] - whole[round(y):round(y + h), round(x):round(x + w)]).mean() < 4 for x, y, w, h in spots)


PHONES = "0912-345-678", "0987-654-321"
PLACES = {
    "large": "<p style='font-size:90px'>電話 {}</p>",
    "after an emoji and over spans": "<p>📞🧋 電話 <b>{0[0]}{0[1]}</b><i>{0[2]}{0[3]}{0[4]}{0[5]}</i>{0[6]}{0[7]}{0[8]}{0[9]}{0[10]}{0[11]}</p>",
    "letters in boxes of their own": "<p style='font-size:40px'>電話 " + "".join(f"<span style='display:inline-block'>{{0[{i}]}}</span>" for i in range(12)) + "</p>",
    "written by the style sheet": "<style>.a::before {{ content: '電話 {}' !important; font-size: 40px }}</style><p class='a'>來電</p>",
    "written from an attribute": "<style>.a::after {{ content: attr(data-text); position: absolute; left: 300px }}</style><p class='a' data-text='電話 {}'>來電</p>",
    "a copy as shadow": "<p style='font-size:60px;color:transparent;text-shadow:0 200px 0 #000'>電話 {}</p>",
    "a button of a form": "<input type='submit' value='撥打 {}'>",
    "a list to choose from": "<select multiple size='4'><option>一般</option><option>電話 {}</option></select>",
    "a hint and a filled field": "<input placeholder='電話 {0}'><textarea style='font-size:50px'>{0}</textarea><input value='{0}' style='font-size:60px'>",
    "instead of a lost picture": "<img src='gone.png' alt='電話 {}' width='400' height='90'>",
    "a closed component": "<div id='h'></div><script>document.getElementById('h').attachShadow({{ mode: 'closed' }}).innerHTML = '<p>電話 {0}</p><input value=\"{0}\">'</script>",
    "written again and again": "<p id='m'></p><script>new Worker(URL.createObjectURL(new Blob(['setInterval(() => postMessage(0), 20)']))).onmessage = () => {{ document.getElementById('m').textContent = '電話 {}'; }}</script>",
    "a field called like a part of the page": "<form><input name='children'><input name='id'><input name='tagName'><p>電話 {}</p></form>",
    "turned and set upright": "<p style='transform:rotate(20deg);margin:200px'>電話 {0}</p><p style='writing-mode:vertical-rl'>電話 {0}</p>",
    "a style never used": "<style>.none {{ background: url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg'><g transform='rotate(3)'><text>{0}</text></g></svg>\"); --x: 'a\\' {0}' }} /* {0} */</style><p>字</p>",
    "in an element without a box of its own": "<div style='display:contents'>電話 {}</div>",
    "a closed part written in the file": "<div><template shadowrootmode='closed'><p>電話 {0}</p></template></div>",
    "over a group of choices": "<select size='4'><optgroup label='電話 {}'><option>一</option></optgroup></select>",
    "the mark of a list": "<ul style='list-style-type:\"電話 {} \";padding-left:300px'><li>項目</li></ul>",
    "a tag's own values": "<p title='{0}' data-phone='{0}' onclick='call(\"{0}\")'>字</p><!-- {0} -->",
}


@pytest.mark.parametrize("place", PLACES)
def test_two_pages_that_differ_only_in_a_secret_give_the_same_show(written, place):
    """Whatever got through, in a word or in one point of a picture, would make them differ."""
    first, second = (webpage.read_page(written("<body><h1>店</h1>" + PLACES[place].format(phone) + "</body></html>"))[0] for phone in PHONES)
    assert all(first[part] == second[part] for part in first), [part for part in first if first[part] != second[part]]
    assert picture(first, "full")[60:].min() < 200


def test_words_that_keep_moving_stand_still_and_are_gone_before_the_picture_is_taken(written, monkeypatch):
    path, taken, real = written("""<body><marquee>電話 0912-345-678</marquee><p id="m" style="position:absolute">電話 0912-345-678</p><script>const next = requestAnimationFrame; let x = 0;
(function go() { document.getElementById('m').style.left = (x = (x + 7) % 600) + 'px'; next(go); })()</script></body></html>"""), [], webpage.shot

    def shot(tab, *how):
        taken.append(tab.evaluate("document.body.innerText"))
        first = tab.screenshot()
        tab.wait_for_timeout(300)
        assert first == tab.screenshot()
        assert tab.evaluate("document.getAnimations().every(one => one.playState !== 'running')")
        return real(tab, *how)
    monkeypatch.setattr(webpage, "shot", shot)
    webpage.read_page(path)
    assert len(taken) >= 5 and all("電話" in said for said in (taken[0], taken[-1])) and all("0912" not in said and "678" not in said for said in taken)


@pytest.mark.parametrize("name, texts", [("山茶 工作室", ("<p>山茶&nbsp;工作室</p>", "<p>山茶\n   工作室</p>", "<p>山&shy;茶<b>工作室</b></p>")), ("Acme Studio", ("<p>Acme\n Studio</p>", "<p>ACME <i>studio</i></p>"))])
def test_a_word_to_hide_is_found_however_it_is_spaced(written, name, texts):
    apart = "".join(f"<span style='display:block'>{part}</span>" for part in name.split()), "<div style='display:flex'>" + "".join(f"<i>{one}</i>" for one in name if one != " ") + "</div>"
    for text in (*texts, *apart):
        data, _ = webpage.read_page(written(f"<body><h1>這裡是</h1>{text}</body></html>"), hide=[name])
        told = "".join(line for _, line in source(data)).replace(" ", "").lower()
        assert data["total"]["hidden"] >= 1 and "工作室" not in told and "studio" not in told and "這裡是" in told


def test_a_page_that_prints_its_own_place_does_not_tell_it(written):
    path = written("<body><p id='p'></p><script>document.getElementById('p').textContent = location.pathname</script><h1>字</h1></body></html>")
    data, _ = webpage.read_page(path)
    assert data["total"]["hidden"] == 1 and path.parent.name not in words_in(data) and path.name not in words_in(data)


@pytest.mark.parametrize("body, told", [("<script>while (true) {}</script>", "停不下來"), ("<h1>字</h1><script>setTimeout(() => { while (true) {} }, 300)</script>", "停不下來"),
                                        ("<meta http-equiv='refresh' content='0;url=other.html'><p>字</p>", "自己換到別的網頁"), ("<script>location.href = 'other.html'</script>", "自己換到別的網頁")])
def test_a_page_that_never_rests_or_leaves_is_refused(written, monkeypatch, body, told):
    monkeypatch.setattr(webpage, "PATIENCE", 4000)
    written("<body><h1>另一頁</h1></body></html>", "other.html")
    with pytest.raises(webpage.Refused, match=told):
        webpage.read_page(written("<body>" + body + "</body></html>"))


def test_a_strict_page_is_read_like_any_other(written):
    data, _ = webpage.read_page(written("<body style='background:#112233'><h1 style='color:#ff0000 !important'>字</h1><h1 id='t'>字</h1></body></html>", head="<!DOCTYPE html><html><head><meta charset='utf-8'><meta http-equiv='Content-Security-Policy' content=\"style-src 'self'; script-src 'none'\"><style>#t#t { color: #ff0000 !important; background: #00ff00 !important }</style></head>"))
    assert picture(data, "full")[600, 600].max() < 0x40 and np.ptp(picture(data, "full"), 2).max() > 200 and np.ptp(states(data)[0][2], 2).max() < 12 and states(data)[0][2][600, 600].min() > 250


@pytest.mark.parametrize("encoding, declared", [("big5", "<meta charset='big5'>"), ("cp950", ""), ("utf-16", ""), ("utf-8-sig", "")])
def test_the_file_is_read_in_its_own_encoding(tmp_path, encoding, declared):
    path = tmp_path / "page.html"
    path.write_bytes(f"<!DOCTYPE html>\n<html><head>{declared}</head><body>\n<h1 class='標題'>早安咖啡</h1></body></html>".encode(encoding))
    assert source(webpage.read_page(path)[0]) == [[3, '<h1 class="標題">早安咖啡</h1>']]





def test_what_is_cut_off_is_not_counted(written):
    data, _ = webpage.read_page(written("<body><h1>看得到</h1><div style='height:0;overflow:hidden'><p>收合的答案</p></div><div style='width:300px;overflow:hidden;display:flex'><p style='flex:0 0 300px'>第一張</p><p style='flex:0 0 300px'>第二張</p></div></body></html>"))
    assert (data["total"]["letters"], data["total"]["elements"]) == (6, 4)


def test_a_page_that_scrolls_inside_a_part_is_shown_in_full_and_what_stays_out_is_named(written):
    inside = "".join(f"<section style='height:100vh;background:#{n}{n}{n}'><h2 style='margin:0'>第 {n} 頁</h2></section>" for n in range(1, 5))
    data, missing = webpage.read_page(written(f"<body style='margin:0'><main style='height:100vh;overflow-y:scroll;scroll-snap-type:y mandatory'>{inside}</main></body></html>"))
    assert missing == [] and data["page"]["h"] == 3200 and abs(picture(data, "full")[2600, 600] - 0x44).max() < 6
    _, missing = webpage.read_page(written("<body><h1>字</h1><div style='height:200px;overflow:auto'><p style='height:900px'>長</p></div><div style='width:2000px;height:20px;background:#abc'></div><div style='width:90px;height:90px;background:url(gone.png)'></div></body></html>"))
    assert missing == ["第 1280 點以右的頁面", "1 個要在裡面捲動的區塊（只有開頭）", "1 張讀不到的圖片"]
    _, missing = webpage.read_page(written("<head><link rel='stylesheet' href='gone.css'><script src='gone.js'></script></head><body><h1>字</h1><script src='gone.js'></script></body></html>"))
    assert missing == ["2 個讀不到的樣式、程式或字型檔"]


def test_words_are_shown_or_hidden_on_request(written):
    path = written("<body><p>訂位 0900-000-000</p><p>星河計畫</p></body></html>")
    told = [webpage.read_page(path, **asked)[0] for asked in ({}, {"show": ["0900-000-000"]}, {"hide": ["星河"]})]
    assert ["0900-000-000" in words_in(data) for data in told] == [False, True, False]
    assert ["星河計畫" in words_in(data) for data in told] == [True, True, False]
    assert [data["total"]["hidden"] for data in told] == [1, 0, 2]
    # What is covered is told as covered, never as other words or numbers.
    assert "0000" not in str(source(told[0])) and "••••" in str(source(told[0])) and "••計畫" in str(source(told[2]))


def test_what_comes_with_scrolling_is_there(written):
    data, _ = webpage.read_page(written("""<style>.late { opacity: 0; transition: opacity 1s; background: #aa0000; height: 200px } .late.on { opacity: 1 }</style><body>
<div style="height: 2000px"></div><section class="late"><h2>晚到的</h2></section>
<script>new IntersectionObserver(all => all.forEach(one => one.isIntersecting && one.target.classList.add('on'))).observe(document.querySelector('.late'))</script></body></html>"""))
    assert np.abs(picture(data, "full")[2150, 600] - [0xaa, 0, 0]).max() < 8 and '<section class="late"><h2>晚到的</h2></section>' in "".join(text for _, text in source(data))


@pytest.mark.parametrize("body, told", [
    ("<h1>真正的內容</h1><div id='l' style='position:fixed;inset:0;background:#fff'>載入中</div><script>setTimeout(() => document.getElementById('l').remove(), 2000)</script>", ["<h1>真正的內容</h1>"]),
    ("<div style='height:2000px'></div><p id='n'>0</p><script>new IntersectionObserver(([one], self) => { if (one.isIntersecting) { self.disconnect(); let n = 0; const go = () => { document.getElementById('n').textContent = n = Math.min(12500, n + 97); if (n < 12500) requestAnimationFrame(go); }; go(); } }).observe(document.getElementById('n'))</script>", ['<p id="n">12500</p>']),
    ("<div id='g'></div><script>[...'一二三四五六七八'].forEach((one, i) => setTimeout(() => document.getElementById('g').insertAdjacentHTML('beforeend', `<p>${one}</p>`), 400 * i))</script><p>尾</p>", None),
])
def test_what_takes_its_time_is_waited_for(written, body, told):
    data, missing = webpage.read_page(written("<body>" + body + "</body></html>"))
    lines = [text for text in (text.removeprefix('<div style="…"></div>') for _, text in source(data)) if text not in ("", "<script>…</script>")]
    assert missing == [] and (data["total"]["letters"] == 9 if told is None else lines == told), lines


def test_what_never_ends_is_named(written):
    _, missing = webpage.read_page(written("<body><h1>字</h1><p id='n'></p><script>let n = 0; setInterval(() => { document.getElementById('n').textContent = ++n; }, 20)</script></body></html>"))
    assert missing == ["一直在動的部分（停在某一刻的樣子）"]


def test_what_hides_again_when_left_is_shown(written):
    data, _ = webpage.read_page(written("<style>section { height: 900px; opacity: 0 } .on { opacity: 1 }</style><body>" + "".join(f"<section><h2>第 {n} 段</h2></section>" for n in range(1, 5))
                                        + "<script>const eye = new IntersectionObserver(all => all.forEach(one => one.target.classList.toggle('on', one.isIntersecting))); document.querySelectorAll('section').forEach(one => eye.observe(one))</script></body></html>"))
    assert data["total"]["letters"] == 12 and "".join(text for _, text in source(data)).count("第") == 4


def test_the_page_never_sees_the_reader_s_marks(written):
    data, _ = webpage.read_page(written("<body>\n<div id='d'><b class='x'>示範</b></div><template><i>樣板</i></template>\n<pre id='p'></pre><script>document.getElementById('p').textContent = document.getElementById('d').innerHTML + document.querySelector('template').innerHTML</script></body></html>"))
    assert source(data)[0] == [8, '<div id="d"><b class="x">示範</b></div>'] and source(data)[-1] == [9, '<pre id="p">&lt;b class="x">示範&lt;/b>&lt;i>樣板&lt;/i></pre>']


def test_only_what_can_be_seen_is_counted(written):
    hidden = "<div style='max-height:0;overflow:hidden'><p>收合的答案</p></div><nav style='position:fixed;left:-400px;width:300px;background:#ccc'><a href='#a'>選單</a></nav>"
    slides = "".join(f"<section style='position:absolute;inset:0;background:#{n}{n}{n}'><h2>投影片{n}</h2><p>內文</p></section>" for n in range(1, 6))
    seen, _ = webpage.read_page(written(f"<body style='margin:0'><div style='position:relative;height:800px'>{slides}</div>{hidden}</body></html>"))
    assert (seen["total"]["letters"], seen["total"]["links"], seen["total"]["elements"]) == (6, 0, 5)
    assert "收合" not in str(source(seen)) and "選單" not in str(source(seen))


def test_a_page_on_one_line_still_tells_every_part_and_what_a_script_made_has_no_line(written):
    tall = "style='height:300px;background:#eee'"
    data, missing = webpage.read_page(written(f"<body><section {tall}><p>一</p></section><section {tall}><p>二</p></section><script>document.body.insertAdjacentHTML('beforeend', `<footer {tall}>三</footer>`)</script></body></html>",
                                              head="<!DOCTYPE html><html><head><meta charset='utf-8'><style>p{margin:9px}div{color:red}p,section{color:blue}</style></head>"))
    assert [part["source"] for part in parts(data)] == [[[1, '<section style="…"><p>一</p></section><section style="…"><p>二</p></section>']], []]
    assert [(part["many"], part["lines"]) for part in parts(data)] == [(2, [1, 1]), (1, None)] and missing == ["1 個區塊的原始碼（檔案裡找不到對應的標記）"]
    assert rules(data, 0) == [(1, "p { margin:9px; }"), (1, "p,section { color:blue; }")] + [(1, "element.style { height:300px; background:#eee; }")] * 2


def test_a_page_built_by_a_script_shows_its_parts_and_names_what_it_cannot(written):
    data, missing = webpage.read_page(written("""<body><div id='root'></div><script>const css = document.createElement('style'); css.textContent = 'section { padding: 60px; background: #cde }'; document.head.append(css);
document.getElementById('root').innerHTML = '<header>頭</header>' + '<section><h2>段</h2><p>話</p></section>'.repeat(3);</script></body></html>"""))
    assert missing == ["3 個區塊的原始碼（檔案裡找不到對應的標記）", "由程式加上的樣式規則"]
    assert [(part["name"], part["many"], part["lines"], part["source"], part["rules"]) for part in parts(data)] == [("header", 1, None, [], [0]), ("section", 2, None, [], []), ("section", 1, None, [], [])]
    assert [stage["stage"] for stage in stages(data, 1)] == ["markup", "layout", "look"]


def test_the_phone_shows_the_phone_s_layout(written):
    data, _ = webpage.read_page(written("<meta name='viewport' content='width=device-width'><style>body { background: #0000cc } @media (max-width: 500px) { body { background: #cc0000 } }</style><body><h1>字</h1></body></html>"))
    assert np.abs(picture(data, "full")[600, 600] - [0, 0, 0xcc]).max() < 8 and np.abs(picture(data, "phone")[600, 200] - [0xcc, 0, 0]).max() < 8


def test_a_page_that_says_nothing_about_phones_is_shown_whole_and_smaller(written):
    data, _ = webpage.read_page(written("<body><h1>字</h1><div style='position:absolute;right:0;top:100px;width:200px;height:200px;background:#cc0000'></div></body></html>"))
    phone = picture(data, "phone")
    assert phone.shape[1] == 390 and np.abs(phone[80, 370] - [0xcc, 0, 0]).max() < 12 and phone[80, 280].min() > 240


def test_what_a_script_made_or_moved_is_never_given_a_wrong_line(written):
    data, _ = webpage.read_page(written("<body>\n<p class='a'>走掉</p>\n<p class='a'>留下</p>\n<title><p>x</p></title><textarea style='display:none'><p>y</p></textarea>\n<script>document.querySelector('.a').remove(); document.body.insertAdjacentHTML('afterbegin', \"<p class='a'>新的</p>\")</script></body></html>"))
    assert [row for row in source(data) if row[1].startswith("<p")] == [[9, '<p class="a">留下</p>']] and "新的" not in str(source(data)) and "走掉" not in str(source(data))


def test_a_tag_whose_class_a_script_changed_keeps_its_line(written):
    data, _ = webpage.read_page(written("<body>\n<p class='a'>一</p>\n<p class='b'>二</p>\n<script>document.querySelector('.b').className = 'c seen'</script></body></html>"))
    assert source(data)[:2] == [[8, '<p class="a">一</p>'], [9, '<p class="b">二</p>']]


def test_a_very_long_page_is_cut_and_a_missing_picture_named(written):
    data, missing = webpage.read_page(written("<body><h1>頭</h1><img src='gone.png' width='90' height='90'><div style='height:12000px'></div><p>尾</p></body></html>"))
    assert data["page"]["cut"] and data["page"]["h"] == 9600 == picture(data, "full").shape[0] and missing == ["第 9600 點以下的頁面", "1 張讀不到的圖片"]


@pytest.mark.parametrize("name, body, told", [("gone.html", None, "找不到檔案"), ("page.txt", "<p>字</p>", "這不是網頁檔"), ("page.html", "<body></body></html>", "網頁是空的")])
def test_what_cannot_be_read_is_refused(written, tmp_path, name, body, told):
    path = tmp_path / name if body is None else written(body, name)
    with pytest.raises(webpage.Refused, match=told):
        webpage.read_page(path)


def test_reading_twice_gives_the_same_and_leaves_the_file_alone(written):
    path = written("<body><section style='background:#123456;height:300px'><h1>同</h1></section></body></html>")
    before = path.read_bytes()
    assert webpage.read_page(path) == webpage.read_page(path) and path.read_bytes() == before and [one.name for one in path.parent.iterdir()] == [path.name]


def test_drawings_are_folded_and_the_words_beside_them_are_kept(written):
    icon = "<svg width='12' height='12'><rect width='12' height='12'/></svg>"
    data, _ = webpage.read_page(written(f"<nav><a href='#a'>{icon}首頁</a> <a href='#b'>{icon}關於</a></nav><p>一段話 a &lt; b</p>"))
    assert [text for _, text in source(data)] == ['<nav><a href="#a"><svg width="…" height="…">…</svg>首頁</a> <a href="#b"><svg width="…" height="…">…</svg>關於</a></nav>', "<p>一段話 a &lt; b</p>"] or len(source(data)) == 1


def test_private_words_in_the_styles_are_covered_and_the_rest_is_left(written):
    sheet = [":root { --tel: 0912-345-678; --mail: wang.daming@example.com; }", ".user-0922333444 { color: #112233; }", ".a { margin: 1200px 0 0 12345px; background: #aabbccdd; }",
             "#A123456789 { transition: all .25s cubic-bezier(0.25, 0.1, 0.25, 1); }", ".b { width: calc(100% - 1234567890px); z-index: 2147483647; }"]
    data, _ = webpage.read_page(written("<style>\n" + "\n".join(sheet) + "\n</style><section class='user-0922333444' id='A123456789'>一段話</section><p class='a'>字</p><p class='b'>字</p>"))
    told = words_in(data)
    assert not any(secret in told for secret in ("0912", "345-678", "wang.daming", "0922333444", "A123456789"))
    assert "margin: 1200px 0 0 12345px;" in told and "background: #aabbccdd;" in told and "#112233" in told and "cubic-bezier(0.25, 0.1, 0.25, 1)" in told


@pytest.mark.parametrize("encoding, ends", [("utf-16", "\n"), ("utf-8", "\r\n"), ("utf-8", "\r")])
def test_lines_are_counted_as_an_editor_does(tmp_path, encoding, ends):
    path = tmp_path / "p.html"
    path.write_bytes(ends.join(["<!DOCTYPE html>", "<html>", "<body>", "<h1>上上上上</h1>", "</body>", "</html>"]).encode(encoding))
    assert webpage.read_page(path)[0]["page"]["lines"] == 6
