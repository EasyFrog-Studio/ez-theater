"""What every show needs to become a page: its one HTML file and a place that overwrites nothing."""
import datetime
import itertools
import json
import pathlib
import re
import sys

ASSETS = pathlib.Path(__file__).parent.parent / "assets"
OUT = pathlib.Path("ez-theater-output")


def page(show, title, scripts, light="day"):
    html = (ASSETS / "page.html").read_text(encoding="utf-8").replace("/*TITLE*/", title).replace("/*LIGHT*/", light)
    code = "\n".join((ASSETS / name).read_text(encoding="utf-8") for name in scripts)
    data = json.dumps(show, ensure_ascii=False).replace("<", "\\u003c")
    return html.replace("/*CODE*/", code).replace("/*DATA*/", data)


def unused(path):
    """The path itself, or the first of path-2, path-3, ... that does not exist yet."""
    numbered = (path.with_name(f"{path.stem}-{n}{path.suffix}") for n in itertools.count(2))
    return next(p for p in itertools.chain([path], numbered) if not p.exists())


def save(html, name):
    safe = re.sub(r'[\\/:*?"<>|\s]', "-", name)[:60]
    target = unused(OUT / f"{datetime.date.today():%Y%m%d}-{safe}.html")
    part = target.with_suffix(".part")
    try:
        OUT.mkdir(exist_ok=True)
        part.write_text(html, encoding="utf-8")
        part.replace(target)
    except OSError as why:
        sys.exit(f"cannot save to the folder {OUT}: {why.strerror}")
    return target.resolve()
