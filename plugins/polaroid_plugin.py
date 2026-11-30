# polaroid_plugin.py
import math
import random
from typing import List, Optional, Tuple

from PIL import Image
from PyQt5.QtGui import QImage, QPainter, QTransform, QColor
from PyQt5.QtCore import Qt

from plugin_interface import CollagePlugin, FramePlacement, CollageMap


class PolaroidPlugin(CollagePlugin):
    """Коллаж в стиле Polaroid. Только создание коллажа — не отбирает кадры."""

    def __init__(self):
        self.config = {}
        self.video_width = 0
        self.video_height = 0
        self.fps = 0.0
        self.collage_map = None

    def get_name(self) -> str:
        return "Полароид"

    def get_version(self) -> str:
        return "3.0"

    def get_author(self) -> str:
        return "Danil"

    def get_description(self) -> str:
        return (
            "Коллаж в стиле Polaroid с разбросанными и повёрнутыми снимками. "
            "Работает с любыми кадрами, отобранными селектором."
        )

    def get_collage_map(self):
        return self.collage_map

    def get_ui_schema(self):
        return {
            "basic_params": [
                {
                    "type": "int",
                    "name": "thumb_width",
                    "label": "Ширина фото",
                    "default": 200,
                    "min": 50,
                    "max": 800
                },
                {
                    "type": "int",
                    "name": "border",
                    "label": "Размер рамки",
                    "default": 15,
                    "min": 0,
                    "max": 50
                },
                {
                    "type": "int",
                    "name": "max_angle",
                    "label": "Максимальный угол поворота",
                    "default": 15,
                    "min": 0,
                    "max": 45
                },
                {
                    "type": "float",
                    "name": "spread",
                    "label": "Разброс",
                    "default": 1.6,
                    "min": 1.0,
                    "max": 3.0,
                    "step": 0.1
                }
            ],
            "advanced_params": [
                {
                    "type": "choice",
                    "name": "bg_mode",
                    "label": "Режим фона",
                    "options": ["Стандартный", "Пользовательский (HEX)"],
                    "default": 0
                },
                {
                    "type": "choice",
                    "name": "bg_preset",
                    "label": "Предустановленный цвет",
                    "options": [
                        "Тёплый белый (#f5f2ea)",
                        "Прозрачный",
                        "Серый (#808080)",
                        "Тёмный (#1e1e1e)"
                    ],
                    "default": 0,
                    "visible_when": {"param": "bg_mode", "value": 0}
                },
                {
                    "type": "color",
                    "name": "bg_custom_color",
                    "label": "Пользовательский цвет",
                    "default": "#f5f2ea",
                    "visible_when": {"param": "bg_mode", "value": 1}
                },
                {
                    "type": "color",
                    "name": "border_color",
                    "label": "Цвет рамки",
                    "default": "#ffffff"
                },
                {
                    "type": "float",
                    "name": "bottom_ratio",
                    "label": "Пропорция нижнего поля",
                    "default": 2.2,
                    "min": 1.0,
                    "max": 4.0,
                    "step": 0.1
                },
                {
                    "type": "bool",
                    "name": "scaling_enabled",
                    "label": "Уменьшать кадры к концу",
                    "default": True
                },
                {
                    "type": "float",
                    "name": "scaling_strength",
                    "label": "Степень уменьшения",
                    "default": 0.25,
                    "min": 0.0,
                    "max": 0.8,
                    "step": 0.05,
                    "visible_when": {"param": "scaling_enabled", "value": True}
                }
            ]
        }

    def set_config(self, config):
        self.config = config

    def set_video_info(self, total_frames, width, height, fps):
        self.video_width = width
        self.video_height = height
        self.fps = fps

    def create_collage(
        self,
        frames_rgba: List[bytes],
        widths: List[int],
        heights: List[int]
    ) -> Optional[Tuple[bytes, int, int]]:

        if not frames_rgba:
            return None

        count = len(frames_rgba)
        src_w, src_h = widths[0], heights[0]
        aspect = src_h / src_w

        thumb_w = self.config.get("thumb_width", 200)
        border = self.config.get("border", 15)
        max_angle = self.config.get("max_angle", 15)
        spread = self.config.get("spread", 1.6)
        border_color_hex = self.config.get("border_color", "#ffffff")
        bottom_ratio = self.config.get("bottom_ratio", 2.2)
        scaling_enabled = self.config.get("scaling_enabled", True)
        scaling_strength = self.config.get("scaling_strength", 0.25)

        thumb_h = int(thumb_w * aspect)
        bottom_border = int(border * bottom_ratio)
        item_w = thumb_w + border * 2
        item_h = thumb_h + border + bottom_border

        random.seed(42)
        positions = self._calculate_spiral_positions(count, item_w, item_h, spread)
        jitter = item_w * 0.1
        positions = [
            (x + random.uniform(-jitter, jitter), y + random.uniform(-jitter, jitter))
            for x, y in positions
        ]

        min_x = min(x for x, _ in positions) - item_w
        max_x = max(x for x, _ in positions) + item_w
        min_y = min(y for _, y in positions) - item_h
        max_y = max(y for _, y in positions) + item_h

        padding = 60
        out_w = int(max_x - min_x) + padding * 2
        out_h = int(max_y - min_y) + padding * 2

        if out_w > 20000 or out_h > 20000:
            return None

        offset_x = -min_x + padding
        offset_y = -min_y + padding

        bg_color = self._get_bg_color()
        canvas_img = Image.new("RGBA", (out_w, out_h), bg_color)
        placements = []

        for i, frame_bytes in enumerate(frames_rgba):
            qimage = QImage(frame_bytes, src_w, src_h, QImage.Format_RGBA8888)
            if qimage.isNull():
                continue

            if scaling_enabled and count > 0:
                scale_factor = 1.0 - (i / count) * scaling_strength
            else:
                scale_factor = 1.0

            w = int(thumb_w * scale_factor)
            h = int(thumb_h * scale_factor)
            scaled = qimage.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)

            bw = int(border * scale_factor)
            bb = int(bottom_border * scale_factor)
            framed = QImage(w + 2 * bw, h + bw + bb, QImage.Format_RGBA8888)
            framed.fill(QColor(border_color_hex))

            painter = QPainter(framed)
            painter.drawImage(bw, bw, scaled)
            painter.end()

            angle = random.uniform(-max_angle, max_angle)
            rotated = framed.transformed(QTransform().rotate(angle), Qt.SmoothTransformation)

            pos_x = int(positions[i][0] + offset_x - rotated.width() * 0.5)
            pos_y = int(positions[i][1] + offset_y - rotated.height() * 0.5)

            rotated_bytes = rotated.constBits().asstring(rotated.byteCount())
            rotated_pil = Image.frombytes("RGBA", (rotated.width(), rotated.height()), rotated_bytes)
            canvas_img.alpha_composite(rotated_pil, (pos_x, pos_y))

            placements.append(FramePlacement(
                frame_index=i,
                x=pos_x, y=pos_y,
                width=rotated.width(), height=rotated.height()
            ))

        self.collage_map = CollageMap(
            items=placements,
            canvas_width=out_w,
            canvas_height=out_h
        )

        return canvas_img.tobytes(), out_w, out_h

    def _calculate_spiral_positions(self, count, item_w, item_h, spread):
        positions = []
        angle_step = 2.4
        radius_step = max(item_w, item_h) * spread / (2 * math.pi)
        for i in range(count):
            angle = i * angle_step
            radius = radius_step * (i + 1) ** 0.6
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            positions.append((x, y))
        return positions

    PRESET_BG_COLORS = {
        0: "#f5f2ea",
        1: "#00000000",
        2: "#808080",
        3: "#1e1e1e"
    }

    def _get_bg_color(self):
        if "bg_mode" in self.config:
            mode = self.config["bg_mode"]
            if mode == 0:
                preset = self.config.get("bg_preset", 0)
                hex_str = self.PRESET_BG_COLORS.get(preset, "#f5f2ea")
            else:
                hex_str = self.config.get("bg_custom_color", "#f5f2ea")
        else:
            bg_type = self.config.get("bg_type", 0)
            legacy = {0: "#f5f2ea", 1: "#00000000", 2: "#808080", 3: "#1e1e1e"}
            hex_str = legacy.get(bg_type, "#f5f2ea")
        return self._hex_to_rgba(hex_str)

    def _hex_to_rgba(self, hex_color: str):
        try:
            hex_color = str(hex_color).strip().lstrip('#')
            if len(hex_color) == 3:
                hex_color = "".join(c * 2 for c in hex_color) + "ff"
            elif len(hex_color) == 4:
                hex_color = "".join(c * 2 for c in hex_color)
            elif len(hex_color) == 6:
                hex_color += "ff"
            elif len(hex_color) != 8:
                return (245, 242, 234, 255)
            return (
                int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16),
                int(hex_color[6:8], 16)
            )
        except Exception:
            return (245, 242, 234, 255)


plugin = PolaroidPlugin()