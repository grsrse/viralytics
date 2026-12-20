"""
Три візуалізації профілів для основного завдання.

  fig_heatmap.png      теплова карта 13 x 108, ознаки згруповані за каналами
  fig_pca.png          дві карти речовин: на сирих z і з рівною вагою ознак
  fig_similarity.png   кореляції між 12 профілями -- чи відрізняються речовини

Кольори на PCA -- як у fig_cells_vs_rms: речовина -- відтінок, доза -- розмір
кружка. Палітра Excel-книг тут не годиться: рожевий Cmpd 2 і зелений Cmpd 1
за дейтеранопії зливаються (dE 2,7).

Запуск:  python src/viz_main_task.py
Вихід:   results/fig_*.png
"""

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from sklearn.decomposition import PCA

from common import CONDITION_ORDER, CONTROL, RESULTS_DIR, load_selected_data
from viz_checks import COMPOUND_COLOR, DOSE_SIZE

#: Розбіжна пара для z та кореляцій: теплий/холодний полюс, сірий посередині.
DIVERGING = LinearSegmentedColormap.from_list(
    "blue_red", ["#1757ac", "#84b9f3", "#efefef", "#f08a8a", "#c0201f"]
)
#: Один відтінок для величини без полярності (кореляції тут усі невід'ємні).
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"]
)
COMPOUNDS = ["Piperine", "Cmpd 1", "Cmpd 2", "Cmpd 3"]
DOSES = ["EC20", "EC50", "EC90"]
CHANNELS = ["wv1", "wv2", "wv3", "wv4", "wv5"]
STRUCTURE = {"wv1": "ядро", "wv2": "ЕР", "wv3": "РНК", "wv4": "AGP", "wv5": "мітохондрії"}

TEXT = "#191919"
MUTED = "#666666"
GRID = "#e4e4e4"
HEAT_LIMIT = 25.0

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


def build_profiles():
    """Повертає (назви речовин із дозами, профілі 13 x 108, назви ознак)."""
    df, features = load_selected_data()
    x = df[features].to_numpy(float)
    cond = df["condition"].to_numpy()
    ref = cond == CONTROL
    z = (x - x[ref].mean(axis=0)) / x[ref].std(axis=0, ddof=1)
    profiles = np.array([np.median(z[cond == g], axis=0) for g in CONDITION_ORDER])
    return CONDITION_ORDER, profiles, features


def draw_pca(ax, coords, labels, share, title):
    """Хмара з 13 точок: колір -- речовина, розмір -- доза, лінія веде EC20 -> EC50 -> EC90."""
    index = {name: i for i, name in enumerate(labels)}
    ax.axhline(0, color=GRID, lw=0.8, zorder=0)
    ax.axvline(0, color=GRID, lw=0.8, zorder=0)
    for compound, colour in COMPOUND_COLOR.items():
        path = np.array([coords[index[f"{compound} {d}"]] for d in DOSES])
        ax.plot(path[:, 0], path[:, 1], color=colour, lw=1.3, alpha=0.35, zorder=1)
        ax.annotate(compound, path[-1], textcoords="offset points", xytext=(9, 5),
                    fontsize=8.5, fontweight="bold", color=colour, zorder=4)
    for name in labels:
        p = coords[index[name]]
        if name == CONTROL:
            ax.scatter(*p, s=110, marker="s", color="#6f7681", edgecolor="white",
                       linewidth=1.8, zorder=3)
            continue
        compound, dose = name.rsplit(" ", 1)
        ax.scatter(*p, s=DOSE_SIZE[dose], color=COMPOUND_COLOR[compound],
                   edgecolor="white", linewidth=1.8, zorder=3)
    ax.annotate("DMSO", coords[index[CONTROL]], textcoords="offset points",
                xytext=(7, -11), fontsize=8, color=MUTED, zorder=4)
    ax.set_title(title, fontsize=11.5, fontweight="bold", loc="left", pad=10)
    ax.set_xlabel(f"PC1 · {100 * share[0]:.0f} %", fontsize=9)
    ax.set_ylabel(f"PC2 · {100 * share[1]:.0f} %", fontsize=9)
    ax.tick_params(labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def draw_correlation(ax, matrix, labels):
    """12 x 12: наскільки профілі речовин схожі між собою."""
    short = [n.replace("Piperine", "Pip").replace("Cmpd ", "C") for n in labels]
    shown = np.ma.masked_array(matrix, mask=np.eye(len(labels), dtype=bool))
    im = ax.imshow(shown, cmap=SEQUENTIAL, vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), short, rotation=90, fontsize=8.5)
    ax.set_yticks(range(len(labels)), short, fontsize=8.5)
    for i in range(len(labels)):
        for j in range(len(labels)):
            if i == j:
                continue
            ax.text(j, i, f"{matrix[i, j]:.2f}".lstrip("0"), ha="center", va="center",
                    fontsize=7.4, color="white" if matrix[i, j] > 0.62 else TEXT)
    for k in (2.5, 5.5, 8.5):
        ax.axhline(k, color="white", lw=2)
        ax.axvline(k, color="white", lw=2)
    ax.set_title("Наскільки профілі речовин схожі один на одного", fontsize=12.5,
                 fontweight="bold", loc="left", pad=16)
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03).ax.tick_params(labelsize=8)


def draw_heatmap(ax, profiles, labels, features):
    """13 x 108: що саме зрушилося, з ознаками, згрупованими за каналами."""
    channel = np.array([f.rsplit(" ", 1)[-1] for f in features])
    order = np.concatenate([np.flatnonzero(channel == c) for c in CHANNELS])
    im = ax.imshow(profiles[:, order], aspect="auto", cmap=DIVERGING,
                   norm=TwoSlopeNorm(0, -HEAT_LIMIT, HEAT_LIMIT))
    ax.set_yticks(range(len(labels)), labels, fontsize=8.5)
    edge = 0
    for c in CHANNELS:
        width = int((channel == c).sum())
        middle = edge + width / 2 - 0.5
        ax.text(middle, -1.0, f"{c} · {STRUCTURE[c]}", ha="center", fontsize=9,
                color=TEXT, fontweight="bold")
        ax.text(middle, len(labels) - 0.2, f"ознак: {width}", ha="center", va="top",
                fontsize=8, color=MUTED)
        edge += width
        if c != CHANNELS[-1]:
            ax.axvline(edge - 0.5, color="white", lw=2.5)
    ax.set_xticks([])
    ax.set_title("Що саме зрушилося під дією кожної речовини", fontsize=12.5,
                 fontweight="bold", loc="left", pad=24)
    bar = plt.colorbar(im, ax=ax, fraction=0.02, pad=0.012, extend="both")
    bar.set_label(f"z (обрізано на ±{HEAT_LIMIT:.0f})", fontsize=8.5)
    bar.ax.tick_params(labelsize=8)


def pca_legend(fig, anchor):
    """Легенда як на fig_cells_vs_rms: речовини кольором, концентрації розміром."""
    compounds = [plt.Line2D([], [], marker="o", ls="", color=c, markeredgecolor="white",
                            markersize=9, label=k) for k, c in COMPOUND_COLOR.items()]
    doses = [plt.Line2D([], [], marker="o", ls="", color="#9c9c9c", markeredgecolor="white",
                        markersize=(s / 11) ** 0.75 + 3.4, label=k) for k, s in DOSE_SIZE.items()]
    dmso = [plt.Line2D([], [], marker="s", ls="", color="#6f7681", markeredgecolor="white",
                       markersize=8, label="DMSO")]
    fig.legend(handles=compounds + doses + dmso, loc="upper right", bbox_to_anchor=anchor,
               ncol=8, frameon=False, fontsize=9, handletextpad=0.3, columnspacing=1.1)


def figure_heatmap(labels, profiles, features):
    fig, ax = plt.subplots(figsize=(15.4, 6.0))
    draw_heatmap(ax, profiles, labels, features)
    out = RESULTS_DIR / "fig_heatmap.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def figure_pca(labels, profiles, raw, equal, scaled):
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 6.2))
    fig.subplots_adjust(top=0.88, wspace=0.22)
    draw_pca(axes[0], raw.transform(profiles), labels, raw.explained_variance_ratio_,
             "A · сирі z")
    draw_pca(axes[1], equal.transform(scaled), labels, equal.explained_variance_ratio_,
             "B · кожна ознака важить однаково")
    pca_legend(fig, (0.985, 0.995))
    out = RESULTS_DIR / "fig_pca.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def figure_similarity(treated, corr):
    fig, ax = plt.subplots(figsize=(8.8, 7.4))
    draw_correlation(ax, corr, treated)
    out = RESULTS_DIR / "fig_similarity.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    labels, profiles, features = build_profiles()
    treated = [n for n in labels if n != CONTROL]
    rows = np.array([labels.index(n) for n in treated])

    scaled = (profiles - profiles.mean(axis=0)) / profiles.std(axis=0, ddof=1)
    raw = PCA(n_components=2).fit(profiles)
    equal = PCA(n_components=2).fit(scaled)
    corr = np.corrcoef(profiles[rows])

    spread = profiles.var(axis=0)
    top5 = 100 * np.sort(spread)[-5:].sum() / spread.sum()

    RESULTS_DIR.mkdir(exist_ok=True)
    for path in (figure_heatmap(labels, profiles, features),
                 figure_pca(labels, profiles, raw, equal, scaled),
                 figure_similarity(treated, corr)):
        print(f"Збережено: {path}")

    off = corr[np.triu_indices(len(treated), 1)]
    i, j = np.unravel_index(np.argmax(corr - np.eye(len(treated))), corr.shape)
    print(f"П'ять найрозкиданіших ознак: {top5:.0f} % дисперсії")
    print(f"PC1: сирі {100 * raw.explained_variance_ratio_[0]:.0f} %, "
          f"рівна вага {100 * equal.explained_variance_ratio_[0]:.0f} %")
    print(f"Кореляція між профілями: медіана {np.median(off):.2f}, "
          f"максимум {corr[i, j]:.2f} — {treated[i]} / {treated[j]}")


if __name__ == "__main__":
    main()
