from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

REPO_ROOT = Path(__file__).resolve().parents[1]
GEIST_FONT_PATH = (
    REPO_ROOT
    / "takumilib"
    / "assets"
    / "fonts"
    / "geist"
    / "geist-latin-wght-300-800.ttf"
)


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    description: str
    width: int
    height: int
    html: str
    css: str
    images: dict[str, bytes]

    @property
    def full_html(self) -> str:
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            f"<style>* {{ box-sizing: border-box; margin: 0; padding: 0; }}\n{self.css}</style>"
            f"</head><body>{self.html}</body></html>"
        )


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def make_synthetic_png(width: int, height: int, seed: int) -> bytes:
    """Create a deterministic RGBA PNG tile in memory without external dependencies."""
    r0 = (45 + seed * 37) % 210 + 30
    g0 = (70 + seed * 53) % 210 + 30
    b0 = (110 + seed * 71) % 210 + 30
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        dy = (y * 255) // max(height - 1, 1)
        for x in range(width):
            dx = (x * 255) // max(width - 1, 1)
            r = (r0 + (dx // 4)) & 0xFF
            g = (g0 + (dy // 4)) & 0xFF
            b = (b0 + ((dx + dy) // 6)) & 0xFF
            rows.extend((r, g, b, 255))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _og_card_scenario() -> Scenario:
    runs = [42, 76, 58, 95, 68, 84, 100]
    peak = max(runs)
    bars = "".join(
        f'<div class="bar" style="height:{int(240 * n / peak)}px"></div>' for n in runs
    )
    html = (
        '<div class="card">'
        f'  <div class="meta"><span class="eyebrow">THIS WEEK</span>'
        f'  <span class="total">{sum(runs)}</span>'
        '  <span class="sub">workflows completed</span></div>'
        f'  <div class="bars">{bars}</div>'
        "</div>"
    )
    css = """
    html, body { width: 1200px; height: 400px; font-family: "Geist", sans-serif; }
    .card {
      display: flex; align-items: center; justify-content: space-between;
      width: 1200px; height: 400px; padding: 0 72px; color: #b4c0e2;
      background: linear-gradient(110deg, #10162b, #242255); font-size: 26px;
    }
    .meta { display: flex; flex-direction: column; gap: 8px; }
    .eyebrow { font-size: 24px; letter-spacing: 2px; color: #9aa9d4; }
    .total { color: #ffffff; font-size: 124px; font-weight: 700; line-height: 1; }
    .sub { font-size: 26px; color: #b4c0e2; }
    .bars { display: flex; align-items: flex-end; gap: 16px; height: 240px; }
    .bar { width: 68px; border-radius: 16px; background: linear-gradient(#b7adff, #6461df); }
    .bar:last-child { background: linear-gradient(#9dffe2, #2dbca4); }
    """
    return Scenario(
        name="og_card",
        description="1200x400 weekly report card (flex, gradients, rounded bars)",
        width=1200,
        height=400,
        html=html,
        css=css,
        images={},
    )


def _text_dense_scenario() -> Scenario:
    paragraph = (
        "Takumi and litehtml both execute layout and text shaping in-process without "
        "spawning a headless browser. Measuring dense multi-paragraph typography exercises "
        "line breaking, font metrics, glyph rasterization, and cache reuse across lines "
        "with mixed weights and inline emphasis."
    )
    blocks = "".join(
        f'<div class="section"><h2>Section {i + 1}: Layout &amp; Shaping Pipeline</h2>'
        f"<p>{paragraph} <strong>Batch #{i + 101}</strong> — "
        f'<span class="tag">P95 latency</span> <span class="tag">glyph cache</span></p></div>'
        for i in range(8)
    )
    html = (
        '<div class="page">'
        "  <h1>Typography &amp; Text Shaping Benchmark</h1>"
        f"  {blocks}"
        "</div>"
    )
    css = """
    html, body { width: 800px; height: 1200px; font-family: "Geist", sans-serif; }
    .page {
      width: 800px; height: 1200px; padding: 36px 44px;
      background: #0f172a; color: #e2e8f0; display: flex; flex-direction: column; gap: 14px;
    }
    h1 { font-size: 28px; font-weight: 700; color: #f8fafc; margin-bottom: 4px; }
    .section {
      padding: 12px 16px; border-radius: 10px; background: #1e293b;
      border: 1px solid #334155; display: flex; flex-direction: column; gap: 6px;
    }
    h2 { font-size: 16px; font-weight: 600; color: #93c5fd; }
    p { font-size: 13px; line-height: 1.45; color: #cbd5e1; }
    strong { color: #f8fafc; font-weight: 700; }
    .tag {
      background: #334155; color: #38bdf8; padding: 1px 6px; border-radius: 4px;
      font-size: 12px;
    }
    """
    return Scenario(
        name="text_dense",
        description="800x1200 dense multi-paragraph typography (8 sections, inline tags)",
        width=800,
        height=1200,
        html=html,
        css=css,
        images={},
    )


def _dom_grid_scenario() -> Scenario:
    cards = "".join(
        '<div class="tile">'
        '  <div class="tile-head">'
        f'    <span class="title">Worker {i + 1:02d}</span>'
        f'    <span class="badge">{"OK" if i % 5 else "WARN"}</span>'
        "  </div>"
        f'  <div class="metric">{120 + i * 19} req/s</div>'
        '  <div class="track">'
        f'    <div class="fill" style="width:{35 + (i * 17) % 60}%"></div>'
        "  </div>"
        '  <div class="foot">'
        f"    <span>p50 {(2.1 + (i % 7) * 0.3):.1f}ms</span>"
        f"    <span>mem {64 + i * 3}MB</span>"
        "  </div>"
        "</div>"
        for i in range(24)
    )
    html = (
        '<div class="board">'
        '  <div class="header"><span>Cluster Overview</span><span>24 Active Nodes</span></div>'
        f'  <div class="grid">{cards}</div>'
        "</div>"
    )
    css = """
    html, body { width: 1200px; height: 1000px; font-family: "Geist", sans-serif; }
    .board {
      width: 1200px; height: 1000px; padding: 28px; background: #0b1120; color: #e2e8f0;
      display: flex; flex-direction: column; gap: 18px;
    }
    .header {
      display: flex; justify-content: space-between; font-size: 22px; font-weight: 700;
      color: #f8fafc;
    }
    .grid {
      display: flex; flex-wrap: wrap; gap: 14px; width: 1144px;
    }
    .tile {
      width: 275px; height: 140px; padding: 14px 16px; border-radius: 12px;
      background: #162033; border: 1px solid #26354d;
      display: flex; flex-direction: column; justify-content: space-between;
    }
    .tile-head { display: flex; justify-content: space-between; align-items: center; }
    .title { font-size: 14px; font-weight: 600; color: #cbd5e1; }
    .badge {
      font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 99px;
      background: #134e4a; color: #5eead4;
    }
    .metric { font-size: 24px; font-weight: 700; color: #ffffff; }
    .track { width: 100%; height: 8px; border-radius: 4px; background: #0f172a; }
    .fill { height: 8px; border-radius: 4px; background: #6366f1; }
    .foot {
      display: flex; justify-content: space-between; font-size: 12px; color: #94a3b8;
    }
    """
    return Scenario(
        name="dom_grid",
        description="1200x1000 24-card status dashboard (~240 DOM nodes)",
        width=1200,
        height=1000,
        html=html,
        css=css,
        images={},
    )


def _image_grid_scenario() -> Scenario:
    images: dict[str, bytes] = {}
    tiles = []
    for i in range(16):
        url = f"https://bench.local/tile-{i}.png"
        images[url] = make_synthetic_png(96, 96, i + 1)
        tiles.append(
            '<div class="img-card">'
            f'  <img src="{url}" width="96" height="96" />'
            f'  <div class="label"><strong>Asset #{i + 1:02d}</strong><span>96x96 PNG</span></div>'
            "</div>"
        )
    html = (
        '<div class="gallery">'
        '  <div class="g-title">In-Memory Image Compositing Grid (16 PNG Tiles)</div>'
        f'  <div class="g-grid">{"".join(tiles)}</div>'
        "</div>"
    )
    css = """
    html, body { width: 1200px; height: 800px; font-family: "Geist", sans-serif; }
    .gallery {
      width: 1200px; height: 800px; padding: 28px; background: #111827; color: #f3f4f6;
      display: flex; flex-direction: column; gap: 18px;
    }
    .g-title { font-size: 22px; font-weight: 700; }
    .g-grid { display: flex; flex-wrap: wrap; gap: 16px; width: 1144px; }
    .img-card {
      width: 274px; height: 158px; padding: 14px; border-radius: 12px;
      background: #1f2937; border: 1px solid #374151;
      display: flex; align-items: center; gap: 14px;
    }
    img { width: 96px; height: 96px; border-radius: 10px; }
    .label { display: flex; flex-direction: column; gap: 4px; font-size: 14px; color: #9ca3af; }
    .label strong { color: #f9fafb; font-size: 16px; }
    """
    return Scenario(
        name="image_grid",
        description="1200x800 16-tile in-memory PNG compositing grid",
        width=1200,
        height=800,
        html=html,
        css=css,
        images=images,
    )


def _micro_badge_scenario() -> Scenario:
    html = '<div class="pill"><span class="k">build</span><span class="v">passing</span></div>'
    css = """
    html, body { width: 320px; height: 80px; font-family: "Geist", sans-serif; }
    .pill {
      width: 320px; height: 80px; display: flex; align-items: center;
      justify-content: space-between; padding: 0 24px; border-radius: 16px;
      background: #18181b; color: #fafafa; font-size: 26px; font-weight: 600;
    }
    .k { color: #a1a1aa; }
    .v {
      background: #16a34a; color: #ffffff; padding: 6px 16px; border-radius: 10px;
      font-size: 22px;
    }
    """
    return Scenario(
        name="micro_badge",
        description="320x80 minimal badge (amplifies FFI / binding overhead)",
        width=320,
        height=80,
        html=html,
        css=css,
        images={},
    )


def load_scenarios() -> dict[str, Scenario]:
    scenarios = [
        _og_card_scenario(),
        _text_dense_scenario(),
        _dom_grid_scenario(),
        _image_grid_scenario(),
        _micro_badge_scenario(),
    ]
    return {s.name: s for s in scenarios}
