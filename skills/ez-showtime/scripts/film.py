"""Show a finished film being cut together by a crew of mouse pointers, each with a job of its own, as one looping web page.

python film.py <film.mp4> [--style tech|cozy] [--clips clip.mp4 ...] [--sounds music.wav ...] [--subtitles film.srt]
               [--project <draft folder or JSON file>] [--hide 12-15.5 ...] [--name NAME]

With --clips and --sounds, every shot and sound is traced to the file it was really cut from by comparing pictures and
sound; without them the cuts are judged from the film alone, and the show says so. --project takes the cuts, clips, sounds
and texts from the CapCut or JianYing draft the film was made with. Every film is cut in a film editor window. --hide pixelates
stretches of the film, in seconds. Prints the path of the page in ./ez-theater-output/; what the page cannot show goes to stderr.
"""
import argparse
import sys

from readers.footage import Refused, read_film
from stage import page, save

PARTS = ("shared/engine.js", "shared/pigeon.js", "shared/screen.js", "shared/mouse.js", "shared/crew.js", "film/editor-window.js", "film/film-plan.js", "film/film-crew.js")
STYLES = {"tech": ("一支影片的誕生", (*PARTS, "shared/look-tech.js", "film/film-show.js")),
          "cozy": ("貓咪的剪輯工作室", (*PARTS, "shared/mates.js", "shared/look-cozy.js", "film/film-show.js"))}


def stretch(text):
    start, _, end = text.partition("-")
    try:
        return float(start), float(end)
    except ValueError:
        raise argparse.ArgumentTypeError(f"看不懂 {text}：請用秒數，例如 12-15.5") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("film")
    parser.add_argument("--style", default="tech", choices=STYLES)
    parser.add_argument("--clips", nargs="+", default=(), metavar="FILE", help="the clips the film was cut from")
    parser.add_argument("--sounds", nargs="+", default=(), metavar="FILE", help="the music, voice or other sounds that were laid under it")
    parser.add_argument("--project", metavar="PATH", help="the CapCut or JianYing draft folder or JSON file it was cut in")
    parser.add_argument("--subtitles", metavar="FILE", help="its subtitles, .srt or .vtt")
    parser.add_argument("--hide", nargs="+", type=stretch, default=(), metavar="FROM-TO", help="seconds of the film to pixelate")
    parser.add_argument("--name", default="", help="a name for the file; it is called after its style unless given")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = parser.parse_args()
    try:
        if args.project and args.clips:
            raise Refused("給了剪輯檔就不用再給素材（--clips）：素材會從剪輯檔記的位置讀")
        show, missing = read_film(args.film, args.clips, args.sounds, args.subtitles, args.hide, args.project)
    except Refused as why:
        sys.exit(str(why))
    title, scripts = STYLES[args.style]
    print(save(page(show, title, scripts), args.name.strip() or title))
    if missing:
        print("畫面裡沒有重現：" + "、".join(missing), file=sys.stderr)


if __name__ == "__main__":
    main()
