"""
Перетворює сирий CSV бонусного набору (MDA-MB-231) на підсвічений Excel-файл.

Нічого не рахує і не змінює в даних -- лише відбирає робочий діапазон
H14-L17 (20 лунок) і розфарбовує його за умовами з карти планшета.

Мапінг звірений з умовою завдання (розділ 02) і з кольорами заливки
у файлі CP-MDA-MB_231_plate_map.xlsx:
  I15, J15, K15 -> Compound X EC80
  I16, J16, K16 -> Compound X EC50
  I17, J17, K17 -> Compound X EC20
  решта H14-L17 -> DMSO 0.1% (11 лунок)
Лунки поза діапазоном на карті позначені "ignore; not part of the data set".

Аркуші:
  "MDA-MB-231 raw"  -- 20 лунок x 19 ознак, шапка об'єкт / канал / вимірювання
  "Карта планшета"  -- рядки H-L x колонки 14-17, залиті кольором умови
  "Легенда"         -- канали, умови, кількість клітин, примітки

Запуск:  python src/make_bonus_colored_xlsx.py
Вихід:   results/MDA-MB-231_bonus_colored.xlsx
"""

import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from common import DATA_DIR, RESULTS_DIR
from styling import (
    CHANNEL_COLOR,
    CHANNEL_STRUCTURE,
    INK,
    OBJECT_BAND,
    RULE,
    paint,
    readable_text,
    tint,
)

BONUS_DATA = DATA_DIR / "bonus-task" / "CP_MDA_MB_231_summary_by_well_bonus_task.csv"
OUT = RESULTS_DIR / "MDA-MB-231_bonus_colored.xlsx"

META_COLUMNS = ["Row", "Column", "WELL LABEL", "Z", "T", "Plate ID"]
CELL_COUNT = "Nuclei Nuclei Count wv1"

WORK_ROWS = ["H", "I", "J", "K", "L"]
WORK_COLS = [14, 15, 16, 17]

CONTROL = "DMSO"
X_BY_COLUMN = {15: "X EC80", 16: "X EC50", 17: "X EC20"}
X_ROWS = {"I", "J", "K"}
CONDITION_ORDER = [CONTROL, "X EC80", "X EC50", "X EC20"]
EXPECTED_N = {CONTROL: 11, "X EC80": 3, "X EC50": 3, "X EC20": 3}

CONDITION_COLOR = {
    CONTROL: "7C8894",
    "X EC80": "7A1733",
    "X EC50": "BC3F5F",
    "X EC20": "E59AAD",
}

# об'єкти в порядку появи; довші префікси першими
OBJECTS = ("Organelles 1", "Organelles 2", "Organelles", "Nuclei", "Cells")

ID_COLUMNS = ["WELL LABEL", "Row", "Column", "condition"]
ID_HEADERS = ["Лунка", "Рядок", "Колонка", "Умова"]
HEAD_OBJECT, HEAD_CHANNEL, HEAD_NAME, HEAD_RAW = 1, 2, 3, 4
FIRST_DATA_ROW = 5


def condition_of(row: str, col: int) -> str:
    if row in X_ROWS and col in X_BY_COLUMN:
        return X_BY_COLUMN[col]
    return CONTROL


def split_feature(name: str) -> tuple[str, str, str]:
    """`Organelles 1 Area wv3` -> ('Organelles 1', 'Area', 'wv3')."""
    m = re.search(r"wv\d$", name)
    channel = m.group() if m else ""
    body = name[: m.start()].strip() if m else name
    for obj in OBJECTS:
        if body.startswith(obj + " "):
            return obj, body[len(obj):].strip(), channel
    return "", body, channel


def load_bonus() -> tuple[pd.DataFrame, list[str]]:
    df = pd.read_csv(BONUS_DATA)
    df = df[df["Row"].isin(WORK_ROWS) & df["Column"].isin(WORK_COLS)].copy()
    df["condition"] = [condition_of(r, int(c)) for r, c in zip(df["Row"], df["Column"])]

    counts = df["condition"].value_counts().to_dict()
    if counts != EXPECTED_N:
        raise ValueError(f"Неочікуваний склад умов: {counts}")

    features = [c for c in df.columns if c not in META_COLUMNS + ["condition"]]
    if df[features].isna().any().any():
        raise ValueError("У робочому діапазоні є пропущені значення")

    order = {c: i for i, c in enumerate(CONDITION_ORDER)}
    df = df.sort_values(
        by=["condition", "Row", "Column"],
        key=lambda s: s.map(order) if s.name == "condition" else s,
    ).reset_index(drop=True)
    return df, features


def build_data_sheet(ws, df: pd.DataFrame, features: list[str]) -> None:
    thin = Side(style="thin", color=RULE)

    for i, title in enumerate(ID_HEADERS, start=1):
        ws.merge_cells(start_row=HEAD_OBJECT, start_column=i, end_row=HEAD_NAME, end_column=i)
        cell = ws.cell(HEAD_OBJECT, i, title)
        paint(cell, OBJECT_BAND, "FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.cell(HEAD_RAW, i, ID_COLUMNS[i - 1])

    parsed = [split_feature(f) for f in features]
    first = len(ID_COLUMNS) + 1

    def band(row: int, start: int, end: int, text: str, fill: str) -> None:
        if end > start:
            ws.merge_cells(start_row=row, start_column=start, end_row=row, end_column=end)
        cell = ws.cell(row, start, text)
        paint(cell, fill, readable_text(fill), bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    def blocks(key):
        start = 0
        for i in range(1, len(parsed) + 1):
            if i == len(parsed) or key(parsed[i]) != key(parsed[i - 1]):
                yield start, i - 1
                start = i

    for s, e in blocks(lambda p: (p[0], p[2])):
        channel = parsed[s][2]
        band(HEAD_CHANNEL, first + s, first + e, channel, CHANNEL_COLOR[channel])
    for s, e in blocks(lambda p: p[0]):
        band(HEAD_OBJECT, first + s, first + e, f"{parsed[s][0]} · {e - s + 1}", OBJECT_BAND)

    for offset, (feature, (_, measurement, channel)) in enumerate(zip(features, parsed)):
        col = first + offset
        cell = ws.cell(HEAD_NAME, col, measurement)
        paint(cell, tint(CHANNEL_COLOR[channel], 0.22), INK)
        cell.alignment = Alignment(textRotation=90, horizontal="center", vertical="bottom", wrap_text=True)
        cell.border = Border(left=thin, right=thin)
        ws.cell(HEAD_RAW, col, feature)

    for r, (_, rec) in enumerate(df.iterrows(), start=FIRST_DATA_ROW):
        fill = CONDITION_COLOR[rec["condition"]]
        ws.cell(r, 1, rec["WELL LABEL"]).alignment = Alignment(horizontal="center")
        ws.cell(r, 2, rec["Row"]).alignment = Alignment(horizontal="center")
        ws.cell(r, 3, int(rec["Column"])).alignment = Alignment(horizontal="center")
        label = ws.cell(r, 4, rec["condition"])
        paint(label, fill, readable_text(fill), bold=True)
        for offset, feature in enumerate(features):
            cell = ws.cell(r, first + offset, float(rec[feature]))
            cell.number_format = "0" if feature == CELL_COUNT else "0.000"
            cell.font = Font(name="Calibri", size=10, bold=(feature == CELL_COUNT))

    ws.row_dimensions[HEAD_OBJECT].height = 30
    ws.row_dimensions[HEAD_CHANNEL].height = 16
    ws.row_dimensions[HEAD_NAME].height = 150
    ws.row_dimensions[HEAD_RAW].hidden = True
    for width, col in zip((9, 7, 9, 12), range(1, 5)):
        ws.column_dimensions[get_column_letter(col)].width = width
    for offset in range(len(features)):
        ws.column_dimensions[get_column_letter(first + offset)].width = 10
    ws.freeze_panes = ws.cell(FIRST_DATA_ROW, first)
    ws.auto_filter.ref = f"A{HEAD_NAME}:D{FIRST_DATA_ROW + len(df) - 1}"


def build_plate_sheet(ws, df: pd.DataFrame) -> None:
    thin = Side(style="thin", color="FFFFFF")
    ws.cell(1, 1, "Робочий діапазон H14–L17 · у лунці: умова та кількість ядер").font = Font(bold=True)
    for j, col in enumerate(WORK_COLS, start=2):
        c = ws.cell(3, j, col)
        paint(c, OBJECT_BAND, "FFFFFF", bold=True)
        c.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = 14
    ws.column_dimensions["A"].width = 6
    counts = df.set_index(["Row", "Column"])[CELL_COUNT]
    for i, row in enumerate(WORK_ROWS, start=4):
        h = ws.cell(i, 1, row)
        paint(h, OBJECT_BAND, "FFFFFF", bold=True)
        h.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[i].height = 36
        for j, col in enumerate(WORK_COLS, start=2):
            cond = condition_of(row, col)
            fill = CONDITION_COLOR[cond]
            c = ws.cell(i, j, f"{cond}\n{int(counts[(row, col)])}")
            paint(c, fill, readable_text(fill), bold=True)
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = Border(left=thin, right=thin, top=thin, bottom=thin)


def build_legend_sheet(ws, df: pd.DataFrame, features: list[str]) -> None:
    for col, w in zip("ABCDE", (16, 46, 12, 12, 10)):
        ws.column_dimensions[col].width = w
    row = 1

    def heading(text: str) -> None:
        nonlocal row
        c = ws.cell(row, 1, text)
        c.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=OBJECT_BAND)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
        row += 2

    heading("Канали")
    for channel in sorted({split_feature(f)[2] for f in features}):
        structure, jump = CHANNEL_STRUCTURE[channel]
        if channel == "wv3":
            structure = "Ядерця та РНК"
        sw = ws.cell(row, 1, channel)
        paint(sw, CHANNEL_COLOR[channel], readable_text(CHANNEL_COLOR[channel]), bold=True)
        sw.alignment = Alignment(horizontal="center")
        ws.cell(row, 2, structure)
        ws.cell(row, 3, jump)
        ws.cell(row, 4, sum(f.endswith(channel) for f in features))
        row += 1
    row += 1

    heading("Умови")
    for i, t in enumerate(("Лунки", "Умова", "Реплікатів", "Клітин (сер.)", "% DMSO"), start=1):
        ws.cell(row, i, t).font = Font(bold=True, size=10)
    row += 1
    mean = df.groupby("condition")[CELL_COUNT].mean()
    for cond in CONDITION_ORDER:
        wells = df.loc[df["condition"] == cond, "WELL LABEL"].str.replace(" - ", "")
        fill = CONDITION_COLOR[cond]
        c = ws.cell(row, 1, ", ".join(wells) if cond != CONTROL else "решта H14–L17")
        paint(c, fill, readable_text(fill), bold=True)
        ws.cell(row, 2, "DMSO 0.1% (негативний контроль)" if cond == CONTROL else f"Сполука {cond}")
        ws.cell(row, 3, len(wells))
        ws.cell(row, 4, round(mean[cond], 1)).number_format = "0.0"
        ws.cell(row, 5, round(100 * mean[cond] / mean[CONTROL], 1)).number_format = "0.0"
        row += 1


def main() -> None:
    df, features = load_bonus()
    wb = Workbook()
    wb.active.title = "MDA-MB-231 raw"
    build_data_sheet(wb.active, df, features)
    build_plate_sheet(wb.create_sheet("Карта планшета"), df)
    build_legend_sheet(wb.create_sheet("Легенда"), df, features)
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"Лунок: {len(df)}   Ознак: {len(features)}")
    print(df["condition"].value_counts().reindex(CONDITION_ORDER).to_string())
    print(f"Збережено: {OUT}")


if __name__ == "__main__":
    main()
