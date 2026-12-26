"""Read a finished .xlsx, and the files it was made from, as the data of a show.

read_workbook(path, sheet=None, sources=(), hide=(), show=()) -> (show data, names of what could not be reproduced)

Texts, colours and sizes are those Excel shows in Traditional Chinese on a display at 175 %.
Personal data is replaced by its length before anything is returned.
"""
import calendar
import collections
import colorsys
import csv
import datetime
import decimal
import functools
import io
import itertools
import json
import math
import pathlib
import re
import urllib.parse
import warnings
import xml.etree.ElementTree as ET
import zipfile

import openpyxl
from openpyxl.cell.cell import MergedCell
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.styles.colors import COLOR_INDEX
from openpyxl.styles.numbers import BUILTIN_FORMATS
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.datetime import to_excel
from openpyxl.utils.exceptions import InvalidFileException

from readers.private import MASK, folded, is_label, mask_private, private_in, readable, sensitive

WINDOW = (300, 40)
SOURCE_WINDOW = (60, 20)
DPI, SCALE, DIGIT = 168, 1.75, 12
DATES = (datetime.datetime, datetime.date, datetime.time, datetime.timedelta)


class Refused(Exception):
    """The workbook cannot be played; the message says what to do."""


TOKEN = re.compile(r"""\[(?P<elapsed>h+|m+|s+)\] | \[(?P<note>[^\]]*)\] | "(?P<text>[^"]*)" | \\(?P<escaped>.) | _(?P<skip>.) | \*(?P<fill>.)
    | (?P<general>General|G/通用格式) | (?P<half>AM/PM|A/P|上午/下午) | (?P<power>E[+-]) | (?P<date>y+|m+|d+|h+|s+|e+|g+|a{3,4})
    | (?P<digit>[0#?]) | (?P<mark>[.,%/@;]) | (?P<plain>.)""", re.I | re.X | re.S)
LOCAL_FORMATS = {"mm-dd-yy": "yyyy/m/d", "m/d/yy h:mm": "yyyy/m/d h:mm", "[$-F800]dddd, mmmm dd, yyyy": 'yyyy"年"m"月"d"日"'}
ROC_DAY, ROC_LONG, HOUR, SECOND = "[$-404]e/m/d", '[$-404]e"年"m"月"d"日"', 'hh"時"mm"分"', 'hh"時"mm"分"ss"秒"'
# openpyxl reads ids missing from its table as General, and turns numbers into dates by the same table.
BUILTIN_FORMATS.update(dict.fromkeys((27, 36, 50, 57), ROC_DAY) | dict.fromkeys((28, 29, 51, 54, 58), ROC_LONG) | dict.fromkeys((34, 52, 55), "上午/下午" + HOUR)
                       | dict.fromkeys((35, 53, 56), "上午/下午" + SECOND) | {30: "m/d/yy", 31: 'yyyy"年"m"月"d"日"', 32: HOUR, 33: SECOND})
NAMED_COLOURS = {"black": "#000000", "blue": "#0000ff", "cyan": "#00ffff", "green": "#00ff00", "magenta": "#ff00ff", "red": "#ff0000",
                 "white": "#ffffff", "yellow": "#ffff00"}
COMPARE = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, "=": lambda a, b: a == b, "<>": lambda a, b: a != b,
           ">=": lambda a, b: a >= b, ">": lambda a, b: a > b}
TOO_WIDE = "########"
LAST_DAY = 2958465


@functools.lru_cache(None)
def sections_of(number_format):
    """The sections for numbers, and the one for text or None; each is {tokens, test, colour, taiwan}."""
    fresh = lambda: {"tokens": [], "test": None, "colour": None, "taiwan": False}
    sections = [fresh()]
    for found in TOKEN.finditer(LOCAL_FORMATS.get(number_format, number_format)):
        kind, said, section = found.lastgroup, found[found.lastgroup], sections[-1]
        if said == ";" and kind == "mark":
            sections.append(fresh())
        elif kind != "note":
            section["tokens"].append(("text" if kind in ("escaped", "plain") else kind, said))
        elif said.startswith("$"):
            currency, _, language = said[1:].partition("-")
            section["tokens"].append(("text", currency))
            section["taiwan"] = language.endswith("404")
        elif test := re.fullmatch(r"([<>=]+)\s*(-?[\d.]+)", said):
            section["test"] = functools.partial(lambda sign, limit, value: COMPARE[sign](value, limit), test[1], float(test[2]))
        elif palette := re.fullmatch(r"color\s*(\d+)", said, re.I):
            section["colour"] = "#" + COLOR_INDEX[int(palette[1]) + 7][-6:].lower()
        else:
            section["colour"] = NAMED_COLOURS.get(said.lower())
    text = sections.pop() if len(sections) == 4 or ("mark", "@") in sections[-1]["tokens"] else None
    return sections, text


def is_fraction(number_format):
    return any(("mark", "/") in s["tokens"] and not is_date(s) for s in sections_of(number_format)[0])


def is_date(section):
    return any(kind in ("date", "elapsed", "half") for kind, _ in section["tokens"])


def decimal_of(value):
    return decimal.Decimal(f"{value:.15g}")


def rounded(number, places):
    return number.quantize(decimal.Decimal(1).scaleb(-places), decimal.ROUND_HALF_UP, decimal.Context(prec=400))


def general(value, room=math.inf):
    """A number without a format: with fewer decimals, then as a power of ten, when it is wider than `room`."""
    number = decimal_of(value)
    sign, size = "-" if number < 0 else "", abs(number)
    trimmed = lambda n: f"{n:f}".rstrip("0").rstrip(".") if "." in f"{n:f}" else f"{n:f}"

    def power(places):
        rise = size.adjusted()
        rise += rounded(size.scaleb(-rise), places) >= 10
        return f"{sign}{trimmed(rounded(size.scaleb(-rise), places))}E{rise:+03d}"
    ways = [functools.partial(power, places) for places in range(5, -1, -1)] if size else []
    if not size or size < 10 ** 11 and (size >= decimal.Decimal("0.0001") or size == rounded(size, 9)):
        ways = [lambda places=places: sign + trimmed(rounded(size, places)) for places in range(max(0, 10 - max(1, size.adjusted() + 1)), -1, -1)] + ways
    return next((text for way in ways if width_of(text := way()) <= room), None) or ways[0]()


def number_pieces(tokens, size):
    """The tokens of a section filled with the digits of `size`, and whether a digit other than zero is left."""
    digits = [i for i, (kind, _) in enumerate(tokens) if kind == "digit"]
    power = next((i for i, (kind, _) in enumerate(tokens) if kind == "power"), len(tokens))
    point = next((i for i, token in enumerate(tokens[:power]) if token == ("mark", ".")), power)
    whole, part, exponent = [i for i in digits if i < point], [i for i in digits if point < i < power], [i for i in digits if i > power]
    commas = [i for i, token in enumerate(tokens) if token == ("mark", ",") and whole and i > whole[0]]
    grouping = [i for i in commas if i < whole[-1]]
    size, rise = size.scaleb(2 * tokens.count(("mark", "%")) - 3 * (len(commas) - len(grouping))), 0
    if exponent and size:
        rise = size.adjusted()
        rise += rounded(size.scaleb(-rise), len(part)) >= 10
        size = size.scaleb(-rise)
    size = rounded(size, len(part))
    units, _, rest = f"{size:f}".partition(".")
    out = [(said,) if kind == "fill" else " " if kind == "skip" else "" if (kind, said) == ("mark", ",") else said for kind, said in tokens]
    needed = next((len(whole) - n for n, i in enumerate(whole) if tokens[i][1] == "0"), 0)
    units = (units if units != "0" else "").zfill(needed)
    marked = [digit + ("," if grouping and n and n % 3 == 0 else "") for n, digit in enumerate(reversed(units))]
    for n, i in enumerate(reversed(whole)):
        out[i] = "".join(reversed(marked[n:] if i == whole[0] else marked[n:n + 1])) or " " * (tokens[i][1] == "?")
    if not whole and point < power:
        out[point] = units + "."
    for i, digit in zip(part, rest):
        out[i] = digit
    for i in reversed(part):
        if out[i] != "0" or tokens[i][1] == "0":
            break
        out[i] = " " * (tokens[i][1] == "?")
    if exponent:
        out[power] = "E" + ("-" if rise < 0 else tokens[power][1][1:].replace("-", ""))
        for n, i in enumerate(exponent):
            out[i] = "" if n else str(abs(rise)).zfill(len(exponent))
    return out, bool(size)


def date_pieces(section, serial):
    tokens = section["tokens"]
    split = sum(kind == "digit" for kind, _ in tokens)
    moment = rounded(decimal_of(serial) * 86400, split)
    days, rest = int(moment // 86400), moment % 86400
    year, month, day = {0: (1900, 1, 0), 60: (1900, 2, 29)}.get(days) or (
        datetime.date(1899, 12, 31) + datetime.timedelta(days - (days > 60))).timetuple()[:3]
    hour, minute, second, weekday = int(rest // 3600), int(rest // 60 % 60), int(rest % 60), (days - 1) % 7
    halves = any(kind == "half" for kind, _ in tokens)
    clock = [(i, said[0].lower()) for i, (kind, said) in enumerate(tokens) if kind in ("date", "elapsed")]
    minutes = {i for (_, before), (i, _), (_, after) in zip([(0, ""), *clock], clock, [*clock[1:], (0, "")]) if before == "h" or after == "s"}
    out = []
    for i, (kind, said) in enumerate(tokens):
        letter, size = said[:1].lower(), len(said)
        if kind == "elapsed":
            out.append(str(int(moment // {"h": 3600, "m": 60, "s": 1}[letter])).zfill(size))
        elif kind == "date":
            number = {"d": day, "h": (hour - 1) % 12 + 1 if halves else hour, "s": second}.get(letter, minute if i in minutes else month)
            if letter == "y":
                out.append(f"{year % 100:02}" if size < 3 else str(year))
            elif letter == "e":
                out.append(str(year - 1911 if section["taiwan"] else year))
            elif letter == "g":
                out.append({2: "民國", 3: "中華民國"}.get(size, "") if section["taiwan"] else "")
            elif letter == "a":
                out.append(("週" if size == 3 else "星期") + "日一二三四五六"[weekday])
            elif size < 3:
                out.append(str(number).zfill(size))
            else:
                name = calendar.month_name[month] if letter == "m" else calendar.day_name[weekday - 1]
                out.append(name if size == 4 else name[:1 if size == 5 else 3])
        elif kind == "half":
            out.append(said.split("/")[hour >= 12])
        elif kind == "digit":
            out.append(f"{rest % 1:f}"[2:] if split else "")
            split = 0
        else:
            out.append((said,) if kind == "fill" else " " if kind == "skip" else said)
    return out


def width_of(text):
    """The width in digits, which is what column widths are counted in."""
    return sum({" ": .538, ",": .55, ".": .55, "-": .62}.get(ch, 2 if ch >= "⺀" else 1) for ch in text)


def laid_out(pieces, room):
    spare = room - sum(width_of(piece) for piece in pieces if isinstance(piece, str))
    return "".join(piece if isinstance(piece, str) else piece[0] * max(0, int(spare / width_of(piece[0]))) for piece in pieces)


def format_value(value, number_format, room=0):
    """The text Excel shows for a value (dates as serial numbers) and the colour its format asks for; `room` is the column's width in digits."""
    if isinstance(value, bool):
        return str(value).upper(), None
    numbers, text = sections_of(number_format)
    if isinstance(value, str) or not numbers:
        if text is None:
            return value, None
        said = value if isinstance(value, str) else general(value)
        pieces = [(t,) if kind == "fill" else said if (kind, t) == ("mark", "@") else " " if kind == "skip" else t for kind, t in text["tokens"]]
        return laid_out(pieces, room), text["colour"]
    if any(section["test"] for section in numbers):
        section, signed = next((s for s in numbers if not s["test"] or s["test"](value)), None), value < 0
        if section is None:
            return TOO_WIDE, None
    else:
        section = numbers[1 if value < 0 and len(numbers) > 1 else 2 if value == 0 and len(numbers) > 2 else 0]
        signed = value < 0 and section is numbers[0]
    if is_date(section):
        return (laid_out(date_pieces(section, value), room) if 0 <= value <= LAST_DAY else TOO_WIDE), section["colour"]
    if ("mark", "/") in section["tokens"]:
        return general(value), section["colour"]
    pieces, left = number_pieces(section["tokens"], abs(decimal_of(value)))
    general_here = any(kind == "general" for kind, _ in section["tokens"])
    sign = ["-"] * bool(signed and (left or value and general_here))
    if general_here:
        others = sum(width_of(piece) for piece, (kind, _) in zip(pieces, section["tokens"]) if kind != "general" and isinstance(piece, str))
        pieces = [general(abs(value), room - others - width_of("".join(sign)) if room else math.inf) if kind == "general" else piece
                  for piece, (kind, _) in zip(pieces, section["tokens"])]
    return laid_out(sign + pieces, room), section["colour"]


HEADER_ROWS = 30
TOTAL = re.compile(r"(合計|總計|小計|總和|總額|平均|加總|(grand |sub)?total|sum|average)\s*[:：]?", re.I)
DAY = re.compile(r"((?:19|20)\d\d)(?:([-/.])(\d\d?)\2(\d\d?)|(\d\d)(\d\d))(?:[ T](\d\d?):(\d\d)(?::(\d\d))?)?")
NUMBER = re.compile(r"[-+]?(\d+|\d{1,3}(,\d{3})+)(\.\d+)?")
def is_text(value):
    return isinstance(value, str) and isinstance(normal(value), str)


def normal(value):
    """The value in the form two sheets are compared in: the same day, number or trimmed text is equal however it is written."""
    if isinstance(value, bool):
        return value, "bool"
    if isinstance(value, (datetime.time, datetime.timedelta)):
        return to_excel(value)
    if isinstance(value, datetime.date):
        return value if isinstance(value, datetime.datetime) else datetime.datetime.combine(value, datetime.time())
    text = str(value).strip()
    if day := DAY.fullmatch(text):
        year, _, month, date, *joined, hour, minute, second = day.groups(0)
        try:
            return datetime.datetime(int(year), int(month or joined[0]), int(date or joined[1]), int(hour), int(minute), int(second))
        except ValueError:
            pass
    if not NUMBER.fullmatch(text):
        return text
    text = text.replace(",", "")
    return float(f"{float(text):.{12 if len(text.partition('.')[0]) < 10 else 15}g}") if "." in text else int(text)


class Sheet:
    """The values of one sheet by 0-based (row, column), which header every cell stands under, and which cells are hidden.

    A field is what one header covers: (0, column) below the header row, (n, column) in the n-th further table, ("label", cell) beside a label.
    """

    def __init__(self, name, values, formats=None, merges=(), errors=()):
        self.name, self.values, self.formats, self.errors = name, values, formats or {}, errors
        self.rows, self.cols = (1 + max(at[i] for at in values) for i in (0, 1)) if values else (0, 0)
        self.hidden, self.shown, self.lines = set(), set(), collections.defaultdict(dict)
        for (r, c), value in sorted(values.items()):
            self.lines[r][c] = value
        merges = [area for area in merges if isinstance(values.get(area[:2]), str)]
        self.spans = {(top, left): right for top, left, _, right in merges if right > left}
        busy = sorted(self.lines.keys() | {r for top, _, bottom, _ in merges for r in range(top, bottom + 1)})
        runs = [[r for _, r in run] for _, run in itertools.groupby(enumerate(busy), lambda pair: pair[1] - pair[0])]
        self.blocks = [range(run[0], run[-1] + 1) for run in runs]
        self.find_headers()

    def spread(self, r, c):
        return range(c, self.spans.get((r, c), c) + 1)

    def surely_heads(self, r):
        """Is a row of texts the header row of what follows, and not data itself: it names personal data, or only numbers stand below one of its texts."""
        row = self.lines.get(r)
        if not row or not all(map(is_text, row.values())) or any(private_in(value) for value in row.values()):
            return False
        block = next(block for block in self.blocks if r in block)
        below = lambda c: [self.lines[n][c] for n in range(r + 1, block.stop) if c in self.lines.get(n, ())]
        return any(map(is_label, row.values())) or any(cells and not any(map(is_text, cells)) for cells in map(below, row))

    def find_labels(self):
        """The labels of forms as {label cell: column of the cell it tells about}, and the rows that belong to a form for certain."""
        pairs = {(r, c): after for r, row in self.lines.items() for c, after in itertools.pairwise(row) if is_label(row[c]) and not is_label(row[after])}
        block_of, said = {r: block for block in self.blocks for r in block} if pairs else {}, collections.defaultdict(set)
        for r, c in pairs:
            said[block_of[r], c].add(folded(self.values[r, c]))
        alone = {block.start for block, after in itertools.pairwise(self.blocks) if len(block) == 1 and self.surely_heads(after.start)} if pairs else ()
        return pairs, {r for r, c in pairs if readable(self.values[r, c]).rstrip().endswith(":") or len(said[block_of[r], c]) > 1 or r in alone}

    def find_headers(self):
        """The header row is the first wide row that is mostly text; a column without one there has its first text for a header."""
        pairs, form = self.find_labels()
        top_rows, filled = [r for r in self.lines if r < HEADER_ROWS], {c for _, c in self.values}
        titles = set()
        for r, c in self.spans:
            below = [n for n in top_rows if n > r]
            if r < HEADER_ROWS and below and (self.spans[r, c] - c >= 3 or not {c - 1, self.spans[r, c] + 1} & filled) and (
                    self.surely_heads(below[0]) or not is_label(self.values[r, c]) and any(len(self.lines[n]) > 1 for n in below)):
                titles.add((r, c))
        rows = {r: [isinstance(value, str) for c, value in self.lines[r].items() if (r, c) not in titles for _ in self.spread(r, c)] for r in top_rows if r not in form}
        widest = max(map(len, rows.values()), default=0)
        line = next((r for r, row in rows.items() if row and len(row) >= .6 * widest and 2 * sum(row) >= len(row)), -1)
        while any((line, c) in self.spans.keys() - titles for c in self.lines.get(line, ())) and self.surely_heads(line + 1):
            line += 1
        nameless = line >= 0 and any(private_in(str(value)) for value in self.lines[line].values()) and not any(sensitive(str(value)) for value in self.lines[line].values())
        self.line = line = -1 if nameless else line
        self.find_tables(form)

        zone = [r for r in next((block for block in self.blocks if line in block), ()) if r <= line and r in self.lines and r not in form]
        self.heads, above = {}, collections.defaultdict(list)
        for r, c in ((r, c) for r in zone for c, value in self.lines[r].items() if isinstance(value, str) and (r, c) not in titles):
            for column in self.spread(r, c):
                self.heads[column] = (r, c)
                above[column] += [self.values[r, c]] * ((r, c) in self.spans)
        named = set(self.heads.values()) | {(line, c) for c in self.lines.get(line, ())} | {at for heads in self.tables for at in heads.values()}
        for (r, c), value in sorted(self.values.items()) if not nameless else ():
            if r > line and c not in self.heads and isinstance(value, str) and r not in form and r not in self.table_of and (r, c) not in titles:
                self.heads[c] = (r, c)
        self.fields = {(0, c): [self.header(c), *above[c]] for c in range(self.cols)}
        self.fields |= {(n, c): [self.values[at]] for n, heads in enumerate(self.tables) for c, at in heads.items()}
        self.labelled = {at: ("label", label) for label in pairs.keys() | {at for at, value in self.values.items() if is_label(value)}
                         for at in self.told_by(label, label in named, label[0] in form, len(filled) == 2)}
        self.fields |= {field: [self.values[field[1]]] for field in self.labelled.values()}
        self.above = {c: [(self.heads.get(c, (-1, c))[0], (0, c)), *((heads[c][0], (n, c)) for n, heads in enumerate(self.tables) if c in heads)] for c in range(self.cols)}

    def told_by(self, label, heads, in_form, narrow):
        """The cells a label tells about: the rest of its row, and the cells below it when it stands over them like a header."""
        r, c = label
        until_label = lambda places: itertools.takewhile(lambda at: not is_label(self.values[at]), places)
        block = next(block for block in self.blocks if r in block)
        in_table = r in self.table_of or self.line in block and r > self.line
        right = [] if heads and not narrow else [*until_label((r, k) for k in self.lines[r] if k > c)]
        below = [] if heads or in_form or in_table else until_label((n, c) for n in block if n > r and c in self.lines.get(n, ()))
        return [*(right[:1] if heads or in_table and c != min(self.lines[r]) else right), *below]

    def find_tables(self, form):
        """Further tables start with a row of texts after an empty row."""
        self.tables, self.table_of = [{}], {}
        for block in self.blocks:
            start = block.start if len(self.lines.get(block.start, ())) > 1 or len(block) == 1 else block.start + 1
            row, main = self.lines.get(start, {}), self.line in block or self.line < 0 and block is self.blocks[0]
            if not main and len(row) > 1 and start not in form and start + 1 < block.stop and all(is_text(value) and not private_in(value) for value in row.values()):
                self.table_of |= dict.fromkeys(range(start, block.stop), len(self.tables))
                self.tables.append({column: (start, c) for c in row for column in self.spread(start, c)})

    def header(self, c):
        return self.values[self.heads[c]].strip() if c in self.heads else ""

    @property
    def headers(self):
        """The texts of all column headers that can be read."""
        spots = [*self.heads.values(), *(at for heads in self.tables for at in heads.values())]
        return {self.values[at].strip() for at in spots if at not in self.hidden}

    @functools.cached_property
    def readable_texts(self):
        return {value.strip().casefold() for at, value in self.values.items() if isinstance(value, str) and at not in self.hidden}

    @property
    def data_rows(self):
        return len({r for r, _ in self.values if r > self.line})

    def is_header(self, r, c):
        heads = self.tables[self.table_of[r]] if r in self.table_of else self.heads
        return c in heads and (r == heads[c][0] or heads is self.heads and r < heads[c][0])

    def wish(self, r, c, wishes):
        """What holds for a cell: 3 hide, 2 show, 1 personal, 0 nothing. A column that is personal stays so below other headers unless they are shown."""
        beside, above = wishes.get(self.labelled.get((r, c)), 0), {field: wishes[field] for top, field in self.above[c] if top < r}
        personal, own = any(wish in (1, 3) for wish in above.values()), next((field for top, field in self.above[c] if top == r), None)
        if own:
            return max(beside, personal and wishes[own] != 2 and not is_label(self.values[r, c]))
        n = self.table_of.get(r, 0)
        return max(beside, above.get((n if c in self.tables[n] else 0, c), 0) or (1 if personal else max(above.values(), default=0)))

    def text(self, r, c, room=0):
        return format_value(plain(self.values[r, c]), self.formats.get((r, c), "General"), room)[0]

    def raw(self, r, c):
        value = self.values[r, c]
        return f"{to_excel(value):.15g}" if isinstance(value, DATES) else self.text(r, c) if isinstance(value, bool) else str(value)

    def kind(self, r, c):
        value = self.values.get((r, c))
        if value is None or (r, c) in self.errors:
            return "error" if value else "blank"
        return "bool" if isinstance(value, bool) else "text" if isinstance(value, str) else "date" if isinstance(value, DATES) else "number"

    def blur(self, wishes):
        """Hide what the wishes for its fields say, and single cells that look private where they say nothing."""
        for (r, c), value in self.values.items():
            wish = self.wish(r, c, wishes)
            self.shown |= {(r, c)} if wish == 2 else set()
            if wish in (1, 3):
                hit = not (isinstance(value, str) and TOTAL.fullmatch(value.strip()))
            else:
                hit = not wish and not isinstance(value, (bool, *DATES)) and (private_in(str(value)) or private_in(self.text(r, c), isinstance(value, str)))
            if hit:
                self.hidden.add((r, c))


def plain(value):
    return to_excel(value) if isinstance(value, DATES) else value


def sheet_of(ws):
    values, formats, errors = {}, {}, set()
    for (r, c), cell in ws._cells.items():
        if cell.value is not None and cell.value != "":
            values[r - 1, c - 1], formats[r - 1, c - 1] = cell.value, cell.number_format
            if cell.data_type == "e":
                errors.add((r - 1, c - 1))
    merges = [(m.min_row - 1, m.min_col - 1, m.max_row - 1, m.max_col - 1) for m in ws.merged_cells.ranges]
    return Sheet(ws.title, values, formats, merges, errors)


BROKEN = (zipfile.BadZipFile, InvalidFileException, KeyError, ValueError, TypeError, AttributeError, SyntaxError, EOFError)
TAG = rb"(?:\w+:)?"
UNCALCULATED = re.compile(rb"<TAGc\b([^>]*)>\s*<TAGf\b(?:[^>]*/>|[^>]*>[^<]*</TAGf>)\s*(?:<TAGv\s*/>|<TAGv>\s*</TAGv>|</TAGc>)".replace(b"TAG", TAG))
SHEET_DATA = re.compile(rb"<TAGsheetData\b.*</TAGsheetData>".replace(b"TAG", TAG), re.S)


class Book:
    """An .xlsx opened for its stored results."""

    def __init__(self, path, sheet=None):
        self.path = path
        self.results = self.load(data_only=True)
        if sheet is not None and sheet not in self.results.sheetnames:
            raise Refused(f"{path.name} has no sheet named {sheet!r}; choose one of: {', '.join(self.results.sheetnames)}")
        self.ws = self.results[sheet] if sheet is not None else self.results.active
        if not hasattr(self.ws, "_cells"):
            raise Refused(f"the sheet {self.ws.title!r} of {path.name} is only a chart; choose a sheet with cells by its name")
        self.sheet = sheet_of(self.ws)
        with zipfile.ZipFile(path) as archive:
            main = next(rel.target for rel in self.links(archive, "") if rel.Type.endswith("/officeDocument"))
            entry = next(s for s in ET.fromstring(archive.read(main)).iter() if s.tag.endswith("}sheet") and s.get("name") == self.ws.title)
            wanted = next(value for key, value in entry.items() if key.endswith("}id"))
            self.part = next(rel.target for rel in self.links(archive, main) if rel.id == wanted)
            self.text = archive.read(self.part)
        if any(b't="str"' not in cell[1] for cell in UNCALCULATED.finditer(self.text)):
            raise Refused(f"{path.name} has formulas without stored results; open the file in Excel once and save it")
        if not self.sheet.values:
            raise Refused(f"the sheet {self.ws.title!r} of {path.name} is empty; choose a sheet with cells by its name")

    def load(self, **how):
        try:
            return openpyxl.load_workbook(self.path, **how)
        except BROKEN as why:
            raise Refused(f"{self.path.name} cannot be read as .xlsx; open it in Excel, remove its password if it has one, "
                          "and save it as an .xlsx workbook") from why

    def beyond_cells(self):
        """What openpyxl leaves out: the sheet's XML without its cells, the number of pivot tables, and all anchored things."""
        with zipfile.ZipFile(self.path) as archive:
            links = self.links(archive, self.part)
            anchors = [anchor for rel in links if rel.Type.endswith("/drawing") for anchor in self.drawing(archive, rel.target)]
        return ET.fromstring(SHEET_DATA.sub(b"", self.text)), sum(rel.Type.endswith("/pivotTable") for rel in links), anchors

    @staticmethod
    def links(archive, part):
        name = get_rels_path(part)
        return list(get_dependents(archive, name)) if name in archive.namelist() else []

    def drawing(self, archive, part):
        """Every anchored thing as (anchor, chart part or None)."""
        targets = {rel.id: rel.target for rel in self.links(archive, part) if rel.Type.endswith("/chart")}
        for anchor in ET.fromstring(archive.read(part)):
            chart = anchor.find(".//{*}graphicData/{*}chart")
            target = next((targets.get(value) for key, value in chart.items() if key.endswith("}id")), None) if chart is not None else None
            yield anchor, ET.fromstring(archive.read(target)) if target else None


def found_file(path, kinds):
    path = pathlib.Path(path)
    if not path.is_file():
        raise Refused(f"{path.name} does not exist; check its path")
    if path.suffix.lower() not in kinds:
        raise Refused(f"{path.name} is not a {' or '.join(kinds)} file; open it in Excel and save it as one")
    return path


def read_source(path):
    path = found_file(path, (".xlsx", ".xlsm", ".csv"))
    if path.suffix.lower() != ".csv":
        book = Book(path)
        return book.sheet, sizes(book.ws)
    content = path.read_bytes()
    for encoding in ("utf-8-sig", "cp950"):
        try:
            lines = csv.reader(io.StringIO(content.decode(encoding), newline=""))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise Refused(f"{path.name} is neither UTF-8 nor Big5 text; save it in Excel as CSV UTF-8")
    values = {(r, c): text for r, line in enumerate(lines) for c, text in enumerate(line) if text.strip()}
    if not values:
        raise Refused(f"{path.name} is empty; choose a file with data")
    return Sheet(path.stem, values), sizes(openpyxl.Workbook().active)


def sizes(ws):
    """Two functions from a 0-based index to CSS pixels, for columns and for rows."""
    form = ws.sheet_format
    pixels = lambda chars: math.trunc((256 * chars + 128 // DIGIT) / 256 * DIGIT)
    usual = pixels(form.defaultColWidth) if form.defaultColWidth else math.ceil(((form.baseColWidth or 8) * DIGIT + 2 * math.ceil(DIGIT / 4) + 1) / 8) * 8
    wide = {c: 0 if d.hidden else pixels(d.width) for d in ws.column_dimensions.values() for c in range(d.min - 1, d.max)}
    high = {r - 1: 0 if d.hidden else d.height for r, d in ws.row_dimensions.items() if d.hidden or d.height is not None}
    return (lambda c: round(wide.get(c, usual) / SCALE, 2),
            lambda r: round(round(high.get(r, form.defaultRowHeight) * DPI / 72) / SCALE, 2))


def digits_in(width, size=11):
    """How many digits of a font size fit into a cell of that many CSS pixels."""
    return (width * SCALE - 7) / DIGIT * 11 / size


def widest_table(sheet):
    """The columns of the block with the most cells; blocks are parted by empty columns."""
    filled, blocks = collections.Counter(c for _, c in sheet.values), []
    for c in sorted(filled):
        if c - 1 in filled:
            blocks[-1].append(c)
        else:
            blocks.append([c])
    return max(blocks, key=lambda block: sum(filled[c] for c in block))


def match(product, formulas, sources):
    """The moves of the contract, and for product cells the [source, row, column] each came from."""
    totals = {r for (r, c), v in product.values.items() if isinstance(v, str) and TOTAL.fullmatch(v.strip()) and not product.is_header(r, c)}
    constants = {c: {} for c in widest_table(product)}
    for (r, c), value in sorted(product.values.items()):
        if c in constants and r > product.line and r not in totals and (r, c) not in formulas and not product.is_header(r, c):
            constants[c][r] = normal(value)
    held = [collections.defaultdict(lambda: collections.defaultdict(list)) for _ in sources]
    for i, source in enumerate(sources):
        for (r, k), value in sorted(source.values.items()):
            if not source.is_header(r, k):
                held[i][k][normal(value)].append(r)
    found, joined, families = {}, {}, []
    for c, cells in constants.items():
        hits = {(i, k): sum(v in held[i][k] for v in cells.values()) for i in range(len(sources)) for k in sorted(held[i])}
        hits = {at: n for at, n in hits.items() if n >= 3}
        found[c] = {at: n for at, n in hits.items() if n >= .8 * len(cells)}
        if not found[c] and (best := appended_columns(product.header(c), cells, hits, held, sources)):
            joined[c] = best
            families.append(set(best))

    def twins(c, i, k, others):
        """The columns of other sources with the header of this one or of the product column, as {source: column}."""
        heads = {sources[i].header(k), product.header(c)} - {""}
        same = {j: [m for m in sorted(held[j]) if sources[j].header(m) in heads and any(v in held[j][m] for v in constants[c].values())] for j in others}
        return {j: columns[0] for j, columns in same.items() if columns}

    single = {}
    for c, places in found.items():
        same = [(i, k) for i, k in places if sources[i].header(k) == product.header(c) != ""]
        if same or len(places) == 1:
            single[c] = (same or list(places))[0]

    def agreement(r, i, columns):
        """In how many of its columns the best row of a source agrees with a product row."""
        votes = collections.Counter(row for c, k in columns.items() for row in held[i][k].get(constants[c].get(r), ()))
        return max(votes.values(), default=0)

    for i in {i for i, _ in single.values()}:
        mine = {c: k for c, (j, k) in single.items() if j == i}
        left = {r for c, k in mine.items() for r, value in constants[c].items() if value not in held[i][k]}
        for j in set(range(len(sources))) - {i} if left else ():
            theirs = {c: columns[j] for c, k in mine.items() if (columns := twins(c, i, k, [j]))}
            if any(agreement(r, j, theirs) > agreement(r, i, mine) for r in left):
                families.append({i, j})
    family_of = {}
    for family in families:
        whole_family = family.union(*(family_of.get(i, ()) for i in family))
        family_of |= dict.fromkeys(whole_family, whole_family)

    def with_family(c, i, k):
        """The source column, and those with its header in the files appended to its file, as {source: column}."""
        return {i: k} | twins(c, i, k, family_of.get(i, {i}) - {i})

    joined = {c: with_family(c, *next(iter(columns.items()))) | columns for c, columns in joined.items()}
    joined |= {c: with_family(c, *place) for c, place in single.items()}

    reach = product.rows if families else WINDOW[0]

    def source_rows():
        """The source row behind each (source, product row); of files appended to each other only the best one keeps a product row."""
        votes = collections.defaultdict(collections.Counter)
        for c, columns in joined.items():
            for r, value in constants[c].items():
                for i, k in columns.items() if r < reach else ():
                    votes[i, r].update(held[i][k].get(value, ()))
        best = {at: min((-n, row) for row, n in count.items()) for at, count in votes.items() if count}
        return {(i, r): row for (i, r), (n, row) in best.items() if (n, i) == min((best[j, r][0], j) for j in family_of.get(i, {i}) if (j, r) in best)}

    def origins_of(c, columns):
        return {(r, c): [i, rows[i, r], k] for i, k in columns.items() for r, v in constants[c].items() if rows.get((i, r)) in held[i][k].get(v, ())}

    rows = source_rows()
    for c in [c for c in found if found[c] and c not in joined]:
        joined[c] = with_family(c, *max(found[c], key=lambda at: len(origins_of(c, with_family(c, *at)))))
    rows, origins, moves = source_rows(), {}, []
    for c, columns in sorted(joined.items()):
        mine = origins_of(c, columns)
        origins |= mine
        for i, k in sorted(columns.items()):
            held_here = [r for (r, _), at in mine.items() if at[0] == i]
            if product.header(c) == sources[i].header(k) != "":
                origins.setdefault(product.heads[c], [i, *sources[i].heads[k]])
            if c < WINDOW[1] and (held_here or i not in family_of):
                moves.append({"from": [i, k], "to": c, "matched": len(held_here) if i in family_of else found[c][i, k],
                              "changed": any(product.text(r, c).strip() != sources[i].text(rows[i, r], k).strip() for r in held_here)})
    return moves, origins


def keys_of(origins, sources):
    """The columns that tell which rows of two sources belong together, as [source, column, other source, its column]; the other one holds each value once."""
    pairs, rows_of = collections.defaultdict(set), collections.defaultdict(set)
    for (r, _), (i, row, _) in origins.items():
        if row > sources[i].line:
            rows_of[r].add((i, row))
    for rows in rows_of.values():
        for (i, row), (j, other) in itertools.permutations(rows, 2):
            pairs[i, j].add((row, other))
    keys = []
    for (i, j), rows in sorted(pairs.items()):
        ours, theirs = sources[i], sources[j]
        column = lambda sheet, k: {r: normal(sheet.values[r, k]) for r in range(sheet.line + 1, sheet.rows) if (r, k) in sheet.values}
        found = [(k, m) for m in range(theirs.cols) for once in [column(theirs, m)] if once and len(set(once.values())) == len(once)
                 for k in range(ours.cols) for mine in [column(ours, k)] if all(row in mine and mine[row] == once.get(other) for row, other in rows)]
        if found:
            keys.append([i, *max(found, key=lambda pair: ours.header(pair[0]) == theirs.header(pair[1]) != ""), j])
    return [[i, k, j, m] for i, k, m, j in keys]


def tables_of(product, places):
    """The tables of the sheet, parted by empty rows and columns: their first and last row and column of data, and the header cell over each column."""
    parts = [places]
    for axis in (1, 0, 1):
        runs = []
        for part in parts:
            busy = sorted({at[axis] for at in part})
            starts = [n for n in busy if n - 1 not in busy]
            runs += [{at for at in part if start <= at[axis] < end} for start, end in itertools.pairwise([*starts, math.inf])]
        parts = runs
    tables = []
    for part in parts:
        columns = sorted({c for _, c in part})
        heads = {c: at for c in columns for at in [product.heads.get(c), *(heads.get(c) for heads in product.tables)] if at and at[0] < max(part)[0] and (at in part or at[0] >= min(part)[0])}
        top = max((r + 1 for r, _ in heads.values()), default=min(part)[0])
        tables.append({"top": top, "left": columns[0], "bottom": max(part)[0], "right": columns[-1], "heads": [[c, *at] for c, at in heads.items()]})
    return tables


def appended_columns(header, cells, hits, held, sources):
    """The best column of each source, as {source: column}, when they fill the product column only together; else nothing."""
    names = {at: sources[at[0]].header(at[1]) for at in hits}
    shared = collections.Counter(name for i, name in {(i, names[i, k]) for i, k in hits} if name)
    rank = lambda at: (names[at] == header != "", shared[names[at]] > 1, hits[at])
    best = {i: max((at for at in hits if at[0] == i), key=rank) for i in {i for i, _ in hits}}
    covered, columns = set(), {}
    for i, k in sorted(best.values(), key=rank, reverse=True):
        more = {r for r, value in cells.items() if value in held[i][k]} - covered
        if more:
            covered |= more
            columns[i] = k
    return columns if len(columns) > 1 and len(covered) >= .8 * len(cells) else {}


def blur_all(sheets, moves, origins, hide, show):
    """Returns the texts of `hide` that name no column. Hide columns (a moved column and its source together) and private cells; sheets[0] is the product, its sources follow, then the sheets of charts."""
    words = set()

    def named(names, or_words=False):
        found = set()
        for name in names:
            same = {(n, field) for n, sheet in enumerate(sheets) for field, texts in sheet.fields.items() if folded(name).casefold() in {folded(text).casefold() for text in texts}}
            letter = re.fullmatch("[A-Za-z]{1,3}", name) and column_index_from_string(name.upper()) - 1
            same = same or {(0, field) for field in sheets[0].fields if field[1] == letter is not None}
            if not same and or_words and folded(name):
                words.add(name.strip())
            elif not same or not folded(name):
                raise Refused(f"no column is called {name!r}; use a header text or a column letter of the finished sheet")
            found |= same
        return found

    hidden, shown = named(hide, or_words=True), named(show)
    groups = {(n, field): {(n, field)} for n, sheet in enumerate(sheets) for field in sheet.fields}
    for move in moves:
        joined = groups[0, (0, move["to"])] | groups[move["from"][0] + 1, (0, move["from"][1])]
        groups |= dict.fromkeys(joined, joined)
    for n, sheet in enumerate(sheets):
        personal = lambda group: any(sensitive(text) for m, field in group for text in sheets[m].fields[field])
        sheet.blur({field: 3 if group & hidden else 2 if group & shown else int(personal(group)) for field in sheet.fields for group in [groups[n, field]]})
    asked = {folded(name).casefold() for name in hide}
    for sheet in sheets:
        spots = [at for at, value in sheet.values.items() if isinstance(value, str) and folded(value).casefold() in asked and not sheet.is_header(*at)]
        sheet.hidden |= {(n, c) for r, c in spots for block in sheet.blocks if r in block for n in block if n > r and (n, c) in sheet.values}
    for at, (i, *there) in [*origins.items()] * 2:
        if at in sheets[0].hidden or tuple(there) in sheets[i + 1].hidden:
            sheets[0].hidden.add(at), sheets[i + 1].hidden.add(tuple(there))
    return words


HARMLESS = {"SUM", "AVERAGE", "COUNT", "COUNTA", "SUBTOTAL", "ROUND"}


def hide_results(product, formulas, ws, wb):
    """Hide the results from which a hidden number could be worked out: only a sum or average of three or more stays, and only when no other one covers part of the same cells."""
    numbers = collections.defaultdict(set)
    for r, c in product.hidden:
        if product.kind(r, c) in ("number", "date"):
            numbers[c].add(r)
    if not numbers:
        return
    reads = {}
    for (r, c), formula in sorted(formulas.items()):
        items = Tokenizer(formula).items
        areas = [area for item in items if item.subtype == "RANGE" for area in areas_read(item.value, r, ws, wb)]
        reads[r, c] = areas, {item.value.upper().rstrip("(") for item in items if item.type == "FUNC" and item.subtype == "OPEN"}

    def hidden_in(area):
        top, left, bottom, right = area
        return frozenset((r, c) for c in list(numbers) if left <= c <= right for r in (range(top, bottom + 1) if bottom - top < len(numbers[c]) else numbers[c]) if r in numbers[c] and top <= r <= bottom)

    def give_away():
        sums = collections.defaultdict(list)
        for at, (areas, functions) in reads.items():
            if at in product.hidden or at in product.shown:
                continue
            found = [cells for cells in map(hidden_in, areas) if cells]
            if found and functions and functions <= HARMLESS and min(map(len, found)) >= 3:
                sums[frozenset().union(*found)].append(at)
            elif found:
                yield at
        times = collections.Counter(cell for cells in sums for cell in cells)
        yield from (at for cells, spots in sums.items() if any(times[cell] > 1 for cell in cells) for at in spots)

    found = True
    while found:
        found = False
        for r, c in give_away():
            product.hidden.add((r, c))
            numbers[c].add(r)
            found = True


def telling(texts):
    """The texts that would give something away if they were repeated: not single characters and small numbers."""
    return {text for text in map(str.strip, texts) if len(text) > 1 and not (NUMBER.fullmatch(text) and sum(map(str.isdigit, text)) < 4)}


def cover(cell):
    """Leave only the length of a cell's text; returns what it said."""
    said = [cell.pop("text"), cell.pop("raw", "")]
    cell.pop("bar", None)
    cell.update(cell.pop("bare", {}))
    cell["hidden"] = len(said[0].strip())
    return said


def whole(secret):
    """A pattern for the text on its own: not inside a longer word or number."""
    before, after = (r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])")
    if re.fullmatch(r"\d{1,3}(,\d{3})+", secret):
        before, after = before + r"(?<!\d,)", after + r"(?!,\d{3})"
    return before * bool(re.match("[A-Za-z0-9]", secret)) + re.escape(secret) + after * bool(re.search("[A-Za-z0-9]$", secret))


def without(marks, secret):
    """The marks of an axis without the secret ones; an axis that ends at one is a step longer."""
    step = marks[1][0] - marks[0][0]
    before = [[marks[0][0] - step, ""]] if secret(marks[0]) else []
    after = [[marks[-1][0] + step, ""]] if secret(marks[-1]) else []
    return [*before, *(mark for mark in marks if not secret(mark)), *after]


def scrub(data, secrets, labels):
    """Hide what the hidden cells say wherever else it is repeated, save the labels of personal data, and with a cell the one it came from or went to."""
    places = [{(cell["r"], cell["c"]): cell for cell in place["cells"]} for place in (data, *data["sources"])]
    pairs = [(cell, places[cell["src"][0] + 1].get(tuple(cell["src"][1:]), cell)) for cell in data["cells"] if "src" in cell]
    before = sum("hidden" in cell for cell in data["cells"])
    while secrets:
        covered = sweep(data, secrets - labels)
        for pair in pairs * 2:
            if any("hidden" in cell for cell in pair):
                covered += [text for cell in pair if "text" in cell for text in cover(cell)]
        secrets = telling(covered)
    data["total"]["hidden"] += sum("hidden" in cell for cell in data["cells"]) - before


def sweep(data, secrets):
    """Mask the secrets in everything the data says; returns the texts of the cells that are hidden for it."""
    everything, covered = json.dumps(data, ensure_ascii=False).casefold(), []
    live = sorted((s for s in secrets if json.dumps(s, ensure_ascii=False)[1:-1].casefold() in everything), key=len, reverse=True)
    if not live:
        return covered
    said = re.compile("|".join(map(whole, live)), re.I)
    clean = lambda text: said.sub(lambda found: MASK * len(found[0]), text)
    data["notes"] = [clean(note) for note in data["notes"]]
    for move in data["moves"]:
        move["names"] = [clean(name) for name in move["names"]]
    for place in (data, *data["sources"]):
        place["name"] = clean(place["name"])
        for cell in place["cells"]:
            if "text" in cell and (said.search(cell["text"]) or said.search(cell.get("raw", ""))):
                covered += cover(cell)
            if "formula" in cell:
                cell["formula"] = clean(cell["formula"])
    for chart in data["charts"]:
        chart["title"], chart["categories"] = clean(chart["title"]), [clean(text) for text in chart["categories"]]
        for series in chart["series"]:
            series["name"] = clean(series["name"])
            for name in {"values", "x"} & series.keys():
                series[name] = [None if value is not None and said.search(f"{value:.15g}") else value for value in series[name]]
        for name in {"ticks", "xticks"} & chart.keys():
            chart[name] = without(chart[name], lambda mark: said.search(f"{mark[0]:.15g}") or said.search(mark[1]))
    return covered


THEME = ("lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink")
ALIASES = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}
LINES = {"thin": (1, "solid"), "medium": (2, "solid"), "thick": (3, "solid"), "double": (3, "double"), "hair": (1, "dotted"),
         "dotted": (1, "dotted"), "mediumDashed": (2, "dashed"), "mediumDashDot": (2, "dashed"), "mediumDashDotDot": (2, "dashed"),
         "slantDashDot": (2, "dashed")}
ACROSS = {"left": "left", "right": "right", "center": "center", "centerContinuous": "center", "distributed": "center", "fill": "left", "justify": "left"}
DOWN = {None: "bottom", "bottom": "bottom", "top": "top"}
INDENT = 9


def lighter(colour, change):
    """The #rrggbb with its lightness put through `change`."""
    hue, light, full = colorsys.rgb_to_hls(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return "#" + "".join(f"{round(part * 255):02x}" for part in colorsys.hls_to_rgb(hue, min(1, max(0, change(light))), full))


class Colours:
    def __init__(self, wb):
        scheme = ET.fromstring(wb.loaded_theme or openpyxl.writer.theme.theme_xml).find(".//{*}clrScheme")
        self.theme = {part.tag.split("}")[1]: "#" + (part[0].get("lastClr") or part[0].get("val")).lower() for part in scheme}
        self.indexed = wb._colors

    def cell(self, colour):
        """A cell colour as #rrggbb; None for automatic."""
        if colour is None or colour.type == "auto" or colour.type == "indexed" and colour.indexed >= len(self.indexed):
            return None
        found = self.theme[THEME[colour.theme]] if colour.type == "theme" else "#" + (
            self.indexed[colour.indexed] if colour.type == "indexed" else colour.rgb)[-6:].lower()
        tint = colour.tint or 0
        return lighter(found, lambda light: light * (1 + tint) if tint < 0 else light * (1 - tint) + tint) if tint else found

    def paint(self, fill):
        """The colour of a chart's solidFill element; None without one."""
        if fill is None:
            return None
        named = fill[0].get("val")
        found = "#" + (fill[0].get("lastClr") or named).lower() if not fill[0].tag.endswith("schemeClr") else self.theme[ALIASES.get(named, named)]
        for change in fill[0]:
            share, kind = int(change.get("val", 0)) / 100000, change.tag.split("}")[1]
            if kind in ("lumMod", "shade"):
                found = lighter(found, lambda light: light * share)
            elif kind in ("lumOff", "tint"):
                found = lighter(found, lambda light: light + share if kind == "lumOff" else 1 - (1 - light) * share)
        return found

    def filled(self, shape, missing):
        """The colour a chart's shape is filled with: "none" for no fill, None when it has nothing of its own; other fills than plain ones are named."""
        for part in shape if shape is not None else ():
            kind = part.tag.split("}")[1]
            if kind in ("noFill", "solidFill"):
                return self.paint(part) if kind == "solidFill" else "none"
            if kind in ("gradFill", "pattFill", "blipFill"):
                missing["特殊填滿的數列"] = 1
                return self.paint(part.find(".//{*}gs") if kind == "gradFill" else part.find("{*}fgClr"))
        return None

    def accent(self, n):
        found = self.theme[f"accent{n % 6 + 1}"]
        return found if n < 6 else lighter(found, lambda light: light * .6)


def edges(border, colours):
    sides = {name: getattr(border, side) for name, side in zip("trbl", ("top", "right", "bottom", "left")) if border}
    return {name: [colours.cell(side.color) or "#000000", *LINES.get(side.style, (1, "dashed"))] for name, side in sides.items() if side and side.style}


def look_of(cell, colours):
    font, fill, align = cell.font, cell.fill, cell.alignment
    if fill.fill_type in ("linear", "path"):
        ground = fill.stop[0].color
    else:
        ground = None if not fill.fill_type else fill.fgColor if fill.fill_type == "solid" else fill.bgColor
    return {"bg": colours.cell(ground), "fg": colours.cell(font.color) or "#000000", "bold": bool(font.b), "italic": bool(font.i),
            "underline": bool(font.u), "size": font.sz or 11, "font": "" if private_in(font.name or "") else re.sub(r"[\"\\\n]", "", font.name or ""), "h": ACROSS.get(align.horizontal),
            "v": DOWN.get(align.vertical, "center"), "wrap": bool(align.wrap_text), **edges(cell.border, colours),
            **({"indent": round(align.indent * INDENT)} if align.indent else {}), **({"strike": True} if font.strike else {})}


OPERATORS = {"lessThan": "<", "lessThanOrEqual": "<=", "equal": "=", "notEqual": "<>", "greaterThanOrEqual": ">=", "greaterThan": ">"}


def order_key(value):
    """Excel's order of mixed values: numbers, texts, booleans; an empty cell counts as 0."""
    value = plain(value)
    return (2, value) if isinstance(value, bool) else (1, value.lower()) if isinstance(value, str) else (0, value or 0)


def is_number(value):
    return isinstance(value, (int, float, *DATES)) and not isinstance(value, bool)


def stop_value(stop, ranked):
    """Where a stop of a colour scale or data bar lies among the sorted numbers."""
    low, high = ranked[0], ranked[-1]
    if stop.type in ("min", "max"):
        return low if stop.type == "min" else high
    share = float(stop.val)
    if stop.type == "percent":
        return low + (high - low) * share / 100
    if stop.type == "percentile":
        at = (len(ranked) - 1) * share / 100
        return ranked[int(at)] + (ranked[math.ceil(at)] - ranked[int(at)]) * (at % 1)
    return share


def spots_in(area, sheet):
    return [(r, c) for r, c in sheet.values if any(p.min_row <= r + 1 <= p.max_row and p.min_col <= c + 1 <= p.max_col for p in area)]


def values_in(area, sheet):
    return [sheet.values[at] for at in spots_in(area, sheet)]


def rule_test(rule, area, sheet):
    """A function (value, row, column) -> does the rule apply; None when this kind of rule is not reproduced."""
    corner = min((part.min_row, part.min_col) for part in area)
    if rule.type == "cellIs":
        def operand(text, r, c):
            if NUMBER.fullmatch(text):
                return float(text.replace(",", ""))
            if text[:1] == '"':
                return text[1:-1].replace('""', '"')
            moved = Translator("=" + text, f"{get_column_letter(corner[1])}{corner[0]}").translate_formula(f"{get_column_letter(c + 1)}{r + 1}")
            letters, row = re.fullmatch(r"=\$?([A-Z]+)\$?(\d+)", moved).groups()
            return sheet.values.get((int(row) - 1, column_index_from_string(letters) - 1))
        if not all(re.fullmatch(r'-?[\d.]+|"([^"]|"")*"|\$?[A-Z]{1,3}\$?\d+', text) for text in rule.formula):
            return None
        if rule.operator in OPERATORS:
            return lambda v, r, c: COMPARE[OPERATORS[rule.operator]](order_key(v), order_key(operand(rule.formula[0], r, c)))
        between = lambda v, r, c: order_key(operand(rule.formula[0], r, c)) <= order_key(v) <= order_key(operand(rule.formula[1], r, c))
        return between if rule.operator == "between" else lambda v, r, c: not between(v, r, c)
    if rule.type == "containsText" and rule.text:
        return lambda v, r, c: v is not None and rule.text.lower() in sheet.text(r, c).lower()
    values = values_in(area, sheet)
    if rule.type in ("duplicateValues", "uniqueValues"):
        times = collections.Counter(map(order_key, values))
        return lambda v, r, c: v is not None and (times[order_key(v)] > 1) == (rule.type == "duplicateValues")
    if rule.type == "top10":
        ranked = sorted((plain(v) for v in values if is_number(v)), reverse=not rule.bottom)
        last = ranked[:max(1, len(ranked) * rule.rank // 100 if rule.percent else rule.rank)][-1:]
        return lambda v, r, c: is_number(v) and (plain(v) <= last[0] if rule.bottom else plain(v) >= last[0])
    return None


def scale_colour(at, stops):
    """The colour of a value between the (value, #rrggbb) stops."""
    for (low, start), (high, end) in zip(stops, stops[1:]):
        if at <= high:
            share = max(0, (at - low) / (high - low)) if high > low else 1
            return "#" + "".join(f"{round(int(start[i:i + 2], 16) * (1 - share) + int(end[i:i + 2], 16) * share):02x}" for i in (1, 3, 5))
    return stops[-1][1]


def dxf_look(dxf, colours):
    font, fill = dxf.font, dxf.fill
    look = {"fg": colours.cell(font.color), "bold": font.b, "italic": font.i, "underline": font.u and True, "strike": font.strike or None} if font else {}
    if fill and fill.fill_type in (None, "solid") and getattr(fill.bgColor, "rgb", None) != "00000000":
        look["bg"] = colours.cell(fill.bgColor)
    look |= edges(dxf.border, colours) | {"format": dxf.numFmt.formatCode if dxf.numFmt else None}
    return {name: value for name, value in look.items() if value is not None}


def value_look(rule, area, sheet, colours, extended, missing):
    """A function value -> look for a colour scale or a data bar; None when it is not reproduced."""
    scale, ranked = rule.colorScale or rule.dataBar, sorted(plain(v) for v in values_in(area, sheet) if is_number(v))
    spots = {at for at in spots_in(area, sheet) if is_number(sheet.values[at])}
    if spots & sheet.hidden and spots - sheet.hidden:
        missing["含模糊數字的色階或橫條"] += 1
        return None
    if not ranked or any(stop.type == "formula" or isinstance(stop.val, str) for stop in scale.cfvo):
        missing["條件格式規則"] += bool(ranked)
        return None
    places = [stop_value(stop, ranked) for stop in scale.cfvo]
    if rule.colorScale:
        stops = list(zip(places, map(colours.cell, scale.color)))
        return lambda v: {"bg": scale_colour(v, stops)}
    (low, high), least, most, colour = places, 10, 90, colours.cell(scale.color)
    if extended is not None:
        least, most = int(extended.get("minLength", 10)), int(extended.get("maxLength", 90))
        automatic = [stop.get("type") for stop in extended.findall("{*}cfvo")]
        low, high = min(0, low) if "autoMin" in automatic else low, max(0, high) if "autoMax" in automatic else high
        if low < 0:
            missing["有負數的資料橫條"] += 1
            return None
    return lambda v: {"bar": [round((least + (most - least) * (min(1, max(0, (v - low) / (high - low))) if high > low else 1)) / 100, 4), colour]}


def conditional_looks(ws, sheet, window, colours, extras, missing):
    looks, stopped, extended = collections.defaultdict(dict), set(), {}
    for block in extras.findall(".//{*}conditionalFormatting"):
        if (area := block.find("{*}sqref")) is not None:
            for rule in block.findall("{*}cfRule"):
                if rule.get("type") == "dataBar":
                    extended[frozenset(area.text.split())] = rule.find("{*}dataBar")
                else:
                    missing["圖示集" if rule.get("type") == "iconSet" else "條件格式規則"] += 1
    for rule, area in sorted(((rule, part.cells) for part in ws.conditional_formatting for rule in part.rules), key=lambda pair: pair[0].priority):
        if rule.colorScale or rule.dataBar:
            look = value_look(rule, area.ranges, sheet, colours, extended.get(frozenset(str(area).split())), missing)
            test = look and (lambda v, r, c: is_number(v))
        else:
            test, fixed = rule_test(rule, area.ranges, sheet), dxf_look(rule.dxf, colours) if rule.dxf else {}
            look = lambda v: fixed
            missing["圖示集" if rule.type == "iconSet" else "條件格式規則"] += not test
        for part in area.ranges if test else ():
            for r in range(part.min_row - 1, min(part.max_row, window[0])):
                for c in range(part.min_col - 1, min(part.max_col, window[1])):
                    value = sheet.values.get((r, c))
                    if (r, c) not in stopped and test(value, r, c):
                        looks[r, c] = look(plain(value)) | looks[r, c]
                        if rule.stopIfTrue:
                            stopped.add((r, c))
    return looks


AREA = re.compile(r"\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?|\$?([A-Z]{1,3}):\$?([A-Z]{1,3})|\$?(\d+):\$?(\d+)")
CALL = re.compile(r"([A-Z][A-Z0-9.]*)\(")
LAST_ROW = 1048575


def formulas_of(ws):
    found = {}
    for (r, c), cell in ws._cells.items():
        if cell.data_type == "f":
            value = cell.value
            text = value if isinstance(value, str) else getattr(value, "text", None) or f"=TABLE({value.r1 or ''},{value.r2 or ''})"
            found[r - 1, c - 1] = re.sub(r"_xl(fn|ws|pm|udf)\.", "", text)
    return found


def bounds(area):
    left, top, right, bottom, first, last, upper, lower = area.groups()
    columns = [column_index_from_string(text) - 1 for text in (left or first or "A", right or last or left or "XFD")]
    lines = [int(text) - 1 for text in (top or upper or 1, bottom or lower or top or LAST_ROW + 1)]
    return min(lines), min(columns), max(lines), max(columns)


def places(text, wb, home="", through=()):
    """The (sheet, first row, first column, last row, last column) a reference stands for, also through names; none when a part is not cells of this workbook."""
    found = []
    for part in re.findall(r"(?:'(?:[^']|'')*'|[^,'])+", text.strip("=() ")):
        sheet, _, local = part.strip().rpartition("!")
        sheet, name = sheet.strip("'").replace("''", "'") or home, local.casefold()
        own = wb[sheet] if sheet in wb.sheetnames else None
        if area := AREA.fullmatch(local):
            inner = [(sheet, *bounds(area))] if hasattr(own, "_cells") else []
        else:
            known = {key.casefold(): value.attr_text for scope in (wb, own) for key, value in getattr(scope, "defined_names", {}).items()}
            inner = places(known[name], wb, home, (*through, name)) if name in known and name not in through and not re.match(r"\[(?!0\])", sheet) else []
        if not inner:
            return []
        found += inner
    return found


def areas_read(name, row, ws, wb):
    """The (first row, first column, last row, last column) a name in a formula stands for on this sheet."""
    table, _, inner = name.rpartition("!")[2].partition("[")
    if table not in ws.tables:
        return [area for sheet, *area in places(name.rstrip("#"), wb, ws.title) if sheet == ws.title]
    table = ws.tables[table]
    (_, top, left, bottom, right), = places(table.ref, wb, ws.title)
    columns = [left + n for n, column in enumerate(table.tableColumns) if f"[{column.name}]" in "[" + inner] or [left, right]
    top, bottom = (row, row) if "#This Row" in inner else (top + 1, bottom - (table.totalsRowCount or 0))
    return [(top, min(columns), bottom, max(columns))]


def told(formula, row, book, wb, window):
    """The formula as the page may show it, with a quoted word only when the sheet itself shows it, the same for a hidden cell, and the ranges it reads inside the window."""
    text, masked, reads = "=", "=", []
    for token in Tokenizer(formula).items:
        said = token.value
        if token.subtype == "RANGE":
            for area in areas_read(said, row, book.ws, wb):
                area = [area[0], area[1], min(area[2], window[0] - 1), min(area[3], window[1] - 1)]
                if area[0] <= area[2] and area[1] <= area[3] and area not in reads:
                    reads.append(area)
            said = re.sub(r"^'[^'\[]*[\\/]", "'", said)
            said = mask_private(re.sub(r"(?<=^)('?)\[(\d+)\]", lambda found: f"{found[1]}[{linked_file(wb, int(found[2]))}]", said))
        known = token.subtype != "TEXT" or not re.search(r"[^\W\d_]{2}", re.sub("[ymdhse]+", "", said[1:-1].lower())) or said[1:-1].strip().casefold() in book.sheet.readable_texts
        text += mask_private(said if known else f'"{MASK * (len(said) - 2)}"') if token.subtype in ("TEXT", "NUMBER") else said
        masked += f'"{MASK * (len(said) - 2)}"' if token.subtype == "TEXT" else MASK * len(said) if token.subtype == "NUMBER" else said
    return text, masked, reads


def linked_file(wb, number):
    return re.split(r"[\\/]", urllib.parse.unquote(wb._external_links[number - 1].file_link.Target))[-1]


CHARTS = {"barChart": "column", "lineChart": "line", "areaChart": "area", "pieChart": "pie", "doughnutChart": "doughnut", "scatterChart": "scatter"}
EMU = 9525


class Elsewhere(Exception):
    """A chart reads something that is not cells of its own workbook."""


def setting(node, name, absent=None):
    found = node.find("{*}" + name) if node is not None else None
    return absent if found is None else found.get("val", "1")


def points(node, see, window, all_cells):
    """What a chart element shows, as (number or None, text, [row, column] on the drawn sheet or None, number format)."""
    if node is None:
        return []
    if (typed := node.find("{*}v")) is not None:
        return [(None, mask_private(typed.text or ""), None, "General")]
    if (written := node.find(".//{*}f")) is not None:
        found, areas = [], see(written.text or "")
        if not areas:
            raise Elsewhere
        for (sheet, across, down, drawn), top, left, bottom, right in areas:
            lines = range(top, 1 + (bottom if bottom < LAST_ROW else max(top, sheet.rows - 1)))
            columns = range(left, 1 + (right if right < 16383 else max(left, sheet.cols - 1)))
            if len(lines) > 1 and len(columns) > 1:
                lines, columns = (lines, columns[-1:]) if len(lines) >= len(columns) else (lines[-1:], columns)
            for r, c in ((r, c) for r in lines for c in columns if all_cells or across(c) and down(r)):
                value, spot = sheet.values.get((r, c)), [r, c] if drawn and r < window[0] and c < window[1] and across(c) and down(r) else None
                text = "" if value is None else sheet.text(r, c).strip()
                covered = (r, c) in sheet.hidden
                found.append((plain(value) if is_number(value) and not covered else None, MASK * len(text) if covered else text, spot,
                              sheet.formats.get((r, c), "General")))
        return found
    level = node.find(".//{*}lvl")
    kept = {int(pt.get("idx")): pt.find("{*}v").text or "" for pt in (node if level is None else level).findall(".//{*}pt")}
    code, count = getattr(node.find(".//{*}formatCode"), "text", None) or "General", node.find(".//{*}ptCount")
    found = []
    for i in range(int(count.get("val")) if count is not None else len(kept)):
        number = float(kept[i]) if i in kept and re.fullmatch(r"[-+.\dEe]+", kept[i]) and node.find(".//{*}strCache") is None else None
        found.append((number, mask_private(kept.get(i, "") if number is None else format_value(number, code)[0]), None, code))
    return found


def is_deleted(axis):
    """Excel hides an axis whose file does not say whether it is deleted."""
    return setting(axis, "delete", "1") in ("1", "true")


def ticks_of(axis, numbers, code, from_zero=True):
    """The marks of a value axis as [value, text]: the limits and step of the file, or round ones around the numbers."""
    def fixed(name):
        found = axis.find(f".//{{*}}{name}") if axis is not None else None
        return None if found is None else float(found.get("val"))
    numbers = [number for number in numbers if number is not None] or [0]
    low, high, bottom, top, step = min(numbers), max(numbers), fixed("min"), fixed("max"), fixed("majorUnit")
    if from_zero or 0 <= low < high * 5 / 6:
        low, high = min(0, low), max(0, high)
    low, high = low if bottom is None else bottom, high if top is None else top
    if low >= high:
        low, high = (high - 1, high) if bottom is None and top is not None else (low, low + 1)
    if not step or (high - low) / step > 100:
        size = 10 ** math.floor(math.log10((high - low) / 5))
        step = next(n * size for n in (1, 2, 5, 10) if n * size * 5 >= (high - low) * (1 - 1e-9))
    low = math.floor(low / step + 1e-9) * step if bottom is None else low
    high = low + math.ceil((high - low) / step - 1e-9) * step if top is None else high
    linked, deleted = axis.find("{*}numFmt") if axis is not None else None, is_deleted(axis)
    if linked is not None and linked.get("sourceLinked", "0") in ("0", "false"):
        code = linked.get("formatCode")
    values = [float(f"{low + n * step:.12g}") for n in range(math.floor((high - low) / step + 1e-9) + 1)]
    marks = [[value, "" if deleted else format_value(value, code)[0].strip()] for value in values]
    return marks if math.isclose(values[-1], high, abs_tol=step / 1e6) else [*marks, [high, ""]]


def heaped(series, by_sign):
    """The heights that stacked series reach; columns pile up on both sides of zero."""
    sums, reached = collections.Counter(), []
    for one in series:
        for i, value in enumerate(one["values"]):
            at = i, by_sign and (value or 0) < 0
            sums[at] += value or 0
            reached.append(sums[at])
    return reached


def read_chart(root, see, window, colours, missing):
    """One chart without its box, or the name of what keeps the page from drawing it."""
    chart = root.find("{*}chart")
    plots = [part for part in chart.find("{*}plotArea") if part.tag.endswith("Chart")]
    plot = next((part for part in plots if part.find("{*}ser") is not None), None)
    if plots and plot is None:
        return "沒有資料的圖表"
    kind = CHARTS.get(plot.tag.split("}")[1]) if plots else None
    if not kind:
        return "其他類型圖表"
    blanks, all_cells = setting(chart, "dispBlanksAs", "gap"), setting(chart, "plotVisOnly", "1") in ("0", "false")
    look, first = lambda node: points(node, see, window, all_cells), lambda node, *names: next((part for name in names if (part := node.find("{*}" + name)) is not None), None)
    round_, lined, found = kind in ("pie", "doughnut"), kind in ("line", "scatter"), plot.findall("{*}ser")
    read = [(look(first(series, "val", "yVal")), look(first(series, "cat", "xVal"))) for series in found]
    size = max(len(part) for pair in read for part in pair)
    if not any(values for values, _ in read):
        return "沒有資料的圖表"
    padded = lambda items: [*items, *[None] * (size - len(items))]
    categories = [text for _, text, *_ in next((labels for _, labels in read if labels), ())]
    varied, special, drawn = kind != "area" and len(found) == 1 and setting(plot, "varyColors", "1" if round_ else "0") in ("1", "true"), collections.Counter(), []
    for n, (series, (values, labels)) in enumerate(zip(found, read)):
        odd, number = {}, int(setting(series, "idx", n))
        own, single = (colours.filled(series.find("{*}spPr" + "/{*}ln" * lined), odd),
                       {int(setting(dot, "idx")): colours.filled(dot.find("{*}spPr" + "/{*}ln" * lined), odd) for dot in series.findall("{*}dPt")})
        if lined and own in (None, "none"):
            mark = "none" if setting(first(series, "marker"), "symbol") == "none" else colours.filled(series.find("{*}marker/{*}spPr"), odd)
            own = mark if mark != "none" else own
        special += collections.Counter(odd)
        each = [single.get(i) or own or colours.accent(i if varied else number) for i in range(size)]
        name = " ".join(text for _, text, *_ in look(series.find("{*}tx")))
        one = {"name": name or f"數列{n + 1}", "color": own or (each[0] if varied else colours.accent(number)),
               "values": padded([0 if blanks == "zero" and number is None and not text else number for number, text, *_ in values]),
               "cells": padded([spot for _, _, spot, _ in values])}
        if round_ or varied and not own or any(single.values()):
            one["colors"] = [None if colour == "none" else colour for colour in each]
        if kind == "scatter":
            across = [number for number, *_ in labels]
            one["x"] = padded(across) if any(number is not None for number in across) or MASK in "".join(categories) else list(range(1, size + 1))
        drawn.append(one | {"color": None if one["color"] == "none" else one["color"]})
    grouping, bar = setting(plot, "grouping"), kind == "column" and setting(plot, "barDir") == "bar"
    if grouping == "percentStacked":
        sums = [sum(abs(one["values"][i] or 0) for one in drawn) or 1 for i in range(size)]
        for one in drawn:
            one["values"] = [None if value is None else value / total for value, total in zip(one["values"], sums)]
    made = {"type": "bar" if bar else kind, "title": chart_title(chart, drawn, look), "categories": categories + [str(i + 1) for i in range(len(categories), size)],
            "legend": chart.find("{*}legend") is not None, "stacked": grouping in ("stacked", "percentStacked"), "gaps": blanks != "span",
            "smooth": lined and any(setting(series, "smooth", "1" if kind == "line" else "0") in ("1", "true") for series in found), "series": drawn}
    if not round_:
        axes = {setting(axis, "axId"): axis for axis in chart.find("{*}plotArea") if axis.tag.endswith("Ax")}
        flat, upright = [*(axes.get(mark.get("val")) for mark in plot.findall("{*}axId")), None, None][:2]
        code = lambda side: next((code for pair in read for _, text, _, code in pair[side] if text), "General")
        heights = heaped(drawn, kind == "column") if made["stacked"] else [value for one in drawn for value in one["values"]]
        made["ticks"] = ticks_of(upright, heights, "0%" if grouping == "percentStacked" else code(0))
        if kind == "scatter":
            made["xticks"] = ticks_of(flat, [number for one in drawn for number in one["x"]], code(1), from_zero=False)
        elif is_deleted(flat):
            made["bare"] = True
    missing += special + collections.Counter({"組合圖表的其他數列": sum(len(other.findall("{*}ser")) for other in plots if other is not plot)})
    return made


def chart_title(chart, drawn, look):
    title = chart.find("{*}title")
    said = title.find("{*}tx") if title is not None else None
    if said is not None:
        lines = ["".join(run.text or "" for run in line.findall(".//{*}t")) for line in said.findall(".//{*}p")]
        return mask_private(" ".join(lines)) if lines else " ".join(text for _, text, *_ in look(said))
    if len(drawn) == 1 and setting(chart, "autoTitleDeleted", "0") in ("0", "false"):
        return drawn[0]["name"]
    return "" if title is None else "圖表標題"


def box_of(anchor, across, down):
    def corner(mark):
        at = {part.tag.split("}")[1]: int(part.text) for part in mark}
        return sum(map(across, range(at["col"]))) + at["colOff"] / EMU, sum(map(down, range(at["row"]))) + at["rowOff"] / EMU
    start, end, size = (anchor.find("{*}" + name) for name in ("from", "to", "ext"))
    x, y = corner(start) if start is not None else (int(anchor.find("{*}pos").get(name)) / EMU for name in "xy")
    w, h = (int(size.get("cx")) / EMU, int(size.get("cy")) / EMU) if end is None else (b - a for a, b in zip((x, y), corner(end)))
    return [round(part, 2) for part in (x, y, w, h)]


STAGE, SMALLEST = (1228, 484), .66
MOST_CHARTS, MOST_SOURCES = 6, 4


def view_of(sizes_of, extents):
    """The part of the sheet the finished picture shows; `sizes_of` gives the size of a column and of a row, `extents` are those of cells and charts."""
    fits = [stage / extent for stage, extent in zip(STAGE, extents)]
    scale = min(1.5, max(SMALLEST, min(fits) if min(fits) >= SMALLEST else fits[0]))

    def cut(stage, extent, size):
        if extent * scale <= stage + 1:
            return extent
        ends = itertools.takewhile(lambda end: end * scale <= stage, itertools.accumulate(map(size, range(16384))))
        return max(ends, default=0) or stage / scale
    return {**{name: round(cut(*side), 2) for name, side in zip("wh", zip(STAGE, extents, sizes_of))}, "scale": scale}


def read_workbook(path, sheet=None, sources=(), hide=(), show=()):
    """The show data of one sheet, and short names of what it has that the data cannot reproduce."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        book = Book(found_file(path, (".xlsx", ".xlsm")), sheet)
        written = book.load()
        froms = [read_source(source) for source in sources]
        return make_data(book, written, froms, hide, show)


def make_data(book, written, froms, hide, show):
    product, ws, missing, colours = book.sheet, book.ws, collections.Counter(), Colours(book.results)
    across, down = sizes(ws)
    extras, pivots, anchors = book.beyond_cells()
    drawn_from = {}
    for name in {name for _, root in anchors if root is not None for reference in root.findall(".//{*}f") for name, *_ in places(reference.text or "", book.results)} - {ws.title}:
        drawn_from[name] = sheet_of(book.results[name])
    formulas, sheets = formulas_of(written[ws.title]), [product, *(source for source, _ in froms)]
    moves, origins = match(product, formulas, sheets[1:])
    words = blur_all([*sheets, *drawn_from.values()], moves, origins, hide, show)
    hide_results(product, formulas, ws, written)
    moves = [move for move in moves if across(move["to"]) and froms[move["from"][0]][1][0](move["from"][1])]
    origins = {at: [i, r, k] for at, (i, r, k) in origins.items() if froms[i][1][0](k) and froms[i][1][1](r)}
    filled = sorted({move["from"][0] for move in moves})
    given = {i: n for n, i in enumerate(filled[:MOST_SOURCES])}
    moves = [move | {"from": [given[i], k], "names": [mask_private(sheets[i + 1].header(k)), mask_private(product.header(move["to"]))]}
             for move in moves for i, k in [move["from"]] if i in given]

    keys = keys_of({at: [given[i], r, k] for at, (i, r, k) in origins.items() if i in given}, [sheets[i + 1] for i in given])

    looks = {}
    for cell in ws._cells.values():
        if not isinstance(cell, MergedCell) and cell.style_id not in looks:
            looks[cell.style_id] = look_of(cell, colours)
    seen = [at for at, cell in ws._cells.items() if not isinstance(cell, MergedCell) and
            (cell.value is not None or looks[cell.style_id]["bg"] or set("trbl") & looks[cell.style_id].keys())]
    seen += [(area.max_row, area.max_col) for area in ws.merged_cells.ranges]
    used = [max(at[i] for at in seen) for i in (0, 1)]
    rows, cols = window = [min(most, limit) for most, limit in zip(used, WINDOW)]
    used = [max((1 + at[i] for at in product.values.keys() | formulas.keys()), default=used[i]) for i in (0, 1)]
    over = conditional_looks(ws, product, window, colours, extras, missing)

    joined = {(m.min_row - 1, m.min_col - 1): sum(map(across, range(m.min_col - 1, m.max_col))) for m in ws.merged_cells.ranges}
    missing["由右至左的工作表"] += bool(ws.sheet_view.rightToLeft)

    cells, styles = [], {}
    for (r, c), cell in sorted((at, cell) for at, cell in ws._cells.items() if at[0] <= rows and at[1] <= cols and not isinstance(cell, MergedCell)):
        r, c = r - 1, c - 1
        if not across(c) or not down(r):
            continue
        look, kind = looks[cell.style_id] | over.get((r, c), {}), product.kind(r, c)
        number_format, bar = look.pop("format", cell.number_format), look.pop("bar", None)
        text, colour = ("", None) if kind == "blank" else format_value(plain(product.values[r, c]), number_format, digits_in(joined.get((r, c), across(c)), look["size"]))
        missing["對角框線"] += bool(cell.border.diagonal and cell.border.diagonal.style and (cell.border.diagonalUp or cell.border.diagonalDown))
        if not text and (r, c) not in formulas and not look["bg"] and not set("trbl") & look.keys():
            continue
        side = {"number": "right", "date": "right", "bool": "center", "error": "center"}.get(kind, "left")
        style, bare = (json.dumps(one | {"fg": ink or one["fg"], "h": one["h"] or side}) for one, ink in ((look, colour), (looks[cell.style_id], None)))
        missing["旋轉文字"] += bool(cell.alignment.textRotation and text)
        missing["縮小字型以適合欄寬"] += bool(cell.alignment.shrink_to_fit and text)
        missing["分數格式"] += kind == "number" and is_fraction(number_format)
        drawn = {"r": r, "c": c, "text": text, "style": style, "kind": kind, "bare": {"style": bare}}
        if text and product.raw(r, c) != text:
            drawn["raw"] = product.raw(r, c)
        if (r, c) in formulas:
            drawn["formula"], drawn["bare"]["formula"], drawn["refs"] = told(formulas[r, c], r, book, written, window)
        if bar:
            drawn["bar"] = bar
        if (r, c) in origins and origins[r, c][0] in given:
            drawn["src"] = [given[origins[r, c][0]], *origins[r, c][1:]]
        if (r, c) in product.hidden:
            cover(drawn)
        cells.append(drawn)

    pages = {name: (sheet, *sizes(book.results[name]), name == ws.title) for name, sheet in {ws.title: product, **drawn_from}.items()}
    see = lambda text: [(pages[name], *area) for name, *area in places(text, book.results)]
    charts, others = [], collections.Counter()
    for anchor, root in anchors:
        frame = anchor.find(".//{*}graphicData")
        if root is not None or frame is not None and "chart" in frame.get("uri", ""):
            try:
                chart = read_chart(root, see, window, colours, missing) if root is not None else "其他類型圖表"
            except Elsewhere:
                chart = "資料在別處的圖表"
            if isinstance(chart, str):
                others[chart] += 1
            else:
                charts.append(chart | {"box": box_of(anchor, across, down)})
        else:
            missing["圖片" if anchor.find(".//{*}pic") is not None else "圖案"] += 1
    extents = [max(sum(map(size, range(count))), *(chart["box"][i] + chart["box"][i + 2] for chart in charts), 0) + 1
               for i, size, count in ((0, across, cols), (1, down, rows))]
    view, total_charts = view_of((across, down), extents), len(charts) + others.total()
    inside = [chart for chart in charts if all(chart["box"][i] + chart["box"][i + 2] <= view[side] + 1 for i, side in enumerate("wh"))][:MOST_CHARTS]
    missing += others + collections.Counter({
        "樞紐分析表": pivots, "走勢圖": len(extras.findall(".//{*}sparkline")),
        "表格樣式": sum(bool(table.tableStyleInfo and table.tableStyleInfo.name) for table in ws.tables.values())})
    functions = collections.Counter(name for text in formulas.values() for name in CALL.findall(re.sub(r""""[^"]*"|'[^']*'""", "", text)))
    data = {
        "kind": "sheet", "name": mask_private(ws.title), "cols": [across(c) for c in range(cols)], "rows": [down(r) for r in range(rows)],
        "grid": ws.sheet_view.showGridLines is not False,
        "total": {"rows": used[0], "cols": used[1], "cells": len(product.values.keys() | formulas.keys()), "formulas": len(formulas),
                  "functions": [name for name, _ in functions.most_common()], "charts": total_charts, "sheets": len(book.results.sheetnames),
                  "sources": len(filled), "sourceRows": sum(sheets[i + 1].data_rows for i in filled), "hidden": len(product.hidden)},
        "cells": cells,
        "merges": [[m.min_row - 1, m.min_col - 1, min(m.max_row, rows) - 1, min(m.max_col, cols) - 1]
                   for m in sorted(ws.merged_cells.ranges, key=lambda m: m.bounds) if m.min_row <= rows and m.min_col <= cols],
        "view": view, "tables": tables_of(product, product.values.keys() | formulas.keys()), "keys": keys, "charts": inside, "sources": [source_data(froms[i][0], *froms[i][1]) for i in given], "moves": moves,
        "notes": [f"來源「{mask_private(source.name)}」" + ("放不下" if i in filled else "沒有對上任何欄位") for i, (source, _) in enumerate(froms) if i not in given]}
    known = [*sheets, *drawn_from.values()]
    everything = "\n".join([json.dumps(data, ensure_ascii=False), *(str(text) for sheet in known for text in (sheet.name, *sheet.values.values()))]).casefold()
    if absent := [word for word in words if word.casefold() not in everything]:
        raise Refused(f"nothing here is called {absent[0]!r}: use a header, a column letter of the finished sheet, or a word that stands in the file")
    secrets = telling(text for sheet in known for at in sheet.hidden for text in (sheet.text(*at), sheet.raw(*at)))
    scrub(data, secrets | words, {text for sheet in known for text in sheet.headers if sensitive(text)})
    for cell in cells:
        cell.pop("bare", None)
        cell["style"] = styles.setdefault(cell["style"], len(styles))
    data["styles"] = [json.loads(look) for look in styles]
    notes = [f"{name} {count} 個" for name, count in missing.items()] + data.pop("notes")
    for most, drawn, size, end, unit in zip(used, window, (down, across), (view["h"], view["w"]), "列欄"):
        fitting = sum(edge <= end + .01 for edge in itertools.accumulate(map(size, range(drawn))))
        notes += [f"完成畫面只放得下前 {max(fitting, 1)} {unit}（共 {most} {unit}）"] if fitting < min(drawn, most) else [f"只畫前 {drawn} {unit}"] if drawn < most else []
    notes += [f"{len(charts) - len(inside)} 張圖表在畫面外"] if len(inside) < len(charts) else []
    return data, notes


def source_data(source, across, down):
    rows, cols = min(source.rows, SOURCE_WINDOW[0]), min(source.cols, SOURCE_WINDOW[1])
    cells = []
    for r, c in sorted(at for at in source.values if at[0] < rows and at[1] < cols and across(at[1]) and down(at[0])):
        cells.append({"r": r, "c": c, "text": source.text(r, c, digits_in(across(c))), "kind": source.kind(r, c)})
        if (r, c) in source.hidden:
            cover(cells[-1])
    return {"name": mask_private(source.name), "cols": [across(c) for c in range(cols)], "rows": [down(r) for r in range(rows)], "cells": cells,
            "head": source.line, "total": {"rows": source.rows, "cols": source.cols, "data": source.data_rows}}
