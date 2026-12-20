"""
Два діагностичні графіки до основного завдання.

  fig_cells_vs_rms.png     сила ефекту проти кількості клітин -- де відповідь
                           переходить у токсичність
  fig_channel_share.png    частка кожного каналу в сумі z^2 -- які структури
                           зумовлюють зміни

Запуск:  python src/viz_checks.py
Вихід:   results/fig_*.png
"""

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

from common import CELL_COUNT, CONDITION_ORDER, CONTROL, RESULTS_DIR, load_selected_data

#: Речовина -- відтінок, доза -- розмір маркера. Усі пари проходять перевірку
#: на дальтонізм (найгірша dE 10,3 за дейтеранопії при порозі 8).
COMPOUND_COLOR = {"Piperine": "#cf4520", "Cmpd 1": "#0b8a6a",
                  "Cmpd 2": "#3a5fd0", "Cmpd 3": "#a1248f"}
DOSE_SIZE = {"EC20": 70, "EC50": 115, "EC90": 170}
#: Орієнтир на графіку: сила ефекту 8 одиниць.
RMS_LINE = 8
CHANNELS = ["wv1", "wv2", "wv3", "wv4", "wv5"]
CHANNEL_COLOR = {"wv1": "#257de0", "wv2": "#f47230", "wv3": "#00b894",
                 "wv4": "#f2a600", "wv5": "#ee7fac"}
STRUCTURE = {"wv1": "ядро", "wv2": "ЕР", "wv3": "РНК", "wv4": "AGP", "wv5": "мітохондрії"}

TEXT, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT,
    "text.color": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def measure():
    """Рахує все, що потрібно обом графікам, за один прохід по даних."""
    df, features = load_selected_data()
    x = df[features].to_numpy(float)
    cond = df["condition"].to_numpy()
    ref = cond == CONTROL
    z = (x - x[ref].mean(axis=0)) / x[ref].std(axis=0, ddof=1)

    treated = [c for c in CONDITION_ORDER if c != CONTROL]
    profiles = np.array([np.median(z[cond == g], axis=0) for g in treated])
    rms = np.sqrt((profiles ** 2).mean(axis=1))

    counts = df.groupby("condition", observed=True)[CELL_COUNT].mean()
    share = 100 * counts / counts[CONTROL]

    channel = np.array([f.rsplit(" ", 1)[-1] for f in features])
    energy = np.array([[(p[channel == c] ** 2).sum() for c in CHANNELS] for p in profiles])
    channel_share = 100 * energy / energy.sum(axis=1, keepdims=True)
    feature_share = 100 * np.array([(channel == c).sum() for c in CHANNELS]) / len(features)

    return dict(labels=treated, rms=rms, cells=share,
                channel_share=channel_share, feature_share=feature_share,
                dmso_cells=100.0, dmso_rms=float(np.sqrt((np.median(z[ref], axis=0) ** 2).mean())))


def tidy(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(labelsize=8)


def figure_cells(d):
    """Сила ефекту проти кількості клітин: де фенотип, а де вже токсичність."""
    fig, ax = plt.subplots(figsize=(9.6, 6.6))
    ax.axvspan(0, 50, color="#fbf0ec", zorder=0)
    ax.text(3, 18.4, "менше половини клітин", fontsize=8, color="#a8614c", style="italic")
    ax.axhline(RMS_LINE, color="#c0201f", lw=1.3, ls=(0, (5, 4)), zorder=1)
    ax.text(124, RMS_LINE + 0.22, f"RMS = {RMS_LINE}", fontsize=8, color="#c0201f",
            ha="right", va="bottom")

    position = {name: (cells, rms) for name, cells, rms
                in zip(d["labels"], d["cells"][d["labels"]], d["rms"])}
    for compound, colour in COMPOUND_COLOR.items():
        path = np.array([position[f"{compound} {k}"] for k in DOSE_SIZE])
        ax.plot(path[:, 0], path[:, 1], color=colour, lw=1.3, alpha=0.35, zorder=2)

    ax.scatter(d["dmso_cells"], d["dmso_rms"], s=110, marker="s", color="#6f7681",
               edgecolor="white", linewidth=1.8, zorder=3)
    ax.annotate("DMSO", (d["dmso_cells"], d["dmso_rms"]), textcoords="offset points",
                xytext=(10, -3), fontsize=8.2, color=MUTED)

    for name, (cells, rms) in position.items():
        compound, dose = name.rsplit(" ", 1)
        ax.scatter(cells, rms, s=DOSE_SIZE[dose], color=COMPOUND_COLOR[compound],
                   edgecolor="white", linewidth=1.8, zorder=3)
        ax.annotate(name, (cells, rms), textcoords="offset points",
                    xytext=(5 + DOSE_SIZE[dose] ** 0.5, -3), fontsize=8.2, color=TEXT)

    ax.set_xlim(0, 125)
    ax.set_ylim(0, 19.6)
    ax.set_xlabel("Клітин, % від DMSO", fontsize=9)
    ax.set_ylabel("Сила ефекту, RMS по 108 ознаках", fontsize=9)
    ax.set_title("Найбільший зсув профілю дає речовина, де вижила восьма частина клітин",
                 fontsize=12, fontweight="bold", loc="left", pad=14)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    tidy(ax)

    compounds = [plt.Line2D([], [], marker="o", ls="", color=c, markeredgecolor="white",
                            markersize=9, label=k) for k, c in COMPOUND_COLOR.items()]
    doses = [plt.Line2D([], [], marker="o", ls="", color="#9c9c9c", markeredgecolor="white",
                        markersize=(s / 11) ** 0.75 + 3.4, label=k) for k, s in DOSE_SIZE.items()]
    first = ax.legend(handles=compounds, loc="upper right", bbox_to_anchor=(1.0, 1.0),
                      frameon=False, fontsize=8.5, title="Речовина", title_fontsize=8.5)
    ax.add_artist(first)
    ax.legend(handles=doses, loc="upper right", bbox_to_anchor=(0.80, 1.0), frameon=False,
              fontsize=8.5, title="Концентрація", title_fontsize=8.5, labelspacing=0.75)

    out = RESULTS_DIR / "fig_cells_vs_rms.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def figure_channels(d):
    """Частка каналу в сумі z^2, з опорним рядком «скільки там ознак»."""
    rows = list(reversed(d["labels"]))
    values = d["channel_share"][::-1]
    fig, ax = plt.subplots(figsize=(11.4, 7.2))

    def bar(y, parts, height):
        left = 0.0
        for k, c in enumerate(CHANNELS):
            width = parts[k]
            ax.barh(y, width - 0.35, left=left, height=height,
                    color=CHANNEL_COLOR[c], edgecolor="none")
            if width >= 7:
                ax.text(left + width / 2, y, f"{width:.0f}", ha="center", va="center",
                        fontsize=7.6, color="white", fontweight="bold")
            left += width

    for i, parts in enumerate(values):
        bar(i, parts, 0.68)
    bar(len(rows) + 0.4, d["feature_share"], 0.5)

    ax.set_yticks(list(range(len(rows))) + [len(rows) + 0.4],
                  rows + ["частка ознак у наборі"], fontsize=8.5)
    for tick in ax.get_yticklabels()[-1:]:
        tick.set_color(MUTED)
        tick.set_style("italic")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Частка каналу в сумі z², %", fontsize=9)
    ax.set_title("Речовини схожі за силою відповіді, але чіпають різні структури",
                 fontsize=12, fontweight="bold", loc="left", pad=22)
    ax.text(0, 1.03, "Верхній рядок — скільки ознак кожен канал дає в наборі зі 108. "
            "Відхилення від нього і є внеском структури.",
            transform=ax.transAxes, fontsize=8.5, color=MUTED)
    tidy(ax)
    ax.tick_params(axis="y", length=0)
    for side in ("left",):
        ax.spines[side].set_visible(False)

    handles = [plt.Line2D([], [], marker="s", ls="", color=CHANNEL_COLOR[c],
                          markersize=9, label=f"{c} · {STRUCTURE[c]}") for c in CHANNELS]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.145),
              ncol=5, frameon=False, fontsize=8.5)

    out = RESULTS_DIR / "fig_channel_share.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    d = measure()
    RESULTS_DIR.mkdir(exist_ok=True)
    for path in (figure_cells(d), figure_channels(d)):
        print(f"Збережено: {path}")


if __name__ == "__main__":
    main()
