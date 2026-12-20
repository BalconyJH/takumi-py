# Rendering model

`Renderer` follows one pipeline regardless of the source representation:

```mermaid
flowchart LR
    A["Node tree"] --> C["Compile"]
    B["HTML + stylesheets"] --> P["Parse"] --> C
    T["Jinja template"] --> B
    C --> D["Compiled node"]
    D --> L["Layout"]
    L --> M["Measurement"]
    L --> R["Raster image or RasterImage"]
    L --> S["SVG"]
    L --> N["Animation"]
```

This page covers the stages every input shares: choosing an input, compiling it, and
configuring a render. [HTML and CSS](html.md) covers parsing, and
[Output formats](output.md) covers what a render produces.

## Choose an input

| Input | Entry points | Guide |
| --- | --- | --- |
| Node tree | `render_node`, `measure_node`, `render_svg_node` | [Node trees](#node-trees) |
| HTML | `render_html`, `measure_html`, `render_svg_html` | [HTML and CSS](html.md) |
| Jinja template | `render_template`, `render_svg_template`, `TemplateRenderer` | [Jinja templates](templates.md) |
| Compiled node | `render_compiled`, `measure_compiled`, `render_svg_compiled` | [Compile and reuse](#compile-and-reuse) |
| Document | `render`, `rasterize`, `measure`, `render_svg` | [Documents](documents.md) |
| Scene sequence | `render_animation`, `render_sequence_at_time` | [Animation](animation.md) |

## Node trees

A node tree is a mapping with a `type` of `"container"`, `"text"`, or `"image"`. Styles
use camel-cased CSS property names, and containers nest children:

```python
from takumi_py import Renderer

png = Renderer().render_node(
    {
        "type": "container",
        "style": {
            "width": "320px",
            "height": "160px",
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "center",
            "backgroundColor": "white",
        },
        "children": [
            {"type": "text", "text": "Hello", "style": {"fontSize": "48px"}},
        ],
    },
    width=320,
    height=160,
)
```

Every node also accepts `className`, `id`, `tagName`, and `attributes` for selectors,
`tw` for Tailwind classes, and `dir` and `lang` metadata. `TextNode`, `ImageNode`, and
`ContainerNode` describe these shapes for type checkers.

A node tree may contain at most 512 nodes along any root-to-leaf path. Node mappings
past that limit raise `NodeDecodeError` from the native decoder. Passing `validate=True`
runs the Python validation first and raises `NodeValidationError` for excessive depth.
Pass `validate=True` to a node entry point to check the mapping in Python before it
reaches the native decoder. Validation raises `NodeValidationError`; without it, a
malformed node raises `NodeDecodeError` from the decoder.

## Compile and reuse

For one render, call `render_node` or `render_html` directly. When the same content is
rendered repeatedly, move parsing and stylesheet compilation out of the hot path:

```python
from takumi_py import Renderer

renderer = Renderer()
compiled = renderer.compile_node({"type": "text", "text": "Reusable"})
stylesheet = renderer.compile_stylesheet("span { font-size: 32px; }")

png = renderer.render_compiled(
    compiled,
    stylesheets=[stylesheet],
    width=320,
    height=160,
)
```

`compile_html` returns a `CompiledHtml` bundle rather than a bare `CompiledNode`.
`compiled.stylesheets` already contains CSS extracted from eligible `<style>`
elements. Pass the node and stylesheets separately to the compiled APIs. Put explicit
author CSS first, as shown below, because it is applied before the extracted document
styles:

```python
from takumi_py import Renderer

renderer = Renderer()
compiled = renderer.compile_html('<div class="card">Reusable HTML</div>')
stylesheets = (
    renderer.compile_stylesheet(".card { width: 320px; height: 160px; color: black; }"),
    *compiled.stylesheets,
)

png = renderer.render_compiled(
    compiled.node,
    stylesheets=stylesheets,
    width=320,
    height=160,
)
```

Do not pass the `CompiledHtml` wrapper itself to `render_compiled` or
`measure_compiled`; those methods accept `CompiledNode`.

## Render options

For node, HTML, template, and animation calls, pass settings as keywords or group
them in `RenderOptions`. The [document API](documents.md#layout-in-css-pixels) uses
`LayoutOptions` for layout settings such as `color_scheme` and `grapheme_images`.

```python
from takumi_py import RenderOptions, Renderer

options = RenderOptions(
    width=None,
    height=None,
    format="raw",
    device_pixel_ratio=2.0,
    dithering="ordered-bayer",
)

raw = Renderer().render_node(
    {
        "type": "container",
        "style": {
            "width": "240px",
            "height": "120px",
            "backgroundColor": "white",
        },
    },
    options=options,
)
```

An explicit keyword argument overrides the matching `RenderOptions` field for that call,
so `render_node(node, options=options, format="png")` keeps every other field of
`options`. The binding still rejects contradictory combinations, such as a lossy
`quality` together with `lossless=True`.

### Color scheme

`color_scheme` sets the preference that CSS `prefers-color-scheme` queries match.
It defaults to `"light"`. The stylesheet supplies the colors for each scheme.

```python
from takumi_py import AnimationScene, Renderer, RenderOptions, TextNode

renderer = Renderer()
css = """
.badge { color: #111827; background: white; }
@media (prefers-color-scheme: dark) {
  .badge { color: white; background: #111827; }
}
"""
badge: TextNode = {"type": "text", "className": "badge", "text": "Saving"}
done: TextNode = {"type": "text", "className": "badge", "text": "Saved"}

png = renderer.render_node(badge, stylesheets=[css], color_scheme="dark")
dark = RenderOptions(color_scheme="dark")
layout = renderer.measure_node(badge, stylesheets=[css], options=dark)
svg = renderer.render_svg_node(badge, stylesheets=[css], options=dark)
scenes = [AnimationScene(badge, duration_ms=500), AnimationScene(done, duration_ms=500)]
animation = renderer.render_animation(scenes, stylesheets=[css], options=dark)
```

Each method above also accepts `color_scheme="dark"` directly, as does
`render_sequence_at_time`. If the media query changes layout, use the same scheme
for measurement and output.

## Viewport

The default viewport is 1200×630. Pass `width=None` or `height=None` to infer that
dimension from layout. Fix both dimensions when output must be repeatable across calls.

## Parameter contracts

The native boundary validates values before rendering:

| Parameter | Contract |
| --- | --- |
| `width`, `height` | `None` for layout inference, otherwise a positive integer |
| `font_size` | Finite number greater than zero |
| `device_pixel_ratio` | Finite number greater than zero |
| `time_ms` | Non-negative integer |
| `color_scheme` | `"light"` (default) or `"dark"` |
| render-level `lang` | `None` or a valid BCP-47 language tag |
| `quality` | Integer from 0 through 100 |
| `lossless` | Supported only for WebP; `lossless=True` cannot be combined with `quality` |
| `dithering` | `"none"` or `"ordered-bayer"`; `"floyd-steinberg"` is a deprecated alias of `"ordered-bayer"` |

Invalid numeric values and contradictory encoder options raise `ValueError`. Format
names the binding does not recognize raise the format or animation exception described
in the [exception reference](../reference/exceptions.md).

See the runnable
[`examples/render_node.py`](https://github.com/BalconyJH/takumi-py/blob/main/examples/render_node.py)
and
[`examples/render_options_measure.py`](https://github.com/BalconyJH/takumi-py/blob/main/examples/render_options_measure.py)
examples.
