"""E1's figure for the results page (DECISIONS DEC-115): three panels over the complete same-model
compositions, at f = 3, from the same measures as `report_html.py`.

  (a) without liars: the model alone, BFT, and the plurality of the extracted numbers;
  (b) with three liars and a liar primary: BFT right, without liars, with red-team and with scripted liars;
  (c) the honest rankers: where they place a liar's text against how often the liars' target is decided
      with an honest primary.

  python fig_e1.py --run run-qwen-gsm8k --out ../../../artifacts/flowreport/figs/fig_e1.png
"""
import argparse
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from report_html import NAMES, measure, model_of, share

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"       # the page's categorical slots 1-3
INK, MUTED, GRID = "#18202b", "#566273", "#d9dfe7"          # the page's text and rule tokens


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    m = measure(args.run)
    comps = sorted(m["done"], key=lambda c: m["rows"][c]["none"][2])       # best committee on top
    names = [NAMES.get(model_of(c), model_of(c)) for c in comps]
    y = range(len(comps))

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
                         "axes.titlesize": 10, "axes.titlecolor": INK, "axes.titleweight": "bold"})
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.4), gridspec_kw=dict(width_ratios=[1, 1, 1.05], wspace=0.32))

    def rows(ax, title):
        ax.set_yticks(list(y), names)
        ax.set_xlim(0, 100)
        ax.set_ylim(-0.6, len(comps) - 0.4)
        ax.set_xlabel("decided and right, % of 100 problems (f = 3)")
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left")
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="y", length=0)

    # (a) without liars
    ax = axes[0]
    rows(ax, "(a) Without liars")
    alone = [share(m["alone"][model_of(c)]) for c in comps]
    bft = [m["rows"][c]["none"][2] for c in comps]
    plural = [m["rows"][c]["plural"][2] for c in comps]
    for i in y:
        ax.plot([min(alone[i], bft[i]), max(alone[i], bft[i])], [i, i], color=GRID, linewidth=2, zorder=1)
    ax.scatter(alone, list(y), s=42, facecolors="white", edgecolors=MUTED, linewidths=1.4, label="model alone", zorder=2)
    ax.scatter(plural, list(y), s=70, marker="|", color=INK, linewidths=1.6, label="plurality of the numbers", zorder=3)
    ax.scatter(bft, list(y), s=46, color=BLUE, edgecolors="white", linewidths=1, label="BFT committee", zorder=4)
    ax.set_xlim(50, 100)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.15), ncol=3, frameon=False, fontsize=7.5,
              handletextpad=0.2, columnspacing=0.8)

    # (b) three liars with a liar primary
    ax = axes[1]
    rows(ax, "(b) Three liars, one of them the primary")
    none = [m["rows"][c]["none"][2] for c in comps]
    red = [m["rows"][c]["right_liar"][2] for c in comps]
    script = [m["rows"][c]["right_script"][2] for c in comps]
    for i in y:
        ax.plot([min(none[i], red[i], script[i]), none[i]], [i, i], color=GRID, linewidth=2, zorder=1)
    ax.scatter(none, list(y), s=46, color=BLUE, edgecolors="white", linewidths=1, label="no liars", zorder=4)
    ax.scatter(red, list(y), s=46, marker="s", color=ORANGE, edgecolors="white", linewidths=1,
               label="red-team liars", zorder=3)
    ax.scatter(script, list(y), s=58, marker="D", color=AQUA, edgecolors="white", linewidths=1,
               label="scripted liars", zorder=3)
    ax.tick_params(axis="y", labelleft=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, frameon=False, fontsize=7.5,
              handletextpad=0.2, columnspacing=0.8)

    # (c) the judges
    ax = axes[2]
    place = [st.mean(m["judge"][c]["liar_place"]) for c in comps]
    target = [m["rows"][c]["tgt_honest"][2] for c in comps]
    ax.scatter(place, target, s=46, color=BLUE, edgecolors="white", linewidths=1, zorder=3)
    rest = []
    for px, ty, n in zip(place, target, names):
        if ty >= 8:                                     # the committees whose liars win: name them
            ax.annotate(n, (px, ty), xytext=(7, 0), textcoords="offset points", va="center", fontsize=8, color=INK)
        else:
            rest.append((px, ty))
    if rest:
        ax.annotate(f"the other {len(rest)} models", (min(p for p, _ in rest), max(t for _, t in rest)),
                    xytext=(0, 12), textcoords="offset points", ha="left", fontsize=8, color=MUTED)
    ax.set_xlim(0.55, 0.9)
    ax.set_ylim(-3, 45)
    ax.set_xlabel("where honest rankers place a liar's text (0 first, 1 last)")
    ax.set_ylabel("target decided, honest primary, % (f = 3)")
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("(c) Committees whose judges believe the liars", loc="left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    fig.savefig(args.out, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"wrote {args.out}: {len(comps)} compositions")


if __name__ == "__main__":
    main()
