# Workbook: analyse an Excel file

A whole crew of pointers analyses the user's file in a spreadsheet window at once. Each is somebody with one job and carries its name: some join the tables and carry one column each, others write formulas, fill, sum, dress the sheet or place charts, while the rest look at figures of finished columns, trace and check formulas, and compare joined values with their source. The raw table is there from the start. Steps overlap as far as the file allows; each takes whole columns, rows or tables, and stands in a list beside the sheet with its shape before and after (24 列 × 6 欄 → 24 列 × 9 欄).

1. **Collect the files**: the finished `.xlsx`, and the files it was made from when the user has them (`.xlsx` or `.csv`, up to four). With sources, their tables come in and join on the real key; without, the show starts from the values already in the sheet. When the user named none, build without asking and say at the hand-over what sources would add. Done when you hold the paths.
2. **Build the page**:

   ```bash
   python "<skill>/scripts/excel.py" "<finished.xlsx>" --from "<source>" "<source>" --style <tech|cozy>
   ```

   `tech` is 「一份報表的誕生」, `cozy` 「貓咪的報表工作室」. `--sheet <name>` picks another sheet than the one the file opens on. Example: `examples/excel/report.xlsx` from `source-orders.xlsx` and `source-goods.xlsx`; `budget.xlsx` stands alone.
3. **Mind what is readable.** Names, phones, addresses, account numbers, pay and the like are blurred by their header and by their shape, with the results that would give them away. `--hide` blurs more, by a header (its column) or by a word (「林志成」, wherever it stands: cells, chart titles, sheet name); `--show <header>` uncovers a column the user says is harmless. The page holds the readable cells of the file.

A workbook written by a program often holds formulas without their results, and is refused: ask the user to open it in Excel and save it once, or do so with LibreOffice when it is installed.

Then go on with step 4 of SKILL.md.

## What is real

Real: every value, formula, colour, chart and count, which source column went where, the key the tables join on, each step with its shapes, and every figure the crew calls out (count, blanks, smallest, largest, sum, average), all proved or worked out from the files; no figure is told of a blurred column, and a column is summed up only where the page holds all its rows. Acted: the pointers, their jobs, the buttons they press, and the order and speed of the steps. A long or wide file is shown by its first rows and columns, while the counts cover the whole sheet.
