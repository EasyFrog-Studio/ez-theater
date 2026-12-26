import pathlib
import re
import shutil
import subprocess
import sys

import pytest

from conftest import RECORD_TEXT

SKILLS = pathlib.Path(__file__).parent.parent / "skills"
SHOWS = {
    "ez-ai-office": {"office.py": ["session/sample.jsonl"]},
    "ez-showtime": {
        "excel.py": ["excel/budget.xlsx"],
        "film.py": ["film/short.mp4"],
        "website.py": ["website/launch.html"],
    },
}
EVERY_SHOW = [(skill, script) for skill, scripts in SHOWS.items() for script in scripts]


def files_of(skill):
    return {path.relative_to(SKILLS / skill).as_posix(): path.read_bytes() for part in ("scripts", "assets", "references") for path in (SKILLS / skill / part).rglob("*")
            if path.is_file() and "__pycache__" not in path.parts}


def test_every_skill_answers_to_the_name_of_its_folder():
    named = {folder.name: re.search(r"^name: (.+)$", (folder / "SKILL.md").read_text(encoding="utf-8"), re.M)[1] for folder in SKILLS.iterdir()}
    assert named == {skill: skill for skill in SHOWS}


@pytest.mark.parametrize("skill, script", EVERY_SHOW)
def test_a_skill_installed_alone_makes_its_shows(tmp_path, skill, script):
    alone = tmp_path / "installed" / skill
    shutil.copytree(SKILLS / skill, alone, ignore=shutil.ignore_patterns("__pycache__"))
    given = [str(alone / "examples" / one) for one in SHOWS[skill][script]]
    made = [subprocess.run([sys.executable, str(alone / "scripts" / script), *given, "--name", "夜鴿"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8") for _ in range(2)]
    assert [(done.returncode, done.stderr) for done in made if done.returncode] == []
    first, second = (pathlib.Path(done.stdout.strip()) for done in made)
    assert first != second and sorted((tmp_path / "ez-theater-output").iterdir()) == sorted([first, second])
    assert 'id="data">{' in first.read_text(encoding="utf-8")


@pytest.mark.parametrize("skill, script", EVERY_SHOW)
def test_a_skill_makes_only_its_own_shows(skill, script):
    assert [other for other in SHOWS if (SKILLS / other / "scripts" / script).exists()] == [skill]


def test_what_several_skills_carry_is_the_same_in_all():
    carried = {}
    for skill in SHOWS:
        for name, content in files_of(skill).items():
            carried.setdefault(name, []).append(content)
    shared = {name: copies for name, copies in carried.items() if len(copies) > 1 and name != "scripts/requirements.txt"}
    assert {"scripts/stage.py", "scripts/video.py", "assets/page.html", "assets/shared/engine.js"} <= shared.keys()
    assert [name for name, copies in shared.items() if len(set(copies)) > 1] == []


@pytest.mark.parametrize("skill", SHOWS)
def test_every_path_a_skill_tells_of_is_there(skill):
    told = [(page.name, path) for page in (SKILLS / skill).rglob("*.md") for path in re.findall(r"<skill>/([\w./-]+)|\]\(((?:references/)?[\w-]+\.md)\)", page.read_text(encoding="utf-8"))]
    missing = [(page, script or link) for page, (script, link) in told if not (SKILLS / skill / (script or link)).exists()]
    assert len(told) > 3 and missing == []


@pytest.mark.parametrize("skill", SHOWS)
def test_a_skill_reads_the_same_in_claude_code_and_codex(skill):
    guide = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    assert "`<skill>` stands for the folder this file is in" in guide
    assert [page.name for page in (SKILLS / skill).rglob("*.md") if "CLAUDE_SKILL_DIR" in page.read_text(encoding="utf-8")] == []
    # Each program has its own switch for "only when the user asks for it".
    assert "\ndisable-model-invocation: true\n" in guide
    assert "allow_implicit_invocation: false" in (SKILLS / skill / "agents" / "openai.yaml").read_text(encoding="utf-8")


OLD_WORDS = re.compile("暴走|超載|零秒|喵喵|幽影|行動|代號|暗號|指揮|特工|情報|重構|突擊|深網|秘技|外域|暗線|傳送門|補給|分身|全域任務|MISSION|OPERATIONS|LIVE FEED|TIMELINE|加密")
PRODUCTS = re.compile(r"Excel|CapCut|剪映|VS\s*Code|Visual\s+Studio|^X$|^‹›$", re.IGNORECASE)
ALL_DRAWN = """step => { const all = new Set([document.title]); for (let t = 0; t <= show.total; t += step) { drawn.length = 0; show.seek(t); drawn.forEach(text => all.add(String(text))); } return [...all]; }"""
# Whether the pigeon is plainly seen at a moment: some point of the picture is far off without it.
PIGEON_SHOWS = """t => { const el = document.querySelector('#stage canvas'), look = () => { show.seek(t); return el.getContext('2d').getImageData(0, 0, el.width, el.height).data; };
  const drawn = pigeon, seen = look(); pigeon = () => {}; const bare = look(); pigeon = drawn; return seen.some((one, i) => Math.abs(one - bare[i]) > 60); }"""
LAST = "() => { const t = show.total - 2; show.seek(t); drawn.length = 0; show.seek(t); return drawn.map(String); }"
SHOWTIME = [
    ("excel.py", ["excel/budget.xlsx"], ["一份報表的誕生", "貓咪的報表工作室"], ["63 格資料", "17 條公式"], ["報表完成", "報表做好了"], ["63", "資料格", "17", "公式"]),
    ("excel.py", ["excel/report.xlsx", "--from", "excel/source-orders.xlsx", "excel/source-goods.xlsx"], ["一份報表的誕生", "貓咪的報表工作室"], ["2 份資料　→　1 份報表"], ["報表完成", "報表做好了"], ["296", "資料格", "84", "公式", "2", "圖表"]),
    ("film.py", ["film/cafe.mp4", "--clips", *[f"film/clip{n}.mp4" for n in range(1, 10)]], ["一支影片的誕生", "貓咪的剪輯工作室"], ["9 段素材　→　27.0 秒"], ["影片完成", "影片剪好了"], ["27.0 秒", "片長", "17", "鏡頭", "9", "素材"]),
    ("film.py", ["film/short.mp4"], ["一支影片的誕生", "貓咪的剪輯工作室"], ["9 個鏡頭　11.1 秒"], ["影片完成", "影片剪好了"], ["11.1 秒", "片長", "9", "鏡頭"]),
    ("website.py", ["website/launch.html"], ["一個網頁的誕生", "貓咪的網頁工作室"], ["6 個區塊　71 行程式碼"], ["網頁完成", "網頁蓋好了"], ["6", "區塊", "71", "行程式碼", "70", "元素"]),
]


@pytest.fixture
def opened(browser, tmp_path):
    def open_one(skill, script, *given):
        given = [str(SKILLS / skill / "examples" / one) if (SKILLS / skill / "examples" / one).is_file() else one for one in given]
        done = subprocess.run([sys.executable, str(SKILLS / skill / "scripts" / script), *given], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
        assert done.returncode == 0, done.stderr
        tab = browser.new_page(viewport={"width": 1280, "height": 720})
        tabs.append(tab)
        tab.add_init_script(RECORD_TEXT)
        tab.goto(pathlib.Path(done.stdout.strip()).as_uri())
        return tab, pathlib.Path(done.stdout.strip())
    tabs = []
    yield open_one
    for tab in tabs:
        tab.close()


@pytest.mark.parametrize("style", [0, 1], ids=["tech", "cozy"])
@pytest.mark.parametrize("script, given, titles, facts, done, figures", SHOWTIME, ids=["budget", "report", "clips", "film alone", "website"])
def test_a_show_opens_and_ends_with_the_true_figures(opened, script, given, titles, facts, done, figures, style):
    tab, page = opened("ez-showtime", script, *given, "--style", ["tech", "cozy"][style])
    assert tab.title() == titles[style] and re.fullmatch(rf"\d{{8}}-{titles[style]}\.html", page.name)
    opening = tab.evaluate("() => { drawn.length = 0; show.seek(1.6); return drawn.join(''); }")
    assert titles[style] in opening and all(fact in opening for fact in facts), opening
    # The cosy web page brings its pigeon in with the desk, after the opening.
    assert tab.evaluate(PIGEON_SHOWS, 3.5 if (script, style) == ("website.py", 1) else 1.8)
    last = tab.evaluate(LAST)
    assert done[style] in last and [one for one in figures if one not in last] == [], last


@pytest.mark.parametrize("skill, script, given", [*[("ez-showtime", script, [*given, "--style", style]) for script, given, *_ in SHOWTIME[::2] for style in ("tech", "cozy")],
                                                  *[("ez-ai-office", "office.py", ["session/sample.jsonl", "--style", style]) for style in ("hacker", "house", "room")]])
def test_no_show_speaks_of_missions_code_names_or_products(opened, skill, script, given):
    tab, _ = opened(skill, script, *given)
    drawn = tab.evaluate(ALL_DRAWN, .25)
    assert len(drawn) > 20 and [text for text in drawn if OLD_WORDS.search(text) or PRODUCTS.search(text)] == []


@pytest.mark.parametrize("style", ["hacker", "house", "room"])
def test_a_replay_shows_a_name_only_when_the_user_gave_one(opened, style):
    plain, named = (opened("ez-ai-office", "office.py", "session/sample.jsonl", "--style", style, *more)[0].evaluate(LAST) for more in ((), ("--name", "週五的整理")))
    assert "週五的整理" in named and sorted(plain) == sorted(text for text in named if text != "週五的整理")
    assert {"39", "步驟", "3", "AI 同事", "歷時"} <= set(plain)
    assert any("執行測試 7 次，其中 2 次失敗" in text for text in plain)
