from pathlib import Path
from typing import cast

import pytest

from takumi_py import (
    AnimationScene,
    ColorScheme,
    Renderer,
    RenderOptions,
    TemplateRenderer,
)
from takumi_py.options import native_render_settings

BOX: dict[str, object] = {"type": "container", "className": "box"}
HTML = '<div class="box"></div>'
CSS = """
.box { width: 1px; height: 1px; background: red; }
@media (prefers-color-scheme: dark) {
    .box { width: 2px; background: blue; }
}
"""
RED = bytes((255, 0, 0, 255))
BLUE = bytes((0, 0, 255, 255))


def test_color_scheme_defaults_to_light_after_existing_positional_options() -> None:
    debug_border = False
    options = RenderOptions(
        1, 1, "raw", None, None, 16, 1, debug_border, 0, "none", None, None, None, "en"
    )
    assert options.lang == "en"
    assert options.color_scheme == "light"
    assert native_render_settings(options).color_scheme == "light"


def test_color_scheme_inherits_and_overrides_on_reused_compiled_content() -> None:
    renderer = Renderer(load_default_fonts=False)
    node = renderer.compile_node(BOX)
    stylesheets = [renderer.compile_stylesheet(CSS)]
    dark = RenderOptions(width=1, height=1, format="raw", color_scheme="dark")

    default = renderer.render_node(
        BOX, stylesheets=[CSS], width=1, height=1, format="raw"
    )
    inherited = renderer.render_compiled(node, stylesheets=stylesheets, options=dark)
    overridden = renderer.render_compiled(
        node, stylesheets=stylesheets, options=dark, color_scheme="light"
    )
    assert default == overridden == RED
    assert inherited == BLUE


def test_color_scheme_selects_layout_during_measurement() -> None:
    renderer = Renderer(load_default_fonts=False)
    options = RenderOptions(width=None, height=None)
    light = renderer.measure_html(HTML, stylesheets=[CSS], options=options)
    dark = renderer.measure_html(
        HTML, stylesheets=[CSS], options=options, color_scheme="dark"
    )
    assert light.width == 1
    assert dark.width == 2


def test_color_scheme_reaches_raster_and_svg_templates(tmp_path: Path) -> None:
    renderer = Renderer(load_default_fonts=False)
    (tmp_path / "box.html").write_text(HTML, encoding="utf-8")
    options = RenderOptions(width=1, height=1, format="raw")
    reusable = TemplateRenderer(tmp_path, renderer=renderer).render(
        "box.html", {}, stylesheets=[CSS], options=options, color_scheme="dark"
    )
    raster = renderer.render_template(
        "box.html",
        {},
        template_dir=tmp_path,
        stylesheets=[CSS],
        options=options,
        color_scheme="dark",
    )
    assert reusable == raster == BLUE

    svg = renderer.render_svg_template(
        "box.html",
        {},
        template_dir=tmp_path,
        stylesheets=[CSS],
        options=options,
        color_scheme="dark",
    )
    assert svg != renderer.render_svg_html(HTML, stylesheets=[CSS], options=options)


def test_color_scheme_reaches_sequences_and_animations() -> None:
    renderer = Renderer(load_default_fonts=False)
    scenes = [AnimationScene(BOX, duration_ms=1000)]
    dark = RenderOptions(width=1, height=1, format="raw", color_scheme="dark")
    frame = renderer.render_sequence_at_time(scenes, 0, stylesheets=[CSS], options=dark)
    assert frame == BLUE

    animation = renderer.render_animation(
        scenes, stylesheets=[CSS], options=dark, fps=1, format="apng"
    )
    assert animation != renderer.render_animation(
        scenes,
        stylesheets=[CSS],
        options=dark,
        color_scheme="light",
        fps=1,
        format="apng",
    )


def test_invalid_color_scheme_is_rejected() -> None:
    with pytest.raises(ValueError, match="color_scheme"):
        Renderer(load_default_fonts=False).render_node(
            BOX, width=1, height=1, color_scheme=cast(ColorScheme, "sepia")
        )
