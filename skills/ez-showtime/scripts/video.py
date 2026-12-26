"""Record one loop of a show page as a 1080p MP4 beside it.

python video.py <page.html>

Prints the path of the video. Frames are rendered one by one, so a slow machine still gives a smooth video.
"""
import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

from browser import Failed, photos
from stage import unused

ENCODING = ["-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-threads", "4", "-movflags", "+faststart"]


def find_ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
    except ImportError:
        raise Failed("ffmpeg not found: install it, or run pip install imageio-ffmpeg") from None
    return imageio_ffmpeg.get_ffmpeg_exe()


def frames(page, fps):
    return (photo for _, photo in photos(page, lambda total, _: (i / fps for i in range(round(total * fps)))))


def feed(encoder, frame):
    """Send one frame, or None to finish. False means the encoder has already exited; its exit code and log say why."""
    try:
        encoder.stdin.write(frame) if frame else encoder.stdin.close()
    except OSError:
        return False
    return True


def record(page, fps=30):
    if not page.is_file():
        raise Failed(f"page not found: {page.name}")
    target, part = unused(page.with_suffix(".mp4")), page.with_suffix(".part.mp4")
    command = [find_ffmpeg(), "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-",
               *ENCODING, str(part)]
    with tempfile.TemporaryFile() as log:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
        try:
            for frame in frames(page, fps):
                if not feed(encoder, frame):
                    break
            else:
                feed(encoder, None)
        except BaseException:
            encoder.kill()
            encoder.wait()
            part.unlink(missing_ok=True)
            raise
        if encoder.wait():
            log.seek(0)
            part.unlink(missing_ok=True)
            raise Failed("ffmpeg failed: " + log.read().decode("utf-8", "replace").strip())
    part.replace(target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page", type=pathlib.Path)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(record(args.page).resolve())
    except Failed as why:
        sys.exit(str(why))


if __name__ == "__main__":
    main()
