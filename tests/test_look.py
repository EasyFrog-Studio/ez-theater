import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import pytest
from PIL import Image

from conftest import OFFICE, OPUS, ROOT, row, tool

EXAMPLES = ROOT / "examples"


@pytest.fixture
def run(tmp_path):
    def run_one(script, *given, env=None):
        done = subprocess.run([sys.executable, str(script), *map(str, given)], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        for name in done.stdout.splitlines():
            if "ez-theater-look-" in name:
                folders.add(pathlib.Path(name).parent)
        return done
    folders = set()
    yield run_one
    for folder in folders:
        shutil.rmtree(folder)


@pytest.fixture
def office_page(session, build, page_of):
    return page_of(build(session([row(i * 3, OPUS, tool("Read")) for i in range(4)]), "--style", "room"))


def seconds_of(done):
    assert done.returncode == 0, done.stderr
    photos = [pathlib.Path(name) for name in done.stdout.splitlines()]
    assert all(Image.open(photo).format == "JPEG" and Image.open(photo).size[0] >= 1280 for photo in photos)
    return [float(photo.stem) for photo in photos]


def test_an_office_is_photographed_in_the_middle_and_at_the_end(office_page, run):
    first, again = run(OFFICE / "scripts" / "look.py", office_page), run(OFFICE / "scripts" / "look.py", office_page)
    assert seconds_of(first) == seconds_of(again) == [12.0, 23.0]
    assert set(first.stdout.splitlines()).isdisjoint(again.stdout.splitlines())
    assert [one.name for one in office_page.parent.iterdir()] == [office_page.name]


def test_a_finished_work_is_photographed_and_its_closing_when_asked(run):
    made = run(ROOT / "scripts" / "excel.py", EXAMPLES / "excel" / "budget.xlsx")
    page = made.stdout.strip()
    middle, finished, last = seconds_of(run(ROOT / "scripts" / "look.py", page))
    closing = seconds_of(run(ROOT / "scripts" / "look.py", page, "--closing"))
    assert middle < finished < last
    assert closing[0] == finished and closing[-1] <= last + 1 and [round(b - a, 1) for a, b in zip(closing, closing[1:])] == [2.0] * (len(closing) - 1) and len(closing) > 2


@pytest.mark.parametrize("text, message", [(None, "not found"), ("<p>hi</p>", "not a show"),
                                           ("<script>window.show = { total: 4, seek() { setTimeout(() => { throw Error('went wrong'); }); }, snapshot: () => 'data:,' };</script>", "went wrong"),
                                           ("<script>window.show = { total: 4, seek() { throw Error('at once'); }, snapshot: () => 'data:,' };</script>", "at once"),
                                           ("<script>throw Error('before the show');</script>", "before the show")])
def test_a_page_that_cannot_be_photographed_is_refused(tmp_path, run, text, message):
    page = tmp_path / "page.html"
    if text:
        page.write_text(text, encoding="utf-8")
    before = set(pathlib.Path(tempfile.gettempdir()).glob("ez-theater-look-*"))
    done = run(ROOT / "scripts" / "look.py", page)
    assert done.returncode == 1 and message in done.stderr and "Traceback" not in done.stderr
    # An error that comes late may come after the first photo.
    assert message == "went wrong" or set(pathlib.Path(tempfile.gettempdir()).glob("ez-theater-look-*")) == before


@pytest.mark.skipif(sys.platform != "win32", reason="only on Windows does Python wake itself over the network")
@pytest.mark.parametrize("what", ["look", "video", "website"])
def test_the_browser_opens_where_the_computer_may_not_even_call_itself(office_page, run, tmp_path, what):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "sitecustomize.py").write_text("import socket\ndef refused(*_):\n    raise OSError('no network here')\nsocket.socketpair = refused\n", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(blocked), "PYTHONIOENCODING": "utf-8"}
    if what == "look":
        assert len(seconds_of(run(ROOT / "scripts" / "look.py", office_page, env=env))) == 2
    elif what == "website":
        assert run(ROOT / "scripts" / "website.py", EXAMPLES / "website" / "launch.html", env=env).returncode == 0
    else:
        recorder = tmp_path / "recorder.py"
        recorder.write_text(f"import pathlib, sys\nsys.path.insert(0, {str(ROOT / 'scripts')!r})\nimport video\nprint(video.record(pathlib.Path(sys.argv[1]), fps=1))\n", encoding="utf-8")
        done = run(recorder, office_page, env=env)
        assert done.returncode == 0, done.stderr
        assert pathlib.Path(done.stdout.strip()).suffix == ".mp4" and pathlib.Path(done.stdout.strip()).stat().st_size > 1000
