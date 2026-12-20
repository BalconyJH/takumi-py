from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import TypeAlias

from jinja2 import Environment, FileSystemLoader, select_autoescape

from takumi_py.document import Document, ResourceSet
from takumi_py.options import (
    UNSET,
    ColorScheme,
    DitheringAlgorithm,
    HtmlOptions,
    ImageOutputFormat,
    ImageResourceInput,
    KeyframesInput,
    RenderOptions,
    UnsetType,
)
from takumi_py.renderer import Renderer

Filter: TypeAlias = Callable[..., object]
__all__ = [
    "Filter",
    "TemplateRenderer",
    "create_environment",
    "render_template_to_document",
    "render_template_to_html",
]


def create_environment(
    template_dir: str | Path,
    *,
    filters: Mapping[str, Filter] | None = None,
) -> Environment:
    environment = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape(
            enabled_extensions=("html", "xml", "jinja"),
            default_for_string=False,
        ),
    )

    if filters:
        environment.filters.update(filters)

    return environment


def render_template_to_html(
    template_name: str,
    context: Mapping[str, object],
    *,
    template_dir: str | Path | None = None,
    filters: Mapping[str, Filter] | None = None,
    environment: Environment | None = None,
) -> str:
    environment = _resolve_environment(
        template_dir,
        filters=filters,
        environment=environment,
    )
    return environment.get_template(template_name).render(**context)


def render_template_to_document(
    template_name: str,
    context: Mapping[str, object],
    *,
    template_dir: str | Path | None = None,
    filters: Mapping[str, Filter] | None = None,
    environment: Environment | None = None,
    resources: ResourceSet | Iterable[ImageResourceInput] = (),
    stylesheets: Iterable[str] = (),
    html_options: HtmlOptions | None = None,
) -> Document:
    """Render a Jinja template and snapshot the result as a ``Document``.

    Template loading and rendering finish before document construction. The
    returned document keeps only the rendered HTML, copied stylesheet inputs,
    resource bytes, and parser options; it does not retain the Jinja environment.
    """
    html = render_template_to_html(
        template_name,
        context,
        template_dir=template_dir,
        filters=filters,
        environment=environment,
    )
    return Document.from_html(
        html,
        resources=resources,
        stylesheets=stylesheets,
        html_options=html_options,
    )


def _resolve_environment(
    template_dir: str | Path | None,
    *,
    filters: Mapping[str, Filter] | None,
    environment: Environment | None,
) -> Environment:
    if environment is not None and template_dir is not None:
        raise ValueError("template_dir and environment are mutually exclusive")

    if environment is None:
        return create_environment(template_dir or ".", filters=filters)

    if filters:
        environment.filters.update(filters)

    return environment


class TemplateRenderer:
    def __init__(
        self,
        template_dir: str | Path | None = None,
        *,
        filters: Mapping[str, Filter] | None = None,
        renderer: Renderer | None = None,
        environment: Environment | None = None,
    ) -> None:
        self._renderer = renderer
        self._environment = _resolve_environment(
            template_dir,
            filters=filters,
            environment=environment,
        )

    @property
    def environment(self) -> Environment:
        return self._environment

    def document(
        self,
        template_name: str,
        context: Mapping[str, object],
        *,
        resources: ResourceSet | Iterable[ImageResourceInput] = (),
        stylesheets: Iterable[str] = (),
        html_options: HtmlOptions | None = None,
    ) -> Document:
        """Render a template into an immutable document for any renderer output.

        This method uses the environment configured on this instance and does
        not render or encode an image. Pass the returned document to
        ``Renderer.render``, ``Renderer.measure``, or ``Renderer.render_svg``.
        """
        return render_template_to_document(
            template_name,
            context,
            environment=self._environment,
            resources=resources,
            stylesheets=stylesheets,
            html_options=html_options,
        )

    def render(
        self,
        template_name: str,
        context: Mapping[str, object],
        *,
        stylesheets: Sequence[str] | None = None,
        keyframes: KeyframesInput | UnsetType | None = UNSET,
        html_options: HtmlOptions | None = None,
        options: RenderOptions | None = None,
        width: int | UnsetType | None = UNSET,
        height: int | UnsetType | None = UNSET,
        format: ImageOutputFormat | UnsetType = UNSET,
        quality: int | UnsetType | None = UNSET,
        lossless: bool | UnsetType | None = UNSET,
        font_size: float | UnsetType = UNSET,
        device_pixel_ratio: float | UnsetType = UNSET,
        draw_debug_border: bool | UnsetType = UNSET,
        time_ms: int | UnsetType = UNSET,
        dithering: DitheringAlgorithm | UnsetType = UNSET,
        images: Sequence[ImageResourceInput] | UnsetType | None = UNSET,
        font_families: Sequence[str] | UnsetType | None = UNSET,
        lang: str | UnsetType | None = UNSET,
        color_scheme: ColorScheme | UnsetType = UNSET,
        grapheme_images: Mapping[str, str] | UnsetType | None = UNSET,
    ) -> bytes:
        html = self._environment.get_template(template_name).render(**context)
        renderer = self._renderer
        if renderer is None:
            renderer = self._renderer = Renderer()
        return renderer.render_html(
            html,
            stylesheets=stylesheets,
            keyframes=keyframes,
            html_options=html_options,
            options=options,
            width=width,
            height=height,
            format=format,
            quality=quality,
            lossless=lossless,
            font_size=font_size,
            device_pixel_ratio=device_pixel_ratio,
            draw_debug_border=draw_debug_border,
            time_ms=time_ms,
            dithering=dithering,
            images=images,
            font_families=font_families,
            lang=lang,
            color_scheme=color_scheme,
            grapheme_images=grapheme_images,
        )
