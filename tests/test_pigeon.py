import pathlib
import subprocess
import sys

import pytest

from conftest import ROOT

EXAMPLES = ROOT / "examples"
SHOWS = {
    "excel": ("excel.py", "excel/budget.xlsx"),
    "film": ("film.py", "film/cafe.mp4", "--sounds", "film/music.m4a", "--subtitles", "film/cafe.srt"),
    "website": ("website.py", "website/launch.html"),
}
# Every flying pigeon of a frame, told from the others by its size.
FLIGHTS = """() => {
  const drawn = pigeon, flights = [];
  let birds = [];
  pigeon = (c, x, y, frame, facing = 1, scale = 1) => { birds.push({ x, frame, facing, scale }); drawn(c, x, y, frame, facing, scale); };
  let last = [];
  for (let t = 0; t < show.total; t += .05) {
    birds = [];
    show.seek(t);
    birds.forEach(bird => { const before = last.find(one => one.scale === bird.scale); if (before && bird.frame && before.frame && before.facing === bird.facing) flights.push([t, bird.x - before.x, bird.facing]); });
    last = birds;
  }
  return flights;
}"""


@pytest.fixture(scope="module", params=[(show, style) for show in SHOWS for style in ("tech", "cozy")], ids="-".join)
def flights(request, browser, tmp_path_factory):
    show, style = request.param
    script, *given = SHOWS[show]
    given = [one if one.startswith("--") else str(EXAMPLES / one) for one in given]
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *given, "--style", style], cwd=tmp_path_factory.mktemp("show"), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    tab = browser.new_page(viewport={"width": 1280, "height": 720})
    tab.goto(pathlib.Path(done.stdout.strip()).as_uri())
    yield tab.evaluate(FLIGHTS)
    tab.close()


def test_the_pigeon_faces_the_way_it_flies(flights):
    sideways = [one for one in flights if abs(one[1]) > .4]
    assert len(sideways) > 5
    assert [one for one in sideways if one[1] * one[2] < 0] == []
