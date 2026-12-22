#!/usr/bin/env python3
"""Render compact 1200x390 light/dark README benchmark figures (scatter + slopegraph)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from takumi_py import Renderer

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = REPO_ROOT / ".github" / "assets"


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    bg: str
    card: str
    border: str
    grid: str
    fg: str
    fg_sub: str
    fg_muted: str
    doc: str
    html: str
    lh: str
    skia: str


LIGHT = Theme(
    name="light",
    bg="#ffffff",
    card="#fafafa",
    border="#e4e4e7",
    grid="#e4e4e7",
    fg="#18181b",
    fg_sub="#3f3f46",
    fg_muted="#71717a",
    doc="#e11d48",  # Takumi primary crimson
    html="#f97316",  # Takumi secondary warm orange
    lh="#64748b",  # Neutral cool slate
    skia="#71717a",  # Neutral zinc
)

DARK = Theme(
    name="dark",
    bg="#0d1117",
    card="#161b22",
    border="#30363d",
    grid="#262c36",
    fg="#f0f6fc",
    fg_sub="#c9d1d9",
    fg_muted="#8b949e",
    doc="#f43f5e",
    html="#fb923c",
    lh="#94a3b8",
    skia="#a1a1aa",
)


def _scatter_svg(theme: Theme) -> str:
    """2D scatter: RAW P50 (X) vs PNG P50 (Y) on dom_grid (1200x1000)."""
    w, h = 530, 224
    x0, x1 = 48.0, 504.0
    y0, y1 = 16.0, 186.0
    max_x, max_y = 24.0, 60.0

    def sx(val: float) -> float:
        return x0 + (val / max_x) * (x1 - x0)

    def sy(val: float) -> float:
        return y1 - (val / max_y) * (y1 - y0)

    grid_lines: list[str] = []
    for tick in (0, 6, 12, 18, 24):
        x = sx(tick)
        grid_lines.append(
            f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y1}" '
            f'stroke="{theme.grid}" stroke-width="1" />'
            f'<text x="{x:.1f}" y="{y1 + 15}" text-anchor="middle" '
            f'fill="{theme.fg_muted}" font-size="10">{tick}ms</text>'
        )
    for tick in (0, 15, 30, 45, 60):
        y = sy(tick)
        grid_lines.append(
            f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" '
            f'stroke="{theme.grid}" stroke-width="1" />'
            f'<text x="{x0 - 8}" y="{y + 3.5:.1f}" text-anchor="end" '
            f'fill="{theme.fg_muted}" font-size="10">{tick}</text>'
        )

    # Points: (label, raw_ms, png_ms, color, lx, ly, anchor)
    points = [
        ("takumi-doc (3.9 / 6.1 ms)", 3.87, 6.13, theme.doc, 165.0, 175.0, "start"),
        ("takumi-html (4.7 / 6.7 ms)", 4.70, 6.65, theme.html, 165.0, 154.0, "start"),
        ("skia 2D (0.9 / 37.9 ms)", 0.85, 37.90, theme.skia, 78.0, 82.0, "start"),
        ("litehtml (20.7 / 51.8 ms)", 20.66, 51.75, theme.lh, 428.0, 43.0, "end"),
    ]
    markers: list[str] = []
    for label, rx, py, color, lx, ly, anchor in points:
        cx, cy = sx(rx), sy(py)
        leader = ""
        if abs(lx - cx) > 18:
            ex = lx - 4 if anchor == "start" else lx + 4
            leader = (
                f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{ex:.1f}" y2="{ly - 3.5:.1f}" '
                f'stroke="{color}" stroke-width="1" stroke-opacity="0.55" />'
            )
        markers.append(
            leader + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="{color}" '
            f'stroke="{theme.card}" stroke-width="2" />'
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'fill="{theme.fg}" font-size="11" font-weight="600">{label}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="Geist, sans-serif">'
        + "".join(grid_lines)
        + f'<text x="{(x0 + x1) / 2:.1f}" y="{h - 4}" text-anchor="middle" '
        f'fill="{theme.fg_muted}" font-size="10.5">RAW Bitmap P50 (ms) · lower is better</text>'
        + f'<text x="12" y="{(y0 + y1) / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 12 {(y0 + y1) / 2:.1f})" '
        f'fill="{theme.fg_muted}" font-size="10.5">PNG P50 (ms)</text>'
        + "".join(markers)
        + "</svg>"
    )


def _slopegraph_svg(theme: Theme) -> str:
    """Slopegraph: 1 Thread -> 4 Threads RAW throughput (og_card, img/s)."""
    w, h = 530, 224
    x_l, x_r = 148.0, 382.0
    y0, y1 = 24.0, 196.0
    max_v = 2250.0

    def sy(val: float) -> float:
        return y1 - (val / max_v) * (y1 - y0)

    axes = (
        f'<line x1="{x_l}" y1="{y0 - 4}" x2="{x_l}" y2="{y1}" '
        f'stroke="{theme.grid}" stroke-width="1.5" />'
        f'<line x1="{x_r}" y1="{y0 - 4}" x2="{x_r}" y2="{y1}" '
        f'stroke="{theme.grid}" stroke-width="1.5" />'
        f'<text x="{x_l}" y="12" text-anchor="middle" '
        f'fill="{theme.fg_muted}" font-size="11" font-weight="600">1 thread</text>'
        f'<text x="{x_r}" y="12" text-anchor="middle" '
        f'fill="{theme.fg_muted}" font-size="11" font-weight="600">4 threads</text>'
    )

    # (name, v1, v4, color, stroke_w, l_dy, r_dy)
    series = [
        ("takumi-doc", 663.3, 2076.7, theme.doc, 2.8, 0, 4),
        ("takumi-html", 524.4, 1609.1, theme.html, 2.4, 6, 4),
        ("skia 2D", 1050.9, 1004.3, theme.skia, 2.0, 4, 4),
        ("litehtml", 312.4, 221.0, theme.lh, 2.0, 4, 4),
    ]
    lines: list[str] = []
    for name, v1, v4, color, sw, l_dy, r_dy in series:
        yl, yr = sy(v1), sy(v4)
        lines.append(
            f'<line x1="{x_l}" y1="{yl:.1f}" x2="{x_r}" y2="{yr:.1f}" '
            f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" />'
            f'<circle cx="{x_l}" cy="{yl:.1f}" r="4.5" fill="{color}" '
            f'stroke="{theme.card}" stroke-width="1.5" />'
            f'<circle cx="{x_r}" cy="{yr:.1f}" r="4.5" fill="{color}" '
            f'stroke="{theme.card}" stroke-width="1.5" />'
            f'<text x="{x_l - 10}" y="{yl + l_dy:.1f}" text-anchor="end" '
            f'fill="{theme.fg}" font-size="11" font-weight="600">'
            f"{name} · {v1:,.0f}</text>"
            f'<text x="{x_r + 10}" y="{yr + r_dy:.1f}" text-anchor="start" '
            f'fill="{theme.fg}" font-size="11" font-weight="600">'
            f"{v4:,.0f} img/s</text>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="Geist, sans-serif">'
        + axes
        + "".join(lines)
        + f'<text x="{(x_l + x_r) / 2:.1f}" y="{h - 4}" text-anchor="middle" '
        f'fill="{theme.fg_muted}" font-size="10.5">'
        f"PNG 4T: takumi-doc 828 · takumi-html 773 · litehtml 126 · skia 63 img/s"
        f"</text></svg>"
    )


def render_chart(theme: Theme) -> bytes:
    html = f"""
    <main>
      <header>
        <div class="title-row">
          <h1>Benchmark</h1>
          <span class="meta">Apple M1 Pro (10 CPUs) · Python 3.11 · 1x · Same Geist TTF</span>
        </div>
        <div class="legend">
          <span class="leg"><i class="dot doc"></i>takumi-doc</span>
          <span class="leg"><i class="dot html"></i>takumi-html</span>
          <span class="leg"><i class="dot lh"></i>litehtml v0.10</span>
          <span class="leg"><i class="dot skia"></i>skia-python (2D)</span>
        </div>
      </header>
      <section class="cols">
        <div class="panel">
          <h2>RAW vs. PNG Latency <span class="unit">dom_grid · 1200x1000</span></h2>
          {_scatter_svg(theme)}
        </div>
        <div class="panel">
          <h2>Multi-Thread Scaling <span class="unit">og_card · RAW img/s ↑</span></h2>
          {_slopegraph_svg(theme)}
        </div>
      </section>
      <footer>
        <span>Layout-only P50 (dom_grid): takumi-doc 2.40 ms · takumi-html 2.85 ms · litehtml 15.71 ms</span>
        <span>skia-python skips HTML/CSS layout (direct 2D Canvas); Takumi trades ~35% PNG size on photo tiles for speed</span>
      </footer>
    </main>
    """

    css = f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    main {{
      width: 1200px; height: 390px; padding: 22px 28px 18px;
      background: {theme.bg}; color: {theme.fg};
      display: flex; flex-direction: column; gap: 14px;
      font-family: "Geist", sans-serif;
    }}
    header {{
      display: flex; align-items: center; justify-content: space-between;
      padding-bottom: 10px; border-bottom: 1px solid {theme.border};
    }}
    .title-row {{ display: flex; align-items: baseline; gap: 12px; }}
    h1 {{ font-size: 19px; font-weight: 700; letter-spacing: -0.3px; color: {theme.fg}; }}
    .meta {{ font-size: 12px; color: {theme.fg_muted}; }}
    .legend {{ display: flex; align-items: center; gap: 14px; }}
    .leg {{
      display: flex; align-items: center; gap: 6px;
      font-size: 12px; font-weight: 600; color: {theme.fg_sub};
    }}
    .dot {{ width: 9px; height: 9px; border-radius: 99px; display: block; }}
    .dot.doc {{ background: {theme.doc}; }}
    .dot.html {{ background: {theme.html}; }}
    .dot.lh {{ background: {theme.lh}; }}
    .dot.skia {{ background: {theme.skia}; }}

    .cols {{ display: flex; gap: 16px; flex: 1; }}
    .panel {{
      flex: 1; background: {theme.card};
      border: 1px solid {theme.border}; border-radius: 10px;
      padding: 13px 16px 10px; display: flex; flex-direction: column; gap: 6px;
    }}
    h2 {{
      font-size: 13px; font-weight: 700; color: {theme.fg};
      display: flex; align-items: baseline; justify-content: space-between;
    }}
    .unit {{ font-size: 11px; font-weight: 500; color: {theme.fg_muted}; }}

    footer {{
      display: flex; justify-content: space-between; align-items: center;
      font-size: 10.5px; color: {theme.fg_muted};
    }}
    """
    return Renderer().render_html(html, stylesheets=[css], width=1200, height=390)


if __name__ == "__main__":
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in (LIGHT, DARK):
        out = ASSETS_DIR / f"readme-bench-{theme.name}.png"
        out.write_bytes(render_chart(theme))
        print(f"Wrote {out}")  # noqa: T201
