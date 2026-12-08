"""Visual language of the documentation figures: the dashboard's palette, in light and dark."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE.parent / "docs" / "assets" / "figures"
FIG_WIDTH = 9.2  # inches; all figures share it so they line up on the page
DPI = 200


def _mix(a: str, b: str, share_a: float) -> str:
    """Blend two ``#rrggbb`` colours."""
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(x * share_a + y * (1 - share_a)):02x}" for x, y in zip(ca, cb, strict=True)
    )


@dataclass(frozen=True)
class Theme:
    """Colours mirrored from ``frontend/src/index.css`` (``--chart-*`` tokens)."""

    name: str
    surface: str
    ink: str
    muted: str
    line: str
    primary: str
    baseline: str
    history: str
    chart: tuple[str, ...]  # --chart-1 .. --chart-8
    soft: str  # --chart-muted
    presentation: str

    @property
    def grid(self) -> str:
        return _mix(self.line, self.surface, 0.55)

    @property
    def amber(self) -> str:
        return self.chart[2]

    @property
    def teal(self) -> str:
        return self.chart[3]

    @property
    def blue(self) -> str:
        return self.chart[7]

    @property
    def purple(self) -> str:
        return self.chart[4]

    @property
    def slate(self) -> str:
        return self.chart[1]

    @property
    def green(self) -> str:
        return self.chart[5]

    @property
    def warehouse_colors(self) -> list[str]:
        """Seven series colours; the primary red is reserved for the forecast."""
        c = self.chart
        return [c[1], c[3], c[4], c[5], c[7], c[6], self.presentation]


LIGHT = Theme(
    name="light",
    surface="#ffffff",
    ink="#222222",
    muted="#68717d",
    line="#e0e3e7",
    primary="#e51636",
    baseline="#475569",
    history="#78716c",
    chart=(
        "#e51636",
        "#334155",
        "#d97706",
        "#0f766e",
        "#86198f",
        "#4d7c0f",
        "#78716c",
        "#0369a1",
    ),
    soft="#94a3b8",
    presentation="#8c564b",
)
DARK = Theme(
    name="dark",
    surface="#15191e",
    ink="#e8eaed",
    muted="#9aa3ad",
    line="#2c333b",
    primary="#ff5a6e",
    baseline="#94a3b8",
    history="#a8a29e",
    chart=(
        "#ff5a6e",
        "#cbd5e1",
        "#fbbf24",
        "#2dd4bf",
        "#e879f9",
        "#a3e635",
        "#d6d3d1",
        "#38bdf8",
    ),
    soft="#64748b",
    presentation="#c49c94",
)
THEMES = (LIGHT, DARK)


def register_fonts() -> str:
    """Use the Inter files bundled in ``scripts/fonts`` so output does not depend on the host."""
    for f in (HERE / "fonts").glob("*.ttf"):
        font_manager.fontManager.addfont(str(f))
    return "Inter"


def apply_theme(th: Theme) -> None:
    mpl.rcParams.update(
        {
            "font.family": [register_fonts()],
            "font.size": 8.5,
            "text.color": th.ink,
            "figure.facecolor": th.surface,
            "savefig.facecolor": th.surface,
            "axes.facecolor": th.surface,
            "axes.edgecolor": th.line,
            "axes.labelcolor": th.muted,
            "axes.labelsize": 8.5,
            "axes.linewidth": 0.8,
            "axes.titlesize": 9.5,
            "axes.titleweight": "semibold",
            "axes.titlelocation": "left",
            "axes.titlecolor": th.ink,
            "axes.titlepad": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.prop_cycle": mpl.cycler(color=th.warehouse_colors),
            "xtick.color": th.muted,
            "ytick.color": th.muted,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "xtick.major.pad": 4,
            "ytick.major.pad": 4,
            "axes.grid": False,
            "grid.color": th.grid,
            "grid.linewidth": 0.7,
            "legend.frameon": False,
            "legend.fontsize": 8,
            "legend.labelcolor": th.ink,
            "lines.linewidth": 1.4,
            "lines.solid_capstyle": "round",
            "axes.unicode_minus": True,
            "svg.fonttype": "none",
        }
    )


def style_ax(ax: Axes, th: Theme, grid: str = "y") -> None:
    """Very light horizontal grid only, thin left/bottom axes."""
    ax.set_axisbelow(True)
    ax.grid(False)
    if grid in ("y", "both"):
        ax.grid(axis="y", color=th.grid, linewidth=0.7)
    if grid in ("x", "both"):
        ax.grid(axis="x", color=th.grid, linewidth=0.7)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(th.line)
    ax.tick_params(length=0)


def legend_tl(ax: Axes, th: Theme, **kw: object) -> None:
    """Legend in the top-left corner above the data, like the dashboard's charts."""
    handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return
    opts: dict[str, object] = {"loc": "lower left", "bbox_to_anchor": (0, 1.0), "ncol": 6}
    opts.update(kw)
    ax.legend(handles, labels, borderaxespad=0.2, handlelength=1.6, columnspacing=1.4, **opts)  # type: ignore[arg-type]


def pct_axis(ax: Axes, axis: str = "y", decimals: int = 0, scale: float = 100.0) -> None:
    fmt = FuncFormatter(
        lambda v, _: f"{v * scale:.{decimals}f}%" if decimals else f"{round(v * scale, 1):g}%"
    )
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def thousands_axis(ax: Axes, axis: str = "y", div: float = 1.0, suffix: str = "") -> None:
    fmt = FuncFormatter(lambda v, _: f"{v / div:,.0f}{suffix}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def holiday_lines(ax: Axes, th: Theme, dates: list[object], label: bool = False) -> None:
    """Amber dashed vertical lines, as used for holidays in the dashboard."""
    for i, d in enumerate(dates):
        ax.axvline(
            d,  # type: ignore[arg-type]
            color=th.amber,
            linestyle=(0, (3, 3)),
            linewidth=0.8,
            alpha=0.75,
            zorder=1,
            label="Holiday" if (label and i == 0) else None,
        )


def holiday_handle(th: Theme) -> Line2D:
    return Line2D([], [], color=th.amber, linestyle=(0, (3, 3)), linewidth=0.9, label="Holiday")


def finish(
    fig: Figure,
    th: Theme,
    name: str,
    title: str,
    subtitle: str,
    source: str,
    header_in: float = 0.62,
    footer_in: float = 0.28,
) -> None:
    """Add the header and source line, lay out, quantise and write ``<name>-<theme>.png``."""
    h = fig.get_size_inches()[1]
    fig.tight_layout(rect=(0.0, footer_in / h, 1.0, 1 - header_in / h), h_pad=1.6, w_pad=1.4)
    fig.text(0.012, 1 - 0.16 / h, title, fontsize=12, fontweight="semibold", va="top", ha="left")
    fig.text(0.012, 1 - 0.42 / h, subtitle, fontsize=8.6, color=th.muted, va="top", ha="left")
    fig.text(0.012, 0.10 / h, source, fontsize=7, color=th.muted, va="bottom", ha="left")
    path = OUT_DIR / f"{name}-{th.name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    _quantise(path)


def _quantise(path: Path) -> None:
    """256-colour PNG: indistinguishable for flat-colour charts, 3-4x smaller."""
    img = Image.open(path).convert("RGB")
    q = img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q.save(path, optimize=True)


def make_fig(h: float, **kw: object) -> tuple[Figure, object]:
    return plt.subplots(figsize=(FIG_WIDTH, h), **kw)  # type: ignore[arg-type]


Builder = Callable[[Theme], None]
