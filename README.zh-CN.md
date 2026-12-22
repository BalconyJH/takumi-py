# takumi-py

[![PyPI 版本](https://img.shields.io/pypi/v/takumi-py?logo=pypi&logoColor=white)](https://pypi.org/project/takumi-py/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](#快速开始)
[![CI 状态](https://img.shields.io/github/actions/workflow/status/BalconyJH/takumi-py/ci.yml?branch=main&label=CI&logo=githubactions&logoColor=white)](https://github.com/BalconyJH/takumi-py/actions/workflows/ci.yml?query=branch%3Amain)
[![许可证](https://img.shields.io/badge/license-GPL--3.0--or--later-28785F)](LICENSE)
[![类型检查：Pyrefly](https://img.shields.io/badge/types-Pyrefly-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![格式检查：Ruff 和 rustfmt](https://img.shields.io/badge/format-Ruff%20%2B%20rustfmt-654FF0?logo=ruff&logoColor=white)](.github/workflows/ci.yml)
[![文档部署](https://img.shields.io/github/deployments/BalconyJH/takumi-py/github-pages?label=docs&logo=githubpages&logoColor=white)](https://balconyjh.github.io/takumi-py/zh/)
[![本地检查：prek](https://img.shields.io/badge/hooks-prek-F05032?logo=git&logoColor=white)](prek.toml)

用 Python 在进程内将 HTML、Jinja 模板和节点树渲染为图片。底层基于 Rust 编写的 [Takumi](https://github.com/kane50613/takumi)，无需启动浏览器。

[English](README.md) · **简体中文** · [中文文档](https://balconyjh.github.io/takumi-py/zh/) · [示例](examples/) · [变更日志](CHANGELOG.md) · [版本发布](https://github.com/BalconyJH/takumi-py/releases)

## 性能表现

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/readme-bench-dark.png">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/readme-bench-light.png">
  <img alt="Apple M1 Pro 平台上 takumi-py、litehtml v0.10 与 skia-python 的性能基准对比" src=".github/assets/readme-bench-light.png">
</picture>

- **对比 `litehtml` v0.10（Cairo/Pango）**：`takumi-py` 在纯 HTML/CSS 排版上快 **5.9×–8.5×**，原始位图渲染快 **2.2×–5.6×**，端到端 PNG 快 **6.0×–8.9×**；4 线程并发时 Rust 释放 GIL 可达 **2,077 RAW / 828 PNG img/s**，而 Cairo/Pango 受限于内部 FreeType 全局锁无法多核扩展。
- **对比 `skia-python`（直接 2D Canvas）**：Skia 跳过 HTML/CSS 解析与排版，因此在单线程原始位图绘制上比 `takumi-py` 快 **1.5×–4.5×**（`0.53–0.93 ms`）；而在端到端 PNG 与多线程并发下，`takumi-py` 依靠快速 PNG 编码（代价是照片类贴图体积略大，`image_grid` 为 69 KB 对比 49–50 KB）与释放 GIL 领先。

完整测试方法与本地复现步骤见 [benchmarks/](benchmarks/README.md)。

## 快速开始

需要 Python 3.11+，使用 **uv** 或 **pip** 安装；需要本地 TeX 公式排版时加上 `[math]`：

```sh
uv add takumi-py          # 或：python -m pip install takumi-py
uv add "takumi-py[math]"  # 可选：本地 TeX 公式排版
```

几行代码即可将 HTML + CSS 渲染为 PNG：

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

批量生成时复用同一个 `Renderer` 可保留字体与解码资源缓存。

## 特性与平台支持

- **多种输入方式**：支持 [HTML + CSS](examples/render_html.py)、[Jinja 模板](examples/render_template.py) 与 [Python 节点树](examples/render_node.py)；`0.5.x` 新增[一次编译、多次输出](examples/render_static.py)，可提前检查所需资源、测量布局并将同一张位图编码为多种格式。
- **丰富的输出格式**：静态图片（`PNG`、`JPEG`、`WebP`、`ICO`、原始 `RGBA`）、[布局树与矢量 `SVG`](examples/render_options_measure.py)，以及[动画](examples/render_animation.py)（`WebP`、`APNG`、`GIF`）。
- **主题与公式 *（0.5.x）***：通过 `color_scheme="dark"` 匹配深色模式 CSS、`grapheme_images` 传入自定义表情字形、`Renderer.cache_stats()` 查看缓存命中，以及基于独立工作进程内置 MathJax 的[本地 TeX 公式排版](examples/render_math.py)。
- **显式、无副作用的运行时**：内置拉丁 Geist 字体（**渲染中文请先[注册中文字体](examples/render_resources.py)**）；不会发起网络请求、执行网页 JavaScript 或扫描系统字体。

| 平台 | 预构建 `cp311-abi3` Wheel | Python |
| --- | --- | --- |
| Linux | `manylinux2014` 与 `musllinux_1_2`（`x86_64`、`aarch64`） | 3.11–3.15 |
| macOS | `arm64`、`x86_64` | 3.11–3.15 |
| Windows | `x64`、`arm64` | 3.11–3.15 |

完整平台与格式限制见[支持矩阵](https://balconyjh.github.io/takumi-py/zh/latest/reference/support/)。

## 从源码构建

需要 **uv**、**Make** 以及 [rust-toolchain.toml](rust-toolchain.toml) 指定的 Rust 工具链。

```sh
git submodule update --init --recursive
uv sync --locked --all-groups --all-extras
make check
make docs-build
```

[开发指南](docs/zh/maintainers/development.md) · [发布指南](docs/zh/maintainers/releasing.md) · [API 参考](docs/zh/reference/api/renderer.md)

## 致谢

- [Takumi](https://github.com/kane50613/takumi) 提供了底层的 Rust 布局与渲染引擎。
- [PyO3](https://github.com/PyO3/pyo3) 与 [maturin](https://github.com/PyO3/maturin) 支持了 Python 扩展绑定与 `abi3` wheel 构建。
- [MathJax](https://github.com/mathjax/MathJax) 与 [MiniRacer](https://github.com/bpcreech/PyMiniRacer) 为可选的 `math` 扩展提供了本地 TeX 到 SVG 排版能力。
- [Geist](https://vercel.com/font) 作为内置默认拉丁无衬线字体随包提供。

## 许可证

项目采用 [GPL-3.0-or-later](LICENSE) 开源。Rust 渲染器、内置字体和公式资源的许可信息见[第三方声明](THIRD_PARTY_NOTICES.md)。
