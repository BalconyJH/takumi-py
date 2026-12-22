# takumi-py

[![PyPI](https://img.shields.io/pypi/v/takumi-py?logo=pypi&logoColor=white)](https://pypi.org/project/takumi-py/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](#quick-start)
[![CI](https://img.shields.io/github/actions/workflow/status/BalconyJH/takumi-py/ci.yml?branch=main&label=CI&logo=githubactions&logoColor=white)](https://github.com/BalconyJH/takumi-py/actions/workflows/ci.yml?query=branch%3Amain)
[![License](https://img.shields.io/badge/license-GPL--3.0--or--later-28785F)](LICENSE)
[![Types: Pyrefly](https://img.shields.io/badge/types-Pyrefly-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Format: Ruff + rustfmt](https://img.shields.io/badge/format-Ruff%20%2B%20rustfmt-654FF0?logo=ruff&logoColor=white)](.github/workflows/ci.yml)
[![Docs](https://img.shields.io/github/deployments/BalconyJH/takumi-py/github-pages?label=docs&logo=githubpages&logoColor=white)](https://balconyjh.github.io/takumi-py/)
[![Hooks: prek](https://img.shields.io/badge/hooks-prek-F05032?logo=git&logoColor=white)](prek.toml)

Render HTML, Jinja templates, and Python node trees to images in-process with [Takumi](https://github.com/kane50613/takumi), a Rust layout and rendering engine that runs without a browser.

**English** · [简体中文](README.zh-CN.md) · [Documentation](https://balconyjh.github.io/takumi-py/) · [Examples](examples/) · [Changelog](CHANGELOG.md) · [Releases](https://github.com/BalconyJH/takumi-py/releases)

## Performance

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/readme-bench-dark.png">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/readme-bench-light.png">
  <img alt="Benchmark comparing takumi-py, litehtml v0.10, and skia-python on Apple M1 Pro" src=".github/assets/readme-bench-light.png">
</picture>

- **vs `litehtml` v0.10 (Cairo/Pango)**: `takumi-py` is **5.9×–8.5× faster** on HTML/CSS layout only, **2.2×–5.6× faster** on raw uncompressed bitmaps, and **6.0×–8.9× faster** on end-to-end PNG output. Under 4 threads, Rust releases the GIL (`2,077` raw / `828` PNG img/s), whereas Cairo/Pango serializes on its FreeType mutex.
- **vs `skia-python` (direct 2D Canvas)**: Because Skia skips HTML/CSS parsing and layout, it is **1.5×–4.5× faster** on single-thread raw rasterization (`0.53–0.93 ms`). On end-to-end PNG output and multi-thread workloads, `takumi-py` leads by using fast PNG encoding (trading ~35% larger PNG files on photo-like tiles: `image_grid` 69 KB vs 49–50 KB) and releasing the GIL.

See [benchmarks/](benchmarks/README.md) for methodology and local reproduction.

## Quick Start

Install with **uv** or **pip** (Python 3.11+); add `[math]` for local TeX-to-SVG formulas:

```sh
uv add takumi-py          # or: python -m pip install takumi-py
uv add "takumi-py[math]"  # optional local TeX typesetting
```

Render HTML + CSS to a PNG file in a few lines:

```python
from pathlib import Path
from takumi_py import Renderer

html = "<main><span>TAKUMI</span><h1>Hello, world</h1></main>"
css = """
main { display:flex; flex-direction:column; justify-content:center; gap:12px;
       width:100%; height:100%; padding:0 64px; background:#111827; color:#f8fafc }
span { color:#fb7185; font-size:20px; font-weight:700; letter-spacing:2px }
h1   { margin:0; font-size:72px; line-height:1 }
"""
Path("card.png").write_bytes(
    Renderer().render_html(html, stylesheets=[css], width=1200, height=400)
)
```

Reuse a single `Renderer` across requests to keep loaded fonts and decoded images cached.

## Features & Support

- **Multiple input paths**: render [HTML + CSS](examples/render_html.py), [Jinja templates](examples/render_template.py), or [Python node trees](examples/render_node.py), or [compile once](examples/render_static.py) to inspect resource needs, measure layout, and encode one bitmap into multiple formats *(0.5.x)*.
- **Rich outputs**: static images (`PNG`, `JPEG`, `WebP`, `ICO`, raw `RGBA`), [layout trees & vector `SVG`](examples/render_options_measure.py), and [animations](examples/render_animation.py) (`WebP`, `APNG`, `GIF`).
- **Styling & math *(0.5.x)***: dark-mode CSS via `color_scheme="dark"`, custom emoji via `grapheme_images`, cache diagnostics via `Renderer.cache_stats()`, and [local TeX math](examples/render_math.py) powered by bundled MathJax in an isolated worker.
- **Explicit, sandboxed runtime**: bundles Latin Geist; never fetches remote URLs, executes page JavaScript, or scans system fonts—[register fonts and supply images](examples/render_resources.py) explicitly.

| Platform | Prebuilt `cp311-abi3` wheels | Python |
| --- | --- | --- |
| Linux | `manylinux2014` & `musllinux_1_2` (`x86_64`, `aarch64`) | 3.11–3.15 |
| macOS | `arm64`, `x86_64` | 3.11–3.15 |
| Windows | `x64`, `arm64` | 3.11–3.15 |

See the [support matrix](https://balconyjh.github.io/takumi-py/latest/reference/support/) for full platform and format limits.

## Development

Requires **uv**, **Make**, and the Rust toolchain pinned in [rust-toolchain.toml](rust-toolchain.toml).

```sh
git submodule update --init --recursive
uv sync --locked --all-groups --all-extras
make check
make docs-build
```

[Development guide](docs/en/maintainers/development.md) · [Releasing](docs/en/maintainers/releasing.md) · [API reference](docs/en/reference/api/renderer.md)

## Acknowledgments

- [Takumi](https://github.com/kane50613/takumi) provides the Rust layout and rendering engine.
- [PyO3](https://github.com/PyO3/pyo3) and [maturin](https://github.com/PyO3/maturin) power the Python extension and `abi3` wheel builds.
- [MathJax](https://github.com/mathjax/MathJax) and [MiniRacer](https://github.com/bpcreech/PyMiniRacer) enable local TeX-to-SVG typesetting in the optional `math` extra.
- [Geist](https://vercel.com/font) is bundled as the default Latin sans-serif font.

## License

Licensed under [GPL-3.0-or-later](LICENSE). Third-party notices for the Rust renderer, bundled fonts, and math assets are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
