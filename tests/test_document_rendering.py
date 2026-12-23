from __future__ import annotations

import struct
from typing import cast

import pytest

from takumi_py import (
    ColorScheme,
    Document,
    Fragment,
    ImageResource,
    LayoutOptions,
    RasterOptions,
    Renderer,
    ResourceSet,
    compile_document,
)

SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="30" height="20">'
    b'<path fill="currentColor" d="M0 0H30V20H0Z"/></svg>'
)


@pytest.mark.parametrize(
    ("tag", "pixel", "fill"),
    [("svg", (255, 0, 0, 255), "#f00"), ("img", (0, 0, 0, 255), "#000")],
)
def test_document_keeps_resources_across_compilation_and_renderers(
    tag: str, pixel: tuple[int, int, int, int], fill: str
) -> None:
    fragment = Fragment(
        {"type": "image", "tagName": tag, "src": "formula", "width": 30, "height": 20},
        ResourceSet(images=(ImageResource("formula", SVG),)),
    )
    compiled = compile_document(
        Document.from_node(
            {
                "type": "container",
                "style": {"display": "block", "color": "red"},
                "children": [fragment],
            }
        )
    )
    layout = LayoutOptions(width=30, height=20)
    first = Renderer().render(
        compiled, layout=layout, output=RasterOptions(format="raw")
    )
    second = Renderer().render(
        compiled, layout=layout, output=RasterOptions(format="raw")
    )
    assert first == second
    assert first == bytes(pixel) * (30 * 20)
    svg = Renderer().render_svg(compiled, layout=layout)
    assert f'fill="{fill}"' in svg


def test_document_canvas_uses_css_pixels_and_scale() -> None:
    document = Document.from_node(
        {"type": "container", "style": {"width": "20px", "height": "10px"}}
    )
    renderer = Renderer()
    layout = LayoutOptions(width=40, height=30)
    png = renderer.render(document, layout=layout, output=RasterOptions(scale=2))
    assert struct.unpack(">II", png[16:24]) == (80, 60)
    measured = renderer.measure(document, layout=layout)
    assert (measured.width, measured.height) == (20, 10)
    svg = renderer.render_svg(document, layout=layout)
    assert 'width="40"' in svg and 'height="30"' in svg


def test_document_inferred_canvas_scales_once() -> None:
    document = Document.from_node(
        {"type": "container", "style": {"width": "20px", "height": "10px"}}
    )
    png = Renderer().render(
        document,
        layout=LayoutOptions(width=None, height=None),
        output=RasterOptions(scale=2),
    )
    assert struct.unpack(">II", png[16:24]) == (40, 20)


def test_document_scaling_preserves_width_media_query() -> None:
    document = Document.from_html(
        '<div class="box"></div>',
        stylesheets=(
            (
                ".box { width: 100vw; height: 10px; background: blue }"
                "@media (min-width: 50px) { .box { background: red } }"
            ),
        ),
    )
    renderer = Renderer()
    for scale in (1, 2):
        pixels = renderer.render(
            document,
            layout=LayoutOptions(width=40, height=10),
            output=RasterOptions(format="raw", scale=scale),
        )
        assert pixels == bytes((0, 0, 255, 255)) * (40 * 10 * scale * scale)


@pytest.mark.parametrize(
    "value", [float("inf"), float("nan"), -1, 0, True, 1e40, 1e-50]
)
def test_document_output_rejects_invalid_scale(value: float) -> None:
    with pytest.raises(ValueError, match="scale"):
        RasterOptions(scale=value)


@pytest.mark.parametrize("width", [0, -1, True, 1.5, 2**32])
def test_document_layout_rejects_invalid_dimension(width: int) -> None:
    with pytest.raises(ValueError, match="width"):
        LayoutOptions(width=width)


def test_document_output_rejects_scaled_dimension_overflow() -> None:
    document = Document.from_html("hello")
    with pytest.raises(ValueError, match="scaled canvas"):
        Renderer().render(
            document,
            layout=LayoutOptions(width=2**32 - 1),
            output=RasterOptions(scale=2),
        )


def test_document_layout_rejects_invalid_options() -> None:
    with pytest.raises(ValueError, match="color_scheme"):
        LayoutOptions(color_scheme=cast(ColorScheme, "system"))
    with pytest.raises(TypeError, match="grapheme_images"):
        LayoutOptions(grapheme_images={"⭐": cast(str, 7)})
    with pytest.raises(ValueError, match="time_ms"):
        LayoutOptions(time_ms=2**63)
    with pytest.raises(TypeError, match="font_families"):
        LayoutOptions(font_families="Geist")
    with pytest.raises(TypeError, match="failed_font_files"):
        LayoutOptions(failed_font_files="font.woff")


def test_document_layout_copies_font_families() -> None:
    names = ["Geist"]
    options = LayoutOptions(font_families=names)
    names.append("Other")
    assert options.font_families == ("Geist",)


def test_legacy_canvas_dimensions_remain_output_pixels() -> None:
    png = Renderer().render_html(
        '<div style="width:20px;height:10px"></div>',
        width=40,
        height=30,
        device_pixel_ratio=2,
    )
    assert struct.unpack(">II", png[16:24]) == (40, 30)


def test_document_color_scheme_applies_to_needs_measurement_and_rendering() -> None:
    renderer = Renderer()
    document = compile_document(
        Document.from_html(
            '<div class="card"></div>',
            stylesheets=[
                (
                    ".card {width:1px; height:1px; background:red}"
                    "@media (prefers-color-scheme:dark) {"
                    ".card {width:2px; background:blue url(night)} }"
                )
            ],
        )
    )
    dark = LayoutOptions(width=None, color_scheme="dark")
    assert renderer.needs(document, layout=dark).images == ("night",)
    assert renderer.needs(document).images == ()
    assert renderer.measure(document, layout=dark).width == 2
    assert (
        renderer.render(document, layout=dark, output=RasterOptions(format="raw"))
        == bytes((0, 0, 255, 255)) * 2
    )
    assert 'fill="#00f"' in renderer.render_svg(document, layout=dark)


def test_document_grapheme_images_snapshot_resource_names() -> None:
    icons = {"👩‍💻": "developer"}
    layout = LayoutOptions(width=48, height=32, grapheme_images=icons)
    icons.clear()
    renderer = Renderer()
    doc = Document.from_html(
        "<div>👩‍💻</div>",
        resources=[ImageResource("developer", SVG.replace(b"currentColor", b"red"))],
    )
    raw = renderer.render(doc, layout=layout, output=RasterOptions(format="raw"))
    assert raw.count(bytes((255, 0, 0, 255))) > 50
