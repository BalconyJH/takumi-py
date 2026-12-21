#!/usr/bin/env python3
"""Render light and dark README benchmark charts in Astral uv/ty editorial style."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from takumi_py import Renderer

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = REPO_ROOT / ".github" / "assets"

# (scenario, dims, takumi-doc, takumi-html, litehtml, skia-python)
RAW_ROWS: list[tuple[str, str, float, float, float, float]] = [
    ("og_card", "1200x400", 1.43, 1.74, 3.14, 0.93),
    ("image_grid", "1200x800", 1.93, 2.20, 6.14, 0.53),
    ("text_dense", "800x1200", 2.46, 2.77, 13.89, 0.63),
    ("dom_grid", "1200x1000", 3.87, 4.70, 20.66, 0.85),
]

PNG_ROWS: list[tuple[str, str, float, float, float, float]] = [
    ("og_card", "1200x400", 2.74, 3.13, 16.55, 15.56),
    ("image_grid", "1200x800", 3.65, 4.07, 31.37, 28.94),
    ("text_dense", "800x1200", 4.84, 5.04, 42.98, 33.93),
    ("dom_grid", "1200x1000", 6.13, 6.65, 51.75, 37.90),
]

# (scenario, dims, takumi-doc, takumi-html, litehtml) — layout only, no raster
LAYOUT_ROWS: list[tuple[str, str, float, float, float]] = [
    ("og_card", "1200x400", 0.14, 0.36, 0.82),
    ("image_grid", "1200x800", 0.66, 0.83, 4.01),
    ("text_dense", "800x1200", 0.91, 1.19, 7.77),
    ("dom_grid", "1200x1000", 2.40, 2.85, 15.71),
]

THROUGHPUT_GROUPS: list[tuple[str, list[tuple[str, str, float]]]] = [
    (
        "RAW bitmap · 4 threads",
        [
            ("takumi-doc", "doc", 2076.7),
            ("takumi-html", "html", 1609.1),
            ("skia-python", "skia", 1004.3),
            ("litehtml", "lh", 221.0),
        ],
    ),
    (
        "PNG · 4 threads",
        [
            ("takumi-doc", "doc", 828.1),
            ("takumi-html", "html", 773.3),
            ("litehtml", "lh", 126.2),
            ("skia-python", "skia", 62.6),
        ],
    ),
]


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    bg: str
    card: str
    border: str
    fg: str
    fg_sub: str
    fg_muted: str
    track: str
    doc: str
    html: str
    lh: str
    skia: str


LIGHT = Theme(
    name="light",
    bg="#ffffff",
    card="#fafafa",
    border="#e4e4e7",
    fg="#18181b",
    fg_sub="#52525b",
    fg_muted="#71717a",
    track="#f4f4f5",
    doc="#e11d48",  # Takumi primary crimson
    html="#f97316",  # Takumi secondary warm orange
    lh="#64748b",  # Neutral cool slate
    skia="#a1a1aa",  # Muted zinc
)

DARK = Theme(
    name="dark",
    bg="#0d1117",
    card="#161b22",
    border="#30363d",
    fg="#f0f6fc",
    fg_sub="#9ca3af",
    fg_muted="#8b949e",
    track="#21262d",
    doc="#f43f5e",  # Takumi primary crimson (dark-calibrated)
    html="#fb923c",  # Takumi secondary warm orange (dark-calibrated)
    lh="#94a3b8",  # Neutral cool slate
    skia="#52525b",  # Muted zinc
)


def _four_bar_rows(rows: list[tuple[str, str, float, float, float, float]]) -> str:
    max_val = max(max(a, b, c, d) for _, _, a, b, c, d in rows)
    parts: list[str] = []
    for name, dims, doc_v, html_v, lh_v, skia_v in rows:
        series = [
            ("doc", doc_v),
            ("html", html_v),
            ("lh", lh_v),
            ("skia", skia_v),
        ]
        best = min(doc_v, html_v, lh_v, skia_v)
        bars = []
        for cls, val in series:
            w = max(2.2, 100.0 * val / max_val)
            val_cls = "val best" if val == best else "val"
            bars.append(
                f'<div class="bar-line">'
                f'  <div class="track"><div class="fill {cls}" style="width:{w:.1f}%"></div></div>'
                f'  <span class="{val_cls}">{val:.2f} ms</span>'
                f"</div>"
            )
        parts.append(
            f'<div class="row">'
            f'  <div class="row-head"><span class="row-name">{name}</span>'
            f'  <span class="dims">{dims}</span></div>'
            f"  {''.join(bars)}"
            f"</div>"
        )
    return "".join(parts)


def _layout_rows(rows: list[tuple[str, str, float, float, float]]) -> str:
    max_val = max(max(a, b, c) for _, _, a, b, c in rows)
    parts: list[str] = []
    for name, dims, doc_v, html_v, lh_v in rows:
        series = [("doc", doc_v), ("html", html_v), ("lh", lh_v)]
        best = min(doc_v, html_v, lh_v)
        bars = []
        for cls, val in series:
            w = max(2.2, 100.0 * val / max_val)
            val_cls = "val best" if val == best else "val"
            bars.append(
                f'<div class="bar-line">'
                f'  <div class="track"><div class="fill {cls}" style="width:{w:.1f}%"></div></div>'
                f'  <span class="{val_cls}">{val:.2f} ms</span>'
                f"</div>"
            )
        parts.append(
            f'<div class="row">'
            f'  <div class="row-head"><span class="row-name">{name}</span>'
            f'  <span class="dims">{dims}</span></div>'
            f"  {''.join(bars)}"
            f"</div>"
        )
    return "".join(parts)


def _throughput_html() -> str:
    blocks: list[str] = []
    for title, series in THROUGHPUT_GROUPS:
        peak = max(v for _, _, v in series)
        lines = []
        for label, cls, val in series:
            w = max(3.0, 100.0 * val / peak)
            val_cls = "val best" if val == peak else "val"
            lines.append(
                f'<div class="t-line">'
                f'  <span class="t-label">{label}</span>'
                f'  <div class="track"><div class="fill {cls}" style="width:{w:.1f}%"></div></div>'
                f'  <span class="{val_cls}">{val:,.0f}</span>'
                f"</div>"
            )
        blocks.append(
            f'<div class="t-group">'
            f'  <div class="t-head">{title} <span class="dims">(img/s)</span></div>'
            f"  {''.join(lines)}"
            f"</div>"
        )
    return "".join(blocks)


def render_chart(theme: Theme) -> bytes:
    html = f"""
    <main>
      <header>
        <div class="title-block">
          <h1>Renderer Benchmark</h1>
          <p class="subtitle">Apple Silicon (arm64, 10 CPUs) · Python 3.11 · 1x scale · Same Geist TTF · Release builds</p>
        </div>
        <div class="legend">
          <span class="leg"><i class="dot doc"></i>takumi-doc</span>
          <span class="leg"><i class="dot html"></i>takumi-html</span>
          <span class="leg"><i class="dot lh"></i>litehtml v0.10</span>
          <span class="leg"><i class="dot skia"></i>skia-python (2D)</span>
        </div>
      </header>
      <section class="grid">
        <div class="panel">
          <h2>RAW Bitmap · Layout + Raster <span class="dims">P50 ms · lower is better</span></h2>
          {_four_bar_rows(RAW_ROWS)}
        </div>
        <div class="panel">
          <h2>End-to-End PNG <span class="dims">P50 ms · lower is better</span></h2>
          {_four_bar_rows(PNG_ROWS)}
        </div>
        <div class="panel">
          <h2>HTML/CSS Layout Only <span class="dims">P50 ms · lower is better</span></h2>
          {_layout_rows(LAYOUT_ROWS)}
        </div>
        <div class="panel right-bottom">
          <h2>4-Thread Throughput · og_card <span class="dims">img/s · higher is better</span></h2>
          {_throughput_html()}
          <p class="footnote">
            skia-python draws directly via 2D Canvas without HTML/CSS parsing or layout, so it leads single-thread RAW drawing.
            Takumi uses fast PNG encoding (larger PNG files on photo-like tiles: image_grid 69 KB vs 49-50 KB) and releases the GIL in Rust.
          </p>
        </div>
      </section>
    </main>
    """

    css = f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    main {{
      width: 1200px; height: 960px; padding: 28px 32px 28px;
      background: {theme.bg}; color: {theme.fg};
      display: flex; flex-direction: column; gap: 18px;
      font-family: "Geist", sans-serif;
    }}
    header {{
      display: flex; align-items: flex-end; justify-content: space-between;
      padding-bottom: 12px; border-bottom: 1px solid {theme.border};
    }}
    .title-block {{ display: flex; flex-direction: column; gap: 3px; }}
    h1 {{ font-size: 22px; font-weight: 700; letter-spacing: -0.4px; color: {theme.fg}; }}
    .subtitle {{ font-size: 12px; color: {theme.fg_muted}; }}
    .legend {{ display: flex; align-items: center; gap: 16px; }}
    .leg {{
      display: flex; align-items: center; gap: 6px;
      font-size: 12px; font-weight: 600; color: {theme.fg_sub};
    }}
    .dot {{ width: 10px; height: 10px; border-radius: 2px; display: block; }}
    .dot.doc {{ background: {theme.doc}; }}
    .dot.html {{ background: {theme.html}; }}
    .dot.lh {{ background: {theme.lh}; }}
    .dot.skia {{ background: {theme.skia}; }}

    .grid {{
      display: flex; flex-wrap: wrap; gap: 16px; width: 1136px;
    }}
    .panel {{
      width: 560px; background: {theme.card};
      border: 1px solid {theme.border}; border-radius: 10px;
      padding: 16px 18px; display: flex; flex-direction: column; gap: 10px;
    }}
    .right-bottom {{ justify-content: space-between; }}
    h2 {{
      font-size: 14px; font-weight: 700; color: {theme.fg};
      display: flex; align-items: baseline; justify-content: space-between;
    }}
    .dims {{ font-size: 11px; font-weight: 400; color: {theme.fg_muted}; }}

    .row {{ display: flex; flex-direction: column; gap: 3px; }}
    .row-head {{ display: flex; justify-content: space-between; align-items: center; }}
    .row-name {{ font-size: 12px; font-weight: 600; color: {theme.fg}; }}
    .bar-line {{ display: flex; align-items: center; gap: 10px; }}
    .track {{
      flex: 1; height: 8px; border-radius: 2px;
      background: {theme.track}; overflow: hidden;
    }}
    .fill {{ height: 8px; border-radius: 2px; }}
    .fill.doc {{ background: {theme.doc}; }}
    .fill.html {{ background: {theme.html}; }}
    .fill.lh {{ background: {theme.lh}; }}
    .fill.skia {{ background: {theme.skia}; }}
    .val {{
      width: 62px; text-align: right; font-size: 11px; font-weight: 500;
      color: {theme.fg_muted};
    }}
    .val.best {{ color: {theme.fg}; font-weight: 700; }}

    .t-group {{ display: flex; flex-direction: column; gap: 7px; }}
    .t-head {{ font-size: 12px; font-weight: 600; color: {theme.fg_sub}; }}
    .t-line {{ display: flex; align-items: center; gap: 10px; }}
    .t-label {{ width: 82px; font-size: 11px; color: {theme.fg_sub}; }}

    .footnote {{
      font-size: 11px; line-height: 1.45; color: {theme.fg_muted};
      padding-top: 8px; border-top: 1px solid {theme.border};
    }}
    """
    return Renderer().render_html(html, stylesheets=[css], width=1200, height=960)


if __name__ == "__main__":
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in (LIGHT, DARK):
        out = ASSETS_DIR / f"readme-bench-{theme.name}.png"
        out.write_bytes(render_chart(theme))
        print(f"Wrote {out}")  # noqa: T201
