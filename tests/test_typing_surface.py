import ast
from importlib.resources import files
import inspect
from typing import assert_type, get_type_hints

import takumi_py
from takumi_py import (
    CacheKindStats,
    CacheMemoryStats,
    CacheStats,
    CompiledDocument,
    ContainerNode,
    Document,
    Fragment,
    ImageNode,
    ImageResource,
    MeasuredNode,
    RasterImage,
    RawRgbaImage,
    RenderNeeds,
    ResourceSet,
    _core,
    compile_document,
    exceptions,
)
import takumi_py.math
from takumi_py.renderer import Renderer

RENDERER_PUBLIC_METHODS = {
    "cache_font",
    "cache_stats",
    "cached_fonts",
    "clear_fonts",
    "compile_html",
    "compile_keyframes",
    "compile_node",
    "compile_stylesheet",
    "compile_stylesheet_lossy",
    "encode_frames",
    "forget_font_file",
    "load_font_file",
    "measure_compiled",
    "measure",
    "measure_html",
    "measure_node",
    "needs",
    "rasterize",
    "register_font",
    "register_fonts",
    "render_animation",
    "render",
    "render_compiled",
    "render_html",
    "render_node",
    "render_sequence_at_time",
    "render_svg_compiled",
    "render_svg",
    "render_svg_html",
    "render_svg_node",
    "render_svg_template",
    "render_template",
    "unregister_font",
}


def test_package_declares_typing_artifacts() -> None:
    package = files("takumi_py")

    assert package.joinpath("py.typed").is_file()
    assert package.joinpath("_core.pyi").is_file()


def test_native_exports_exist_at_runtime() -> None:
    stub = ast.parse(
        files("takumi_py").joinpath("_core.pyi").read_text(encoding="utf-8")
    )
    declared = {
        item.name
        for item in stub.body
        if isinstance(item, (ast.ClassDef, ast.FunctionDef))
        and not item.name.startswith("_")
    }
    assert declared == set(_core.__all__)
    assert declared <= vars(_core).keys()
    for item in stub.body:
        if isinstance(item, ast.ClassDef) and item.name in declared:
            native = getattr(_core, item.name)
            for member in item.body:
                if isinstance(member, ast.FunctionDef):
                    assert hasattr(native, member.name), f"{item.name}.{member.name}"
    for name in exceptions.__all__:
        error = getattr(exceptions, name)
        assert error is getattr(_core, name)
        assert issubclass(error, exceptions.TakumiError)


def test_document_output_types() -> None:
    document = Document.from_html('<div style="width: 2px; height: 3px"></div>')
    renderer = Renderer()
    compiled = assert_type(compile_document(document), CompiledDocument)
    needs = assert_type(renderer.needs(compiled), RenderNeeds)
    measured = assert_type(renderer.measure(document), MeasuredNode)
    image = assert_type(renderer.rasterize(document), RasterImage)
    assert_type(image.to_fragment(), Fragment[ImageNode])
    assert_type(image.to_raw_source(), RawRgbaImage)
    assert needs.images == ()
    assert (measured.width, measured.height) == (2, 3)
    encoded = assert_type(image.encode(), bytes)
    assert encoded == renderer.render(document)


def test_renderer_public_surface_is_intentional_and_documented() -> None:
    public_methods = {
        name
        for name, value in vars(Renderer).items()
        if callable(value) and not name.startswith("_")
    }

    assert public_methods == RENDERER_PUBLIC_METHODS
    assert inspect.getdoc(Renderer.__init__) is not None
    assert all(inspect.getdoc(getattr(Renderer, name)) for name in public_methods)


def test_cache_stats_have_distinct_memory_and_counter_fields() -> None:
    stats = assert_type(Renderer().cache_stats(), CacheStats)
    memory = assert_type(stats["memory"], CacheMemoryStats)
    images = assert_type(stats["images"], CacheKindStats)
    glyphs = assert_type(stats["glyphs"], CacheKindStats)
    assert set(stats) == CacheStats.__required_keys__
    assert set(memory) == CacheMemoryStats.__required_keys__
    assert set(images) == set(glyphs) == CacheKindStats.__required_keys__


def test_mutable_image_input_becomes_an_immutable_snapshot() -> None:
    data = bytearray(b"image")
    resource = assert_type(ImageResource("logo", data), ImageResource[bytearray])
    snapshot = ResourceSet([resource])
    data.clear()
    assert assert_type(snapshot.images[0].data, bytes) == b"image"


def test_node_optional_keys_match_minimal_valid_inputs() -> None:
    assert ContainerNode.__required_keys__ == {"type"}
    assert ImageNode.__required_keys__ == {"type", "src"}
    assert RawRgbaImage.__required_keys__ == {"width", "height", "data"}


def test_public_annotations_resolve_at_runtime() -> None:
    for module in (takumi_py, takumi_py.math):
        for name in module.__all__:
            exported = getattr(module, name)
            if inspect.isfunction(exported):
                get_type_hints(exported)
            elif inspect.isclass(exported) and exported.__module__.startswith(
                "takumi_py"
            ):
                get_type_hints(exported)
                for attr, member in vars(exported).items():
                    if attr.startswith("_") and attr != "__init__":
                        continue
                    if isinstance(member, property):
                        target = member.fget
                    elif isinstance(member, (classmethod, staticmethod)):
                        target = member.__func__
                    else:
                        target = member
                    if inspect.isfunction(target):
                        get_type_hints(target)
