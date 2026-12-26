import datetime
import json
import pathlib
import re
import sys
import zipfile

import openpyxl
import pytest

ROOT = pathlib.Path(__file__).parent.parent / "skills" / "ez-showtime"
sys.path.insert(0, str(ROOT / "scripts"))
from readers import workbook  # noqa: E402

SHOWN = pathlib.Path(__file__).parent / "shown"
FRACTION = "# ?/?"
FORMATS = [tuple(pair) for pair in json.loads((SHOWN / "formats.json").read_text(encoding="utf-8"))]
WIDTH_USED = 60


@pytest.mark.parametrize("number_format", dict.fromkeys(pair[1] for pair in FORMATS if pair[1] != FRACTION))
def test_values_read_as_excel_displays_them(number_format):
    pairs = [(value, text) for value, used, text in FORMATS if used == number_format]
    assert [(value, workbook.format_value(value, number_format, WIDTH_USED)[0]) for value, _ in pairs] == pairs


def test_fractions_fall_back_to_the_plain_number():
    """Excel picks fractions by a rule of its own (0.3 is 1/3, not 2/7), so they are named as not reproduced instead."""
    assert [workbook.format_value(value, FRACTION)[0] for value in (0.256, 1234.5)] == ["0.256", "1234.5"]


@pytest.mark.parametrize("value, number_format, text, colour", [
    (-5, "0;[Red]-0", "-5", "#ff0000"), (5, "0;[Red]-0", "5", None), (3, "[Blue]0", "3", "#0000ff"), (12, "[Color10]0", "12", "#008000"),
    (912345678, "0000-000-000", "0912-345-678", None), (True, "General", "TRUE", None), (5, ";;;", "", None), ("a", ";;;", "", None),
    (46023, "yyyy/m/d;@", "2026/1/1", None), ("待定", "yyyy/m/d;@", "待定", None), (46023, "mm-dd-yy", "2026/1/1", None),
    (46023, "[$-404]e/m/d", "115/1/1", None), (60, "yyyy/m/d", "1900/2/29", None), (0.5, "ss.00", "00.00", None),
    (1.005, "0.00", "1.01", None), (99999.5, "0.0E+00", "1.0E+05", None), (-3, "yyyy/m/d", "########", None)])
def test_formats_outside_the_recorded_pairs(value, number_format, text, colour):
    assert workbook.format_value(value, number_format) == (text, colour)


# ---- the real files against what Excel displayed

EXCEL = ROOT / "examples" / "excel"
SOURCES = [EXCEL / "source-orders.xlsx", EXCEL / "source-goods.xlsx"]
FILES = ("report", "budget", "source-orders", "source-goods")
HEADINGS = ["訂單編號", "日期", "客戶", "電話", "品名", "分類", "數量", "單價"]


def shown(name):
    return json.loads((SHOWN / f"{name}.json").read_text(encoding="utf-8"))


def in_clear(name):
    """The file with nothing hidden, so every text can be compared."""
    return workbook.read_workbook(EXCEL / f"{name}.xlsx", show=[h for h in ("客戶", "電話", "customer", "phone") if h in str(shown(name))])


def at(data):
    return {(cell["r"], cell["c"]): cell for cell in data["cells"]}


def rgb(number):
    return [number & 255, number >> 8 & 255, number >> 16]


def channels(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


@pytest.mark.parametrize("name", FILES)
def test_every_cell_reads_as_in_excel(name):
    data, missing = in_clear(name)
    assert {(r + 1, c + 1): cell["text"] for (r, c), cell in at(data).items() if cell["text"]} == {(r, c): t for r, c, t, *_ in shown(name)["cells"]}
    assert missing == []


@pytest.mark.parametrize("name", FILES)
def test_every_cell_has_the_colours_excel_shows(name):
    data, _ = in_clear(name)
    cells = at(data)
    for r, c, _, ground, ink, pattern in shown(name)["cells"]:
        style = data["styles"][cells[r - 1, c - 1]["style"]]
        assert channels(style["fg"]) == rgb(ink), (r, c)
        assert (style["bg"] is None) == (pattern == -4142), (r, c)
        assert style["bg"] is None or max(abs(a - b) for a, b in zip(channels(style["bg"]), rgb(ground))) <= 2, (r, c)


@pytest.mark.parametrize("name", FILES)
def test_sizes_and_chart_boxes_are_those_of_excel(name):
    data, _ = in_clear(name)
    truth = shown(name)
    assert data["cols"] == pytest.approx([points * 4 / 3 for points in truth["widths"]], abs=1)
    assert data["rows"] == pytest.approx([points * 4 / 3 for points in truth["heights"]], abs=1)
    assert len(data["charts"]) == len(truth["charts"]) == data["total"]["charts"]
    for chart, box in zip(data["charts"], truth["charts"]):
        assert chart["box"] == pytest.approx([points * 4 / 3 for points in box], abs=2)


def test_what_is_told_about_the_whole_report():
    data, missing = workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES)
    assert data["total"] == {"rows": 27, "cols": 15, "cells": 296, "formulas": 84, "functions": ["SUMIF", "SUM"], "charts": 2, "sheets": 1,
                             "sources": 2, "sourceRows": 33, "hidden": 48}
    assert (data["kind"], data["name"], data["grid"], data["merges"], missing) == ("sheet", "一月合併月報", False, [[0, 0, 0, 10]], [])
    budget, _ = workbook.read_workbook(EXCEL / "budget.xlsx")
    assert (budget["name"], budget["grid"], budget["merges"]) == ("年度損益", True, [[0, 0, 1, 0], [0, 1, 0, 6], [0, 7, 1, 7]])
    assert (budget["total"]["sheets"], budget["total"]["functions"]) == (2, ["SUM", "IFERROR", "ABS"])
    assert workbook.read_workbook(EXCEL / "budget.xlsx", sheet="備註")[0]["cells"][0]["text"] == "這一頁不會演"


def test_cells_carry_kind_raw_formula_and_the_ranges_they_read():
    data, _ = workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES)
    cells = at(data)
    assert {k: cells[2, 1][k] for k in ("kind", "text", "raw")} == {"kind": "date", "text": "2026/1/1", "raw": "46023"}
    assert "raw" not in cells[2, 6] and cells[2, 8]["raw"] == "1050"
    assert (cells[2, 13]["formula"], cells[2, 13]["refs"]) == ("=SUMIF($F$3:$F$26,M3,$I$3:$I$26)", [[2, 5, 25, 5], [2, 12, 2, 12], [2, 8, 25, 8]])
    title, header, number, total = (data["styles"][cells[at]["style"]] for at in ((0, 0), (1, 0), (2, 8), (26, 8)))
    assert title == {"bg": "#1f3a5f", "fg": "#ffffff", "bold": True, "italic": False, "underline": False, "size": 16, "font": "Microsoft JhengHei",
                     "h": "center", "v": "center", "wrap": False}
    assert (header["size"], number["h"], number["t"], total["t"]) == (11, "right", ["#d5dce6", 1, "solid"], ["#1f3a5f", 2, "solid"])
    assert cells[26, 1]["kind"] == "blank" and cells[26, 1]["text"] == "" and (0, 11) not in cells


def test_data_bars_run_from_a_tenth_to_nine_tenths_of_the_cell():
    cells = at(workbook.read_workbook(EXCEL / "report.xlsx")[0])
    assert cells[14, 8]["bar"] == [0.9, "#8fc1e8"] and cells[10, 8]["bar"] == [pytest.approx(.1 + .8 * 80 / 4800, abs=.001), "#8fc1e8"]
    assert "bar" not in cells[2, 9]


def test_charts_of_the_real_files():
    (columns, pie), (line,) = (workbook.read_workbook(EXCEL / f"{name}.xlsx")[0]["charts"] for name in ("report", "budget"))
    told = lambda chart: [chart[key] for key in ("type", "title", "legend", "stacked", "smooth")]
    assert told(columns) == ["column", "各分類營收", False, False, False]
    assert told(pie) == ["pie", "營收占比", True, False, False]
    assert told(line) == ["line", "收入與淨利", True, False, True]
    spots = [[r, 13] for r in range(2, 6)]
    assert columns["categories"] == pie["categories"] == ["咖啡", "茶飲", "甜點", "禮盒"]
    assert columns["series"] == [{"name": "營收", "color": "#3e6fa8", "values": [6445, 3980, 4890, 9600], "cells": spots}]
    assert pie["series"][0]["colors"] == ["#3e6fa8", "#7fb069", "#e6a23c", "#c0563b"]
    assert [(s["name"], s["color"], s["values"][0], s["cells"][5]) for s in line["series"]] == [
        ("收入", "#4f81bd", 820000, [2, 6]), ("淨利", "#c0504d", 374250.5, [7, 6])]


# ---- small files made here

def saved(tmp_path, fill, results=(), swap=(), extra=()):
    """A workbook filled by `fill(book, sheet)`; `results` are the stored results of its formulas, `swap` replaces text in its parts, `extra` adds parts."""
    path, book = tmp_path / "made.xlsx", openpyxl.Workbook()
    fill(book, book.active)
    book.save(path)
    with zipfile.ZipFile(path) as archive:
        parts = {part: archive.read(part).decode("utf-8") if part.endswith((".xml", ".rels")) else archive.read(part) for part in archive.namelist()}
    for spot, result in dict(results).items():
        kind = ' t="str"' if isinstance(result, str) else ""
        parts["xl/worksheets/sheet1.xml"], n = re.subn(rf'<c r="{spot}"([^>]*)>(<f.*?</f>)<v ?/?>(</v>)?</c>', lambda m: f'<c r="{spot}"{m[1]}{kind}>{m[2]}<v>{result}</v></c>',
                                                       parts["xl/worksheets/sheet1.xml"])
        assert n == 1, spot
    for part, old, new in swap:
        assert old in parts[part], old
        parts[part] = parts[part].replace(old, new)
    with zipfile.ZipFile(path, "w") as archive:
        for part, content in {**parts, **dict(extra)}.items():
            archive.writestr(part, content)
    return path


def rows(*lines):
    return lambda book, sheet: [sheet.append(line) for line in lines]


def test_formulas_are_told_in_plain_names_with_the_ranges_they_read(tmp_path):
    def fill(book, sheet):
        sheet.title = "表 一"
        for line in [["品", "量"], ["a", 1], ["b", 2], ["c", 3]]:
            sheet.append(line)
        sheet.add_table(openpyxl.worksheet.table.Table(displayName="T", ref="A1:B4"))
        book.create_sheet("別頁")["A1"] = 5
        book.defined_names["稅"] = openpyxl.workbook.defined_name.DefinedName("稅", attr_text="'表 一'!$B$2")
        sheet["D1"], sheet["D2"], sheet["D3"] = "=_xlfn.CONCAT(A2,\"x\")", "=SUM(B:B)+別頁!A1", "=稅*SUM('表 一'!B3:B999)"
        sheet["D4"], sheet["D5"], sheet["D6"] = "=T[[#This Row],[量]]", "=SUM(T[量])", r"='C:\秘密\[外部.xlsx]頁'!$A$1"
    data, _ = workbook.read_workbook(saved(tmp_path, fill, {"D1": "ax", "D2": 11, "D3": 5, "D4": 3, "D5": 6, "D6": 1}))
    cells = at(data)
    assert [(cells[r, 3]["formula"], cells[r, 3]["refs"]) for r in range(6)] == [
        ('=CONCAT(A2,"x")', [[1, 0, 1, 0]]), ("=SUM(B:B)+別頁!A1", [[0, 1, 5, 1]]), ("=稅*SUM('表 一'!B3:B999)", [[1, 1, 1, 1], [2, 1, 5, 1]]),
        ("=T[[#This Row],[量]]", [[3, 1, 3, 1]]), ("=SUM(T[量])", [[1, 1, 3, 1]]), ("='[外部.xlsx]頁'!$A$1", [])]
    assert (cells[0, 3]["text"], cells[0, 3]["kind"], data["total"]["functions"]) == ("ax", "text", ["SUM", "CONCAT"])


def test_theme_tints_indexed_colours_borders_and_alignment(tmp_path):
    styles, Colour = openpyxl.styles, openpyxl.styles.colors.Color

    def fill(book, sheet):
        for spot, colour in {"A1": Colour(theme=4, tint=.5999), "A2": Colour(theme=4, tint=-.25), "A3": Colour(indexed=10), "A4": Colour(theme=1)}.items():
            sheet[spot], sheet[spot].fill = spot, styles.PatternFill("solid", fgColor=colour)
        sheet["B1"], sheet["B2"], sheet["B3"], sheet["B4"] = True, "#N/A", 5, "low"
        sheet["B4"].alignment = styles.Alignment(horizontal="right", vertical="top", wrap_text=True)
        sheet["B4"].font = styles.Font(italic=True, underline="single", name="Arial", size=9)
        sheet["C1"].border = styles.Border(left=styles.Side("double", Colour(rgb="FF112233")), bottom=styles.Side("dashDot"), right=styles.Side("hair"))
        sheet["C2"].alignment = styles.Alignment(horizontal="center")
        sheet["B1"].alignment = styles.Alignment(textRotation=45)
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    look = lambda r, c: data["styles"][at(data)[r, c]["style"]]
    for r, colour in enumerate(["#b8cce4", "#366092", "#ff0000", "#000000"]):
        assert max(abs(a - b) for a, b in zip(channels(look(r, 0)["bg"]), channels(colour))) <= 2
    assert [(at(data)[r, 1]["kind"], look(r, 1)["h"]) for r in range(4)] == [("bool", "center"), ("error", "center"), ("number", "right"), ("text", "right")]
    assert [look(3, 1)[key] for key in ("italic", "underline", "font", "size", "v", "wrap")] == [True, True, "Arial", 9, "top", True]
    assert {side: look(0, 2).get(side) for side in "trbl"} == {
        "t": None, "l": ["#112233", 3, "double"], "b": ["#000000", 1, "dashed"], "r": ["#000000", 1, "dotted"]}
    assert (1, 2) not in at(data) and missing == ["旋轉文字 1 個"]


def test_conditional_rules_mix_by_priority_and_unknown_kinds_are_named(tmp_path):
    rule, styles = openpyxl.formatting.rule, openpyxl.styles
    paint = lambda colour: {"fill": styles.PatternFill(bgColor=colour)}

    def fill(book, sheet):
        rows(["分數", "名", "量", "級"], [90, "good", 1, 1], [60, "bad", 2, 2], [40, "Goods", 3, 3], [60, "x", 4, 4], [70, "y", 5, 5])(book, sheet)
        add = sheet.conditional_formatting.add
        add("A2:A6", rule.CellIsRule(operator="lessThan", formula=["$A$3"], stopIfTrue=True, font=styles.Font(color="FF0000"), **paint("111111")))
        add("A2:A6", rule.CellIsRule(operator="between", formula=["40", "65"], **paint("222222")))
        add("B2:B6", rule.Rule(type="containsText", operator="containsText", text="good", dxf=styles.differential.DifferentialStyle(**paint("333333"))))
        add("A2:A6", rule.Rule(type="duplicateValues", dxf=styles.differential.DifferentialStyle(font=styles.Font(bold=True))))
        add("C2:C6", rule.Rule(type="top10", rank=2, dxf=styles.differential.DifferentialStyle(**paint("444444"))))
        add("D2:D6", rule.IconSetRule("3Arrows", "percent", [0, 33, 67]))
        add("D2:D6", rule.FormulaRule(formula=["D2>C2"], **paint("555555")))
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    look = lambda r, c: data["styles"][at(data)[r, c]["style"]]
    assert [look(r, 0)["bg"] for r in range(1, 6)] == [None, "#222222", "#111111", "#222222", None]
    assert [look(r, 0)["bold"] for r in range(1, 6)] == [False, True, False, True, False] and look(3, 0)["fg"] == "#ff0000"
    assert [look(r, 1)["bg"] for r in range(1, 5)] == ["#333333", None, "#333333", None]
    assert [look(r, 2)["bg"] for r in range(1, 6)] == [None, None, None, "#444444", "#444444"]
    assert [look(r, 3)["bg"] for r in range(1, 6)] == [None] * 5 and sorted(missing) == ["圖示集 1 個", "條件格式規則 1 個"]


def chart_of(kind, sheet, columns, lines, **settings):
    chart = kind()
    if hasattr(chart, "x_axis"):
        chart.x_axis.delete = chart.y_axis.delete = False
    for name, value in settings.items():
        setattr(chart, name, value)
    ref = openpyxl.chart.Reference
    chart.add_data(ref(sheet, min_col=2, max_col=columns, min_row=1, max_row=lines), titles_from_data=True)
    chart.set_categories(ref(sheet, min_col=1, min_row=2, max_row=lines))
    return chart


def test_other_chart_types_places_and_kinds_that_are_only_named(tmp_path):
    spread = openpyxl.drawing.spreadsheet_drawing

    def fill(book, sheet):
        rows(["月", "甲", "乙"], ["一", 1, 4], ["二", 2, None], ["三", 3, 6])(book, sheet)
        stacked = chart_of(openpyxl.chart.BarChart, sheet, 3, 4, type="bar", grouping="stacked", title="堆疊")
        stacked.anchor = spread.TwoCellAnchor(_from=spread.AnchorMarker(col=1, colOff=9525, row=2, rowOff=0), to=spread.AnchorMarker(col=3, row=5))
        sheet.add_chart(stacked)
        small = {"width": 4, "height": 3}
        for spot, kind in {"H1": openpyxl.chart.AreaChart, "H7": openpyxl.chart.DoughnutChart, "K1": openpyxl.chart.RadarChart}.items():
            sheet.add_chart(chart_of(kind, sheet, 2, 4, **small), spot)
        dots = openpyxl.chart.ScatterChart(**small)
        dots.series.append(openpyxl.chart.Series(openpyxl.chart.Reference(sheet, min_col=3, min_row=2, max_row=4), openpyxl.chart.Reference(sheet, min_col=2, min_row=2, max_row=4)))
        sheet.add_chart(dots, "H13")
        combined = chart_of(openpyxl.chart.BarChart, sheet, 2, 4, **small)
        combined += chart_of(openpyxl.chart.LineChart, sheet, 2, 4)
        sheet.add_chart(combined, "K7")
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    stacked, area, ring, dots, combined = data["charts"]
    wide, high = data["cols"][0], data["rows"][0]
    assert stacked["box"] == pytest.approx([wide + 1, 2 * high, 2 * wide - 1, 3 * high], abs=.1)
    assert [stacked[key] for key in ("type", "stacked", "title", "legend")] == ["bar", True, "堆疊", True]
    assert [s["values"] for s in stacked["series"]] == [[1, 2, 3], [4, None, 6]] and [s["name"] for s in stacked["series"]] == ["甲", "乙"]
    assert (area["type"], area["title"], ring["type"]) == ("area", "甲", "doughnut")
    assert len(set(ring["series"][0]["colors"])) == 3 and ring["series"][0]["colors"][0] == ring["series"][0]["color"]
    assert (dots["type"], dots["categories"], dots["series"][0]["values"]) == ("scatter", ["1", "2", "3"], [4, None, 6])
    assert len(combined["series"]) == 1 and missing == ["組合圖表的其他數列 1 個", "其他類型圖表 1 個"] and data["total"]["charts"] == 6


def test_pictures_shapes_and_table_styles_are_named(tmp_path):
    def fill(book, sheet):
        rows(["a", "b"], [1, 2], [3, 4])(book, sheet)
        table = openpyxl.worksheet.table.Table(displayName="T", ref="A1:B3")
        table.tableStyleInfo = openpyxl.worksheet.table.TableStyleInfo(name="TableStyleMedium9")
        sheet.add_table(table)
        for spot in ("D1", "D20"):
            sheet.add_chart(chart_of(openpyxl.chart.BarChart, sheet, 2, 3), spot)
    path = saved(tmp_path, fill)
    drawing = zipfile.ZipFile(path).read("xl/drawings/drawing1.xml").decode()
    frames = re.findall(r"<graphicFrame.*?</graphicFrame>|<xdr:graphicFrame.*?</xdr:graphicFrame>", drawing, re.S)
    path = saved(tmp_path, fill, swap=[("xl/drawings/drawing1.xml", frames[0], "<pic/>"), ("xl/drawings/drawing1.xml", frames[1], "<sp/>")])
    assert workbook.read_workbook(path)[1] == ["圖片 1 個", "圖案 1 個", "表格樣式 1 個"]


def test_only_the_first_rows_and_columns_are_drawn_but_all_are_counted(tmp_path):
    path = saved(tmp_path, rows([f"h{c}" for c in range(45)], *([r + c for c in range(45)] for r in range(349))))
    data, missing = workbook.read_workbook(path, sources=[path])
    assert (len(data["rows"]), len(data["cols"]), max(at(data))) == (300, 40, (299, 39))
    assert (data["total"]["rows"], data["total"]["cols"], data["total"]["cells"], data["total"]["sourceRows"]) == (350, 45, 350 * 45, 349)
    assert missing == ["完成畫面只放得下前 36 列（共 350 列）", "完成畫面只放得下前 31 欄（共 45 欄）"]
    source = data["sources"][0]
    assert (len(source["rows"]), len(source["cols"]), source["total"]) == (60, 20, {"rows": 350, "cols": 45, "data": 349}) and max(at(source)) == (59, 19)


def test_hidden_rows_and_columns_have_no_size(tmp_path):
    def fill(book, sheet):
        rows(["a", "b", "c"], [1, 2, 3], [4, 5, 6])(book, sheet)
        sheet.column_dimensions["B"].hidden = sheet.row_dimensions[2].hidden = True
        sheet.row_dimensions[3].height = 30
    data, _ = workbook.read_workbook(saved(tmp_path, fill))
    assert (data["cols"][1], data["rows"][1], data["rows"][2]) == (0, 0, 40) and data["cols"][0] > 0


# ---- sources

def test_report_columns_find_the_source_columns_they_came_from():
    data, _ = workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES)
    source_text = lambda i, r, c: at(data["sources"][i])[r, c]["text"]
    named = {at(data)[1, move["to"]]["text"]: (source_text(move["from"][0], 0, move["from"][1]), move["matched"], move["changed"]) for move in data["moves"]}
    assert named == dict(zip(HEADINGS, [("order_no", 24, False), ("date", 24, True), ("customer", 24, False), ("phone", 24, False),
                                        ("name", 24, False), ("type", 24, False), ("qty", 24, False), ("price", 24, False)]))
    cells = at(data)
    assert [cells[2, c]["src"] for c in range(8)] == [[0, 1, 0], [0, 1, 1], [0, 1, 2], [0, 1, 3], [1, 6, 1], [1, 6, 2], [0, 1, 5], [1, 6, 3]]
    for (r, c), cell in cells.items():
        if "src" in cell and "text" in cell and c != 1:
            assert source_text(*cell["src"]) == cell["text"]
    assert sum("src" in cell for cell in cells.values()) == 24 * 8 and "src" not in cells[1, 0] and "src" not in cells[26, 0]
    assert [(s["name"], s["total"]) for s in data["sources"]] == [("訂單", {"rows": 25, "cols": 6, "data": 24}), ("商品", {"rows": 10, "cols": 5, "data": 9})]


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp950"])
def test_a_csv_source_is_compared_by_value_not_by_spelling(tmp_path, encoding):
    source = tmp_path / "一月.csv"
    source.write_text('編號,日,量,重,城\n001,2026/1/5,"1,200",2,台北\n002,2026-01-06,30,2,高雄\n003,20260107,7,3,台中\n004,2026/1/8,30,30,台南\n', encoding=encoding)
    day = datetime.datetime
    path = saved(tmp_path, rows(["編號", "日期", "量", "重", "城市"], ["001", day(2026, 1, 5), 1200, 2, "台北"], ["002", day(2026, 1, 6), 30, 2, " 高雄 "],
                                ["003", day(2026, 1, 7), 7, 3, "台中"], ["004", day(2026, 1, 8), 30, 30, "新竹"], ["合計", None, 1267, 37, None]))
    data, _ = workbook.read_workbook(path, sources=[source])
    assert [(move["from"][1], move["to"], move["matched"], move["changed"]) for move in data["moves"]] == [(0, 0, 4, False), (1, 1, 4, True), (2, 2, 4, True), (3, 3, 4, False)]
    cells = at(data)
    assert (cells[0, 0]["src"], cells[0, 2]["src"], cells[4, 2]["src"]) == ([0, 0, 0], [0, 0, 2], [0, 4, 2])
    assert "src" not in cells[0, 1] and "src" not in cells[4, 4] and "src" not in cells[5, 2]
    drawn = data["sources"][0]
    assert (drawn["name"], drawn["total"], at(drawn)[1, 2]) == ("一月", {"rows": 5, "cols": 5, "data": 4}, {"r": 1, "c": 2, "text": "1,200", "kind": "text"})
    assert data["total"]["sourceRows"] == 4


def test_four_fifths_of_a_column_and_the_same_rows_decide_between_candidates(tmp_path):
    source = tmp_path / "s.csv"
    source.write_text("k,x,y\na,1,3\nb,2,2\nc,3,1\nd,4,4\ne,5,5\n", encoding="utf-8")
    made = lambda last: saved(tmp_path, rows(["鍵", "值"], ["a", 3], ["b", 2], ["c", 1], ["d", 4], [last[0], last[1]]))
    data, _ = workbook.read_workbook(made(("z", 5)), sources=[source])
    assert [(move["from"][1], move["to"], move["matched"]) for move in data["moves"]] == [(0, 0, 4), (2, 1, 5)]
    source.write_text("k,x,y\na,1,3\nb,2,2\nc,3,1\n", encoding="utf-8")
    assert workbook.read_workbook(made(("z", 9)), sources=[source])[0]["moves"] == []


# ---- personal data

def test_names_and_phones_of_the_report_are_nowhere_in_the_data():
    data, _ = workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES)
    said = json.dumps(data, ensure_ascii=False)
    private = {text for r, c, text, *_ in shown("report")["cells"] if c in (3, 4) and 2 < r < 27}
    assert len(private) > 10 and [text for text in private if text in said] == []
    cell, first = at(data)[2, 2], at(data["sources"][0])[1, 2]
    assert (cell["hidden"], first["hidden"]) == (3, 3) and not {"text", "raw"} & (cell.keys() | first.keys())
    assert at(data)[1, 2]["text"] == "客戶" and at(data["sources"][0])[0, 2]["text"] == "customer"


def test_hide_and_show_move_a_column_and_its_source_together():
    read = lambda **how: workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES, **how)[0]
    told = lambda data: ("text" in at(data)[2, 2], "text" in at(data["sources"][0])[1, 2], "text" in at(data)[2, 4], "text" in at(data["sources"][1])[6, 1])
    assert told(read()) == (False, False, True, True)
    assert told(read(show=["客戶"])) == (True, True, True, True)
    assert told(read(show=["customer"], hide=["品名"])) == (True, True, False, False)
    assert told(read(show=["客戶"], hide=["C", "name"])) == (False, False, False, False)
    assert "text" in at(read(show=["電話"]))[2, 3]


def test_private_looking_values_are_hidden_in_any_column(tmp_path):
    secret = ["ann.lee@example.com", "0912-345-678", "請打 02-23456789", "+886 912 345 678", "A123456789", "4111 1111 1111 1111", 4111111111111111]
    plain = ["2026-01-01", "4111 1111 1111 1112", "B-123456789", 1234567890123, "100-200", "3.14159265358979"]
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["備註"], *([value] for value in secret + plain))))
    assert [cell["r"] for cell in data["cells"] if "hidden" in cell] == list(range(1, 8)) and data["total"]["hidden"] == 7
    assert not [value for value in secret if str(value) in json.dumps(data, ensure_ascii=False)]


@pytest.mark.parametrize("header, covered", [("會員數", False), ("客戶人數", False), ("number of customers", False), ("Customer count", False), ("Hotel", False),
                                             ("業務類別", False), ("收件人數", False), ("業 務 員", True), ("業務", True), ("業務：", True), ("客　戶", True), ("ＴＥＬ", True), ("電 話", True),
                                             *((name, True) for name in ("負責人", "業務員", "經手人", "承辦人", "聯絡窗口", "收件", "寄件者", "戶名")),
                                             ("會員", True), ("客戶名稱", True), ("customer_name", True), ("customerName", True), ("E-mail", True), ("月薪資", True)])
def test_headers_decide_which_columns_are_personal(tmp_path, header, covered):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["店", header], ["甲店", "五十人"], ["乙店", "七十人"], ["合計", "合計"])))
    assert ["hidden" in at(data)[r, 1] for r in range(4)] == [False, covered, covered, False]


def test_a_merged_title_does_not_make_its_column_personal(tmp_path):
    def fill(book, sheet):
        rows(["客戶名單"], ["編號", "城市"], ["k1", "台北"], ["k2", "台中"])(book, sheet)
        sheet.merge_cells("A1:B1")
    assert workbook.read_workbook(saved(tmp_path, fill))[0]["total"]["hidden"] == 0


def test_a_hidden_value_is_covered_wherever_it_is_repeated(tmp_path):
    def fill(book, sheet):
        sheet.title = "王小明專案"
        rows(["客戶", "薪資", "量", "備註"], ["王小明", 52000, 3, "轉給王小明"], ["李大華", 61000, 4, "無"], ["陳美", 70000, 5, 52000])(book, sheet)
        sheet["E1"], sheet["E2"], sheet["E3"] = "查", '=IF(A2="王小明",52000,1)', '=HYPERLINK("mailto:a.b@example.com","信")'
        sheet["B5"] = "=61000+70000"
        chart = chart_of(openpyxl.chart.BarChart, sheet, 2, 4, title="王小明的薪資")
        sheet.add_chart(chart, "G1")
    data, _ = workbook.read_workbook(saved(tmp_path, fill, {"E2": 1, "E3": "信", "B5": 131000}))
    said = json.dumps(data, ensure_ascii=False)
    assert [text for text in ("王小明", "李大華", "陳美", "52000", "61000", "70000", "131000", "a.b@example.com") if text in said] == []
    cells, chart = at(data), data["charts"][0]
    assert (cells[1, 3]["hidden"], cells[3, 3]["hidden"], cells[2, 3]["text"], cells[1, 2]["text"]) == (5, 5, "無", "3")
    assert (cells[1, 4]["formula"], cells[4, 1]["formula"]) == ('=IF(A2="•••",•••••,1)', "=•••••+•••••")
    assert (data["name"], chart["title"], chart["categories"], chart["series"][0]["values"]) == ("•••專案", "•••的薪資", ["•••", "•••", "••"], [None] * 3)


def test_names_a_chart_takes_from_another_sheet_are_covered_too(tmp_path):
    def fill(book, sheet):
        sheet["A1"] = "儀表板"
        other = book.create_sheet("資料")
        rows(["客戶", "量"], ["王小明", 3], ["李大華", 4])(book, other)
        sheet.add_chart(chart_of(openpyxl.chart.BarChart, other, 2, 3), "B2")
    chart, = workbook.read_workbook(saved(tmp_path, fill))[0]["charts"]
    assert (chart["categories"], chart["series"][0]["values"], chart["series"][0]["cells"]) == (["•••", "•••"], [3, 4], [None, None])


# ---- what is refused

def refused(*args, **how):
    with pytest.raises(workbook.Refused) as why:
        workbook.read_workbook(*args, **how)
    return str(why.value)


def test_files_that_cannot_be_read_are_refused_with_the_way_out(tmp_path):
    (tmp_path / "locked.xlsx").write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 600)
    (tmp_path / "old.xls").write_bytes(b"x")
    whole = (EXCEL / "budget.xlsx").read_bytes()
    (tmp_path / "torn.xlsx").write_bytes(whole[:len(whole) // 2])
    assert "locked.xlsx" in refused(tmp_path / "locked.xlsx") and "password" in refused(tmp_path / "locked.xlsx")
    assert "save it as" in refused(tmp_path / "old.xls") and "open it in Excel" in refused(tmp_path / "torn.xlsx")
    assert "check its path" in refused(tmp_path / "none.xlsx") and str(tmp_path) not in refused(tmp_path / "none.xlsx")


def test_a_sheet_that_does_not_exist_or_is_empty_is_refused(tmp_path):
    assert "年度損益, 備註" in refused(EXCEL / "budget.xlsx", sheet="沒有")
    assert "empty" in refused(saved(tmp_path, lambda book, sheet: None))

    def with_chart_sheet(book, sheet):
        rows(["a", "b"], ["c", 1])(book, sheet)
        book.create_chartsheet("圖").add_chart(chart_of(openpyxl.chart.BarChart, sheet, 2, 2))
    assert "only a chart" in refused(saved(tmp_path, with_chart_sheet), sheet="圖")


def test_formulas_without_stored_results_are_refused_but_an_empty_result_is_not(tmp_path):
    fill = rows(["a", "b"], [1, "=A2*2"], [2, '=IF(A3>9,"x","")'])
    assert "open the file in Excel once and save it" in refused(saved(tmp_path, fill))
    assert "made.xlsx has formulas without stored results" in refused(saved(tmp_path, fill, {"B2": 2}))
    path = saved(tmp_path, fill, {"B2": 2, "B3": ""})
    assert at(workbook.read_workbook(path)[0])[2, 1]["formula"] == '=IF(A3>9,"x","")'
    assert "open the file in Excel once" in refused(EXCEL / "budget.xlsx", sources=[saved(tmp_path, fill)])


def test_sources_and_names_that_make_no_sense_are_refused(tmp_path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "bad.csv").write_bytes(b"a,b\n\xff\xff,\x81\n")
    (tmp_path / "none.csv").write_text("", encoding="utf-8")
    assert ".csv" in refused(EXCEL / "report.xlsx", sources=[tmp_path / "a.txt"])
    assert "UTF-8" in refused(EXCEL / "report.xlsx", sources=[tmp_path / "bad.csv"])
    assert "empty" in refused(EXCEL / "report.xlsx", sources=[tmp_path / "none.csv"])
    assert "'客護'" in refused(EXCEL / "report.xlsx", hide=["客護"]) and "header text" in refused(EXCEL / "report.xlsx", show=["ZZ"])


@pytest.mark.parametrize("note, covered", [("付 1,200,000", False), ("付 200,000", True), ("付200000元", True), ("付 1200000", False), ("Annex", False), ("by Ann.", True)])
def test_a_repeated_value_counts_only_on_its_own(tmp_path, note, covered):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["客戶", "薪資", "備註"], ["Ann", "200,000", "甲"], ["Bob", 200000, note])))
    assert ("hidden" in at(data)[2, 2]) == covered


def test_another_file_named_in_a_formula_loses_its_folder(tmp_path):
    def fill(book, sheet):
        rows(["a"], ["=[1]頁!$A$1*T[[#This Row],[1]]"])(book, sheet)
    link = "file:///C:/%E7%A7%98%E5%AF%86/%E5%A4%96%E9%83%A8.xlsx"
    path = saved(tmp_path, fill, {"A2": 5}, swap=[
        ("[Content_Types].xml", "</Types>", '<Override PartName="/xl/externalLinks/externalLink1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.externalLink+xml"/></Types>'),
        ("xl/_rels/workbook.xml.rels", "</Relationships>", '<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLink" Target="externalLinks/externalLink1.xml"/></Relationships>'),
        ("xl/workbook.xml", "</sheets>", '</sheets><externalReferences><externalReference xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId99"/></externalReferences>')],
        extra={"xl/externalLinks/externalLink1.xml": '<externalLink xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><externalBook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId1"><sheetNames><sheetName val="頁"/></sheetNames></externalBook></externalLink>',
               "xl/externalLinks/_rels/externalLink1.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLinkPath" Target="{link}" TargetMode="External"/></Relationships>'})
    assert at(workbook.read_workbook(path)[0])[1, 0]["formula"] == "=[外部.xlsx]頁!$A$1*T[[#This Row],[1]]"


def test_a_data_bar_from_a_newer_excel_fills_the_whole_cell(tmp_path):
    main = "http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"
    fill = lambda low: lambda book, sheet: (rows(["a"], [low], [50], [100])(book, sheet), sheet.conditional_formatting.add(
        "A2:A4", openpyxl.formatting.rule.DataBarRule(start_type="min", end_type="max", color="FF638EC6")))
    newer = ("xl/worksheets/sheet1.xml", "</worksheet>", f'<extLst><ext xmlns:x14="{main}" uri="{{78C0D931-6437-407d-A8EE-F0AAD7539E65}}"><x14:conditionalFormattings>'
             '<x14:conditionalFormatting xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main"><x14:cfRule type="dataBar" id="{1}"><x14:dataBar minLength="0" maxLength="100">'
             '<x14:cfvo type="autoMin"/><x14:cfvo type="autoMax"/></x14:dataBar></x14:cfRule><xm:sqref>A2:A4</xm:sqref></x14:conditionalFormatting></x14:conditionalFormattings></ext></extLst></worksheet>')
    bars = lambda data: [at(data)[r, 0].get("bar", [None])[0] for r in (1, 2, 3)]
    assert bars(workbook.read_workbook(saved(tmp_path, fill(25)))[0]) == [.1, pytest.approx(.3667, abs=.001), .9]
    assert bars(workbook.read_workbook(saved(tmp_path, fill(25), swap=[newer]))[0]) == [.25, .5, 1]
    data, missing = workbook.read_workbook(saved(tmp_path, fill(-25), swap=[newer]))
    assert (bars(data), missing) == ([None] * 3, ["有負數的資料橫條 1 個"])


def test_rounded_percent_and_text_formats_reach_the_cells_with_their_colour(tmp_path):
    def fill(book, sheet):
        for r, (value, form) in enumerate([(-5, "0;[Red]-0"), (.5, "# ?/?"), (7, '_-* #,##0_-'), ("x", '"<"@">"')], 1):
            sheet.cell(r, 1, value).number_format = form
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    texts = [at(data)[r, 0]["text"] for r in range(4)]
    assert (texts[0], texts[1], texts[2].strip(), texts[3]) == ("-5", "0.5", "7", "<x>") and 5 < len(texts[2]) < 20
    assert data["styles"][at(data)[0, 0]["style"]]["fg"] == "#ff0000" and missing == ["分數格式 1 個"]


def test_reading_twice_gives_the_same_and_leaves_the_file_alone():
    before = (EXCEL / "report.xlsx").read_bytes()
    first, second = (workbook.read_workbook(EXCEL / "report.xlsx", sources=SOURCES) for _ in range(2))
    assert first == second and (EXCEL / "report.xlsx").read_bytes() == before


@pytest.mark.parametrize("ours, theirs", [("對象", "customer"), ("客戶", "who")])
def test_one_personal_header_hides_both_ends_of_a_move(tmp_path, ours, theirs):
    source = tmp_path / "s.csv"
    source.write_text(f"no,{theirs}\n1,王小明\n2,李大華\n3,陳美\n4,趙六七\n", encoding="utf-8")
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["號", ours], [1, "王小明"], [2, "李大華"], [3, "陳美"])), sources=[source])
    assert [cell["r"] for part in (data, data["sources"][0]) for cell in part["cells"] if "hidden" in cell] == [1, 2, 3, 1, 2, 3, 4]
    assert "趙六七" not in json.dumps(data, ensure_ascii=False) and len(data["moves"]) == 2


def test_sparklines_and_newer_icon_sets_are_named(tmp_path):
    main = "http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"
    newer = (f'<extLst><ext xmlns:x14="{main}" xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main" uri="x"><x14:sparklineGroups><x14:sparklineGroup><x14:sparklines>'
             '<x14:sparkline><xm:sqref>C1</xm:sqref></x14:sparkline><x14:sparkline><xm:sqref>C2</xm:sqref></x14:sparkline></x14:sparklines></x14:sparklineGroup></x14:sparklineGroups>'
             '<x14:conditionalFormattings><x14:conditionalFormatting><x14:cfRule type="iconSet" id="{1}"/><xm:sqref>A1:A2</xm:sqref></x14:conditionalFormatting></x14:conditionalFormattings></ext></extLst></worksheet>')
    path = saved(tmp_path, rows([1, 2], [3, 4]), swap=[("xl/worksheets/sheet1.xml", "</worksheet>", newer)])
    assert sorted(workbook.read_workbook(path)[1]) == ["圖示集 1 個", "走勢圖 2 個"]


# ---- products made by appending files

ORDER = ["單號", "日期", "客戶", "城市", "品名", "單價"]
CITIES, GOODS = ("台北", "台中"), [("美式", 95), ("拿鐵", 120), ("紅茶", 80), ("禮盒", 480)]


def month(number, count):
    """Orders as (key, day, customer, city, goods row); the same few cities and goods come back in every month."""
    return [(f"{number}-{n:03}", f"2026{number:02}{n + 1:02}", f"顧{number}客{n:02}", CITIES[n % 2], n % 4) for n in range(count)]


def appended(tmp_path, january, february, goods=False, headers=("no,day,who,city,item", "no,day,who,city,item")):
    """The product of two months one below the other, and its source files; with `goods`, names and prices are looked up in a third file."""
    sources = []
    for name, orders, header in zip(("jan", "feb"), (january, february), headers):
        sources.append(tmp_path / f"{name}.csv")
        sources[-1].write_text("\n".join([header, *(f"{key},{day},{who},{city},P{item}" for key, day, who, city, item in orders)]), encoding="utf-8")
    if goods:
        sources.append(tmp_path / "goods.csv")
        sources[-1].write_text("\n".join(["item,name,price", *(f"P{i},{name},{price}" for i, (name, price) in enumerate(GOODS))]), encoding="utf-8")
    lines = [[key, datetime.datetime.strptime(day, "%Y%m%d"), who, city, *GOODS[item]] for key, day, who, city, item in january + february]
    return saved(tmp_path, rows(ORDER[:6 if goods else 4], *(line[:6 if goods else 4] for line in lines))), sources


def moved(data):
    return [(*move["from"], move["to"], move["matched"], move["changed"]) for move in data["moves"]]


@pytest.mark.parametrize("first, second", [(9, 5), (4, 11)])
def test_months_put_below_each_other_each_fill_their_own_rows(tmp_path, first, second):
    path, sources = appended(tmp_path, month(1, first), month(2, second))
    data, _ = workbook.read_workbook(path, sources=sources)
    assert moved(data) == [(i, c, c, count, c == 1) for c in range(4) for i, count in enumerate((first, second))]
    cells = at(data)
    assert [cells[r, c]["src"] for r in range(1, first + second + 1) for c in range(4)] == [
        [i, r + 1, c] for i, count in enumerate((first, second)) for r in range(count) for c in range(4)]


def test_a_lookup_file_keeps_its_columns_next_to_appended_ones(tmp_path):
    path, sources = appended(tmp_path, month(1, 8), month(2, 12), goods=True)
    data, _ = workbook.read_workbook(path, sources=sources)
    assert moved(data) == [(i, c, c, count, c == 1) for c in range(4) for i, count in enumerate((8, 12))] + [(2, 1, 4, 20, False), (2, 2, 5, 20, False)]
    cells = at(data)
    assert [cells[r, 4]["src"] for r in (1, 2, 9, 12)] == [[2, 1, 1], [2, 2, 1], [2, 1, 1], [2, 4, 1]]
    assert [cells[r, 3]["src"][0] for r in range(1, 21)] == [0] * 8 + [1] * 12


def test_appended_rows_beyond_the_window_are_counted_too(tmp_path):
    path, sources = appended(tmp_path, *([(f"{key}{n}", f"2026{key}01", f"客{key}{n}", CITIES[n % 2], 0) for n in range(count)]
                                         for key, count in (("01", 320), ("02", 200))))
    assert [move[3] for move in moved(workbook.read_workbook(path, sources=sources)[0])] == [320, 200] * 4


def test_months_whose_headers_differ_are_joined_by_their_values(tmp_path):
    path, sources = appended(tmp_path, month(1, 6), month(2, 6), headers=("no,day,who,city,item", "id,date,name,town,item"))
    data, _ = workbook.read_workbook(path, sources=sources)
    assert [move for move in moved(data) if move[2] < 3] == [(i, c, c, 6, c == 1) for c in range(3) for i in range(2)]
    assert all(cell["src"][0] == (cell["r"] > 6) for cell in data["cells"] if "src" in cell)


def test_files_that_only_share_a_few_values_do_not_fill_a_column(tmp_path):
    names = [f"k{n}" for n in range(10)]
    for name, held in (("a", names[:3]), ("b", names[3:6])):
        (tmp_path / f"{name}.csv").write_text("\n".join(["key,x", *(f"{key},z{key}" for key in held)]), encoding="utf-8")
    read = lambda count: workbook.read_workbook(saved(tmp_path, rows(["key", "y"], *([key, f"w{key}"] for key in names[:count]))),
                                                sources=[tmp_path / "a.csv", tmp_path / "b.csv"])[0]["moves"]
    assert read(10) == [] and [move["matched"] for move in read(7)] == [3, 3]


@pytest.mark.parametrize("how, covered", [({}, True), ({"hide": ["who"]}, True), ({"show": ["客戶"]}, False)])
def test_a_personal_column_hides_every_column_joined_to_it(tmp_path, how, covered):
    path, sources = appended(tmp_path, month(1, 9), month(2, 5))
    sources[1].write_text(sources[1].read_text(encoding="utf-8") + "\n9-9,20260228,方不在,台北,P1", encoding="utf-8")
    data, _ = workbook.read_workbook(path, sources=sources, **how)
    assert [sum("hidden" in cell for cell in part["cells"]) for part in (data, *data["sources"])] == [14 * covered, 9 * covered, 6 * covered]
    assert any(name in json.dumps(data, ensure_ascii=False) for name in ("顧1客00", "顧2客04", "方不在")) != covered


# ---- number formats a file names by an East Asian id only

def by_id(tmp_path, number, lines):
    """A sheet whose column B carries nothing but the built-in format id."""
    def fill(book, sheet):
        rows(*lines)(book, sheet)
        for row in range(2, len(lines) + 1):
            sheet.cell(row, 2).number_format = "0.000"
    return saved(tmp_path, fill, swap=[("xl/styles.xml", 'numFmtId="164" fontId', f'numFmtId="{number}" fontId'),
                                       ("xl/styles.xml", '<numFmts count="1"><numFmt numFmtId="164" formatCode="0.000"/></numFmts>', "")])


@pytest.mark.parametrize("number, text", [
    (27, "115/1/1"), (57, "115/1/1"), (28, '115年1月1日'), (58, '115年1月1日'), (30, "1/1/26"), (31, "2026年1月1日"), (32, "13時05分"),
    (33, "13時05分30秒"), (34, "下午01時05分"), (55, "下午01時05分"), (35, "下午01時05分30秒"), (56, "下午01時05分30秒")])
def test_formats_known_by_an_east_asian_id_are_dates(tmp_path, number, text):
    serial = 46023 + (13 * 3600 + 5 * 60 + 30) / 86400
    cell = at(workbook.read_workbook(by_id(tmp_path, number, [["單號", "日期"], ["a", serial]]))[0])[1, 1]
    assert (cell["text"], cell["kind"]) == (text, "date") and float(cell["raw"]) == pytest.approx(serial)


def test_dates_by_id_match_source_dates_and_conditional_rules(tmp_path):
    lines = [["單號", "日期"], *([f"a{n}", 46023 + n] for n in range(4))]
    path, source = by_id(tmp_path, 31, lines), tmp_path / "s.csv"
    source.write_text("id,day\n" + "\n".join(f"a{n},2026010{n + 1}" for n in range(4)), encoding="utf-8")
    data, _ = workbook.read_workbook(path, sources=[source, path])
    assert (data["moves"][1]["from"], data["moves"][1]["matched"]) == ([0, 1], 4)
    assert at(data["sources"][0])[2, 1] == {"r": 2, "c": 1, "text": "2026年1月2日", "kind": "date"}
    data, _ = workbook.read_workbook(path, sources=[source])
    assert moved(data)[1] == (0, 1, 1, 4, True)
    scale = '<conditionalFormatting sqref="B2:B5"><cfRule type="colorScale" priority="1"><colorScale><cfvo type="min"/><cfvo type="max"/><color rgb="FF000000"/><color rgb="FFFFFFFF"/></colorScale></cfRule></conditionalFormatting><pageMargins'
    parts = {name: zipfile.ZipFile(path).read(name) for name in zipfile.ZipFile(path).namelist()}
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in parts.items():
            archive.writestr(name, content.replace(b"<pageMargins", scale.encode()) if name.endswith("sheet1.xml") else content)
    data, _ = workbook.read_workbook(path)
    assert [data["styles"][at(data)[r, 1]["style"]]["bg"] for r in (1, 4)] == ["#000000", "#ffffff"]


def test_a_third_month_that_adds_no_new_city_still_fills_its_rows(tmp_path):
    lines, sources = [], []
    for name, cities in (("jan", ("台北", "台中")), ("feb", ("台南", "高雄")), ("mar", ("台北", "台北"))):
        orders = [(f"{name}{n}", cities[n % 2]) for n in range(6)]
        lines += orders
        sources.append(tmp_path / f"{name}.csv")
        sources[-1].write_text("\n".join(["no,city", *map(",".join, orders)]), encoding="utf-8")
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["單號", "城市"], *lines)), sources=sources)
    assert moved(data) == [(i, c, c, 6, False) for c in range(2) for i in range(3)]


# ---- what the finished picture shows

WIDE, HIGH = 104 / 1.75, 20


def grid(columns, lines, **sizes):
    """A table of plain cells; `sizes` are widths by column letter and heights by row number as r1, r2, ..."""
    def fill(book, sheet):
        rows([f"h{c}" for c in range(columns)], *([r * c for c in range(columns)] for r in range(1, lines)))(book, sheet)
        for name, size in sizes.items():
            if name[1:]:
                sheet.row_dimensions[int(name[1:])].height = size
            else:
                sheet.column_dimensions[name].width = size
    return fill


@pytest.mark.parametrize("fill, w, h, scale, notes", [
    (grid(3, 4), 3 * WIDE + 1, 4 * HIGH + 1, 1.5, []),
    (grid(18, 20), 18 * WIDE + 1, 401, 1228 / (18 * WIDE + 1), []),
    (grid(10, 36), 10 * WIDE + 1, 36 * HIGH + 1, 484 / (36 * HIGH + 1), []),
    (grid(40, 20), 31 * WIDE, 401, .66, ["完成畫面只放得下前 31 欄（共 40 欄）"]),
    (grid(45, 5), 31 * WIDE, 101, .66, ["完成畫面只放得下前 31 欄（共 45 欄）"]),
    (grid(3, 350), 3 * WIDE + 1, 16 * HIGH, 1.5, ["完成畫面只放得下前 16 列（共 350 列）"]),
    (grid(3, 350, **{f"r{r}": 1.5 for r in range(1, 351)}), 3 * WIDE + 1, 688, 484 / 688, ["只畫前 300 列"]),
    (grid(2, 3, A=250), 3000 / 1.75 + WIDE + 1, 61, 1228 / (3000 / 1.75 + WIDE + 1), []),
    (grid(2, 3, r1=409, r2=409), 2 * WIDE + 1, 484 / 1.5, 1.5, ["完成畫面只放得下前 1 列（共 3 列）"])])
def test_the_view_ends_at_the_last_edge_that_fits_the_stage(tmp_path, fill, w, h, scale, notes):
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    assert data.get("view") == pytest.approx({"w": w, "h": h, "scale": scale}, abs=.05) and missing == notes


def test_only_charts_inside_the_view_are_given_but_all_are_counted(tmp_path):
    def fill(spots):
        def add(book, sheet):
            rows(["x", "y"], ["a", 1], ["b", 2])(book, sheet)
            for n, spot in enumerate(spots):
                chart = chart_of(openpyxl.chart.BarChart, sheet, 2, 3, title=f"圖{n}", width=4, height=3)
                sheet.add_chart(chart, spot)
        return add
    read = lambda *spots: workbook.read_workbook(saved(tmp_path, fill(spots)))
    data, missing = read("D2", "AC80", "G2")
    assert ([chart["title"] for chart in data["charts"]], data["total"]["charts"], missing) == (["圖0", "圖2"], 3, ["1 張圖表在畫面外"])
    data, missing = read(*(f"{column}{row}" for row in (2, 10) for column in "DGJM"))
    assert ([chart["title"] for chart in data["charts"]], data["total"]["charts"], missing) == ([f"圖{n}" for n in range(6)], 8, ["2 張圖表在畫面外"])
    for box in (chart["box"] for chart in data["charts"]):
        assert box[0] + box[2] <= data["view"]["w"] and box[1] + box[3] <= data["view"]["h"]


# ---- which sources are given, and what is told about them

def csv_file(tmp_path, name, *lines):
    path = tmp_path / f"{name}.csv"
    path.write_text("\n".join(",".join(map(str, line)) for line in lines), encoding="utf-8")
    return path


def test_only_sources_that_filled_a_column_are_given_and_the_others_are_named(tmp_path):
    kept = csv_file(tmp_path, "對的", ["號", "量"], *([f"K{n}", n * 7] for n in range(8)))
    other = csv_file(tmp_path, "王小明_0912-345-678", ["完全", "無關"], ["甲", 91], ["乙", 92], ["丙", 93])
    path = saved(tmp_path, rows(["號", "量", "客戶"], *([f"K{n}", n * 7, "王小明"] for n in range(8))))
    data, missing = workbook.read_workbook(path, sources=[other, kept])
    assert [source["name"] for source in data["sources"]] == ["對的"] and {move["from"][0] for move in data["moves"]} == {0}
    assert at(data)[1, 0]["src"] == [0, 1, 0] and (data["total"]["sources"], data["total"]["sourceRows"]) == (1, 8)
    assert missing == ["來源「•••_••••••••••••」沒有對上任何欄位"]
    data, missing = workbook.read_workbook(path, sources=[other])
    assert (data["sources"], data["moves"], data["total"]["sources"], data["total"]["sourceRows"], len(missing)) == ([], [], 0, 0, 1)


def test_at_most_four_sources_are_given(tmp_path):
    files = [csv_file(tmp_path, f"s{i}", ["號", f"值{i}"], *([f"K{r}", r * 100 + i] for r in range(8 + i))) for i in range(6)]
    path = saved(tmp_path, rows(["號", *(f"值{i}" for i in range(6))], *([f"K{r}", *(r * 100 + i for i in range(6))] for r in range(8))))
    data, missing = workbook.read_workbook(path, sources=files)
    assert [source["name"] for source in data["sources"]] == ["s0", "s1", "s2", "s3"] and missing == ["來源「s4」放不下", "來源「s5」放不下"]
    assert {move["from"][0] for move in data["moves"]} == {cell["src"][0] for cell in data["cells"] if "src" in cell} == {0, 1, 2, 3}
    assert (data["total"]["sources"], data["total"]["sourceRows"]) == (6, sum(range(8, 14)))


def test_a_source_tells_its_header_row_and_a_move_both_headers(tmp_path):
    def titled(book, sheet):
        rows(["匯出自系統"], ["day", "n", "note"], *([f"202601{d:02}", d * 11, "x"] for d in range(1, 9)))(book, sheet)
    source = saved(tmp_path, titled).rename(tmp_path / "titled.xlsx")
    path = saved(tmp_path, rows(["2026 年訂單報表"], ["日期", "王小明的量", "客戶"], *([datetime.date(2026, 1, d), d * 11, "王小明"] for d in range(1, 9))))
    data, _ = workbook.read_workbook(path, sources=[source])
    assert (data["sources"][0].get("head"), data["sources"][0]["total"]) == (1, {"rows": 10, "cols": 3, "data": 8})
    assert [move.get("names") for move in data["moves"]] == [["day", "日期"], ["n", "•••的量"]]


@pytest.mark.parametrize("first, second", [(20, 3), (3, 20), (30, 1)])
@pytest.mark.parametrize("goods", [False, True])
def test_a_short_month_put_below_a_long_one_fills_its_rows_too(tmp_path, first, second, goods):
    path, sources = appended(tmp_path, month(1, first), month(2, second), goods=goods)
    data, _ = workbook.read_workbook(path, sources=sources)
    assert moved(data) == [(i, c, c, count, c == 1) for c in range(4) for i, count in enumerate((first, second))] + (
        [(2, 1, 4, first + second, False), (2, 2, 5, first + second, False)] if goods else [])
    cells = at(data)
    assert [cells[r, 2]["src"] for r in range(1, first + second + 1)] == [[i, r + 1, 2] for i, count in enumerate((first, second)) for r in range(count)]


def test_a_changed_value_does_not_make_a_lookup_file_an_appended_one(tmp_path):
    orders = csv_file(tmp_path, "orders", ["no", "city"], *([f"K{n}", CITIES[n % 2]] for n in range(10)))
    places = csv_file(tmp_path, "places", ["city", "area"], ["台北", "北"], ["台中", "中"], ["高雄", "南"])
    lines = [[f"K{n}", CITIES[n % 2], "北中"[n % 2]] for n in range(10)]
    lines[4][1:] = ["高雄", "南"]
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["no", "city", "area"], *lines)), sources=[orders, places])
    assert moved(data) == [(0, 0, 0, 10, False), (0, 1, 1, 9, False), (1, 1, 2, 10, False)] and "src" not in at(data)[5, 1]


# ---- charts as Excel draws them

COLUMN, LINE, AREA_KIND, PIE = (getattr(openpyxl.chart, f"{name}Chart") for name in ("Bar", "Line", "Area", "Pie"))
CHART_PART = "xl/charts/chart1.xml"


def one_chart(tmp_path, kind, lines, swap=(), formats=None, more=None, hidden=(), **settings):
    """The first chart over a table (None when it was left out) and what is named as missing; `swap` changes the chart's own XML."""
    def fill(book, sheet):
        rows(*lines)(book, sheet)
        for r in range(2, len(lines) + 1):
            sheet.cell(r, 2).number_format = formats or "General"
        for r in hidden:
            sheet.row_dimensions[r].hidden = True
        chart = kind if isinstance(kind, openpyxl.chart._chart.ChartBase) else chart_of(kind, sheet, len(lines[0]), len(lines), **settings)
        sheet.add_chart(chart, "F1")
        if more:
            more(book, sheet)
    data, missing = workbook.read_workbook(saved(tmp_path, fill, swap=[(CHART_PART, old, new) for old, new in swap]))
    assert "notes" not in data
    return (data["charts"] or [None])[0], missing


def test_series_and_categories_are_filled_up_to_the_longest(tmp_path):
    def short(book, sheet):
        sheet._charts[0].set_categories(openpyxl.chart.Reference(sheet, min_col=1, min_row=2, max_row=3))
        sheet._charts[0].series[1].val.numRef.f = "'Sheet'!$C$2:$C$4"
    lines = [["月", "甲", "乙"], ["一", 10, 30], ["二", 20, 20], ["三", 30, 10], ["四", 40, 25]]
    chart, _ = one_chart(tmp_path, COLUMN, lines, more=short)
    assert chart["categories"] == ["一", "二", "3", "4"] and [s["values"] for s in chart["series"]] == [[10, 20, 30, 40], [30, 20, 10, None]]
    assert chart["series"][1]["cells"] == [[1, 2], [2, 2], [3, 2], None]
    chart, _ = one_chart(tmp_path, PIE, [["品", "量"], ["a", 1], ["b", 2]], more=lambda book, sheet: sheet._charts[0].set_categories(
        openpyxl.chart.Reference(sheet, min_col=1, min_row=2, max_row=5)))
    assert (chart["categories"], chart["series"][0]["values"], len(chart["series"][0]["colors"])) == (["a", "b", "", ""], [1, 2, None, None], 4)


@pytest.mark.parametrize("kind, lines, code, settings, ticks", [
    (COLUMN, [["月", "率"], ["1", .0005], ["2", .0003], ["3", .0011]], "0.00%", {}, [[0, "0.00%"], [.0005, "0.05%"], [.001, "0.10%"], [.0015, "0.15%"]]),
    (LINE, [["月", "甲"], ["1", 1200], ["2", 9800]], "#,##0", {}, [[n, f"{n:,}"] for n in range(0, 10001, 2000)]),
    (COLUMN, [["月", "甲", "乙"], ["1", 10, -30], ["2", -20, 20], ["3", 30, 10]], "General", {"grouping": "stacked"}, [[n, str(n)] for n in range(-40, 41, 20)]),
    (AREA_KIND, [["月", "甲", "乙"], ["1", 10, 30], ["2", 20, 25]], "General", {"grouping": "stacked"}, [[n, str(n)] for n in range(0, 51, 10)]),
    (AREA_KIND, [["月", "甲"], ["1", None], ["2", None]], "General", {}, [[0, "0"], [.2, "0.2"], [.4, "0.4"], [.6, "0.6"], [.8, "0.8"], [1, "1"]]),
    (COLUMN, [["月", "甲", "乙"], ["1", 10, 30], ["2", 20, 20]], "0.0", {"grouping": "percentStacked"}, [[n / 5, f"{n * 20}%"] for n in range(6)])])
def test_the_value_axis_has_round_steps_in_the_format_of_the_numbers(tmp_path, kind, lines, code, settings, ticks):
    chart, _ = one_chart(tmp_path, kind, lines, formats=code, **settings)
    assert [text for _, text in chart.get("ticks", [])] == [text for _, text in ticks] and [n for n, _ in chart["ticks"]] == pytest.approx([n for n, _ in ticks])


def test_an_axis_keeps_the_limits_the_step_and_the_format_of_the_file(tmp_path):
    lines = [["月", "甲"], ["1", 95], ["2", 100], ["3", 105]]

    def axis(low, high, unit=None, code=None):
        def change(book, sheet):
            own = sheet._charts[0].y_axis
            own.scaling.min, own.scaling.max, own.majorUnit = low, high, unit
            if code:
                own.number_format = code
        return [text for _, text in one_chart(tmp_path, LINE, lines, more=change)[0].get("ticks", [])]
    assert axis(90, 110) == ["90", "95", "100", "105", "110"]
    assert axis(90, None, 10, "0.0") == ["90.0", "100.0", "110.0"]
    assert axis(None, 200, 100) == ["0", "100", "200"] and axis(90, 110, 15) == ["90", "105", ""]


@pytest.mark.parametrize("across, expected", [([1, 2, 100], [0, 20, 40, 60, 80, 100]), ([95, 100, 105], [94, 96, 98, 100, 102, 104, 106]), ([-4, 1, 6], [-4, -2, 0, 2, 4, 6])])
def test_a_scatter_has_its_own_numbers_across(tmp_path, across, expected):
    def fill(book, sheet):
        rows(["x", "y"], *zip(across, (1, 4, 9)))(book, sheet)
        ref, chart = openpyxl.chart.Reference, openpyxl.chart.ScatterChart()
        chart.series.append(openpyxl.chart.Series(ref(sheet, min_col=2, min_row=2, max_row=4), ref(sheet, min_col=1, min_row=2, max_row=4), title="點"))
        sheet.add_chart(chart, "D1")
    chart, = workbook.read_workbook(saved(tmp_path, fill))[0]["charts"]
    assert (chart["series"][0].get("x"), chart["series"][0]["name"]) == (across, "點")
    assert [n for n, _ in chart["xticks"]] == expected and [n for n, _ in chart["ticks"]] == [0, 2, 4, 6, 8, 10]


@pytest.mark.parametrize("blank, gaps, values", [("gap", True, [10, None, 40]), ("span", False, [10, None, 40]), ("zero", True, [10, 0, 40]), (None, True, [10, None, 40])])
def test_missing_values_interrupt_bridge_or_count_as_nothing(tmp_path, blank, gaps, values):
    swap = [('<dispBlanksAs val="gap"/>', f'<dispBlanksAs val="{blank}"/>' if blank else "")]
    chart, _ = one_chart(tmp_path, LINE, [["月", "甲"], ["1", 10], ["2", None], ["3", 40]], swap=swap)
    assert (chart.get("gaps"), chart["series"][0]["values"]) == (gaps, values)


def test_fills_a_series_can_have(tmp_path):
    lines = [["月", "甲", "乙", "丙", "丁"], ["1", 1, 2, 3, 4], ["2", 1, 2, 3, 4]]
    drawing = openpyxl.drawing.fill

    def paint(book, sheet):
        none, blend, dots, solid = (one.graphicalProperties for one in sheet._charts[0].series)
        none.noFill, solid.solidFill = True, "00AA00"
        blend.gradFill = drawing.GradientFillProperties(gsLst=[drawing.GradientStop(pos=0, srgbClr="112233"), drawing.GradientStop(pos=100000, srgbClr="FFFFFF")])
        dots.pattFill = drawing.PatternFillProperties(prst="pct5", fgClr=drawing.ColorChoice(srgbClr="445566"), bgClr=drawing.ColorChoice(srgbClr="FFFFFF"))
    chart, missing = one_chart(tmp_path, COLUMN, lines, more=paint)
    assert [s["color"] for s in chart["series"]] == [None, "#112233", "#445566", "#00aa00"] and missing == ["特殊填滿的數列 2 個"]

    def unseen(book, sheet):
        one, two = sheet._charts[0].series
        one.graphicalProperties.line.noFill = two.graphicalProperties.line.noFill = True
        one.marker = openpyxl.chart.marker.Marker("none")
        two.marker = openpyxl.chart.marker.Marker("circle", spPr=openpyxl.chart.shapes.GraphicalProperties(solidFill="ABCDEF"))
    chart, missing = one_chart(tmp_path, LINE, [line[:3] for line in lines], more=unseen)
    assert [s["color"] for s in chart["series"]] == [None, "#abcdef"] and missing == []


def test_a_series_name_typed_into_the_chart_is_used(tmp_path):
    def named(book, sheet):
        sheet._charts[0].series[0].tx = openpyxl.chart.series.SeriesLabel(v="打的字")
    assert one_chart(tmp_path, COLUMN, [["月", "甲"], ["1", 1]], more=named)[0]["series"][0]["name"] == "打的字"


def names_on_another_sheet(cats, vals, attrs, local=False):
    """A chart over a list of people on another sheet, reached through names; its stored copy of the texts says them in clear."""
    source = openpyxl.chart.data_source

    def fill(book, sheet):
        rows(["部門", "人數"], ["甲", 2], ["乙", 3])(book, sheet)
        other = book.create_sheet("名冊")
        rows(["姓名", "薪資", "件數"], ["林測試", 71234, 5], ["陳範例", 65432, 6])(book, other)
        for name, attr in attrs.items():
            (sheet if local else book).defined_names[name] = openpyxl.workbook.defined_name.DefinedName(name, attr_text=attr)
        chart = COLUMN(title="圖")
        one = openpyxl.chart.Series(openpyxl.chart.Reference(other, min_col=2, min_row=2, max_row=3), title="x")
        one.cat = source.AxDataSource(strRef=source.StrRef(f=cats, strCache=source.StrData(ptCount=2, pt=[source.StrVal(idx=0, v="林測試"), source.StrVal(idx=1, v="陳範例")])))
        one.val = source.NumDataSource(numRef=source.NumRef(f=vals, numCache=source.NumData(formatCode="General", ptCount=2, pt=[source.NumVal(idx=0, v="71234"), source.NumVal(idx=1, v="65432")])))
        chart.series.append(one)
        sheet.add_chart(chart, "D1")
    return fill


@pytest.mark.parametrize("cats, vals, attrs, local", [
    ("made.xlsx!names", "made.xlsx!pays", {"names": "名冊!$A$2:$A$3", "pays": "名冊!$B$2:$B$3"}, False),
    ("Sheet!NAMES", "Sheet!pays", {"names": "'名冊'!$A$2:$A$3", "pays": "名冊!$B$2:$B$3"}, True),
    ("(名冊!$A$2,名冊!$A$3)", "[0]!Again", {"again": "made.xlsx!pays", "pays": "名冊!$B$2:$B$3"}, False)])
def test_names_a_chart_reads_through_lead_to_cells_and_are_covered(tmp_path, cats, vals, attrs, local):
    data, missing = workbook.read_workbook(saved(tmp_path, names_on_another_sheet(cats, vals, attrs, local)))
    chart, = data["charts"]
    assert (chart["categories"], chart["series"][0]["values"], missing) == (["•••", "•••"], [None, None], [])
    assert not [text for text in ("林測試", "陳範例", "71234", "65432") if text in json.dumps(data, ensure_ascii=False)]


def test_a_visible_column_behind_a_name_gives_its_numbers(tmp_path):
    fill = names_on_another_sheet("名冊!$A$2:$A$3", "made.xlsx!pieces", {"pieces": "名冊!$C$2:$C$3"})
    assert workbook.read_workbook(saved(tmp_path, fill))[0]["charts"][0]["series"][0]["values"] == [5, 6]


@pytest.mark.parametrize("vals", ["[1]名冊!$B$2:$B$3", "made.xlsx!nothing", "made.xlsx!moving", "#REF!", "made.xlsx!round"])
def test_a_chart_whose_cells_are_unknown_is_only_named(tmp_path, vals):
    fill = names_on_another_sheet("名冊!$A$2:$A$3", vals, {"moving": "OFFSET(名冊!$B$2,0,0,2,1)", "round": "made.xlsx!round"})
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    assert (data["charts"], data["total"]["charts"], missing) == ([], 1, ["資料在別處的圖表 1 個"]) and "71234" not in json.dumps(data)


def test_a_chart_without_series_is_only_named(tmp_path):
    chart, missing = one_chart(tmp_path, PIE(), [["x", "y"], [1, 1]])
    assert (chart, missing) == (None, ["沒有資料的圖表 1 個"])


@pytest.mark.parametrize("only, values, categories", [("1", [10, 30], ["一", "三"]), ("0", [10, 20, 30], ["一", "二", "三"])])
def test_points_in_hidden_rows_are_left_out_unless_the_chart_keeps_them(tmp_path, only, values, categories):
    chart, _ = one_chart(tmp_path, COLUMN, [["月", "甲"], ["一", 10], ["二", 20], ["三", 30]], hidden=[3], swap=[('<plotVisOnly val="1"/>', f'<plotVisOnly val="{only}"/>')])
    assert (chart["series"][0]["values"], chart["categories"]) == (values, categories)
    assert chart["series"][0]["cells"] == ([[1, 1], [3, 1]] if only == "1" else [[1, 1], None, [3, 1]])


# ---- how a text sits in its cell

@pytest.mark.parametrize("value, width, text", [
    (5 / 3, None, "1.666667"), (-5 / 3, None, "-1.66667"), (1234567.891234, None, "1234568"), (1234.5, None, "1234.5"), (22000 / 7, 7, "3142.9"), (22000 / 7, 6, "3143"), (123456789, None, "1.23E+08"),
    (0.0000123456, None, "1.23E-05"), (0.5, 4, "0.5"), (5 / 3, 20, "1.666666667"), (12345, 3, "12345")])
def test_general_numbers_are_rounded_to_the_width_of_their_column(tmp_path, value, width, text):
    def fill(book, sheet):
        rows(["量"], [value])(book, sheet)
        if width:
            sheet.column_dimensions["A"].width = width
    path = saved(tmp_path, fill)
    cell = at(workbook.read_workbook(path)[0])[1, 0]
    assert cell["text"] == text and float(cell.get("raw", cell["text"])) == pytest.approx(value, rel=1e-12)


def test_rounding_takes_the_width_of_a_merged_cell_the_size_of_the_font_and_the_words_around(tmp_path):
    def fill(book, sheet):
        rows(["量", None, "字", "元"], [5 / 3, None, 5 / 3, 5 / 3])(book, sheet)
        sheet.merge_cells("A2:B2")
        sheet["C2"].font, sheet["D2"].number_format = openpyxl.styles.Font(size=22), 'General"元"'
    cells = at(workbook.read_workbook(saved(tmp_path, fill))[0])
    assert [cells[1, c]["text"] for c in (0, 2, 3)] == ["1.666666667", "1.67", "1.6667元"]


def test_a_source_number_is_rounded_to_its_column_too(tmp_path):
    path = saved(tmp_path, rows(["號", "率"], *([f"K{n}", n + 1 / 3] for n in range(4))))
    data, _ = workbook.read_workbook(path, sources=[path])
    assert at(data["sources"][0])[1, 1]["text"] == at(data)[1, 1]["text"] == "0.333333" and not data["moves"][1]["changed"]


def test_indents_and_struck_text_are_told_and_the_rest_is_named(tmp_path):
    styles = openpyxl.styles

    def fill(book, sheet):
        rows(["a", "b", "c"], ["d", 5, "f"], ["g"])(book, sheet)
        sheet["A1"].alignment, sheet["A2"].font = styles.Alignment(horizontal="left", indent=2), styles.Font(strike=True)
        sheet["B1"].alignment, sheet["C1"].alignment = styles.Alignment(shrink_to_fit=True), styles.Alignment(shrink_to_fit=True, horizontal="right", indent=1)
        sheet["B2"].border = sheet["B3"].border = styles.Border(diagonal=styles.Side("thin"), diagonalUp=True)
        sheet["C2"].border = styles.Border(diagonal=styles.Side("thin"))
        sheet.sheet_view.rightToLeft = True
    data, missing = workbook.read_workbook(saved(tmp_path, fill))
    look = lambda r, c: {key: data["styles"][at(data)[r, c]["style"]].get(key) for key in ("indent", "strike")}
    assert [look(0, 0), look(1, 0), look(0, 2), look(1, 1)] == [{"indent": 18, "strike": None}, {"indent": None, "strike": True}, {"indent": 9, "strike": None}, dict.fromkeys(("indent", "strike"))]
    assert sorted(missing) == sorted(["縮小字型以適合欄寬 2 個", "對角框線 2 個", "由右至左的工作表 1 個"])


# ---- personal data in less usual places

def hidden_in(data):
    return {place for place, cell in at(data).items() if "hidden" in cell}


def said_in(data, texts):
    return [text for text in texts if text in json.dumps(data, ensure_ascii=False)]


@pytest.mark.parametrize("value, covered", [
    ("０９１２３４５６７８", True), ("０９１２－３４５－６７８", True), ("0912.345.678", True), ("0912–345–678", True), ("a.b＠ex.com", True), ("a123456789", True), ("02.2345.6789", True),
    ("0223456789", True), ("請打0423456789", True), (223456789, False), ("0123456789", False), ("1.0223456789", False), ("192.168.100.200", False), ("ab123456789", False), ("2026.01.05", False)])
def test_other_writings_of_private_values_count_too(tmp_path, value, covered):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["備註", "量"], [value, 1], ["x", 2])))
    assert hidden_in(data) == ({(1, 0)} if covered else set())


@pytest.mark.parametrize("note, secret", [
    ("送到台北市大安區和平東路一段100號3樓", "和平東路"), ("密碼 hunter2", "hunter2"), ("帳號 123-456-7890123", "7890123"), ("驗證碼 885512", "885512"), ("生日 1990/3/14", "1990/3/14"),
    ("LINE ID: amyshop77", "amyshop77"), ("我叫王小明", "王小明"), ("手機 0912/345/678", "345"), ("密碼只有店長知道", None), ("帳號已經開好了", None), ("SO-20250101-003", None), ("1234567", None), ("第 100 號客人", None),
    ("共 1,234,567 元", None), ("週一到週五 0900-1800", None)])
def test_a_note_that_tells_an_address_a_code_or_a_name_is_hidden(tmp_path, note, secret):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["備註", "量"], [note, 1], ["請回電", 2])))
    assert hidden_in(data) == ({(1, 0)} if secret else set())
    assert not secret or secret not in json.dumps(data, ensure_ascii=False)


def test_a_landline_counts_only_when_it_is_text(tmp_path):
    def fill(book, sheet):
        rows(["編號"], [223456789], [912345678])(book, sheet)
        sheet["A2"].number_format = sheet["A3"].number_format = "0000000000"
    assert hidden_in(workbook.read_workbook(saved(tmp_path, fill))[0]) == {(2, 0)}


def test_formulas_do_not_tell_private_names_of_sheets_or_numbers(tmp_path):
    def fill(book, sheet):
        rows(["項目", "值"], ["a", "='0912-345-678'!A1"], ["b", "=IF(TRUE,4111111111111111,0)*0"], ["c", '=INDEX({"0223456789","x"},2)'])(book, sheet)
        book.create_sheet("0912-345-678")["A1"] = 5
    data, _ = workbook.read_workbook(saved(tmp_path, fill, {"B2": 5, "B3": 0, "B4": "x"}))
    assert said_in(data, ["0912-345-678", "4111111111111111", "0223456789"]) == [] and at(data)[1, 1]["formula"] == "='••••••••••••'!A1"


def test_a_hidden_source_cell_hides_its_product_cell_and_the_other_way_round(tmp_path):
    source = csv_file(tmp_path, "s", ["day", "n", "生日"], *([f"202601{d:02}", d * 3, "20260103"] for d in range(1, 9)))
    path = saved(tmp_path, rows(["訂單日", "量"], *([datetime.date(2026, 1, d), d * 3] for d in range(1, 9))))
    data, _ = workbook.read_workbook(path, sources=[source])
    assert (hidden_in(data), hidden_in(data["sources"][0]) - {(r, 2) for r in range(1, 9)}, data["total"]["hidden"]) == ({(3, 0)}, {(3, 0)}, 1)

    def fill(book, sheet):
        rows(["號", "碼"], *([f"K{n}", 912345670 + n] for n in range(4)), ["K9", 912345670])(book, sheet)
        for r in (2, 3):
            sheet.cell(r, 2).number_format = "0000-000-000"
    source = csv_file(tmp_path, "t", ["號", "值"], *([f"K{n}", 912345670 + n] for n in range(4)))
    data, _ = workbook.read_workbook(saved(tmp_path, fill), sources=[source])
    assert hidden_in(data) == {(1, 1), (2, 1), (5, 1)} and hidden_in(data["sources"][0]) == {(1, 1), (2, 1)}


def test_cells_in_hidden_rows_and_columns_are_left_out(tmp_path):
    def fill(book, sheet):
        rows(["品項", "成本機密", "金額"], ["茶", 77123, 100], ["咖啡", 88123, 250], ["蛋糕", 99123, 300], ["餅", 66123, 400])(book, sheet)
        sheet.column_dimensions["B"].hidden = sheet.row_dimensions[3].hidden = True
    path = saved(tmp_path, fill)
    data, _ = workbook.read_workbook(path, sources=[path])
    secret = ["77123", "88123", "成本機密", "咖啡"]
    assert said_in(data, secret) == [] and {c for _, c in at(data)} == {c for _, c in at(data["sources"][0])} == {0, 2}
    assert [move["to"] for move in data["moves"]] == [0, 2] and data["total"]["cells"] == 15 and "src" not in at(data).get((2, 0), {})
    plain = saved(tmp_path, rows(["品項", "成本", "金額"], ["茶", 77123, 100], ["咖啡", 88123, 250], ["蛋糕", 99123, 300], ["餅", 66123, 400])).rename(tmp_path / "plain.xlsx")
    data, _ = workbook.read_workbook(plain, sources=[saved(tmp_path, fill)])
    given = at(data["sources"][0])
    assert [move["to"] for move in data["moves"]] == [0, 2] and all(tuple(cell["src"][1:]) in given for cell in data["cells"] if "src" in cell)


def test_conditional_looks_do_not_tell_hidden_values(tmp_path):
    def fill(book, sheet):
        rows(["會員", "薪資", "量"], ["林測試", 30000, 1], ["陳範例", 60000, 2], ["黃樣本", 90000, 30000])(book, sheet)
        rule = openpyxl.formatting.rule
        sheet.conditional_formatting.add("B2:C4", rule.ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="FF0000"))
        sheet.conditional_formatting.add("B2:B4", rule.DataBarRule(start_type="min", end_type="max", color="FF638EC6"))
        sheet.conditional_formatting.add("A2:A4", rule.CellIsRule(operator="equal", formula=['"林測試"'], fill=openpyxl.styles.PatternFill(bgColor="00FF00")))
        for r in (2, 3):
            sheet.cell(r, 2).number_format = "[Red]0"
    data, _ = workbook.read_workbook(saved(tmp_path, fill))
    look = lambda r, c: data["styles"][at(data)[r, c]["style"]]
    assert hidden_in(data) == {(r, c) for r in (1, 2, 3) for c in (0, 1)} | {(3, 2)}
    assert {(look(r, c)["bg"], look(r, c)["fg"], "bar" in at(data)[r, c]) for r, c in hidden_in(data)} == {(None, "#000000", False)} and look(1, 2)["bg"] is None


def merged(area, *lines):
    return lambda book, sheet: (rows(*lines)(book, sheet), sheet.merge_cells(area))


@pytest.mark.parametrize("fill, covered", [
    (merged("A1:B1", ["姓名", None, "金額"], ["林測試", "小林", 100], ["陳範例", "小陳", 200]), {(1, 0), (1, 1), (2, 0), (2, 1)}),
    (merged("A1:B1", ["客戶資料", None, "金額"], ["代號", "城市", "元"], ["k1", "台北", 100], ["k2", "台中", 200]), {(2, 0), (2, 1), (3, 0), (3, 1)}),
    (merged("A1:D1", ["客戶訂單", None, None, None, "註"], ["編號", "城市", "量", "價", "其他"], ["k1", "台北", 1, 2, "x"]), set()),
    (merged("A1:C1", ["客戶訂單", None, None, "註"], ["編號", "城市", "量", "其他"], ["k1", "台北", 1, "x"]), {(2, 0), (2, 1), (2, 2)}),
    (merged("A1:C1", ["客戶訂單", None, None], ["編號", "城市", "量"], ["k1", "台北", 1]), set()),
    (merged("A1:D1", ["客戶", None, None, None], ["林測試", "小林", "男", "北"], ["陳範例", "小陳", "女", "中"]), {(r, c) for r in (1, 2) for c in range(4)})])
def test_a_merged_header_is_one_for_all_its_columns_unless_it_is_a_title(tmp_path, fill, covered):
    assert hidden_in(workbook.read_workbook(saved(tmp_path, fill))[0]) == covered


FORM = [["姓名", "林測試"], ["電話：", "分機 12"], ["聯絡地址", "台北市樣本路1號"], ["金額", 100]]


@pytest.mark.parametrize("lines, covered", [
    (FORM, {(0, 1), (1, 1), (2, 1)}),
    ([["客戶：", None, "林測試", "電話:", "分機 3"], [], ["品名", "量", "價", "計", "註"], ["茶", 1, 2, 2, "x"]], {(0, 2), (0, 4)}),
    ([["客戶", "林測試"], [], ["品名", "量", "價"], ["茶", 1, 2], ["咖啡", 3, 4]], {(0, 1)}),
    ([["品名", "量", "價"], ["茶", 1, 2], ["咖啡", 3, 4], [], ["承辦人", "林測試"]], {(4, 1)}),
    ([["品名", "說明"], ["員工餐", "便宜"], ["請聯絡客戶", "好"]], set()),
    ([["客戶", "城市"], ["林測試", "台北"], ["客戶", "城市"], ["陳範例", "台中"]], {(0, 1), (1, 0), (2, 0), (2, 1), (3, 0)}),
    ([["聯絡人", "林測試"], ["備註", "請回電"]], {(0, 1), (1, 0)}),
    ([["姓名", "林測試"], ["金額", 100]], {(0, 1), (1, 0)}),
    ([["品名", "量"], ["茶", 1], [], ["聯絡人", "林測試"], ["備註", "請回電"]], {(3, 1), (4, 0)}),
    ([["客戶", "數量"], ["林測試", 3], ["陳範例", 4]], {(0, 1), (1, 0), (2, 0)}),
    ([["客戶", "數量", "價"], ["林測試", 3, 5], ["陳範例", 4, 6]], {(1, 0), (2, 0)})])
def test_a_label_hides_the_next_cell_of_its_row(tmp_path, lines, covered):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(*lines)))
    assert hidden_in(data) == covered


def test_a_label_skips_merged_cells_and_can_be_shown(tmp_path):
    fill = lambda book, sheet: (rows(FORM[0][:1] + [None, None, "林測試", "其他"], *FORM[1:])(book, sheet), sheet.merge_cells("A1:C1"), sheet.merge_cells("D1:F1"))
    path = saved(tmp_path, fill)
    assert hidden_in(workbook.read_workbook(path)[0]) == {(0, 3), (1, 1), (2, 1)}
    assert hidden_in(workbook.read_workbook(path, show=["姓名", "電話"])[0]) == {(2, 1)}


GOODS_TABLE = [["品項", "金額"], ["茶", 100], ["咖啡", 250], []]


@pytest.mark.parametrize("lines, covered", [
    ([*GOODS_TABLE, ["姓名", "地址"], ["林測試", "樣本路1號"], ["陳範例", "樣本路2號"], [], ["備註", "已付款"]], {(5, 0), (5, 1), (6, 0), (6, 1), (8, 0), (8, 1)}),
    ([*GOODS_TABLE, ["通訊錄"], ["姓名", "城市"], ["林測試", "台北"]], {(5, 1), (6, 0)}),
    ([["客戶", "金額"], ["林測試", 100], [], ["品項", "數量"], ["茶", 5], ["咖啡", 6]], {(0, 1), (1, 0), (3, 0), (4, 0), (5, 0)}),
    ([["客戶", "金額", "註"], ["林測試", 100, "x"], [], ["陳範例", "未付"], ["黃樣本", 500], ["吳假名", 600]], {(1, 0), (3, 0), (4, 0), (5, 0)}),
    ([["客戶", "金額", "註"], ["林測試", 100, "x"], [], ["聯絡人", "數量", "註"], ["陳範例", 5, "x"], [], ["項", "數", "註"], ["茶", 5, "x"]], {(1, 0), (4, 0), (6, 0), (7, 0)}),
    ([["客戶", "城市"], ["林測試", "台北"], [], ["陳範例", "台中"], ["黃樣本", "台南"], [], ["吳假名", "高雄"]], {(0, 1), (1, 0), (3, 0), (4, 0), (6, 0)}),
    ([["姓名", "城市"], ["林測試", "台北"], [], ["品項", "量", "價", "計"], ["茶", 1, 2, 2], ["咖啡", 1, 3, 3]], {(1, 0), (3, 0), (4, 0), (5, 0)}),
    ([*GOODS_TABLE, ["姓名", "城市"], ["林測試", "台北"], [], ["陳範例", "台中"], ["黃樣本", "台南"]], {(4, 1), (5, 0), (7, 0), (8, 0)})])
def test_a_second_table_has_headers_of_its_own(tmp_path, lines, covered):
    assert hidden_in(workbook.read_workbook(saved(tmp_path, rows(*lines)))[0]) == covered


def test_hide_and_show_reach_a_second_table_by_its_header(tmp_path):
    path = saved(tmp_path, rows(*GOODS_TABLE, ["姓名", "庫位"], ["林測試", 7001], ["陳範例", 7002]))
    assert hidden_in(workbook.read_workbook(path, hide=["庫位"], show=["姓名"])[0]) == {(5, 1), (6, 1)}


def test_a_hidden_value_is_covered_whatever_its_case(tmp_path):
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["客戶", "備註"], ["Amy Chen", "AMY CHEN paid"], ["Bob Li", "ok"])))
    assert hidden_in(data) == {(0, 1), (1, 0), (2, 0), (1, 1)}


def test_headers_found_only_on_a_sheet_a_chart_draws_from_can_be_hidden_and_shown(tmp_path):
    def fill(book, sheet):
        sheet["A1"], other = "儀表板", book.create_sheet("資料")
        rows(["客戶", "量"], ["王小明", 3001], ["李大華", 4001])(book, other)
        sheet.add_chart(chart_of(COLUMN, other, 2, 3), "B2")
    path = saved(tmp_path, fill)
    told = lambda **how: [(chart["categories"], chart["series"][0]["values"]) for chart in workbook.read_workbook(path, **how)[0]["charts"]]
    assert told(show=["客戶"]) == [(["王小明", "李大華"], [3001, 4001])] and told(hide=["量"]) == [(["•••", "•••"], [None, None])]
    assert "'金額'" in refused(path, hide=["金額"])


def test_a_list_without_headers_has_none(tmp_path):
    lines = [[f"0911-111-1{n}", f"茶{n}", n * 7] for n in range(10, 16)]
    source = csv_file(tmp_path, "s", *lines)
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["號", "品", "量"], *lines)), sources=[source])
    assert (data["sources"][0]["head"], data["sources"][0]["total"]["data"]) == (-1, 6) and [move["names"] for move in data["moves"]] == [["", "號"], ["", "品"], ["", "量"]]
    assert [move["matched"] for move in data["moves"]] == [6, 6, 6] and len(hidden_in(data["sources"][0])) == 6


@pytest.mark.parametrize("kind", [LINE, openpyxl.chart.ScatterChart])
def test_a_line_that_says_nothing_about_its_points_has_the_accent_colour(tmp_path, kind):
    marker = '<marker><symbol val="none"/><spPr><a:ln xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:prstDash val="solid"/></a:ln></spPr></marker>'
    lines = [["x", "y"], [1, 10], [2, 20]]
    if kind is LINE:
        chart, _ = one_chart(tmp_path, LINE, lines, swap=[(marker, "")])
    else:
        def fill(book, sheet):
            rows(*lines)(book, sheet)
            made = kind()
            made.series.append(openpyxl.chart.Series(*(openpyxl.chart.Reference(sheet, min_col=c, min_row=2, max_row=3) for c in (2, 1)), title="s"))
            sheet.add_chart(made, "D1")
        chart = workbook.read_workbook(saved(tmp_path, fill, swap=[(CHART_PART, marker, ""), (CHART_PART, "<xVal><numRef><f>'Sheet'!$A$2:$A$3</f></numRef></xVal>", "")]))[0]["charts"][0]
        assert chart["series"][0]["x"] == [1, 2]
    assert (chart["series"][0]["color"], chart["series"][0]["values"]) == ("#4f81bd", [10, 20])


@pytest.mark.parametrize("secret, texts", [(4000, ["0", "1,000", "2,000", "3,000", ""]), (2000, ["0", "1,000", "3,000", "4,000"])])
def test_an_axis_does_not_say_a_hidden_number(tmp_path, secret, texts):
    chart, _ = one_chart(tmp_path, COLUMN, [["店", "量"], ["甲", 3900], ["乙", 1000]], formats="#,##0", more=lambda book, sheet: [sheet.cell(r, 4, v) for r, v in ((1, "薪資"), (2, secret))])
    assert [text for _, text in chart["ticks"]] == texts and secret not in [value for value, _ in chart["ticks"]]


@pytest.mark.parametrize("how, covered", [
    ({}, {(1, 0), (3, 0), (4, 0), (6, 0), (7, 0)}), ({"show": ["客戶"]}, set()), ({"show": ["品項"]}, {(1, 0), (6, 0), (7, 0)}),
    ({"show": ["客戶"], "hide": ["金額"]}, {(1, 1), (3, 1), (4, 1), (6, 1), (7, 1)})])
def test_a_personal_column_stays_personal_below_other_headers_unless_shown(tmp_path, how, covered):
    path = saved(tmp_path, rows(["客戶", "金額", "註"], ["林測試", 100, "x"], [], ["品項", "數量", "註"], ["茶", 5, "x"], [], ["區", "件數", "註"], ["北", 7, "x"]))
    assert hidden_in(workbook.read_workbook(path, **how)[0]) == covered


@pytest.mark.parametrize("across, upright", [(True, True), (True, False), (False, True), (False, False), (None, False), (False, None)])
def test_an_axis_deleted_or_not_mentioned_has_no_labels(tmp_path, across, upright):
    def delete(chart):
        chart.x_axis.delete, chart.y_axis.delete = across, upright
    lines = [["x", "y"], [1, 10], [2, 20]]
    chart, _ = one_chart(tmp_path, COLUMN, lines, more=lambda book, sheet: delete(sheet._charts[0]))
    assert chart["ticks"] == [[n, "" if upright is not False else str(n)] for n in range(0, 21, 5)] and chart.get("bare") == (across is not False or None)

    def dots(book, sheet):
        rows(*lines)(book, sheet)
        made = openpyxl.chart.ScatterChart()
        made.series.append(openpyxl.chart.Series(*(openpyxl.chart.Reference(sheet, min_col=c, min_row=2, max_row=3) for c in (2, 1)), title="s"))
        delete(made)
        sheet.add_chart(made, "D1")
    chart, = workbook.read_workbook(saved(tmp_path, dots))[0]["charts"]
    assert [bool(text) for _, text in chart["xticks"]] == [across is False] * 5 and [bool(text) for _, text in chart["ticks"]] == [upright is False] * 5 and "bare" not in chart


def calculated(tmp_path, lines, number):
    """The lines as a workbook whose formulas hold the result `number((row, column))` gives."""
    spots = [(r, c) for r, line in enumerate(lines) for c, value in enumerate(line) if isinstance(value, str) and value.startswith("=")]
    return saved(tmp_path, rows(*lines), {f"{chr(65 + c)}{r + 1}": number((r, c)) for r, c in spots})


def everything(path, **how):
    return json.dumps(workbook.read_workbook(path, **how)[0], ensure_ascii=False)


@pytest.mark.parametrize("lines, gone, kept", [
    ([["姓名", "薪資", "獎金率", "折算"], *([n, p, 5, f"=B{r}*0.1"] for r, (n, p) in enumerate((("王小明", 51234), ("李大華", 62345), ("陳美玉", 40321)), 2)), ["合計", None, None, "=SUM(D2:D4)"]], ["5123.4", "6234.5", "4032.1"], []),
    ([["部門", "薪資", "含稅"], ["甲", 51234, "=B2+1000"], ["乙", 40321, "=C2+B3"]], ["52234", "92555"], []),
    ([["部門", "薪資", "累計"], ["甲", 51234, None], ["乙", 40321, None], ["丙", 33111, "=SUM(B2:B4)"], ["丁", 30077, "=SUM(B2:B5)"]], ["124666", "154743"], []),
    ([["部門", "薪資", "最高"], ["甲", 51234, "=MAX(B2:B4)"], ["乙", 40321, None], ["丙", 33111, None]], ["51234"], []),
    ([["部門", "薪資", "總和"], ["甲", 51234, "=SUM(B2:B4)"], ["乙", 40321, None], ["丙", 33111, None]], ["51234", "40321", "33111"], ["124666"])])
def test_a_result_that_gives_a_hidden_number_away_is_hidden_too(tmp_path, lines, gone, kept):
    def number(at):
        r, c = at
        value = lines[r][c]
        if not (isinstance(value, str) and value.startswith("=")):
            return value
        body = re.sub(r"(SUM|MAX)\(([A-Z])(\d):[A-Z](\d)\)", lambda f: str({"SUM": sum, "MAX": max}[f[1]](number((n - 1, ord(f[2]) - 65)) for n in range(int(f[3]), int(f[4]) + 1))), value[1:])
        return round(eval(re.sub(r"([A-Z])(\d)", lambda f: str(number((int(f[2]) - 1, ord(f[1]) - 65))), body)), 6)
    path = calculated(tmp_path, lines, number)
    said = everything(path)
    assert [text for text in gone if text in said] == [] and all(text in said for text in kept)


@pytest.mark.parametrize("lines, gone", [
    ([["品項", "數量"], ["茶", 5], [], ["姓名", 2025, 2026], ["王小明", 1, 2], ["李大華", 3, 4]], ["王小明", "李大華"]),
    ([["品項", "數量"], ["茶", 5], [], ["名冊", None], ["二月", None], ["姓名", "天數"], ["王小明", 1], ["李大華", 3]], ["王小明", "李大華"]),
    ([["品項", "數量"], ["茶", 5], [], ["姓名"], ["王小明"], ["李大華"]], ["王小明", "李大華"]),
    ([["姓名", "王小明", "李大華"], ["薪資", 51234, 40321], ["地址", "中山路一號", "民生路二號"]], ["王小明", "李大華", "51234", "40321", "中山路", "民生路"]),
    ([["月份", "一月", "二月", "三月"], ["薪資", 51234, 40321, 33111], ["餐費", 7001, 7002, 7003]], ["51234", "40321", "33111"]),
    ([["備註", "量"], ["客戶：王小明", 1], ["姓名: 李大華 電話：23456789", 2], ["薪資 51234 元", 3]], ["王小明", "李大華", "23456789", "51234"]),
    ([["姓名", "量"], ["王小明", 1], ["李大華", 2], [], [None, "王小明", "李大華"], ["一月", 3, 4]], ["王小明", "李大華"]),
    ([["品項", "量"], ["茶", '=SUMIF(A2:A3,"王小明",B3:B3)'], ["咖啡", 2]], ["王小明"])])
def test_personal_data_in_other_layouts_is_hidden(tmp_path, lines, gone):
    said = everything(calculated(tmp_path, lines, lambda at: 1))
    assert [text for text in gone if text in said] == []


@pytest.mark.parametrize("header", ["月薪", "底薪", "工資", "獎金", "Wage", "住址", "統一編號", "SSN", "IBAN", "Birth date", "病歷號碼", "聯絡方式", "行動", "Full Name", "申請人"])
def test_more_headers_are_personal(tmp_path, header):
    data, _ = workbook.read_workbook(saved(tmp_path, rows([header, "量", "價"], ["Q7731X", 1, 5], ["Z8842Y", 2, 6])))
    assert hidden_in(data) == {(1, 0), (2, 0)}


def test_a_word_to_hide_is_covered_wherever_it_stands(tmp_path):
    def fill(book, sheet):
        rows(["項目", "量"], ["林志成專案", 1], ["茶", 2])(book, sheet)
        sheet.title = "員工林志成"
        chart = chart_of(openpyxl.chart.BarChart, sheet, 2, 3)
        chart.title = "客戶 林志成 的訂單"
        sheet.add_chart(chart, "D1")
    path = saved(tmp_path, fill)
    assert "林志成" in everything(path) and "林志成" not in everything(path, hide=["林志成"])
    with pytest.raises(workbook.Refused, match="沒這個人"):
        workbook.read_workbook(path, hide=["沒這個人"])


def test_a_header_inside_a_table_hides_the_cells_below_it_when_asked(tmp_path):
    path = saved(tmp_path, rows(["品項", "量", "價"], ["茶", 5, 1], ["咖啡", 6, 2], ["姓名", 2025, 2026], ["王小明", 1, 2], ["李大華", 3, 4]))
    assert "王小明" in everything(path)
    said = everything(path, hide=["姓名"])
    assert "王小明" not in said and "李大華" not in said and "咖啡" in said


def test_a_value_the_file_shows_as_nothing_is_not_told(tmp_path):
    def fill(book, sheet):
        rows(["項目", "量"], ["暗號七七七", 98765], ["茶", 2])(book, sheet)
        for cell in sheet[2]:
            cell.number_format, cell.fill = ";;;", openpyxl.styles.PatternFill("solid", "FFFF00")
    said = everything(saved(tmp_path, fill))
    assert "暗號" not in said and "98765" not in said


@pytest.mark.parametrize("ours, theirs, matched", [
    ([20260101000021 + n for n in range(5)], [20260101000001 + n for n in range(5)], None), ([20260101000005 - n for n in range(5)], [20260101000001 + n for n in range(5)], 5),
    (["1234567890123451", "1234567890123452", "1234567890123453"], ["1234567890123454", "1234567890123455", "1234567890123456"], None), ([.1 + .2, 1.5, 2.25], [.3, 1.5, 2.25], 3)])
def test_only_equal_numbers_match(tmp_path, ours, theirs, matched):
    source = saved(tmp_path, rows(["單"], *([n] for n in theirs))).rename(tmp_path / "source.xlsx")
    data, _ = workbook.read_workbook(saved(tmp_path, rows(["單"], *([n] for n in ours))), sources=[source])
    assert [move["matched"] for move in data["moves"]] == ([matched] if matched else [])
    for cell in data["cells"]:
        if "src" in cell and cell["r"] and "text" in cell:
            assert data["sources"][0]["cells"][cell["src"][1]]["text"] == cell["text"]


def test_rows_with_nothing_but_borders_are_not_counted(tmp_path):
    def fill(book, sheet):
        rows(["項目", "量"], ["茶", 2])(book, sheet)
        for r in range(1, 41):
            sheet.cell(r, 1).border = openpyxl.styles.Border(bottom=openpyxl.styles.Side("thin"))
    data, notes = workbook.read_workbook(saved(tmp_path, fill))
    assert (data["total"]["rows"], data["total"]["cols"]) == (2, 2) and not any("共" in note for note in notes)


@pytest.mark.parametrize("font, told", [("Arial", "Arial"), ('A"; x', "A; x"), ("王小明 0912-345-678", "")])
def test_a_font_name_tells_nothing_private_and_cannot_break_out(tmp_path, font, told):
    def fill(_, sheet):
        sheet["A1"] = "字"
        sheet["A1"].font = openpyxl.styles.Font(name=font)
    data, *_ = workbook.read_workbook(saved(tmp_path, fill))
    fonts = {style["font"] for style in data["styles"]}
    assert told in fonts and (font == told or font not in fonts)
