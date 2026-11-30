from dataclasses import dataclass
from typing import List


@dataclass
class FramePlacement:
    frame_index: int

    x: int
    y: int

    width: int
    height: int

    mask: bytes | None = None


@dataclass
class CollageMap:
    items: List[FramePlacement]
    canvas_width: int
    canvas_height: int
