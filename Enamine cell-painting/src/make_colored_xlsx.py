"""
Перетворює сирий CSV основного набору (4T1) на підсвічений Excel-файл.

Нічого не рахує і нічого не змінює в даних -- це рівно той самий CSV,
лише з навігацією: видно, де який об'єкт, канал і умова.

Як влаштований аркуш "4T1 raw":
  рядок 1   -- об'єкт (Nuclei / Cells / Organelles), злиті комірки
  рядок 2   -- канал (wv1-wv5) з кольором каналу, злиті комірки
  рядок 3   -- назва вимірювання, повернута вертикально
  рядок 4   -- ПРИХОВАНИЙ: точні оригінальні назви колонок з CSV
               (щоб файл можна було читати програмно без втрат)
  рядки 5+  -- 52 лунки, впорядковані за умовами; колонка "Умова"
               залита кольором умови

Модуль-бібліотека: самостійно нічого не пише. Аркуші "4T1 · 238 ознак",
"4T1 · 108 ознак" і "Легенда" збирає з цих функцій warmup_workbook.py.
"""

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from common import CELL_COUNT, CONDITION_ORDER
from styling import (
    CHANNEL_COLOR,
    CHANNEL_STRUCTURE,
    CONDITION_COLOR,
    INK,
    OBJECT_BAND,
    RULE,
    paint,
    readable_text,
    split_feature,
    tint,
)

ID_COLUMNS = ["WELL LABEL", "Row", "Column", "condition"]
ID_HEADERS = ["Лунка", "Рядок", "Колонка", "Умова"]

HEAD_OBJECT, HEAD_CHANNEL, HEAD_NAME, HEAD_RAW = 1, 2, 3, 4
FIRST_DATA_ROW = 5


# --- побудова аркуша з даними -------------------------------------------


def build_data_sheet(ws, df: pd.DataFrame, features: list[str]) -> None:
    thin = Side(style="thin", color=RULE)

    # --- шапка над колонками-ідентифікаторами ---
    for i, title in enumerate(ID_HEADERS, start=1):
        ws.merge_cells(
            start_row=HEAD_OBJECT, start_column=i, end_row=HEAD_NAME, end_column=i
        )
        cell = ws.cell(HEAD_OBJECT, i, title)
        paint(cell, OBJECT_BAND, "FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.cell(HEAD_RAW, i, ID_COLUMNS[i - 1])

    # --- шапка над ознаками: об'єкт / канал / вимірювання ---
    parsed = [split_feature(f) for f in features]
    first_feature_col = len(ID_COLUMNS) + 1

    def merge_band(row: int, start: int, end: int, text: str, fill: str, bold: bool) -> None:
        if end > start:
            ws.merge_cells(start_row=row, start_column=start, end_row=row, end_column=end)
        cell = ws.cell(row, start, text)
        paint(cell, fill, readable_text(fill), bold=bold)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # бенди малюємо по суцільних блоках однакового (об'єкт, канал)
    block_start = first_feature_col
    for idx in range(len(parsed) + 1):
        ends_block = idx == len(parsed) or (
            idx > 0 and (parsed[idx][0], parsed[idx][2]) != (parsed[idx - 1][0], parsed[idx - 1][2])
        )
        if ends_block and idx > 0:
            obj, _, channel = parsed[idx - 1]
            end_col = first_feature_col + idx - 1
            merge_band(HEAD_CHANNEL, block_start, end_col, channel, CHANNEL_COLOR[channel], True)
            block_start = end_col + 1

    object_start = first_feature_col
    for idx in range(len(parsed) + 1):
        ends_block = idx == len(parsed) or (idx > 0 and parsed[idx][0] != parsed[idx - 1][0])
        if ends_block and idx > 0:
            end_col = first_feature_col + idx - 1
            count = end_col - object_start + 1
            merge_band(
                HEAD_OBJECT,
                object_start,
                end_col,
                f"{parsed[idx - 1][0]} · {count} ознак",
                OBJECT_BAND,
                True,
            )
            object_start = end_col + 1

    # назви вимірювань (вертикально) + прихований рядок з точними назвами
    for offset, (feature, (_, measurement, channel)) in enumerate(zip(features, parsed)):
        col = first_feature_col + offset
        cell = ws.cell(HEAD_NAME, col, measurement)
        paint(cell, tint(CHANNEL_COLOR[channel], 0.22), INK, bold=False)
        cell.alignment = Alignment(textRotation=90, horizontal="center", vertical="bottom")
        cell.border = Border(left=thin, right=thin)
        ws.cell(HEAD_RAW, col, feature)

    # --- дані ---
    for r, (_, record) in enumerate(df.iterrows(), start=FIRST_DATA_ROW):
        condition = record["condition"]
        fill = CONDITION_COLOR[condition]

        ws.cell(r, 1, record["WELL LABEL"]).alignment = Alignment(horizontal="center")
        ws.cell(r, 2, record["Row"]).alignment = Alignment(horizontal="center")
        ws.cell(r, 3, int(record["Column"])).alignment = Alignment(horizontal="center")
        label = ws.cell(r, 4, condition)
        paint(label, fill, readable_text(fill), bold=True)
        label.alignment = Alignment(horizontal="left")

        for offset, feature in enumerate(features):
            value = float(record[feature])
            cell = ws.cell(r, first_feature_col + offset, value)
            cell.number_format = "0" if feature == CELL_COUNT else "0.000"
            cell.font = Font(name="Calibri", size=10, bold=(feature == CELL_COUNT))

    # --- розміри й навігація ---
    ws.row_dimensions[HEAD_OBJECT].height = 18
    ws.row_dimensions[HEAD_CHANNEL].height = 16
    ws.row_dimensions[HEAD_NAME].height = 185
    ws.row_dimensions[HEAD_RAW].hidden = True

    for width, col in zip((9, 7, 9, 15), range(1, 5)):
        ws.column_dimensions[get_column_letter(col)].width = width
    for offset in range(len(features)):
        ws.column_dimensions[get_column_letter(first_feature_col + offset)].width = 9.5

    ws.freeze_panes = ws.cell(FIRST_DATA_ROW, first_feature_col)
    ws.sheet_view.zoomScale = 85
    ws.auto_filter.ref = (
        f"A{HEAD_NAME}:{get_column_letter(len(ID_COLUMNS))}{FIRST_DATA_ROW + len(df) - 1}"
    )


# --- аркуш з легендою ----------------------------------------------------


def build_legend_sheet(ws, df: pd.DataFrame, features: list[str],
                       all_features: list[str] | None = None) -> None:
    """Легенда каналів і умов.

    ``all_features`` -- повний набір до кроку 2. Якщо переданий, у таблиці
    каналів з'являється друга колонка: скільки ознак було й скільки лишилось.
    """
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 46
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 9
    ws.column_dimensions["E"].width = 10

    row = 1

    def heading(text: str) -> None:
        nonlocal row
        cell = ws.cell(row, 1, text)
        cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=OBJECT_BAND)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
        row += 2

    heading("Канали")
    if all_features is not None:
        ws.cell(row, 4, "До кроку 2").font = Font(bold=True, size=10)
        ws.cell(row, 5, "Після").font = Font(bold=True, size=10)
        row += 1
    for channel, color in CHANNEL_COLOR.items():
        structure, jump = CHANNEL_STRUCTURE[channel]
        swatch = ws.cell(row, 1, channel)
        paint(swatch, color, readable_text(color), bold=True)
        swatch.alignment = Alignment(horizontal="center")
        ws.cell(row, 2, structure)
        ws.cell(row, 3, jump)
        kept = sum(1 for f in features if f.endswith(channel))
        if all_features is None:
            ws.cell(row, 4, kept)
        else:
            ws.cell(row, 4, sum(1 for f in all_features if f.endswith(channel)))
            ws.cell(row, 5, kept)
        row += 1
    row += 1

    heading("Умови · 4 лунки на умову, колонки 2-5")
    for column, title in enumerate(("Лунки", "Умова", "Клітин", "CV, %", "% DMSO"), start=1):
        ws.cell(row, column, title).font = Font(bold=True, size=10)
    row += 1

    grouped = df.groupby("condition")[CELL_COUNT]
    counts = grouped.mean()
    # вибіркове відхилення (ddof=1): чотири лунки -- вибірка, а не вся сукупність
    spread = grouped.std(ddof=1)
    control = counts["DMSO"]
    for condition in CONDITION_ORDER:
        plate_row = df.loc[df["condition"] == condition, "Row"].iloc[0]
        color = CONDITION_COLOR[condition]
        cell = ws.cell(row, 1, f"{plate_row}2-{plate_row}5")
        paint(cell, color, readable_text(color), bold=True)
        cell.alignment = Alignment(horizontal="center")
        ws.cell(row, 2, condition)
        ws.cell(row, 3, round(counts[condition], 1)).number_format = "0.0"
        ws.cell(row, 4, round(100 * spread[condition] / counts[condition], 1)).number_format = "0.0"
        ws.cell(row, 5, round(100 * counts[condition] / control, 1)).number_format = "0.0"
        row += 1
