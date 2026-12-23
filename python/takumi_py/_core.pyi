from collections.abc import Sequence
from typing import TypeAlias, TypedDict, final, type_check_only

from takumi_py.options import (
    AnimationEncodeOptions,
    FontResourceInput,
    HtmlStylePresets,
    ImageOutputFormat,
    ImageResource,
    KeyframesInput,
    NativeRenderSettings,
    RenderOptions,
)
from takumi_py.types import (
    CacheStats,
    NodeInput,
    RawAnimationFrame,
    _MeasuredNodeOutput,
)

__all__ = [
    "AnimationError",
    "CompiledNode",
    "CompiledResources",
    "CompiledStyleSheet",
    "FontError",
    "HtmlParseError",
    "NativeRenderer",
    "NodeDecodeError",
    "NodeValidationError",
    "RasterImage",
    "RenderError",
    "ResourceError",
    "StyleSheetError",
    "TakumiError",
    "UnsupportedFormatError",
    "compile_html",
    "compile_keyframes",
    "compile_node",
    "compile_resources",
    "compile_stylesheet",
    "merge_stylesheets",
    "parse_html",
    "set_glyph_cache_max_bytes",
]

class TakumiError(Exception): ...
class HtmlParseError(TakumiError): ...
class NodeValidationError(TakumiError): ...
class NodeDecodeError(TakumiError): ...
class StyleSheetError(TakumiError): ...
class RenderError(TakumiError): ...
class ResourceError(TakumiError): ...
class FontError(TakumiError): ...
class AnimationError(TakumiError): ...
class UnsupportedFormatError(TakumiError): ...

@final
class CompiledNode:
    def resource_urls(self) -> list[str]: ...

@final
class CompiledStyleSheet:
    def resource_urls(self) -> list[str]: ...

@final
class CompiledResources:
    def merged(self, resources: Sequence[ImageResource]) -> CompiledResources: ...

@final
class RasterImage:
    @staticmethod
    def from_raw(data: bytes, width: int, height: int) -> RasterImage: ...
    @property
    def width(self) -> int: ...
    @property
    def height(self) -> int: ...
    def tobytes(self) -> bytes: ...
    def encode(
        self,
        *,
        format: ImageOutputFormat = "png",
        quality: int | None = None,
        lossless: bool | None = None,
    ) -> bytes: ...

_Scenes: TypeAlias = Sequence[tuple[CompiledNode, int]]

def compile_node(node: NodeInput) -> CompiledNode: ...
def compile_resources(resources: Sequence[ImageResource]) -> CompiledResources: ...
def compile_html(
    html: str,
    *,
    presets: HtmlStylePresets = "chromium",
    tailwind_property: str | None = None,
    max_depth: int | None = None,
) -> CompiledNode: ...
def compile_stylesheet(
    css: str,
    *,
    strict: bool = True,
) -> CompiledStyleSheet: ...
def parse_html(
    html: str,
    *,
    presets: HtmlStylePresets = "chromium",
    tailwind_property: str | None = None,
    max_depth: int | None = None,
) -> tuple[CompiledNode, list[str]]: ...
def compile_keyframes(keyframes: KeyframesInput) -> CompiledStyleSheet: ...
def merge_stylesheets(
    stylesheets: Sequence[CompiledStyleSheet],
) -> CompiledStyleSheet: ...
def set_glyph_cache_max_bytes(max_bytes: int) -> None: ...

@type_check_only
class _KeyframeOptions(TypedDict):
    keyframes: KeyframesInput

@final
class NativeRenderer:
    def __new__(
        cls,
        *,
        load_default_fonts: bool = True,
        fonts: Sequence[FontResourceInput] | None = None,
        cache_max_bytes: int | None = None,
        font_cache_max_bytes: int | None = None,
    ) -> NativeRenderer: ...
    def cache_stats(self) -> CacheStats: ...
    def compile_node(self, node: NodeInput) -> CompiledNode: ...
    def compile_html(
        self,
        html: str,
        *,
        presets: HtmlStylePresets = "chromium",
        tailwind_property: str | None = None,
        max_depth: int | None = None,
    ) -> CompiledNode: ...
    def compile_stylesheet(self, css: str) -> CompiledStyleSheet: ...
    def compile_stylesheet_lossy(self, css: str) -> CompiledStyleSheet: ...
    def compile_keyframes(self, keyframes: _KeyframeOptions) -> CompiledStyleSheet: ...
    def register_font(self, font: FontResourceInput) -> list[str]: ...
    def register_fonts(self, fonts: Sequence[FontResourceInput]) -> list[str]: ...
    def cache_font(self, font: FontResourceInput, key: str) -> list[str]: ...
    def cached_fonts(self, key: str, pin: bool = False) -> list[str] | None: ...
    def unregister_font(self, family: str) -> bool: ...
    def clear_fonts(self) -> None: ...
    def load_font_file(self, url: str, data: bytes) -> None: ...
    def forget_font_file(self, url: str) -> bool: ...
    def needs_compiled(
        self,
        node: CompiledNode,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
    ) -> tuple[list[str], list[int], list[str]]: ...
    def render_compiled(
        self,
        node: CompiledNode,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
        encoding: RenderOptions,
    ) -> bytes: ...
    def measure_compiled(
        self,
        node: CompiledNode,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
    ) -> _MeasuredNodeOutput: ...
    def rasterize_compiled(
        self,
        node: CompiledNode,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
    ) -> RasterImage: ...
    def render_svg_compiled(
        self,
        node: CompiledNode,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
    ) -> str: ...
    def render_sequence_at_time_compiled(
        self,
        scenes: _Scenes,
        time_ms: int,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
        encoding: RenderOptions,
    ) -> bytes: ...
    def render_animation_compiled(
        self,
        scenes: _Scenes,
        stylesheets: Sequence[CompiledStyleSheet],
        settings: NativeRenderSettings,
        fps: int,
        encoding: AnimationEncodeOptions,
    ) -> bytes: ...
    def encode_frames(
        self,
        frames: Sequence[RawAnimationFrame],
        encoding: AnimationEncodeOptions,
    ) -> bytes: ...
