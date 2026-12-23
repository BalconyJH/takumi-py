# Renderer

`Renderer` 是编译、测量、静态渲染、SVG、动画和可复用文档的主要入口。

`Renderer(cache_max_bytes=...)` 设置图片、字形和其他渲染资源共享的预算。
`cache_stats()` 报告该渲染器的缓存使用情况。`font_cache_max_bytes` 单独限制通过
`cache_font` 缓存的字体。详见[缓存预算](../../guides/resources.md#cache-budgets)。

`Renderer.cache_stats()` 返回 `CacheStats` 字典。其中 `memory` 的类型为
`CacheMemoryStats`，包含当前字节数 `current` 和峰值字节数 `high`。`images` 与
`glyphs` 的类型均为 `CacheKindStats`，包含 `current`、`hits`、`misses` 和
`evictions`。这三种类型都可以直接从 `takumi_py` 导入。

::: takumi_py.renderer.set_glyph_cache_max_bytes

::: takumi_py.renderer.Renderer
    options:
      members:
        - __init__
        - cache_stats
        - render
        - rasterize
        - needs
        - measure
        - render_svg
        - compile_node
        - compile_stylesheet
        - compile_stylesheet_lossy
        - compile_keyframes
        - register_font
        - register_fonts
        - cache_font
        - cached_fonts
        - load_font_file
        - forget_font_file
        - unregister_font
        - clear_fonts
        - render_compiled
        - measure_compiled
        - render_node
        - measure_node
        - compile_html
        - render_html
        - measure_html
        - render_template
        - render_svg_compiled
        - render_svg_node
        - render_svg_html
        - render_svg_template
        - render_sequence_at_time
        - render_animation
        - encode_frames

## CompiledHtml { #compiledhtml }

::: takumi_py.renderer.CompiledHtml
    options:
      members:
        - node
        - stylesheets

## 位图对象 { #raster-images }

::: takumi_py.raster.RasterImage
    options:
      members:
        - from_raw
        - width
        - height
        - size
        - stride
        - nbytes
        - data
        - tobytes
        - encode
        - to_raw_source
        - to_fragment

## 文档 API { #document-apis }

文档 API 是下一主版本预览。这些能力是增量的，现有渲染入口继续保持兼容和当前的像素
尺寸语义。

`CompiledDocument` 会把编码后的图片字节复制一次到不透明的原生快照。它的渲染器方法借用
该快照，解码后的图片仍保留在所选用渲染器的资源缓存中。`resource_urls()` 是节点和
样式表图片引用去重后的并集。`missing_resources()` 是保守诊断，不会阻止渲染。
`with_resources()` 可在不重新编译节点或样式表的情况下附加图片资源。

::: takumi_py.document.Document

::: takumi_py.document.Fragment

::: takumi_py.document.ResourceSet

::: takumi_py.document.CompiledDocument

::: takumi_py.document.compile_document

::: takumi_py.options.LayoutOptions

::: takumi_py.options.RasterOptions
