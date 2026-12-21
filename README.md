<div align="center">

# takumi-py

[![PyPI](https://img.shields.io/pypi/v/takumi-py?logo=pypi&logoColor=white)](https://pypi.org/project/takumi-py/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](#quick-start)
[![CI](https://img.shields.io/github/actions/workflow/status/BalconyJH/takumi-py/ci.yml?branch=main&label=CI&logo=githubactions&logoColor=white)](https://github.com/BalconyJH/takumi-py/actions/workflows/ci.yml?query=branch%3Amain)
[![License](https://img.shields.io/badge/license-GPL--3.0--or--later-28785F)](LICENSE)

[![Types: Pyrefly](https://img.shields.io/badge/types-Pyrefly-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Format: Ruff + rustfmt](https://img.shields.io/badge/format-Ruff%20%2B%20rustfmt-654FF0?logo=ruff&logoColor=white)](.github/workflows/ci.yml)
[![Docs](https://img.shields.io/github/deployments/BalconyJH/takumi-py/github-pages?label=docs&logo=githubpages&logoColor=white)](https://balconyjh.github.io/takumi-py/)
[![Hooks: prek](https://img.shields.io/badge/hooks-prek-F05032?logo=git&logoColor=white)](prek.toml)

Render HTML, Jinja templates, and Python node trees to images with [Takumi](https://github.com/kane50613/takumi), a Rust renderer that runs without a browser.

**English** · [简体中文](README.zh-CN.md) · [Quick Start](#quick-start) · [Documentation](https://balconyjh.github.io/takumi-py/) · [Examples](examples/) · [Releases](https://github.com/BalconyJH/takumi-py/releases)

</div>

![Weekly report with 523 completed workflows and seven daily bars](.github/assets/readme-card.png)

## Capabilities and support

| Workflow | Start with | Outputs |
| --- | --- | --- |
| Cards and reports | [HTML](examples/render_html.py), [Jinja](examples/render_template.py), or [nodes](examples/render_node.py) | PNG, JPEG, WebP, ICO, raw RGBA |
| Layout inspection and vectors | [Options and measurement](examples/render_options_measure.py) | Layout tree, SVG |
| Animations and frame encoding | [Animation](examples/render_animation.py) | WebP, APNG, GIF |
| Reusable documents and math *(0.5.x)* | [Static document](examples/render_static.py), [TeX math](examples/render_math.py) | Retained bitmap, explicit SVG formulas |

Prebuilt `cp311-abi3` wheels cover Linux (`manylinux2014` and `musllinux_1_2` on x86_64/aarch64), macOS (arm64/x86_64), and Windows (x64/arm64). Reuse a single `Renderer` across calls to keep fonts and decoded resources cached. The renderer bundles Latin Geist, never fetches URLs, executes page JavaScript, or loads system fonts—[register fonts and supply images](examples/render_resources.py) explicitly. See the [support matrix](https://balconyjh.github.io/takumi-py/latest/reference/support/) for platform and format details.

## Quick Start

### 1. Install

Requires Python 3.11 or newer. Install with **uv** or **pip**; add the optional `math` extra for local TeX typesetting.

```sh
uv add takumi-py
# or
python -m pip install takumi-py
# with optional TeX math typesetting
uv add "takumi-py[math]"
```

### 2. Render an image

Save the script below as `report.py` and run `uv run python report.py` (or `python report.py`) to produce the 1200 × 400 PNG shown at the top. Updating `runs` updates both the total and the bars.

```python
from pathlib import Path

from takumi_py import Renderer

runs = [42, 76, 58, 95, 68, 84, 100]
peak = max(runs) or 1
bars = "".join(f'<i style="height:{100 * n / peak}%"></i>' for n in runs)
html = f"""
<main>
  <section>THIS WEEK<strong>{sum(runs)}</strong>workflows completed</section>
  <div>{bars}</div>
</main>
"""
css = """
main { display:flex; align-items:center; justify-content:space-between;
       width:100%; height:100%; padding:0 72px; color:#b4c0e2;
       background:linear-gradient(110deg, #10162b, #242255); font-size:26px }
section { display:flex; flex-direction:column; gap:8px }
strong { color:white; font-size:128px; line-height:1; letter-spacing:-6px }
div { display:flex; align-items:flex-end; gap:16px; height:240px }
i { width:68px; border-radius:16px; background:linear-gradient(#b7adff, #6461df) }
i:last-child { background:linear-gradient(#9dffe2, #2dbca4) }
"""
png = Renderer().render_html(html, stylesheets=[css], width=1200, height=400)
Path("week.png").write_bytes(png)
```

### 3. Explore 0.5.x features

The example above works on both 0.4.x and 0.5.x. The following capabilities are available on this source branch (and may be ahead of [PyPI](https://pypi.org/project/takumi-py/)):

- **Compile once, encode many**: [compile a document](examples/render_static.py), inspect required fonts/images, measure layout, and encode a retained bitmap to multiple formats.
- **Color schemes, custom emoji, and cache stats**: match dark-mode CSS with `color_scheme="dark"`, pass custom glyphs via `grapheme_images`, and inspect reuse with `Renderer.cache_stats()`.
- **Local TeX formulas**: [typeset TeX](examples/render_math.py) into explicit SVG fragments with the `math` extra; bundled MathJax runs in an isolated worker on the first cache miss.

## Performance

![Benchmark comparing takumi-py against skia-python on Apple Silicon](.github/assets/readme-bench.png)

On Apple Silicon (arm64, Python 3.11), `takumi-py` renders 1200 × 400 PNG cards in **2.73 ms** (`compile_document` reuse) / **3.18 ms** (`render_html`) and scales to **856 PNG/s** (2,360 raw bitmaps/s) across 4 threads by releasing the GIL in Rust. See [benchmarks/](benchmarks/README.md) to reproduce locally, including the standalone `litehtml` (Cairo/Pango) C++ harness.

## Development

Requires **uv**, **Make**, and the Rust toolchain pinned in [rust-toolchain.toml](rust-toolchain.toml).

```sh
git submodule update --init --recursive
uv sync --locked --all-groups --all-extras
make check
make docs-build
```

[Development guide](docs/en/maintainers/development.md) · [Releasing](docs/en/maintainers/releasing.md) · [Changelog](CHANGELOG.md) · [API reference](docs/en/reference/api/renderer.md)

## Acknowledgments

- [Takumi](https://github.com/kane50613/takumi) provides the Rust layout and rendering engine.
- [PyO3](https://github.com/PyO3/pyo3) and [maturin](https://github.com/PyO3/maturin) power the Python extension and `abi3` wheel builds.
- [MathJax](https://github.com/mathjax/MathJax) and [MiniRacer](https://github.com/bpcreech/PyMiniRacer) enable local TeX-to-SVG typesetting in the optional `math` extra.
- [Geist](https://vercel.com/font) is bundled as the default Latin sans-serif font.

## License

Licensed under [GPL-3.0-or-later](LICENSE). The Rust renderer, bundled fonts, and optional math assets carry separate notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
