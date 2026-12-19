"""
Спільні сутності для основного набору (планшет 4T1).

Цей модуль — єдине джерело правди про те, яка лунка до якої умови належить.
Усі скрипти імпортують мапінг звідси і НЕ визначають його в себе локально,
інакше профілі різних учасників стануть непорівнюваними.

Мапінг звірений із двох незалежних джерел:
  1) таблиця в умові завдання (розділ 02, планшет 4T1);
  2) кольори заливки у файлі CP_4T1_main_task_plate_map.xlsx (у лунках карти
     немає тексту — умови закодовані лише кольором, звіреним за легендою).
Обидва джерела збігаються повністю.

Важливо: рядок K на планшеті не використовується, а EC20 для Cmpd 2
винесена в рядок O. Нумерувати рядки підряд від B до N НЕ можна.
"""

from pathlib import Path

import pandas as pd

# --- шляхи ---------------------------------------------------------------

#: Тека cell-painting/ -- на рівень вище за src/.
PROJECT_DIR = Path(__file__).resolve().parent.parent

#: Дані Enamine. У git не входять (.gitignore відсікає data/, *.csv, *.xlsx).
DATA_DIR = PROJECT_DIR / "data"

#: Готові Excel-таблиці -- дві книги, які будують два скрипти-точки входу.
RESULTS_DIR = PROJECT_DIR / "results"

MAIN_DATA = DATA_DIR / "main-task" / "CP_4T1summary_by_well_raw_data_main_task.csv"

#: Результат кроку 2 від команди (реалізація на R: src/step2/step2.R).
#: 52 рядки, 6 службових колонок + 108 відібраних ознак у вихідній шкалі.
#: Звірено з незалежною реалізацією на Python: набір і порядок ознак збігаються.
SELECTED_DATA = DATA_DIR / "main-task" / "selected.csv"

# --- мапінг лунок --------------------------------------------------------

#: рядок планшета -> умова. Лунки кожної умови: колонки 2-5 цього рядка.
CONDITION_BY_ROW = {
    "B": "DMSO",
    "C": "Piperine EC90",
    "D": "Piperine EC50",
    "E": "Piperine EC20",
    "F": "Cmpd 1 EC90",
    "G": "Cmpd 1 EC50",
    "H": "Cmpd 1 EC20",
    "I": "Cmpd 2 EC90",
    "J": "Cmpd 2 EC50",
    "O": "Cmpd 2 EC20",  # <- не K: EC20 для Cmpd 2 винесена в рядок O
    "L": "Cmpd 3 EC90",
    "M": "Cmpd 3 EC50",
    "N": "Cmpd 3 EC20",
}

#: негативний контроль (розчинник)
CONTROL = "DMSO"

#: порядок умов для всіх таблиць і графіків
CONDITION_ORDER = [CONTROL] + [
    f"{compound} {dose}"
    for compound in ("Piperine", "Cmpd 1", "Cmpd 2", "Cmpd 3")
    for dose in ("EC90", "EC50", "EC20")
]

#: службові колонки CSV, які не є ознаками
META_COLUMNS = ["Row", "Column", "WELL LABEL", "Z", "T", "Plate ID"]

#: колонка з кількістю ядер у лунці (крок 1)
CELL_COUNT = "Nuclei Nuclei Count wv1"

#: очікувана кількість технічних реплікатів на умову
N_REPLICATES = 4


def load_main_data() -> pd.DataFrame:
    """Зчитує основний набір і додає колонку ``condition``.

    Повертає DataFrame на 52 рядки (по одному на лунку). Структура даних
    перевіряється одразу: якщо планшет не такий, як описано в умові,
    краще впасти тут, ніж тихо порахувати не те.
    """
    df = pd.read_csv(MAIN_DATA).copy()
    df["condition"] = df["Row"].map(CONDITION_BY_ROW)

    unmapped = df.loc[df["condition"].isna(), "Row"].unique()
    if len(unmapped):
        raise ValueError(f"Невідомі рядки планшета: {sorted(unmapped)}")

    counts = df["condition"].value_counts()
    bad = counts[counts != N_REPLICATES]
    if len(bad):
        raise ValueError(f"Очікували {N_REPLICATES} реплікати на умову, маємо:\n{bad}")

    missing = set(CONDITION_ORDER) - set(df["condition"])
    if missing:
        raise ValueError(f"У даних немає умов: {sorted(missing)}")

    return df


def feature_columns(df: pd.DataFrame) -> list[str]:
    """Повертає назви колонок-ознак (усе, крім службових)."""
    skip = set(META_COLUMNS) | {"condition"}
    return [c for c in df.columns if c not in skip]


def load_selected_data() -> tuple[pd.DataFrame, list[str]]:
    """Зчитує результат кроку 2 і додає колонку ``condition``.

    Повертає (таблиця на 52 лунки, перелік відібраних ознак).

    Значення звіряються з вихідним CSV: файл кроку 2 має містити ті самі
    числа, лише з меншою кількістю колонок. Якщо хтось дорогою перерахував
    або округлив дані, перевірка це покаже.
    """
    df = pd.read_csv(SELECTED_DATA).copy()
    df["condition"] = df["Row"].map(CONDITION_BY_ROW)
    features = feature_columns(df)

    if df["condition"].isna().any():
        raise ValueError("У файлі кроку 2 є нерозпізнані рядки планшета")
    counts = df["condition"].value_counts()
    if (counts != N_REPLICATES).any():
        raise ValueError(f"Очікували по {N_REPLICATES} реплікати на умову:\n{counts}")

    raw = load_main_data().set_index("WELL LABEL")
    check = df.set_index("WELL LABEL")
    missing = [f for f in features if f not in raw.columns]
    if missing:
        raise ValueError(f"Ознак немає у вихідному CSV: {missing[:5]}")
    diff = (check[features] - raw.loc[check.index, features]).abs().to_numpy()
    scale = raw.loc[check.index, features].abs().to_numpy().clip(min=1e-12)
    if (diff / scale > 1e-12).any():
        raise ValueError("Значення у файлі кроку 2 не збігаються з вихідним CSV")

    return df, features
