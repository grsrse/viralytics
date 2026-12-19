"""
Warm-up, крок 1. Кількість клітин.

Використовується рівно одна колонка -- `Nuclei Nuclei Count wv1` (кількість
ядер у лунці). Інші ознаки не залучаються, нічого не вилучається: крок
описовий і потрібен, щоб оцінити, скільки клітин лишилося в кожній умові.

Для кожної з 13 умов (по чотири лунки-реплікати) рахуємо:
  * середню кількість клітин;
  * коефіцієнт варіації (CV) по цих чотирьох лунках;
  * % від DMSO.

Домовленості, зафіксовані для всієї команди:
  * CV = 100 * std / mean, де std -- ВИБІРКОВЕ відхилення (ddof=1).
    На вибірці з 4 лунок різниця з ddof=0 помітна (множник ~1.15),
    тому варіант має бути однаковий у всіх.
  * CV цього кроку рахується по лунках однієї умови для кількості клітин.
    Не плутати з CV кроку 2, який рахується по контрольних лунках
    окремо для кожної ознаки.

Модуль-бібліотека: самостійно нічого не пише. Таблицю з цих чисел
збирає warmup_workbook.py на аркуші "Підсумок".
"""

import pandas as pd

from common import CELL_COUNT, CONDITION_ORDER, CONTROL

#: Межа, нижче якої вибірка вцілілих клітин перестає бути репрезентативною.
#: У таблицю не виводиться: колонку з прапорцем легко прочитати як привід
#: вилучити умову, а завдання вимагає протилежного -- лунки не виключати.
#: Значення лишається тут, щоб скрипт міг назвати такі умови в консолі.
LOW_COUNT_THRESHOLD = 400


def compute_cell_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Рахує статистику кількості клітин по умовах."""
    grouped = df.groupby("condition")[CELL_COUNT]

    table = pd.DataFrame(
        {
            "n_wells": grouped.size(),
            "mean_cell_count": grouped.mean(),
            "sd_cell_count": grouped.std(ddof=1),
        }
    )
    table["cv_percent"] = 100 * table["sd_cell_count"] / table["mean_cell_count"]
    table["pct_of_dmso"] = 100 * table["mean_cell_count"] / table.loc[CONTROL, "mean_cell_count"]

    # Описова позначка, а не фільтр: лунки з малою кількістю клітин
    # НЕ видаляються -- це біологічний результат, а не дефект.
    table["low_count_flag"] = table["mean_cell_count"] < LOW_COUNT_THRESHOLD

    return table.loc[CONDITION_ORDER].round(
        {"mean_cell_count": 1, "sd_cell_count": 1, "cv_percent": 1, "pct_of_dmso": 1}
    )
