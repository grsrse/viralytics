"""
Warm-up. Підсумкова таблиця на 13 рядків.

Збирає в один файл результати всіх кроків:

    крок 1  ->  середня кількість клітин, CV, % від DMSO
    крок 2  ->  кількість відібраних ознак (виноска під таблицею)
    крок 5  ->  сила ефекту
    крок 6  ->  відтворюваність і висновок про наявність сигналу

Завдання вимагає саме такий склад стовпців. CV лишено додатково: крок 1
прямо просить його обчислити, і він пояснює, чому деякі умови провалюють
крок 6.

Усі 13 умов присутні, включно з DMSO. Жодна не виключається: мала
кількість клітин і низька відтворюваність є результатом, а не дефектом.

Модуль-бібліотека: самостійно нічого не пише. Аркуш "Підсумок"
у готовій книзі збирає warmup_workbook.py.
"""

import pandas as pd
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Font

from common import CONDITION_ORDER, CONTROL, load_main_data, load_selected_data
from step1_cell_count import compute_cell_counts
from step3_4_profiles import condition_profiles, zscore_wells
from step5_effect_size import effect_size
from step6_reproducibility import REPRODUCIBILITY_THRESHOLD, reproducibility
from styling import (
    CONDITION_COLOR,
    INK,
    paint,
    readable_text,
    set_widths,
    write_header,
)

SIGNAL_FILL = "DCEBE1"
NO_SIGNAL_FILL = "EFEDE9"


def build_table() -> tuple[pd.DataFrame, int]:
    """Рахує всі кроки й повертає (таблиця на 13 рядків, кількість ознак)."""
    raw = load_main_data()
    counts = compute_cell_counts(raw)

    df, features = load_selected_data()
    z = zscore_wells(df, features)
    profiles = condition_profiles(z, features)

    table = pd.DataFrame(index=pd.Index(CONDITION_ORDER, name="condition"))
    table["plate_rows"] = [
        df.loc[df["condition"] == c, "Row"].iloc[0] for c in CONDITION_ORDER
    ]
    table["mean_cell_count"] = counts["mean_cell_count"]
    table["cv_percent"] = counts["cv_percent"]
    table["pct_of_dmso"] = counts["pct_of_dmso"]
    table["effect_size"] = effect_size(profiles)
    table["reproducibility"] = reproducibility(z, features)
    table["has_signal"] = table["reproducibility"] >= REPRODUCIBILITY_THRESHOLD
    return table, len(features)


def fill_summary(ws, table: pd.DataFrame, n_features: int) -> None:
    """Заповнює вже створений аркуш підсумковою таблицею."""
    write_header(
        ws,
        1,
        ["Лунки", "Умова", "Клітин (середнє)", "CV, %", "% від DMSO",
         "Сила ефекту", "Відтворюваність", "Висновок"],
    )

    for row, condition in enumerate(CONDITION_ORDER, start=2):
        record = table.loc[condition]
        fill = CONDITION_COLOR[condition]

        cell = ws.cell(row, 1, f"{record['plate_rows']}2–{record['plate_rows']}5")
        paint(cell, fill, readable_text(fill), bold=True)
        cell.alignment = Alignment(horizontal="center")

        ws.cell(row, 2, condition).font = Font(
            name="Calibri", size=10, bold=(condition == CONTROL)
        )
        ws.cell(row, 3, float(record["mean_cell_count"])).number_format = "0.0"
        ws.cell(row, 4, float(record["cv_percent"])).number_format = "0.0"
        ws.cell(row, 5, float(record["pct_of_dmso"])).number_format = "0.0"
        ws.cell(row, 6, float(record["effect_size"])).number_format = "0.00"
        ws.cell(row, 7, float(record["reproducibility"])).number_format = "0.000"

        if condition == CONTROL:
            verdict, fill_verdict = "контроль", NO_SIGNAL_FILL
        elif record["has_signal"]:
            verdict, fill_verdict = "сигнал є", SIGNAL_FILL
        else:
            verdict, fill_verdict = "сигналу немає", NO_SIGNAL_FILL
        cell = ws.cell(row, 8, verdict)
        paint(cell, fill_verdict, INK, bold=record["has_signal"])
        cell.alignment = Alignment(horizontal="center")

    last = len(CONDITION_ORDER) + 1
    ws.conditional_formatting.add(
        f"E2:E{last}",
        DataBarRule(start_type="num", start_value=0, end_type="num", end_value=110,
                    color="6E8FA8", showValue=True),
    )
    ws.conditional_formatting.add(
        f"F2:F{last}",
        DataBarRule(start_type="num", start_value=0, end_type="num",
                    end_value=float(table["effect_size"].max()),
                    color="8C6BB1", showValue=True),
    )

    # виноски під таблицею
    notes = [
        f"Ознак після відбору на кроці 2: {n_features} зі 238.",
        f"Сигнал: відтворюваність ≥ {REPRODUCIBILITY_THRESHOLD}"
        " (медіана 6 попарних кореляцій Пірсона між z-профілями реплікатів).",
        "Сила ефекту: корінь із середнього квадрата z профілю по всіх ознаках.",
        "DMSO нормалізується сам на себе, тож його сила ефекту й відтворюваність"
        " описують власний шум контролю, а не дію речовини.",
        "Жодну умову не виключено: мала кількість клітин і низька відтворюваність"
        " є результатом, а не дефектом.",
    ]
    for offset, text in enumerate(notes):
        row = last + 2 + offset
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        cell = ws.cell(row, 1, text)
        cell.font = Font(name="Calibri", size=9, italic=True, color="575F68")

    set_widths(ws, [10, 16, 17, 9, 12, 12, 16, 15])
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:H{last}"
