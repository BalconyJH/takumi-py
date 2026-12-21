# Benchmarks: `takumi-py` vs `litehtml` (Cairo/Pango) vs `skia-python`

This benchmark suite compares three in-process native Python rendering paths directly in the development environment:

| Engine | Stack | What it measures |
| --- | --- | --- |
| `takumi-html` | PyO3 + Rust Takumi (`Renderer.render_html`) | Full HTML/CSS parse + layout + text shaping + rasterization + encode |
| `takumi-doc` | PyO3 + Rust Takumi (`compile_document` + `Renderer.render`) | Compiled document reuse (0.5.x) + rasterization + encode |
| `litehtml` | Self-contained C++ `litehtml` v0.10 + Cairo/Pango ([litehtml_bench.cpp](native/litehtml_bench.cpp)) via `ctypes` | Direct C ABI binding (GIL released, zero framework overhead) |
| `skia` | pybind11 + C++ Skia (`skia-python`) | Direct 2D canvas drawing + text + encode (zero HTML/CSS layout baseline) |

## Fairness controls

- **Same font**: Every engine loads the repository's bundled Geist TTF (`takumilib/assets/fonts/geist/geist-latin-wght-300-800.ttf`). `litehtml` runs with an isolated `FONTCONFIG_FILE` pointing only to that directory.
- **Same pixel output**: `96.0 * scale` DPI (`litehtml`) matches `device_pixel_ratio=float(scale)` (`takumi-py`) and `width * scale` (`skia`). Every run verifies output dimensions.
- **Both `raw` and `png` formats**: Use `--format raw` to compare pure layout + rasterization without PNG encoder differences, and `--format png` for end-to-end output.
- **No network or disk I/O in hot loops**: `image_grid` tiles are pre-encoded in memory and preloaded into each engine.

## Running in the dev environment

Rebuild the editable extension in release mode when measuring performance:

```sh
uv run maturin develop --release --locked
```

Optional — build the standalone `litehtml` + Cairo/Pango library (`cmake`, `pkg-config`, `cairo`, `pango`, `fontconfig`; on macOS: `brew install cmake cairo pango fontconfig`):

```sh
cmake -S benchmarks/native -B benchmarks/.build -DCMAKE_BUILD_TYPE=Release
cmake --build benchmarks/.build --parallel
```

Run directly with `uv run` (add `--with skia-python` to include the Skia baseline without modifying `uv.lock`):

```sh
# End-to-end PNG comparison (auto-detects available engines)
uv run --with skia-python python benchmarks/run.py --format png --iterations 50 --concurrency 1,4

# Raw uncompressed bitmap comparison (isolates rasterization from PNG encoding)
uv run --with skia-python python benchmarks/run.py --format raw --iterations 50 --concurrency 1,4
```

Optional flags:

- `--engines takumi-html,takumi-doc,litehtml,skia`
- `--scenarios og_card,text_dense,dom_grid,image_grid,micro_badge`
- `--scale 1|2`
- `--save-outputs /tmp/bench-out` to save rendered ONGs for visual inspection
- `--json-out /tmp/bench-results.json` to export raw metrics
