"""
Спільна палітра й помічники для оформлення Excel-файлів.

Кольори однакові в усіх вихідних файлах і на оглядовій сторінці:
канал завжди має той самий колір, умова -- свій.
"""

import re

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# --- палітра -------------------------------------------------------------

CHANNEL_COLOR = {
    "wv1": "3F6FD8",  # DNA, ядро
    "wv2": "1F9668",  # ER
    "wv3": "C99212",  # RNA, ядерця
    "wv4": "D2662F",  # AGP, мембрана/Гольджі/актин
    "wv5": "C0392F",  # Mito
}

CHANNEL_STRUCTURE = {
    "wv1": ("Ядро (ДНК)", "DNA"),
    "wv2": ("Ендоплазматичний ретикулум", "ER"),
    "wv3": ("Ядерця та РНК (по ньому сегментовані клітини)", "RNA"),
    "wv4": ("Плазматична мембрана, апарат Гольджі, актин", "AGP"),
    "wv5": ("Мітохондрії", "Mito"),
}

CONDITION_COLOR = {
    "DMSO": "7C8894",
    "Piperine EC90": "8A5A10",
    "Piperine EC50": "C08A2A",
    "Piperine EC20": "E8C47C",
    "Cmpd 1 EC90": "145C3F",
    "Cmpd 1 EC50": "2D9168",
    "Cmpd 1 EC20": "8FCFB2",
    "Cmpd 2 EC90": "7A1733",
    "Cmpd 2 EC50": "BC3F5F",
    "Cmpd 2 EC20": "E59AAD",
    "Cmpd 3 EC90": "3A2C7A",
    "Cmpd 3 EC50": "6657BD",
    "Cmpd 3 EC20": "ABA2E0",
}

OBJECT_BAND = "3C4450"
INK = "16191C"
RULE = "D9D5CE"


# --- помічники -----------------------------------------------------------


def tint(hex_color: str, factor: float) -> str:
    """Освітлює колір, підмішуючи білий (factor=0 -> білий, 1 -> вихідний)."""
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    mix = lambda c: round(255 - (255 - c) * factor)
    return f"{mix(r):02X}{mix(g):02X}{mix(b):02X}"


def readable_text(hex_color: str) -> str:
    """Чорний або білий текст -- залежно від яскравості заливки."""
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return INK if luminance > 150 else "FFFFFF"


def split_feature(name: str) -> tuple[str, str, str]:
    """`Nuclei Entropy wv3` -> ('Nuclei', 'Entropy', 'wv3')."""
    channel_match = re.search(r"wv\d$", name)
    channel = channel_match.group() if channel_match else ""
    body = name[: channel_match.start()].strip() if channel_match else name
    for obj in ("Organelles", "Nuclei", "Cells"):
        if body.startswith(obj):
            return obj, body[len(obj) :].strip(), channel
    return "", body, channel


def paint(cell, fill: str | None = None, color: str | None = None, bold: bool = False) -> None:
    """Заливка + шрифт однією дією."""
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    cell.font = Font(name="Calibri", size=10, bold=bold, color=color or INK)


def write_header(ws, row: int, titles: list[str]) -> None:
    """Темна шапка таблиці."""
    for col, title in enumerate(titles, start=1):
        cell = ws.cell(row, col, title)
        paint(cell, OBJECT_BAND, "FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def set_widths(ws, widths: list[float]) -> None:
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = width
