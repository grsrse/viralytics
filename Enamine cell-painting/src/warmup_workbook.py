"""
Warm-up, підсумкова книга.

Збирає весь результат в один файл Excel на п'яти аркушах:

    1. "Підсумок"          -- фінальна таблиця на 13 умов (кроки 1, 5, 6)
    2. "4T1 · 238 ознак"   -- сирі дані як є, до відбору ознак
    3. "4T1 · 108 ознак"   -- те саме після кроку 2
    4. "Легенда"           -- розшифровка каналів і кольорів
    5. "Крок 3 · z"        -- 52 лунки × 108 ознак, нормалізовані значення
    6. "Крок 4 · профілі"  -- 13 умов × 108 ознак, медіани по реплікатах

Аркуші будуються тими самими функціями, що й окремі файли, тож
розбіжностей між ними бути не може.

Порядок аркушів відповідає тому, як таблицю читають: спершу висновок,
далі -- звідки він узявся.

Запуск:  python src/warmup_workbook.py
Вихід:   results/warmup_4T1_final.xlsx
"""

from openpyxl import Workbook

from common import (
    CONDITION_ORDER,
    RESULTS_DIR,
    feature_columns,
    load_main_data,
    load_selected_data,
)
from make_colored_xlsx import build_data_sheet, build_legend_sheet
from step3_4_profiles import condition_profiles, fill_matrix, sort_by_condition, zscore_wells
from warmup_table import build_table, fill_summary


def build_workbook() -> Workbook:
    """Збирає книгу з трьох аркушів."""
    df, features = load_selected_data()
    ordered = sort_by_condition(df)

    raw_df = load_main_data()
    raw_features = feature_columns(raw_df)
    raw_ordered = sort_by_condition(raw_df)
    z = zscore_wells(ordered, features)
    profiles = condition_profiles(z, features)
    table, n_features = build_table()

    if n_features != len(features):
        raise ValueError(f"Розбіжність у кількості ознак: {n_features} проти {len(features)}")

    wb = Workbook()

    summary = wb.active
    summary.title = "Підсумок"
    fill_summary(summary, table, n_features)

    before = wb.create_sheet(f"4T1 · {len(raw_features)} ознак")
    build_data_sheet(before, raw_ordered, raw_features)

    after = wb.create_sheet(f"4T1 · {len(features)} ознак")
    build_data_sheet(after, ordered, features)

    build_legend_sheet(wb.create_sheet("Легенда"), ordered, features, raw_features)

    wells = wb.create_sheet("Крок 3 · z по лунках")
    fill_matrix(
        wells,
        z.set_index("well")[features],
        features,
        label_column="Лунка",
        labels=list(z["well"]),
        conditions=list(z["condition"]),
    )

    matrix = wb.create_sheet("Крок 4 · профілі")
    fill_matrix(
        matrix,
        profiles,
        features,
        label_column="",
        labels=CONDITION_ORDER,
        conditions=CONDITION_ORDER,
    )

    return wb, len(z), len(profiles), n_features, len(raw_features)


def main() -> None:
    wb, n_wells, n_conditions, n_features, n_raw = build_workbook()

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / "warmup_4T1_final.xlsx"
    wb.save(out)

    size = {
        "Підсумок": f"{n_conditions} умов × 8 колонок",
        f"4T1 · {n_raw} ознак": f"{n_wells} лунок × {n_raw} ознак (до відбору)",
        f"4T1 · {n_features} ознак": f"{n_wells} лунок × {n_features} ознак (після кроку 2)",
        "Легенда": "канали, об'єкти, кольори умов",
        "Крок 3 · z по лунках": f"{n_wells} лунок × {n_features} ознак",
        "Крок 4 · профілі": f"{n_conditions} умов × {n_features} ознак",
    }
    print("Аркуші:")
    for i, name in enumerate(wb.sheetnames, start=1):
        print(f"  {i}. {name:<22} {size.get(name, '')}")
    print(f"\nЗбережено: {out}")


if __name__ == "__main__":
    main()
