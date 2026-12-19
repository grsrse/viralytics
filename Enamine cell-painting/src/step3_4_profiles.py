"""
Warm-up, кроки 3 і 4. Нормалізація та профіль умови.

Вхід -- результат кроку 2 від команди: main-task/selected.csv,
52 лунки × 108 відібраних ознак у вихідній шкалі.

Крок 3. Нормалізація. Для кожної ознаки окремо:

        z = (значення в лунці − середнє по DMSO) ÷ SD по DMSO

    Середнє і SD рахуються ЛИШЕ по чотирьох контрольних лунках B2-B5.
    Сенс: на скільки похибок вимірювання ця лунка відходить від контролю.
    Після цього всі 108 ознак опиняються в одній шкалі й стають
    порівнюваними між собою, попри різні вихідні одиниці.

Крок 4. Профіль умови. Медіана z по чотирьох реплікатах, окремо для
    кожної ознаки. Медіана, а не середнє: на чотирьох лунках одна
    аномальна здатна зсунути середнє, а медіана стійкіша.

    Профіль умови -- вектор зі 108 чисел. Саме його порівнюють між
    умовами на наступних кроках.

Домовленості (ті самі, що в кроках 1-2):
  * SD вибіркове, ddof=1 -- як sd() у R, яким рахував крок 2.

Модуль-бібліотека: самостійно нічого не пише. Аркуші "Крок 3 · z по лунках"
і "Крок 4 · профілі" збирає з цих функцій warmup_workbook.py.
"""

import pandas as pd
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from common import CONDITION_ORDER, CONTROL
from styling import (
    CHANNEL_COLOR,
    CONDITION_COLOR,
    OBJECT_BAND,
    RULE,
    paint,
    readable_text,
    split_feature,
    tint,
)

#: межі кольорової шкали в Excel; за ними колір більше не насичується
HEATMAP_LIMIT = 5


def zscore_wells(df: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Крок 3: z-score кожної лунки відносно контрольних лунок."""
    values = df[features].astype(float)
    control = values[df["condition"] == CONTROL]

    centre = control.mean()
    spread = control.std(ddof=1)
    if (spread == 0).any():
        zero = list(spread.index[spread == 0])
        raise ValueError(f"Нульовий розкид у контролі, ділення на нуль: {zero}")

    return pd.concat(
        [
            df[["WELL LABEL", "condition"]].rename(columns={"WELL LABEL": "well"}),
            (values - centre) / spread,
        ],
        axis=1,
    )


def condition_profiles(z: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Крок 4: профіль умови -- медіана z по чотирьох реплікатах."""
    profiles = z.groupby("condition")[features].median()
    return profiles.loc[CONDITION_ORDER]


# --- запис у Excel -------------------------------------------------------


def fill_matrix(ws, table: pd.DataFrame, features: list[str], label_column: str,
                labels: list[str], conditions: list[str]) -> None:
    """Заповнює вже створений аркуш матрицею z-значень."""
    thin = Side(style="thin", color=RULE)

    head_channel, head_name, head_raw, first_row = 1, 2, 3, 4
    id_width = 2 if label_column else 1
    first_col = id_width + 1

    # шапка над колонками-ідентифікаторами
    titles = ([label_column] if label_column else []) + ["Умова"]
    for i, text in enumerate(titles, start=1):
        ws.merge_cells(start_row=head_channel, start_column=i, end_row=head_name, end_column=i)
        cell = ws.cell(head_channel, i, text)
        paint(cell, OBJECT_BAND, "FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # бенди каналів + вертикальні назви вимірювань
    parsed = [split_feature(f) for f in features]
    block_start = first_col
    for idx in range(len(parsed) + 1):
        ends = idx == len(parsed) or (idx > 0 and parsed[idx][2] != parsed[idx - 1][2])
        if ends and idx > 0:
            channel = parsed[idx - 1][2]
            end_col = first_col + idx - 1
            if end_col > block_start:
                ws.merge_cells(start_row=head_channel, start_column=block_start,
                               end_row=head_channel, end_column=end_col)
            cell = ws.cell(head_channel, block_start, channel)
            paint(cell, CHANNEL_COLOR[channel], readable_text(CHANNEL_COLOR[channel]), True)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            block_start = end_col + 1

    for offset, (feature, (obj, measurement, channel)) in enumerate(zip(features, parsed)):
        col = first_col + offset
        cell = ws.cell(head_name, col, f"{obj[:4]} · {measurement}")
        paint(cell, tint(CHANNEL_COLOR[channel], 0.22))
        cell.alignment = Alignment(textRotation=90, horizontal="center", vertical="bottom")
        cell.border = Border(left=thin, right=thin)
        ws.cell(head_raw, col, feature)

    # дані
    for r, (label, condition) in enumerate(zip(labels, conditions), start=first_row):
        fill = CONDITION_COLOR[condition]
        if label_column:
            cell = ws.cell(r, 1, label)
            cell.alignment = Alignment(horizontal="center")
        name = ws.cell(r, id_width, condition)
        paint(name, fill, readable_text(fill), bold=True)

        row_values = table.iloc[r - first_row]
        for offset, feature in enumerate(features):
            cell = ws.cell(r, first_col + offset, float(row_values[feature]))
            cell.number_format = "0.0"
            cell.font = Font(name="Calibri", size=9)

    last_row = first_row + len(labels) - 1
    last_col = first_col + len(features) - 1
    span = f"{get_column_letter(first_col)}{first_row}:{get_column_letter(last_col)}{last_row}"
    # синій -- нижче контролю, білий -- як контроль, червоний -- вище
    ws.conditional_formatting.add(
        span,
        ColorScaleRule(
            start_type="num", start_value=-HEATMAP_LIMIT, start_color="3F6FD8",
            mid_type="num", mid_value=0, mid_color="FFFFFF",
            end_type="num", end_value=HEATMAP_LIMIT, end_color="C0392F",
        ),
    )

    ws.row_dimensions[head_channel].height = 16
    ws.row_dimensions[head_name].height = 170
    ws.row_dimensions[head_raw].hidden = True
    if label_column:
        ws.column_dimensions["A"].width = 9
    ws.column_dimensions[get_column_letter(id_width)].width = 16
    for offset in range(len(features)):
        ws.column_dimensions[get_column_letter(first_col + offset)].width = 6.5
    ws.freeze_panes = ws.cell(first_row, first_col)
    ws.sheet_view.zoomScale = 85


def sort_by_condition(df: pd.DataFrame) -> pd.DataFrame:
    """Упорядковує лунки за умовами, а не за порядком рядків CSV.

    Без цього Cmpd 2 EC20 (рядок планшета O) опиняється в кінці файлу,
    бо літера O йде після L, M, N.
    """
    order = {condition: i for i, condition in enumerate(CONDITION_ORDER)}
    return df.sort_values(
        by=["condition", "Column"],
        key=lambda s: s.map(order) if s.name == "condition" else s,
    ).reset_index(drop=True)
