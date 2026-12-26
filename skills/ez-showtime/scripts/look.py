"""Photograph a show page, to look at it before handing it over.

python look.py <page.html> [--closing]

Prints the path of each photo, named after its second: the middle, the finished work where the show has such a moment,
and the end. --closing takes one every 2 seconds from the finished work to the end instead.
"""
import argparse
import pathlib
import sys
import tempfile
import uuid

from browser import Failed, photos


def moments(total, finished):
    return [second for second in (total / 2, finished, total - 1) if second is not None]


def closing(total, finished):
    if finished is None:
        raise Failed("this show has no closing: leave --closing out")
    return [finished + 2 * n for n in range(int((total - finished) / 2) + 1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page", type=pathlib.Path)
    parser.add_argument("--closing", action="store_true", help="every 2 seconds from the finished work to the end")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if not args.page.is_file():
        sys.exit(f"page not found: {args.page.name}")
    # A folder of mkdtemp is locked to its owner, which in Codex's sandbox is not the one who looks at the photos.
    folder = pathlib.Path(tempfile.gettempdir()) / f"ez-theater-look-{uuid.uuid4().hex}"
    try:
        for second, photo in photos(args.page, closing if args.closing else moments):
            folder.mkdir(exist_ok=True)
            path = folder / f"{second:.1f}.jpg"
            path.write_bytes(photo)
            print(path)
    except Failed as why:
        sys.exit(str(why))


if __name__ == "__main__":
    main()
