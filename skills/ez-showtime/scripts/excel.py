"""Show a finished Excel file being worked out from its data, column by column, by a crew of mouse pointers, each with a job of its own, as one looping web page.

python excel.py <report.xlsx> [--style tech|cozy] [--from source.xlsx source.csv ...]
                [--sheet NAME] [--hide COLUMN ...] [--show COLUMN ...] [--name NAME]

With --from, the tables the report was really made from come in and are joined. Names, phones, e-mails, addresses and
account numbers are blurred and never written into the page; --hide and --show correct the choice per column.
Prints the path of the page in ./ez-theater-output/; what the page cannot show goes to stderr.
"""
import argparse
import sys

from stage import page, save
from readers.workbook import Refused, read_workbook

PARTS = ("shared/engine.js", "shared/pigeon.js", "shared/screen.js", "shared/mouse.js", "shared/crew.js", "excel/sheet.js", "excel/excel-window.js", "excel/sheet-plan.js", "excel/sheet-crew.js")
STYLES = {"tech": ("一份報表的誕生", (*PARTS, "shared/look-tech.js", "excel/sheet-show.js")),
          "cozy": ("貓咪的報表工作室", (*PARTS, "shared/mates.js", "shared/look-cozy.js", "excel/sheet-show.js"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workbook")
    parser.add_argument("--style", default="tech", choices=STYLES)
    parser.add_argument("--from", dest="sources", nargs="+", default=(), metavar="FILE", help="the files the workbook was made from")
    parser.add_argument("--sheet", help="the sheet to show; the active one unless given")
    parser.add_argument("--hide", nargs="+", default=(), metavar="COLUMN", help="columns to blur, by header or letter")
    parser.add_argument("--show", nargs="+", default=(), metavar="COLUMN", help="columns to leave readable, by header or letter")
    parser.add_argument("--name", default="", help="a name for the file; it is called after its style unless given")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        show, missing = read_workbook(args.workbook, args.sheet, args.sources, args.hide, args.show)
    except Refused as why:
        sys.exit(str(why))
    title, scripts = STYLES[args.style]
    print(save(page(show, title, scripts), args.name.strip() or title))
    if missing:
        print("畫面裡沒有重現：" + "、".join(missing), file=sys.stderr)


if __name__ == "__main__":
    main()
