from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
import ctypes
import os
from pathlib import Path
import struct
import sys
import tempfile
from typing import Any, Literal, Protocol

from fixtures import GEIST_FONT_PATH, Scenario

ImageFormat = Literal["png", "jpeg", "raw"]
NATIVE_BUILD_DIR = Path(__file__).resolve().parent / ".build"


class BenchEngine(Protocol):
    name: str
    version: str

    def prepare(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> None: ...

    def render_once(self) -> bytes: ...

    def render_cold(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> bytes: ...

    def render_batch(self, count: int, concurrency: int) -> None: ...

    def close(self) -> None: ...


def image_dimensions(
    data: bytes,
    image_format: ImageFormat,
    expected_size: tuple[int, int],
) -> tuple[int, int]:
    if image_format == "raw":
        expected_bytes = expected_size[0] * expected_size[1] * 4
        if len(data) != expected_bytes:
            raise ValueError(
                f"Expected {expected_bytes} raw RGBA/ARGB bytes, got {len(data)}"
            )
        return expected_size
    if image_format == "png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Output is not a valid PNG")
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height)
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Output is not a valid JPEG")
    idx = 2
    while idx + 9 < len(data):
        if data[idx] != 0xFF:
            idx += 1
            continue
        marker = data[idx + 1]
        if marker in {0xC0, 0xC1, 0xC2}:
            height, width = struct.unpack(">HH", data[idx + 5 : idx + 9])
            return int(width), int(height)
        length = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
        idx += 2 + length
    raise ValueError("Could not find JPEG dimensions")


class TakumiHtmlEngine:
    name = "takumi-html"

    def __init__(self) -> None:
        from importlib.metadata import version

        import takumi_py

        self._takumi = takumi_py
        self.version = version("takumi-py")
        self._renderer = takumi_py.Renderer()
        self._scenario: Scenario | None = None
        self._format: ImageFormat = "png"
        self._scale = 1
        self._options: Any = None

    def prepare(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> None:
        self._scenario = scenario
        self._format = image_format
        self._scale = scale
        self._options = self._takumi.RenderOptions(
            width=scenario.width,
            height=scenario.height,
            device_pixel_ratio=float(scale),
            format=image_format,
            quality=85 if image_format == "jpeg" else None,
            images=tuple(scenario.images.items()) or None,
        )

    def layout_only(self) -> int:
        assert self._scenario is not None
        node = self._renderer.measure_html(
            self._scenario.html,
            stylesheets=[self._scenario.css],
            width=self._scenario.width,
            height=self._scenario.height,
        )
        return int(node["height"]) if isinstance(node, dict) else int(node.height)

    def render_once(self) -> bytes:
        assert self._scenario is not None
        return self._renderer.render_html(
            self._scenario.html,
            stylesheets=[self._scenario.css],
            options=self._options,
        )

    def render_cold(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> bytes:
        fresh = self._takumi.Renderer()
        options = self._takumi.RenderOptions(
            width=scenario.width,
            height=scenario.height,
            device_pixel_ratio=float(scale),
            format=image_format,
            quality=85 if image_format == "jpeg" else None,
            images=tuple(scenario.images.items()) or None,
        )
        return fresh.render_html(
            scenario.html, stylesheets=[scenario.css], options=options
        )

    def render_batch(self, count: int, concurrency: int) -> None:
        if concurrency <= 1:
            for _ in range(count):
                self.render_once()
            return
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = [pool.submit(self.render_once) for _ in range(count)]
            for future in futures:
                future.result()

    def close(self) -> None:
        pass


class TakumiDocumentEngine(TakumiHtmlEngine):
    name = "takumi-doc"

    def __init__(self) -> None:
        super().__init__()
        self._doc: Any = None
        self._layout: Any = None
        self._output: Any = None

    def prepare(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> None:
        super().prepare(scenario, image_format, scale)
        resources = self._takumi.ResourceSet(scenario.images.items())
        document = self._takumi.Document.from_html(
            scenario.html,
            stylesheets=[scenario.css],
            resources=resources,
        )
        self._doc = self._takumi.compile_document(document)
        self._layout = self._takumi.LayoutOptions(
            width=scenario.width,
            height=scenario.height,
        )
        self._output = self._takumi.RasterOptions(
            format=image_format,
            scale=scale,
            quality=85 if image_format == "jpeg" else None,
        )

    def layout_only(self) -> int:
        assert self._doc is not None
        node = self._renderer.measure(self._doc, layout=self._layout)
        return int(node["height"]) if isinstance(node, dict) else int(node.height)

    def render_once(self) -> bytes:
        assert self._doc is not None
        return self._renderer.render(
            self._doc,
            layout=self._layout,
            output=self._output,
        )

    def render_cold(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> bytes:
        fresh = self._takumi.Renderer()
        resources = self._takumi.ResourceSet(scenario.images.items())
        document = self._takumi.Document.from_html(
            scenario.html,
            stylesheets=[scenario.css],
            resources=resources,
        )
        doc = self._takumi.compile_document(document)
        layout = self._takumi.LayoutOptions(
            width=scenario.width,
            height=scenario.height,
        )
        output = self._takumi.RasterOptions(
            format=image_format,
            scale=scale,
            quality=85 if image_format == "jpeg" else None,
        )
        return fresh.render(doc, layout=layout, output=output)


def _find_litehtml_library() -> Path:
    env_path = os.getenv("LITEHTML_BENCH_LIB")
    if env_path:
        path = Path(env_path)
        if path.is_file():
            return path
    suffix = ".dylib" if sys.platform == "darwin" else ".so"
    candidates = [
        NATIVE_BUILD_DIR / f"liblitehtml_bench{suffix}",
        NATIVE_BUILD_DIR / "Release" / f"liblitehtml_bench{suffix}",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ImportError(
        "liblitehtml_bench is not built. Build it with:\n"
        "  cmake -S benchmarks/native -B benchmarks/.build -DCMAKE_BUILD_TYPE=Release\n"
        "  cmake --build benchmarks/.build --parallel"
    )


class LitehtmlEngine:
    """Self-contained litehtml + Cairo/Pango C ABI binding (no NoneBot wrapper)."""

    name = "litehtml"

    def __init__(self) -> None:
        lib_path = _find_litehtml_library()
        self._fc_dir = tempfile.TemporaryDirectory(prefix="litehtml-fc-")
        fc_conf = Path(self._fc_dir.name) / "fonts.conf"
        fc_conf.write_text(
            '<?xml version="1.0"?>\n'
            '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n'
            "<fontconfig>\n"
            f"  <dir>{GEIST_FONT_PATH.parent}</dir>\n"
            f"  <cachedir>{self._fc_dir.name}/cache</cachedir>\n"
            "</fontconfig>\n",
            encoding="utf-8",
        )
        os.environ["FONTCONFIG_FILE"] = str(fc_conf)

        lib = ctypes.CDLL(str(lib_path))
        lib.lh_bench_create.restype = ctypes.c_void_p
        lib.lh_bench_destroy.argtypes = [ctypes.c_void_p]
        lib.lh_bench_clear_images.argtypes = [ctypes.c_void_p]
        lib.lh_bench_add_image.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_size_t,
        ]
        lib.lh_bench_add_image.restype = ctypes.c_int
        lib.lh_bench_layout_only.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_double,
        ]
        lib.lh_bench_layout_only.restype = ctypes.c_int
        lib.lh_bench_render_raw.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_double,
            ctypes.c_char_p,
            ctypes.c_size_t,
        ]
        lib.lh_bench_render_raw.restype = ctypes.c_int
        lib.lh_bench_render_png.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_size_t),
        ]
        lib.lh_bench_render_png.restype = ctypes.c_int
        lib.lh_bench_free.argtypes = [ctypes.c_void_p]

        self._lib = lib
        self._handle = lib.lh_bench_create()
        self.version = "v0.10 (cairo_pango)"
        self._scenario: Scenario | None = None
        self._html_bytes = b""
        self._format: ImageFormat = "png"
        self._scale = 1

    def _load_images(self, handle: int, images: dict[str, bytes]) -> None:
        self._lib.lh_bench_clear_images(handle)
        for url, payload in images.items():
            rc = self._lib.lh_bench_add_image(
                handle, url.encode("utf-8"), payload, len(payload)
            )
            if rc != 0:
                raise RuntimeError(f"litehtml failed to decode PNG image {url!r}")

    def prepare(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> None:
        if image_format == "jpeg":
            raise RuntimeError(
                "litehtml cairo_pango bench supports png and raw formats (not jpeg)"
            )
        self._scenario = scenario
        self._html_bytes = scenario.full_html.encode("utf-8")
        self._format = image_format
        self._scale = scale
        self._load_images(self._handle, scenario.images)

    def _render_with_handle(
        self,
        handle: int,
        html_bytes: bytes,
        *,
        width: int,
        height: int,
        scale: int,
        image_format: ImageFormat,
    ) -> bytes:
        if image_format == "raw":
            buf_size = width * scale * height * scale * 4
            buf = ctypes.create_string_buffer(buf_size)
            rc = self._lib.lh_bench_render_raw(
                handle, html_bytes, width, height, float(scale), buf, buf_size
            )
            if rc != 0:
                raise RuntimeError(f"lh_bench_render_raw failed with code {rc}")
            return buf.raw

        out_ptr = ctypes.c_void_p()
        out_len = ctypes.c_size_t()
        rc = self._lib.lh_bench_render_png(
            handle,
            html_bytes,
            width,
            height,
            float(scale),
            ctypes.byref(out_ptr),
            ctypes.byref(out_len),
        )
        if rc != 0:
            raise RuntimeError(f"lh_bench_render_png failed with code {rc}")
        try:
            return ctypes.string_at(out_ptr.value, out_len.value)
        finally:
            self._lib.lh_bench_free(out_ptr)

    def layout_only(self) -> int:
        assert self._scenario is not None
        height = int(
            self._lib.lh_bench_layout_only(
                self._handle,
                self._html_bytes,
                self._scenario.width,
                self._scenario.height,
                float(self._scale),
            )
        )
        if height < 0:
            raise RuntimeError(f"lh_bench_layout_only failed with code {height}")
        return height

    def render_once(self) -> bytes:
        assert self._scenario is not None
        return self._render_with_handle(
            self._handle,
            self._html_bytes,
            width=self._scenario.width,
            height=self._scenario.height,
            scale=self._scale,
            image_format=self._format,
        )

    def render_cold(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> bytes:
        if image_format == "jpeg":
            raise RuntimeError(
                "litehtml cairo_pango bench supports png and raw formats (not jpeg)"
            )
        fresh = self._lib.lh_bench_create()
        try:
            self._load_images(fresh, scenario.images)
            return self._render_with_handle(
                fresh,
                scenario.full_html.encode("utf-8"),
                width=scenario.width,
                height=scenario.height,
                scale=scale,
                image_format=image_format,
            )
        finally:
            self._lib.lh_bench_destroy(fresh)

    def render_batch(self, count: int, concurrency: int) -> None:
        assert self._scenario is not None
        if concurrency <= 1:
            for _ in range(count):
                self.render_once()
            return

        # Each worker thread gets its own litehtml container (container_cairo_pango
        # is not thread-safe per instance, and synchronizes FreeType internally).
        scenario = self._scenario
        html_bytes = self._html_bytes
        scale = self._scale
        image_format = self._format
        per_worker = [count // concurrency] * concurrency
        for i in range(count % concurrency):
            per_worker[i] += 1

        def _worker(n: int) -> None:
            handle = self._lib.lh_bench_create()
            try:
                self._load_images(handle, scenario.images)
                for _ in range(n):
                    self._render_with_handle(
                        handle,
                        html_bytes,
                        width=scenario.width,
                        height=scenario.height,
                        scale=scale,
                        image_format=image_format,
                    )
            finally:
                self._lib.lh_bench_destroy(handle)

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = [pool.submit(_worker, n) for n in per_worker if n > 0]
            for future in futures:
                future.result()

    def close(self) -> None:
        if self._handle:
            self._lib.lh_bench_destroy(self._handle)
            self._handle = 0
        self._fc_dir.cleanup()


class SkiaEngine:
    """Direct 2D Skia canvas baseline (zero HTML/CSS layout overhead)."""

    name = "skia"

    def __init__(self) -> None:
        from importlib.metadata import version

        import skia  # type: ignore[import-not-found]

        self._skia = skia
        self.version = version("skia-python")
        self._typeface = skia.Typeface.MakeFromFile(str(GEIST_FONT_PATH))
        self._scenario: Scenario | None = None
        self._format: ImageFormat = "png"
        self._scale = 1
        self._decoded_images: list[Any] = []
        self._draw_fn: Callable[[Any], None] | None = None

    def prepare(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> None:
        self._scenario = scenario
        self._format = image_format
        self._scale = scale
        self._decoded_images = [
            self._skia.Image.MakeFromEncoded(data) for data in scenario.images.values()
        ]
        dispatch: dict[str, Callable[[Any], None]] = {
            "og_card": self._draw_og_card,
            "text_dense": self._draw_text_dense,
            "dom_grid": self._draw_dom_grid,
            "image_grid": self._draw_image_grid,
            "micro_badge": self._draw_micro_badge,
        }
        self._draw_fn = dispatch[scenario.name]

    def _encode(self, surface: object, image_format: ImageFormat) -> bytes:
        image = surface.makeImageSnapshot()  # type: ignore[attr-defined]
        if image_format == "raw":
            return bytes(image.tobytes())
        if image_format == "png":
            data = image.encodeToData(self._skia.kPNG, 100)
        else:
            data = image.encodeToData(self._skia.kJPEG, 85)
        return bytes(data)

    def _font(self, size: float) -> object:
        return self._skia.Font(self._typeface, size)

    def _draw_og_card(self, canvas: Any) -> None:  # noqa: ANN401
        skia = self._skia
        bg_paint = skia.Paint(
            Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (1200.0, 400.0)],
                colors=[skia.Color(0x10, 0x16, 0x2B), skia.Color(0x24, 0x22, 0x55)],
            )
        )
        canvas.drawRect(skia.Rect.MakeWH(1200, 400), bg_paint)

        text_muted = skia.Paint(Color=skia.Color(0xB4, 0xC0, 0xE2), AntiAlias=True)
        text_white = skia.Paint(Color=skia.ColorWHITE, AntiAlias=True)
        canvas.drawString("THIS WEEK", 72, 118, self._font(24), text_muted)
        canvas.drawString("523", 72, 238, self._font(124), text_white)
        canvas.drawString("workflows completed", 72, 286, self._font(26), text_muted)

        runs = [42, 76, 58, 95, 68, 84, 100]
        peak = max(runs)
        bar_paint = skia.Paint(
            AntiAlias=True,
            Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 80.0), (0.0, 320.0)],
                colors=[skia.Color(0xB7, 0xAD, 0xFF), skia.Color(0x64, 0x61, 0xDF)],
            ),
        )
        last_paint = skia.Paint(
            AntiAlias=True,
            Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 80.0), (0.0, 320.0)],
                colors=[skia.Color(0x9D, 0xFF, 0xE2), skia.Color(0x2D, 0xBC, 0xA4)],
            ),
        )
        start_x = 1200 - 72 - (7 * 68 + 6 * 16)
        for i, n in enumerate(runs):
            h = int(240 * n / peak)
            x = start_x + i * (68 + 16)
            y = 320 - h
            paint = last_paint if i == len(runs) - 1 else bar_paint
            canvas.drawRoundRect(skia.Rect.MakeXYWH(x, y, 68, h), 16, 16, paint)

    def _draw_text_dense(self, canvas: Any) -> None:  # noqa: ANN401
        skia = self._skia
        canvas.clear(skia.Color(0x0F, 0x17, 0x2A))
        title_paint = skia.Paint(Color=skia.Color(0xF8, 0xFA, 0xFC), AntiAlias=True)
        head_paint = skia.Paint(Color=skia.Color(0x93, 0xC5, 0xFD), AntiAlias=True)
        body_paint = skia.Paint(Color=skia.Color(0xCB, 0xD5, 0xE1), AntiAlias=True)
        card_paint = skia.Paint(Color=skia.Color(0x1E, 0x29, 0x3B), AntiAlias=True)
        border_paint = skia.Paint(
            Color=skia.Color(0x33, 0x41, 0x55),
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=1.0,
            AntiAlias=True,
        )
        canvas.drawString(
            "Typography & Text Shaping Benchmark", 44, 64, self._font(28), title_paint
        )
        lines = [
            "Takumi and litehtml both execute layout and text shaping in-process without spawning",
            "a headless browser. Measuring dense multi-paragraph typography exercises line breaking,",
            "font metrics, glyph rasterization, and cache reuse across lines with mixed weights.",
        ]
        head_font = self._font(16)
        body_font = self._font(13)
        y = 86
        for i in range(8):
            rect = skia.Rect.MakeXYWH(44, y, 712, 122)
            canvas.drawRoundRect(rect, 10, 10, card_paint)
            canvas.drawRoundRect(rect, 10, 10, border_paint)
            canvas.drawString(
                f"Section {i + 1}: Layout & Shaping Pipeline",
                60,
                y + 28,
                head_font,
                head_paint,
            )
            for li, line in enumerate(lines):
                canvas.drawString(line, 60, y + 54 + li * 20, body_font, body_paint)
            y += 136

    def _draw_dom_grid(self, canvas: Any) -> None:  # noqa: ANN401
        skia = self._skia
        canvas.clear(skia.Color(0x0B, 0x11, 0x20))
        white = skia.Paint(Color=skia.ColorWHITE, AntiAlias=True)
        muted = skia.Paint(Color=skia.Color(0x94, 0xA3, 0xB8), AntiAlias=True)
        tile_bg = skia.Paint(Color=skia.Color(0x16, 0x20, 0x33), AntiAlias=True)
        tile_border = skia.Paint(
            Color=skia.Color(0x26, 0x35, 0x4D),
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=1.0,
            AntiAlias=True,
        )
        badge_bg = skia.Paint(Color=skia.Color(0x13, 0x4E, 0x4A), AntiAlias=True)
        badge_fg = skia.Paint(Color=skia.Color(0x5E, 0xEA, 0xD4), AntiAlias=True)
        track_bg = skia.Paint(Color=skia.Color(0x0F, 0x17, 0x2A), AntiAlias=True)
        fill_bg = skia.Paint(Color=skia.Color(0x63, 0x66, 0xF1), AntiAlias=True)

        canvas.drawString("Cluster Overview", 28, 50, self._font(22), white)
        canvas.drawString("24 Active Nodes", 990, 50, self._font(22), white)

        f_title = self._font(14)
        f_badge = self._font(11)
        f_metric = self._font(24)
        f_foot = self._font(12)
        for i in range(24):
            col = i % 4
            row = i // 4
            x = 28 + col * (275 + 14)
            y = 74 + row * (140 + 14)
            rect = skia.Rect.MakeXYWH(x, y, 275, 140)
            canvas.drawRoundRect(rect, 12, 12, tile_bg)
            canvas.drawRoundRect(rect, 12, 12, tile_border)
            canvas.drawString(f"Worker {i + 1:02d}", x + 16, y + 28, f_title, muted)
            canvas.drawRoundRect(
                skia.Rect.MakeXYWH(x + 212, y + 14, 46, 20), 10, 10, badge_bg
            )
            canvas.drawString(
                "OK" if i % 5 else "WARN", x + 220, y + 28, f_badge, badge_fg
            )
            canvas.drawString(f"{120 + i * 19} req/s", x + 16, y + 72, f_metric, white)
            canvas.drawRoundRect(
                skia.Rect.MakeXYWH(x + 16, y + 90, 243, 8), 4, 4, track_bg
            )
            pct = (35 + (i * 17) % 60) / 100.0
            canvas.drawRoundRect(
                skia.Rect.MakeXYWH(x + 16, y + 90, 243 * pct, 8), 4, 4, fill_bg
            )
            canvas.drawString(
                f"p50 {(2.1 + (i % 7) * 0.3):.1f}ms", x + 16, y + 122, f_foot, muted
            )
            canvas.drawString(f"mem {64 + i * 3}MB", x + 190, y + 122, f_foot, muted)

    def _draw_image_grid(self, canvas: Any) -> None:  # noqa: ANN401
        skia = self._skia
        canvas.clear(skia.Color(0x11, 0x18, 0x27))
        white = skia.Paint(Color=skia.Color(0xF9, 0xFA, 0xFB), AntiAlias=True)
        muted = skia.Paint(Color=skia.Color(0x9C, 0xA3, 0xAF), AntiAlias=True)
        card_bg = skia.Paint(Color=skia.Color(0x1F, 0x29, 0x37), AntiAlias=True)
        card_border = skia.Paint(
            Color=skia.Color(0x37, 0x41, 0x51),
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=1.0,
            AntiAlias=True,
        )
        canvas.drawString(
            "In-Memory Image Compositing Grid (16 PNG Tiles)",
            28,
            50,
            self._font(22),
            white,
        )
        f_title = self._font(16)
        f_sub = self._font(14)
        for i, img in enumerate(self._decoded_images):
            col = i % 4
            row = i // 4
            x = 28 + col * (274 + 16)
            y = 74 + row * (158 + 16)
            rect = skia.Rect.MakeXYWH(x, y, 274, 158)
            canvas.drawRoundRect(rect, 12, 12, card_bg)
            canvas.drawRoundRect(rect, 12, 12, card_border)
            canvas.drawImage(img, x + 14, y + 31)
            canvas.drawString(f"Asset #{i + 1:02d}", x + 124, y + 74, f_title, white)
            canvas.drawString("96x96 PNG", x + 124, y + 98, f_sub, muted)

    def _draw_micro_badge(self, canvas: Any) -> None:  # noqa: ANN401
        skia = self._skia
        bg = skia.Paint(Color=skia.Color(0x18, 0x18, 0x1B), AntiAlias=True)
        green = skia.Paint(Color=skia.Color(0x16, 0xA3, 0x4A), AntiAlias=True)
        muted = skia.Paint(Color=skia.Color(0xA1, 0xA1, 0xAA), AntiAlias=True)
        white = skia.Paint(Color=skia.ColorWHITE, AntiAlias=True)
        canvas.drawRoundRect(skia.Rect.MakeWH(320, 80), 16, 16, bg)
        canvas.drawString("build", 24, 50, self._font(26), muted)
        canvas.drawRoundRect(skia.Rect.MakeXYWH(180, 18, 116, 44), 10, 10, green)
        canvas.drawString("passing", 196, 48, self._font(22), white)

    def render_once(self) -> bytes:
        assert self._scenario is not None
        assert self._draw_fn is not None
        surface = self._skia.Surface.MakeRasterN32Premul(
            self._scenario.width * self._scale,
            self._scenario.height * self._scale,
        )
        canvas = surface.getCanvas()
        if self._scale != 1:
            canvas.scale(float(self._scale), float(self._scale))
        self._draw_fn(canvas)
        return self._encode(surface, self._format)

    def render_cold(
        self, scenario: Scenario, image_format: ImageFormat, scale: int
    ) -> bytes:
        self.prepare(scenario, image_format, scale)
        return self.render_once()

    def render_batch(self, count: int, concurrency: int) -> None:
        if concurrency <= 1:
            for _ in range(count):
                self.render_once()
            return
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = [pool.submit(self.render_once) for _ in range(count)]
            for future in futures:
                future.result()

    def close(self) -> None:
        pass


def build_engines(requested: list[str] | None = None) -> list[BenchEngine]:
    factories: dict[str, Callable[[], BenchEngine]] = {
        "takumi-html": TakumiHtmlEngine,
        "takumi-doc": TakumiDocumentEngine,
        "litehtml": LitehtmlEngine,
        "skia": SkiaEngine,
    }
    names = requested or list(factories)
    engines: list[BenchEngine] = []
    for name in names:
        if name not in factories:
            raise SystemExit(
                f"Unknown engine: {name!r} (available: {', '.join(factories)})"
            )
        try:
            engines.append(factories[name]())
        except ImportError as exc:
            if requested is not None:
                raise SystemExit(f"Engine {name!r} is not available: {exc}") from exc
    return engines
