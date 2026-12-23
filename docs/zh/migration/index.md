---
icon: lucide/route
---

# 迁移

迁移指南描述 Takumi 核心版本之间的行为变化和必需的代码改动，不重复变更日志中逐个提交的
记录。

`0.5.x` 预览版将 Takumi 从 2.20.0 升级到 2.23.2，将 `takumi-core` 从 0.36.0 升级到
0.40.1。字形与图片现在共享渲染器的[缓存预算](../guides/resources.md#cache-budgets)。
可在 `RenderOptions` 中设置 [`color_scheme`](../guides/rendering.md#color-scheme) 和
[`grapheme_images`](../guides/resources.md#grapheme-images)。使用文档 API 时，请在
[`LayoutOptions`](../guides/documents.md#layout-in-css-pixels) 中设置这两项。

作为图片载入的 SVG 现在用自身颜色解析 `currentColor`，默认为黑色。如需继承周围文字的颜色，
请使用内联 SVG，或在图片节点中设置 `"tagName": "svg"`。公式节点和片段已自动设置此字段。
以 HTML `<img>` 输出公式时，可通过 `MathOptions.color` 指定颜色。

<div class="grid cards" markdown>

-   :material-numeric-2-box:{ .lg .middle } **Takumi v2**

    资源归属、HTML 解析、字体描述符、语言行为和输出方面的变化。

    [:octicons-arrow-right-24: 打开迁移指南](takumi-v2.md)

-   :material-update:{ .lg .middle } **Takumi 2.17**

    按 `unicode_range` 划分的字体子集、弃用的 `subset_of` 与 Floyd–Steinberg 抖动、
    动画帧率上限，以及与 Chrome 对齐的渲染。

    [:octicons-arrow-right-24: 打开迁移指南](takumi-2.17.md)

-   :material-update:{ .lg .middle } **Takumi 2.20**

    级联感知的资源发现、HTML `<style>` 提取、`@font-face` 文件，以及更多渲染变化。

    [:octicons-arrow-right-24: 打开迁移指南](takumi-2.20.md)

-   :material-image-multiple:{ .lg .middle } **静态渲染**

    自有位图、重复编码、模板到文档的转换，以及保守的图片资源发现。

    [:octicons-arrow-right-24: 打开迁移指南](static-rendering.md)

</div>

!!! tip "同时阅读迁移指南和发布历史"

    升级前，还请查阅当前版本与目标版本之间的
    [变更日志](https://github.com/BalconyJH/takumi-py/blob/main/CHANGELOG.md) 条目。
