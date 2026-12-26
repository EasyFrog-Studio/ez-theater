import copy
import json
import pathlib
import subprocess
import sys

import pytest
from playwright.sync_api import sync_playwright

SKILLS = pathlib.Path(__file__).parent.parent / "skills"
ROOT, OFFICE = SKILLS / "ez-showtime", SKILLS / "ez-ai-office"


def tool(name, *, error=False, patch=None, took=0, **given):
    """A tool call; `error`, `patch` and `took` (seconds) describe the result line the session fixture writes after it."""
    return {"type": "tool_use", "name": name, "input": given, "result": {"error": error, "patch": patch, "took": took}}


def stamp(second):
    return f"2026-12-06T{second // 3600:02}:{second // 60 % 60:02}:{second % 60:02}.000Z"


def at_second(text):
    return sum(int(part) * unit for part, unit in zip(text[11:19].split(":"), (3600, 60, 1)))


def results_of(line):
    """The user line Claude Code writes back; only a lone result carries toolUseResult."""
    tools = [b for b in line["message"].get("content", []) if isinstance(b, dict) and "result" in b]
    if not tools:
        return []
    told = [(b["id"], b.pop("result")) for b in tools]
    back = {"type": "user", "timestamp": stamp(at_second(line["timestamp"]) + max(r["took"] for _, r in told)), "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": i, "content": "", "is_error": r["error"]} for i, r in told]}}
    if len(told) == 1 and told[0][1]["patch"]:
        back["toolUseResult"] = {"structuredPatch": [{"lines": told[0][1]["patch"]}]}
    return [back]


def row(second, model, *tools, msg=None, tokens=(1, 2, 3, 4)):
    """One assistant line as Claude Code writes it; ids are unique per second and model unless given."""
    msg = msg or f"msg-{model}-{second}"
    keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
    blocks = [{**t, "id": t.get("id", f"tool-{msg}-{i}")} for i, t in enumerate(tools)]
    return {"type": "assistant", "timestamp": stamp(second),
            "message": {"id": msg, "model": model, "usage": dict(zip(keys, tokens)), "content": blocks}}


@pytest.fixture
def session(tmp_path):
    def write(main, *subs, name="s1"):
        path = tmp_path / "projects" / f"{name}.jsonl"
        files = [path, *(path.with_suffix("") / "subagents" / f"agent-{i}.jsonl" for i in range(len(subs)))]
        for file, rows in zip(files, [main, *subs]):
            file.parent.mkdir(parents=True, exist_ok=True)
            lines = [out for r in copy.deepcopy(rows) for out in (r, *results_of(r))]
            file.write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
        return path
    return write


@pytest.fixture
def build(tmp_path):
    def run(*args):
        return subprocess.run([sys.executable, str(OFFICE / "scripts" / "office.py"), *map(str, args)],
                              cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    return run


@pytest.fixture
def page_of():
    def read(done):
        assert done.returncode == 0, done.stderr
        return pathlib.Path(done.stdout.strip())
    return read


def data_in(page):
    text = page.read_text(encoding="utf-8")
    return json.loads(text.split('id="data">', 1)[1].split("</script>", 1)[0])


OPUS, SONNET, HAIKU = "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"
MIXED = ["Read", "Edit", "Bash", "WebSearch", "Skill", "mcp__a__b", "ToolSearch"]
RECORD_TEXT = """window.drawn = [];
const fill = CanvasRenderingContext2D.prototype.fillText;
CanvasRenderingContext2D.prototype.fillText = function (text, ...at) { drawn.push(text); return fill.call(this, text, ...at); };"""


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        chromium = p.chromium.launch(args=["--disable-gpu"])
        yield chromium
        chromium.close()


@pytest.fixture
def play(browser, session, build, page_of):
    problems, pages = [], []

    def open_page(main, *subs, name="第一份", more=()):
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        pages.append(page)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("console", lambda m: m.type == "error" and problems.append(m.text))
        page.on("request", lambda r: r.url.startswith("file:") or r.url.startswith("data:") or problems.append(r.url))
        page.add_init_script(RECORD_TEXT)
        page.goto(page_of(build(session(main, *subs), "--name", name, *more)).as_uri())
        return page
    yield open_page
    for page in pages:
        page.close()
    assert problems == []


def crowd(size, calls=6):
    lead = [row(20 * i, OPUS, tool("Agent")) for i in range(size)] + [row(20 * size + 60, OPUS, tool("Read", file_path="a.py"))]
    models = [OPUS, SONNET, HAIKU]
    return lead, [[row(20 * i + 2 + 3 * k, models[i % 3], tool(MIXED[(i + k) % 7]), msg=f"s{i}-{k}") for k in range(calls)] for i in range(size)]


def solo(calls=40):
    return [row(3 * i, SONNET, tool(MIXED[i * i % 7])) for i in range(calls)]


def finale_text(page):
    return page.evaluate("() => { const t = show.total - 2; show.seek(t); drawn.length = 0; show.seek(t); return drawn.join('|'); }")


def together(size, gap=0):
    lead = [row(0, OPUS, *[tool("Agent")] * size), row(90, OPUS, tool("Read"))]
    return lead, [[row(1 + gap * i + 4 * k, SONNET, tool(MIXED[(i + k) % 7]), msg=f"p{i}-{k}") for k in range(20)] for i in range(size)]


def walk_through(page, step=0.05):
    return page.evaluate("""step => {
      const hits = [], inside = (p, r) => p.x + 5 > r.x && p.x - 5 < r.x + r.w && p.y > r.y && p.y < r.y + r.h;
      for (let t = 0; t < show.total; t += step) for (const p of show.state(t).people) for (const r of show.obstacles)
        if (r.owner !== p.desk && inside(p, r)) hits.push([t.toFixed(1), p.name, r.owner, Math.round(p.x), Math.round(p.y)]);
      return hits; }""", step)


def shared_chairs(page):
    return page.evaluate("""() => { const shared = []; for (let t = 0; t < show.total; t += .1) { const taken = {};
      for (const p of show.state(t).people) if (p.seated) (taken[p.desk] ||= []).push(p.name);
      for (const names of Object.values(taken)) if (names.length > 1) shared.push([t, names]); } return shared; }""")


def label_clashes(page):
    return page.evaluate("""() => { const hits = []; let most = 0; for (let t = 3; t < show.total - 6.5; t += .1) {
      const all = show.state(t).labels; most = Math.max(most, all.length);
      all.forEach((a, i) => all.slice(i + 1).forEach(b => {
        if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) hits.push([t, a, b]); })); } return { hits: hits.slice(0, 3), most }; }""")


def looks_of(page, x, y, w, h, finale=6.6):
    """How many different pictures one part of the world shows from the opening to the finale."""
    return page.evaluate("""([x, y, w, h, finale]) => { const seen = new Set(), world = document.querySelector('#stage canvas').getContext('2d');
      for (let t = 3.5; t < show.total - finale; t += .15) { show.seek(t); seen.add(world.getImageData(x * 2, y * 2, w * 2, h * 2).data.join()); } return seen.size; }""", [x, y, w, h, finale])


def team(size, name, took=20, calls=4):
    """Helpers sent off together who all do the same, with a pause after every call."""
    return [row(0, OPUS, *[tool("Agent", took=150) for _ in range(size)])], [[row(3 + 30 * k, SONNET, tool(name, took=took), msg=f"t{i}-{k}") for k in range(calls)] for i in range(size)]


def two_shifts(helpers=3):
    """One helper works early and again much later; the others keep going all the time."""
    early_and_late = [row(second, HAIKU, tool(name, took=4), msg=f"e{second}") for second, name in [(5, "Read"), (12, "Bash"), (20, "Edit"), (900, "Bash"), (910, "Edit"), (920, "Read")]]
    steady = [[row(6 + 30 * k + i, SONNET, tool(["Edit", "Bash", "Read"][(i + k) % 3], took=20), msg=f"w{i}-{k}") for k in range(31)] for i in range(helpers - 1)]
    return [row(0, OPUS, *[tool("Agent")] * helpers)], [early_and_late, *steady]
