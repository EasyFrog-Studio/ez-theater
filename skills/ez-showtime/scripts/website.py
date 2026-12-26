"""Show a finished web page being built in a code editor by a crew of mouse pointers, each with a job of its own, as one looping web page.

python website.py <page.html> [--style tech|cozy] [--hide WORDS ...] [--show WORDS ...] [--name NAME]

The page is opened in a browser as a double click would; every part, line, rule and state of the preview is taken from there.
Phone numbers, accounts, addresses, names after "I am" and filled-in fields are pixelated; --hide covers more words,
--show leaves words readable. Prints the path of the show in ./ez-theater-output/; what it cannot show goes to stderr.
"""
import argparse
import sys

from stage import page, save
from readers.webpage import Refused, read_page

PARTS = ("shared/engine.js", "shared/pigeon.js", "shared/screen.js", "shared/mouse.js", "shared/crew.js", "website/code-window.js", "website/site-plan.js", "website/site-crew.js")
STYLES = {"tech": ("一個網頁的誕生", (*PARTS, "shared/look-tech.js", "website/site-show.js")),
          "cozy": ("貓咪的網頁工作室", (*PARTS, "shared/mates.js", "shared/look-cozy.js", "website/site-show.js"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page")
    parser.add_argument("--style", default="tech", choices=STYLES)
    parser.add_argument("--hide", nargs="+", default=(), metavar="WORDS", help="words to cover wherever they stand")
    parser.add_argument("--show", nargs="+", default=(), metavar="WORDS", help="words to leave readable although they look private")
    parser.add_argument("--name", default="", help="a name for the file; it is called after its style unless given")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = parser.parse_args()
    try:
        show, missing = read_page(args.page, args.hide, args.show)
    except Refused as why:
        sys.exit(str(why))
    title, scripts = STYLES[args.style]
    print(save(page(show, title, scripts), args.name.strip() or title))
    if missing:
        print("畫面裡沒有重現：" + "、".join(missing), file=sys.stderr)


if __name__ == "__main__":
    main()
