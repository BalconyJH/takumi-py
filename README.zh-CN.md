<div align="center">

# takumi-py

[![PyPI 版本](https://img.shields.io/pypi/v/takumi-py?logo=pypi&logoColor=white)](https://pypi.org/project/takumi-py/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](#快速开始)
[![CI 状态](https://img.shields.io/github/actions/workflow/status/BalconyJH/takumi-py/ci.yml?branch=main&label=CI&logo=githubactions&logoColor=white)](https://github.com/BalconyJH/takumi-py/actions/workflows/ci.yml?query=branch%3Amain)
[![许可证](https://img.shields.io/badge/license-GPL--3.0--or--later-28785F)](LICENSE)

[![类型检查：Pyrefly](https://img.shields.io/badge/types-Pyrefly-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![格式检查：Ruff 和 rustfmt](https://img.shields.io/badge/format-Ruff%20%2B%20rustfmt-654FF0?logo=ruff&logoColor=white)](.github/workflows/ci.yml)
[![文档部署](https://img.shields.io/github/deployments/BalconyJH/takumi-py/github-pages?label=docs&logo=githubpages&logoColor=white)](https://balconyjh.github.io/takumi-py/zh/)
[![本地检查：prek](https://img.shields.io/badge/hooks-prek-F05032?logo=git&logoColor=white)](prek.toml)

用 Python 把 HTML、Jinja 模板和节点树渲染成图片。底层使用 Rust 编写的 [Takumi](https://github.com/kane50613/takumi)，无需启动浏览器。

[English](README.md) · **简体中文** · [快速开始](#快速开始) · [中文文档](https://balconyjh.github.io/takumi-py/zh/) · [示例](examples/) · [版本发布](https://github.com/BalconyJH/takumi-py/releases)

</div>

## 能力与支持矩阵

| 场景 | 入口示例 | 输出格式 |
| --- | --- | --- |
| 生成卡片或报表 | [HTML](examples/render_html.py)、[Jinja](examples/render_template.py)、[节点树](examples/render_node.py) | PNG、JPEG、WebP、ICO、原始 RGBA |
| 测量布局或导出矢量图 | [选项与测量](examples/render_options_measure.py) | 布局树、SVG |
| 制作动画或编码已有帧 | [动画](examples/render_animation.py) | WebP、APNG、GIF |
| 复用文档与公式排版 *（0.5.x）* | [静态文档](examples/render_static.py)、[TeX 公式](examples/render_math.py) | 保留位图、显式 SVG 公式片段 |

预构建的 `cp311-abi3` wheel 覆盖 Linux（`manylinux2014` 与 `musllinux_1_2`，x86_64/aarch64）、macOS（arm64/x86_64）和 Windows（x64/arm64）。批量渲染时复用同一个 `Renderer` 可保留字体与资源缓存。内置 Geist 字体仅覆盖拉丁字符，**渲染中文请先[注册中文字体](examples/render_resources.py)**；渲染器不会下载 URL、执行网页 JavaScript 或自动加载系统字体。详见[支持矩阵](https://balconyjh.github.io/takumi-py/zh/latest/reference/support/)。

## 快速开始

### 1. 安装

需要 Python 3.11 或更高版本，任选 **uv** 或 **pip** 安装；需要本地 TeX 公式排版时安装可选的 `math` 扩展。

```sh
uv add takumi-py
# 或
python -m pip install takumi-py
# 包含可选的 TeX 公式排版
uv add "takumi-py[math]"
```

### 2. 渲染第一张图片

将下面的脚本保存为 `report.py`，执行 `uv run python report.py`（或 `python report.py`），即可生成一张 1200 × 400 的 PNG 卡片（`week.png`）。修改 `runs` 中的七个数字即可同步更新总数与柱高。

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

### 3. 体验 0.5.x 新特性

上面的周报示例同时兼容 0.4.x 与 0.5.x。以下能力已在当前源码分支实现（可能早于 [PyPI 发布版](https://pypi.org/project/takumi-py/)）：

- **一次编译，多次输出**：[编译静态文档](examples/render_static.py)，检查所需字体与图片资源、测量布局，并将同一张位图编码为多种格式。
- **深色模式、自定义表情与缓存统计**：通过 `color_scheme="dark"` 匹配深色 CSS，通过 `grapheme_images` 传入自定义字形图片，用 `Renderer.cache_stats()` 查看缓存复用情况。
- **本地 TeX 公式排版**：安装 `math` 依赖后，[将 TeX 排版为显式 SVG 片段](examples/render_math.py)；首次缓存未命中时会在独立工作进程中启动内置 MathJax。

## 性能表现

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/readme-bench-dark.png">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/readme-bench-light.png">
  <img alt="Apple Silicon 平台上 takumi-py、litehtml v0.10 与 skia-python 的性能基准对比" src=".github/assets/readme-bench-light.png">
</picture>

- **对比 `litehtml` v0.10（Cairo/Pango）**：`takumi-py` 在纯 HTML/CSS 排版上快 **5.9×–8.5×**，原始位图渲染快 **2.2×–5.6×**，端到端 PNG 快 **6.0×–8.9×**；4 线程并发时 Rust 释放 GIL 可达 **2,077 RAW / 828 PNG img/s**，而 Cairo/Pango 受限于内部 FreeType 全局锁无法多核扩展。
- **对比 `skia-python`（直接 2D Canvas）**：Skia 跳过 HTML/CSS 解析与排版，因此在单线程原始位图绘制上比 `takumi-py` 快 **1.5×–4.5×**（`0.53–0.93 ms`）；而在端到端 PNG 与多线程并发下，`takumi-py` 依靠快速 PNG 编码（代价是照片类贴图体积略大，`image_grid` 为 69 KB 对比 49–50 KB）与释放 GIL 领先。

完整测试方法与本地复现步骤见 [benchmarks/](benchmarks/README.md)。

## 从源码构建

需要 **uv**、**Make** 以及 [rust-toolchain.toml](rust-toolchain.toml) 指定的 Rust 工具链。

```sh
git submodule update --init --recursive
uv sync --locked --all-groups --all-extras
make check
make docs-build
```

[开发指南](docs/zh/maintainers/development.md) · [发布指南](docs/zh/maintainers/releasing.md) · [变更日志](CHANGELOG.md) · [API 参考](docs/zh/reference/api/renderer.md)

## 致谢

- [Takumi](https://github.com/kane50613/takumi) 提供了底层的 Rust 布局与渲染引擎。
- [PyO3](https://github.com/PyO3/pyo3) 与 [maturin](https://github.com/PyO3/maturin) 支持了 Python 扩展绑定与 `abi3` wheel 构建。
- [MathJax](https://github.com/mathjax/MathJax) 与 [MiniRacer](https://github.com/bpcreech/PyMiniRacer) 为可选的 `math` 扩展提供了本地 TeX 到 SVG 排版能力。
- [Geist](https://vercel.com/font) 作为内置默认拉丁无衬线字体随包提供。

## 许可证

项目采用 [GPL-3.0-or-later](LICENSE) 开源。Rust 渲染器、内置字体和公式资源的许可信息见[第三方声明](THIRD_PARTY_NOTICES.md)。
