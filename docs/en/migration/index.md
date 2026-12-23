---
icon: lucide/route
---

# Migration

Migration guides describe behavioral changes and required code changes between Takumi
core versions. They do not duplicate the commit-by-commit record in the changelog.

The `0.5.x` preview upgrades Takumi from 2.20.0 to 2.23.2 and `takumi-core` from
0.36.0 to 0.40.1. Glyphs now share the renderer's [cache budget](../guides/resources.md#cache-budgets)
with images. Set [`color_scheme`](../guides/rendering.md#color-scheme) and
[`grapheme_images`](../guides/resources.md#grapheme-images) in `RenderOptions` or,
for documents, in [`LayoutOptions`](../guides/documents.md#layout-in-css-pixels).

An SVG used as an image now resolves `currentColor` against its own color
(black by default). To inherit the surrounding text color, use inline SVG or
set `"tagName": "svg"` on the image node. Math nodes and fragments already
set this field. For a formula rendered as an HTML `<img>`, set `MathOptions.color`.

<div class="grid cards" markdown>

-   :material-numeric-2-box:{ .lg .middle } **Takumi v2**

    Resource ownership, HTML parsing, font descriptors, language behavior, and output
    changes.

    [:octicons-arrow-right-24: Open migration guide](takumi-v2.md)

-   :material-update:{ .lg .middle } **Takumi 2.17**

    Font subsets by `unicode_range`, deprecated `subset_of` and Floyd–Steinberg
    dithering, animation frame-rate limits, and Chrome-aligned rendering.

    [:octicons-arrow-right-24: Open migration guide](takumi-2.17.md)

-   :material-update:{ .lg .middle } **Takumi 2.20**

    Cascade-aware resource discovery, HTML `<style>` extraction, `@font-face`
    files, and additional rendering changes.

    [:octicons-arrow-right-24: Open migration guide](takumi-2.20.md)

-   :material-image-multiple:{ .lg .middle } **Static rendering**

    Owned raster images, repeated encoding, template-to-document conversion, and
    conservative image resource discovery.

    [:octicons-arrow-right-24: Open migration guide](static-rendering.md)

</div>

!!! tip "Read both migration guidance and release history"

    Before upgrading, also review the
    [changelog](https://github.com/BalconyJH/takumi-py/blob/main/CHANGELOG.md)
    entries between your current and target versions.
