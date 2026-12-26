import re
import subprocess
import sys
import threading

import pytest

from conftest import ROOT, row, tool

sys.path.insert(0, str(ROOT / "scripts"))
import video  # noqa: E402

MODEL = "claude-opus-5-6"


@pytest.fixture
def html(session, build, page_of):
    return page_of(build(session([row(i * 3, MODEL, tool("Read"), tool("Bash", command="git log")) for i in range(4)]), "--style", "room"))


def described(movie):
    text = subprocess.run([video.find_ffmpeg(), "-i", str(movie), "-map", "0:v", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    hours, minutes, seconds = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text).groups()
    return text, int(hours) * 3600 + int(minutes) * 60 + float(seconds), int(re.findall(r"frame=\s*(\d+)", text)[-1])


def test_records_the_whole_loop_in_full_hd_and_keeps_earlier_videos(html):
    movie = video.record(html, fps=2)
    text, length, frames = described(movie)
    assert movie == html.with_suffix(".mp4")
    assert "1920x1080" in text and "h264" in text and "yuv420p" in text
    assert (round(length, 1), frames) == (24.0, 48)
    first = movie.read_bytes()
    again = video.record(html, fps=2)
    assert again.name == f"{html.stem}-2.mp4"
    assert movie.read_bytes() == first == again.read_bytes()
    assert sorted(p.suffix for p in html.parent.iterdir()) == [".html", ".mp4", ".mp4"]


def test_a_failed_recording_leaves_no_video_behind(html, monkeypatch):
    html.with_suffix(".part.mp4").write_bytes(b"half a video")
    monkeypatch.setattr(video, "ENCODING", ["-c:v", "no_such_codec"])
    with pytest.raises(video.Failed, match="no_such_codec"):
        video.record(html, fps=2)
    assert [p.name for p in html.parent.iterdir()] == [html.name]


def test_a_browser_that_breaks_midway_ends_the_recording(html, monkeypatch):
    def broken(page, fps):
        yield b"not a picture"
        raise OSError("browser gone")
    monkeypatch.setattr(video, "frames", broken)
    outcome = []

    def attempt():
        try:
            video.record(html)
        except OSError as why:
            outcome.append(str(why))
    worker = threading.Thread(target=attempt, daemon=True)
    worker.start()
    worker.join(10)
    assert outcome == ["browser gone"]
    assert [p.name for p in html.parent.iterdir()] == [html.name]


@pytest.mark.parametrize("make, message", [(lambda d: d / "gone.html", "not found"), (lambda d: d / "plain.html", "not a show")])
def test_pages_that_cannot_be_recorded_are_refused(tmp_path, make, message):
    (tmp_path / "plain.html").write_text("<p>hi</p>", encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "video.py"), str(make(tmp_path))], capture_output=True, text=True)
    assert done.returncode == 1 and message in done.stderr
    assert list(tmp_path.glob("*.mp4")) == []


def test_missing_ffmpeg_is_explained(monkeypatch):
    monkeypatch.setattr(video.shutil, "which", lambda name: None)
    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", None)
    with pytest.raises(video.Failed, match="ffmpeg"):
        video.find_ffmpeg()
