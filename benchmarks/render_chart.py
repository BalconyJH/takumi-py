#!/usr/bin/env python3
"""Render the README 4-engine benchmark comparison card with takumi-py itself."""

from __future__ import annotations

from pathlib import Path

from takumi_py import Renderer

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / ".github" / "assets" / "readme-bench.png"

# (scenario, dims, takumi-doc, takumi-html, litehtml, skia-python) — PNG P50 ms
LATENCY_ROWS: list[tuple[str, str, float, float, float, float]] = [
    ("og_card", "1200x400", 2.74, 3.13, 16.55, 15.56),
    ("image_grid", "1200x800", 3.65, 4.07, 31.37, 28.94),
    ("text_dense", "800x1200", 4.84, 5.04, 42.98, 33.93),
    ("dom_grid", "1200x1000", 6.13, 6.65, 51.75, 37.90),
]

THROUGHPUT_GROUPS: list[tuple[str, list[tuple[str, str, float]]]] = [
    (
        "PNG · 4 threads",
        [
            ("takumi-doc", "doc", 828.1),
            ("takumi-html", "html", 773.3),
            ("litehtml", "lh", 126.2),
            ("skia-python", "skia", 62.6),
        ],
    ),
    (
        "RAW bitmap · 4 threads",
        [
            ("takumi-doc", "doc", 2076.7),
            ("takumi-html", "html", 1609.1),
            ("skia-python", "skia", 1004.3),
            ("litehtml", "lh", 221.0),
        ],
    ),
]


def _latency_html() -> str:
    max_ms = max(max(lh, skia) for _, _, _, _, lh, skia in LATENCY_ROWS)
    items: list[str] = []
    for name, dims, doc_ms, html_ms, lh_ms, skia_ms in LATENCY_ROWS:
        speedup = lh_ms / doc_ms
        doc_w = max(3.5, 100.0 * doc_ms / max_ms)
        html_w = max(3.5, 100.0 * html_ms / max_ms)
        lh_w = max(3.5, 100.0 * lh_ms / max_ms)
        skia_w = max(3.5, 100.0 * skia_ms / max_ms)
        items.append(
            f'<div class="row">'
            f'  <div class="row-head">'
            f'    <span class="row-name">{name} <span class="dims">{dims}</span></span>'
            f'    <span class="speedup">{speedup:.1f}x vs litehtml</span>'
            f"  </div>"
            f'  <div class="bar-line"><div class="track"><div class="fill doc" style="width:{doc_w:.1f}%"></div></div><span class="val">{doc_ms:.2f} ms</span></div>'
            f'  <div class="bar-line"><div class="track"><div class="fill html" style="width:{html_w:.1f}%"></div></div><span class="val">{html_ms:.2f} ms</span></div>'
            f'  <div class="bar-line"><div class="track"><div class="fill lh" style="width:{lh_w:.1f}%"></div></div><span class="val muted">{lh_ms:.2f} ms</span></div>'
            f'  <div class="bar-line"><div class="track"><div class="fill skia" style="width:{skia_w:.1f}%"></div></div><span class="val muted">{skia_ms:.2f} ms</span></div>'
            f"</div>"
        )
    return "".join(items)


def _throughput_html() -> str:
    blocks: list[str] = []
    for title, series in THROUGHPUT_GROUPS:
        peak = max(v for _, _, v in series)
        lines = []
        for label, cls, val in series:
            w = max(4.0, 100.0 * val / peak)
            val_cls = "val" if cls in {"doc", "html"} else "val muted"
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


def render_chart() -> bytes:
    html = f"""
    <main>
      <header>
        <div class="title-block">
          <h1>Performance Benchmark</h1>
          <p class="subtitle">Apple Silicon (arm64, 10 CPUs) · Python 3.11 · 1x scale · takumi-py vs litehtml v0.10 vs skia-python</p>
        </div>
        <div class="legend">
          <span class="pill"><i class="dot doc"></i>takumi-doc</span>
          <span class="pill"><i class="dot html"></i>takumi-html</span>
          <span class="pill"><i class="dot lh"></i>litehtml</span>
          <span class="pill"><i class="dot skia"></i>skia-python</span>
        </div>
      </header>
      <section class="panels">
        <div class="panel left">
          <h2>End-to-End PNG Latency <span class="dims">(P50 ms, lower is better)</span></h2>
          {_latency_html()}
        </div>
        <div class="panel right">
          <h2>Concurrent Throughput <span class="dims">(og_card, higher is better)</span></h2>
          {_throughput_html()}
          <div class="note">
            <strong>Single-thread RAW P50 (og_card):</strong> skia 0.93 ms · takumi-doc 1.43 ms · takumi-html 1.74 ms · litehtml 3.14 ms.
            <span>Rust releases the GIL for multi-core scaling; skia-python draws directly via 2D Canvas without HTML/CSS layout.</span>
          </div>
        </div>
      </section>
    </main>
    """

    css = """
    * { box-sizing: border-box; margin: 0; padding: 0; }
    main {
      width: 1200px; height: 590px; padding: 28px 34px 26px;
      background: linear-gradient(115deg, #10162b, #242255);
      color: #e2e8f0; display: flex; flex-direction: column; gap: 18px;
      font-family: "Geist", sans-serif;
    }
    header {
      display: flex; align-items: center; justify-content: space-between;
    }
    .title-block { display: flex; flex-direction: column; gap: 4px; }
    h1 { font-size: 26px; font-weight: 700; color: #ffffff; letter-spacing: -0.5px; }
    .subtitle { font-size: 13px; color: #9aa9d4; }
    .legend { display: flex; align-items: center; gap: 10px; }
    .pill {
      display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600;
      color: #e2e8f0; background: rgba(15, 23, 42, 0.55);
      border: 1px solid rgba(148, 163, 184, 0.22); border-radius: 99px;
      padding: 5px 11px;
    }
    .dot { width: 9px; height: 9px; border-radius: 99px; display: block; }
    .dot.doc { background: #5eead4; }
    .dot.html { background: #9b93ff; }
    .dot.lh { background: #f59e0b; }
    .dot.skia { background: #64748b; }

    .panels { display: flex; gap: 20px; flex: 1; }
    .panel {
      background: rgba(12, 18, 36, 0.62);
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 16px; padding: 18px 22px;
      display: flex; flex-direction: column; gap: 12px;
    }
    .left { width: 650px; }
    .right { flex: 1; justify-content: space-between; }
    h2 { font-size: 15px; font-weight: 700; color: #f8fafc; }
    .dims { font-size: 12px; font-weight: 400; color: #94a3b8; }

    .row { display: flex; flex-direction: column; gap: 4px; }
    .row-head { display: flex; justify-content: space-between; align-items: center; }
    .row-name { font-size: 13px; font-weight: 600; color: #f1f5f9; }
    .speedup {
      font-size: 12px; font-weight: 700; color: #5eead4;
      background: rgba(45, 188, 164, 0.16); padding: 1px 8px; border-radius: 99px;
    }
    .bar-line { display: flex; align-items: center; gap: 10px; }
    .track {
      flex: 1; height: 9px; border-radius: 5px;
      background: rgba(148, 163, 184, 0.12); overflow: hidden;
    }
    .fill { height: 9px; border-radius: 5px; }
    .fill.doc { background: linear-gradient(90deg, #2dbca4, #9dffe2); }
    .fill.html { background: linear-gradient(90deg, #6461df, #b7adff); }
    .fill.lh { background: linear-gradient(90deg, #d97706, #fbbf24); }
    .fill.skia { background: #64748b; }
    .val { width: 66px; text-align: right; font-size: 12px; font-weight: 600; color: #f8fafc; }
    .val.muted { color: #94a3b8; font-weight: 500; }

    .t-group { display: flex; flex-direction: column; gap: 9px; }
    .t-head { font-size: 13px; font-weight: 600; color: #cbd5e1; }
    .t-line { display: flex; align-items: center; gap: 10px; }
    .t-label { width: 84px; font-size: 12px; color: #cbd5e1; }

    .note {
      font-size: 12px; line-height: 1.45; color: #cbd5e1;
      background: rgba(30, 41, 59, 0.55); border-radius: 10px;
      padding: 11px 13px; border: 1px solid rgba(148, 163, 184, 0.14);
      display: flex; flex-direction: column; gap: 4px;
    }
    .note strong { color: #f8fafc; }
    .note span { color: #94a3b8; }
    """
    return Renderer().render_html(html, stylesheets=[css], width=1200, height=590)


if __name__ == "__main__":
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_bytes(render_chart())
    print(f"Wrote {OUTPUT_PATH}")  # noqa: T201
