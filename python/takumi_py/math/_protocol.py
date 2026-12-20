"""Values exchanged by the math worker and its parent process."""

from typing import Literal, TypedDict


class TypesetRequest(TypedDict):
    op: Literal["typeset"]
    bundle_path: str
    tex: str
    display: bool
    font_size_px: float
    ex_ratio: float
    color: str | None
    extensions: list[str]
    timeout_sec: float
    memory_limit_bytes: int
    max_svg_bytes: int


class TypesetResult(TypedDict):
    svg: str
    width_px: float
    height_px: float
    depth_px: float
