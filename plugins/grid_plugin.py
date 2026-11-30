# grid_plugin.py
import math
from typing import List, Dict, Any, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from plugin_interface import CollagePlugin, FramePlacement, CollageMap


class GridPlugin(CollagePlugin):
    """
    Сеточный коллаж с расширенными визуальными настройками.
    Только создание коллажа — не отбирает кадры.
    """

    MAX_SIZE = 20000

    def __init__(self):
        self.config = {}
        self.video_width = 0
        self.video_height = 0
        self.fps = 0.0
        self.collage_map = None

    # =========================================================
    # INFO
    # =========================================================

    def get_name(self) -> str:
        return "Сетка"

    def get_version(self) -> str:
        return "5.0"

    def get_author(self) -> str:
        return "Danil"

    def get_description(self) -> str:
        return (
            "Классический сеточный коллаж с настройками отступов, "
            "фона, обводки и скругления углов. "
            "Работает с любыми кадрами, отобранными селектором."
        )

    # =========================================================
    # UI — только параметры коллажа, БЕЗ start/step
    # =========================================================

    def get_ui_schema(self) -> Dict[str, Any]:
        return {
            "basic_params": [
                {
                    "type": "choice",
                    "name": "column_mode",
                    "label": "Колонки",
                    "options": ["Авто", "Вручную"],
                    "default": 0
                },
                {
                    "type": "int",
                    "name": "columns",
                    "label": "Количество колонок",
                    "default": 4,
                    "min": 1,
                    "max": 50,
                    "visible_when": {"param": "column_mode", "value": 1}
                },
                {
                    "type": "int",
                    "name": "padding",
                    "label": "Отступ между кадрами",
                    "default": 10,
                    "min": 0,
                    "max": 100
                },
                {
                    "type": "int",
                    "name": "outer_margin",
                    "label": "Внешний отступ",
                    "default": 20,
                    "min": 0,
                    "max": 300
                }
            ],
            "advanced_params": [
                {
                    "type": "bool",
                    "name": "show_timestamps",
                    "label": "Показывать тайм-коды",
                    "default": False
                },
                {
                    "type": "choice",
                    "name": "timestamp_position",
                    "label": "Позиция тайм-кода",
                    "options": [
                        "Верхний левый",
                        "Верхний правый",
                        "Нижний левый",
                        "Нижний правый"
                    ],
                    "default": 0,
                    "visible_when": {"param": "show_timestamps", "value": True}
                },
                {
                    "type": "int",
                    "name": "timestamp_font_size",
                    "label": "Размер шрифта",
                    "default": 14,
                    "min": 8,
                    "max": 72,
                    "visible_when": {"param": "show_timestamps", "value": True}
                },
                {
                    "type": "bool",
                    "name": "show_frame_numbers",
                    "label": "Показывать номера кадров",
                    "default": False
                },
                # Фон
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
                        "Тёмный (#1e1e1e)",
                        "Светлый (#f0f0f0)",
                        "Серый (#808080)",
                        "Прозрачный"
                    ],
                    "default": 0,
                    "visible_when": {"param": "bg_mode", "value": 0}
                },
                {
                    "type": "color",
                    "name": "bg_custom_color",
                    "label": "Пользовательский цвет",
                    "default": "#1e1e1e",
                    "visible_when": {"param": "bg_mode", "value": 1}
                },
                # Скругление
                {
                    "type": "int",
                    "name": "corner_radius",
                    "label": "Скругление углов",
                    "default": 0,
                    "min": 0,
                    "max": 100
                },
                # Обводка
                {
                    "type": "bool",
                    "name": "frame_border",
                    "label": "Обводка кадров",
                    "default": False
                },
                {
                    "type": "string",
                    "name": "border_color",
                    "label": "Цвет обводки",
                    "default": "#ffffff",
                    "visible_when": {"param": "frame_border", "value": True}
                },
                {
                    "type": "int",
                    "name": "border_size",
                    "label": "Толщина обводки",
                    "default": 2,
                    "min": 1,
                    "max": 20,
                    "visible_when": {"param": "frame_border", "value": True}
                }
            ]
        }

    # =========================================================
    # REQUIRED
    # =========================================================

    def get_collage_map(self):
        return self.collage_map

    def set_config(self, config):
        self.config = config

    def set_video_info(self, total_frames: int, width: int, height: int, fps: float):
        self.video_width = width
        self.video_height = height
        self.fps = fps

    # =========================================================
    # COLLAGE CREATION
    # =========================================================

    def create_collage(
        self,
        frames_rgba: List[bytes],
        widths: List[int],
        heights: List[int]
    ) -> Optional[Tuple[bytes, int, int]]:

        if not frames_rgba:
            return None

        w = widths[0]
        h = heights[0]
        count = len(frames_rgba)

        column_mode = self.config.get("column_mode", 0)
        if column_mode == 0:
            columns = int(math.ceil(math.sqrt(count)))
        else:
            columns = max(1, self.config.get("columns", 4))

        padding = max(0, self.config.get("padding", 10))
        outer_margin = max(0, self.config.get("outer_margin", 20))
        rows = math.ceil(count / columns)

        out_width = columns * w + (columns - 1) * padding + outer_margin * 2
        out_height = rows * h + (rows - 1) * padding + outer_margin * 2

        if out_width > self.MAX_SIZE or out_height > self.MAX_SIZE:
            return None

        bg_color = self._get_bg_color()
        collage = Image.new("RGBA", (out_width, out_height), bg_color)
        draw = ImageDraw.Draw(collage)
        placements = []

        for i, frame_bytes in enumerate(frames_rgba):
            # Наложение текста (таймкоды / номера)
            show_timestamps = self.config.get("show_timestamps", False)
            show_frame_numbers = self.config.get("show_frame_numbers", False)
            if show_timestamps or show_frame_numbers:
                # Используем порядковый номер как frame_number
                frame_bytes = self._add_text_to_frame(frame_bytes, w, h, i)

            frame_img = Image.frombytes("RGBA", (w, h), frame_bytes)
            frame_img = self._apply_rounded_corners(frame_img)

            row = i // columns
            col = i % columns
            x0 = outer_margin + col * (w + padding)
            y0 = outer_margin + row * (h + padding)

            collage.alpha_composite(frame_img, (x0, y0))
            self._draw_border(draw, x0, y0, w, h)

            placements.append(FramePlacement(
                frame_index=i,
                x=x0, y=y0,
                width=w, height=h,
                mask=self._create_rounded_mask(w, h)
            ))

        self.collage_map = CollageMap(
            items=placements,
            canvas_width=out_width,
            canvas_height=out_height
        )

        return collage.tobytes(), out_width, out_height

    # =========================================================
    # HELPERS
    # =========================================================

    PRESET_BG_COLORS = {
        0: "#1e1e1e",
        1: "#f0f0f0",
        2: "#808080",
        3: "#00000000"
    }

    def _get_bg_color(self) -> Tuple[int, int, int, int]:
        mode = self.config.get("bg_mode", 0)
        if mode == 0:
            preset = self.config.get("bg_preset", 0)
            hex_str = self.PRESET_BG_COLORS.get(preset, "#1e1e1e")
        else:
            hex_str = self.config.get("bg_custom_color", "#1e1e1e")
        return self._hex_to_rgba(hex_str)

    def _hex_to_rgba(self, hex_color: str) -> Tuple[int, int, int, int]:
        try:
            if not hex_color:
                return (30, 30, 30, 255)
            hex_color = str(hex_color).strip()
            if hex_color.startswith('#'):
                hex_color = hex_color[1:]
            if len(hex_color) == 3:
                hex_color = "".join(c * 2 for c in hex_color) + "ff"
            elif len(hex_color) == 4:
                hex_color = "".join(c * 2 for c in hex_color)
            elif len(hex_color) == 6:
                hex_color += "ff"
            elif len(hex_color) != 8:
                return (30, 30, 30, 255)
            return (
                int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16),
                int(hex_color[6:8], 16)
            )
        except Exception:
            return (30, 30, 30, 255)

    def _create_rounded_mask(self, w: int, h: int) -> Optional[bytes]:
        radius = self.config.get("corner_radius", 0)
        if radius <= 0:
            return None
        mask_img = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask_img)
        draw.rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
        return mask_img.tobytes()

    def _apply_rounded_corners(self, img: Image.Image) -> Image.Image:
        radius = self.config.get("corner_radius", 0)
        if radius <= 0:
            return img
        mask = Image.new("L", img.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([0, 0, img.width, img.height], radius=radius, fill=255)
        rounded = Image.new("RGBA", img.size, (0, 0, 0, 0))
        rounded.paste(img, (0, 0), mask)
        return rounded

    def _draw_border(self, draw, x, y, w, h):
        if not self.config.get("frame_border", False):
            return
        border_size = self.config.get("border_size", 2)
        border_color = self._hex_to_rgba(self.config.get("border_color", "#ffffff"))
        corner_radius = max(0, self.config.get("corner_radius", 0))
        for i in range(border_size):
            rect = [x - i, y - i, x + w + i - 1, y + h + i - 1]
            if corner_radius > 0:
                draw.rounded_rectangle(rect, radius=corner_radius + i, outline=border_color)
            else:
                draw.rectangle(rect, outline=border_color)

    def _format_timestamp(self, frame_number: int) -> str:
        if self.fps <= 0:
            return "00:00"
        seconds = frame_number / self.fps
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"

    def _load_font(self, size):
        try:
            return ImageFont.truetype("arial.ttf", size)
        except Exception:
            return ImageFont.load_default()

    def _add_text_to_frame(self, frame_bytes, width, height, frame_number):
        img = Image.frombytes('RGBA', (width, height), frame_bytes)
        draw = ImageDraw.Draw(img)
        font_size = self.config.get("timestamp_font_size", 14)
        font = self._load_font(font_size)
        text_lines = []
        if self.config.get("show_timestamps", False):
            text_lines.append(self._format_timestamp(frame_number))
        if self.config.get("show_frame_numbers", False):
            text_lines.append(f"#{frame_number}")
        text = "\n".join(text_lines)
        position = self.config.get("timestamp_position", 0)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        padding = 8
        if position == 0:
            x, y = padding, padding
        elif position == 1:
            x, y = width - text_width - padding, padding
        elif position == 2:
            x, y = padding, height - text_height - padding
        else:
            x, y = width - text_width - padding, height - text_height - padding
        draw.rounded_rectangle(
            [x - 4, y - 4, x + text_width + 4, y + text_height + 4],
            radius=6, fill=(0, 0, 0, 170)
        )
        draw.text((x, y), text, fill=(255, 255, 255, 255), font=font)
        return img.tobytes()


plugin = GridPlugin()