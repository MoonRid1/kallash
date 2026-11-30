# shape_plugin.py
import math
from typing import List, Optional, Tuple

import numpy as np
from PyQt5.QtGui import QImage
from PyQt5.QtCore import Qt
from scipy.ndimage import gaussian_filter

from plugin_interface import CollagePlugin, FramePlacement, CollageMap


class ShapeCollagePlugin(CollagePlugin):
    """Коллаж внутри фигуры с расширенными настройками фона и сглаживания."""

    def __init__(self):
        self.config = {}
        self.video_width = 0
        self.video_height = 0
        self.fps = 0.0
        self.collage_map = None

    def get_name(self):
        return "Фигурный коллаж"

    def get_version(self):
        return "2.2"

    def get_author(self):
        return "Danil"

    def get_description(self):
        return (
            "Коллаж, вписанный в заданную фигуру (сердце, круг, звезда и др.). "
            "Работает с любыми кадрами, отобранными селектором."
        )

    def get_collage_map(self):
        return self.collage_map

    def get_ui_schema(self):
        return {
            "basic_params": [
                {
                    "type": "combo",
                    "name": "shape",
                    "label": "Форма",
                    "values": ["heart", "circle", "star", "diamond", "hexagon"],
                    "labels": ["Сердце", "Круг", "Звезда", "Ромб", "Шестиугольник"],
                    "default": "heart"
                },
                {
                    "type": "int",
                    "name": "canvas_size",
                    "label": "Размер холста",
                    "default": 2000,
                    "min": 500,
                    "max": 8000
                },
                {
                    "type": "int",
                    "name": "padding",
                    "label": "Отступ между кадрами",
                    "default": 2,
                    "min": 0,
                    "max": 20
                }
            ],
            "advanced_params": [
                {
                    "type": "float",
                    "name": "smooth_sigma",
                    "label": "Сглаживание краёв",
                    "default": 1.5,
                    "min": 0.0,
                    "max": 5.0,
                    "step": 0.1
                },
                # Настройки фона
                {
                    "type": "choice",
                    "name": "bg_mode",
                    "label": "Режим фона",
                    "options": ["Прозрачный", "Пользовательский (HEX)"],
                    "default": 0
                },
                {
                    "type": "color",
                    "name": "bg_custom_color",
                    "label": "Цвет фона",
                    "default": "#00000000",
                    "visible_when": {"param": "bg_mode", "value": 1}
                }
            ]
        }

    def set_config(self, config):
        self.config = config

    def set_video_info(self, total_frames, width, height, fps):
        self.video_width = width
        self.video_height = height
        self.fps = fps

    @staticmethod
    def get_shape_mask(shape, size, sigma=1.5):
        """Создает маску фигуры с гарантией ненулевой области."""
        mask = np.zeros((size, size), dtype=np.uint8)
        yy, xx = np.mgrid[:size, :size]
        cx = cy = size / 2 - 0.5

        # Убедимся, что фигура имеет достаточно места
        margin = 2
        r_max = size / 2 - margin

        if shape == "circle":
            r = r_max
            inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= r ** 2
            mask = inside.astype(np.uint8) * 255

        elif shape == "heart":
            scale = size / 4.8
            offset_y = size * 0.06
            x = (xx - cx) / scale
            y = ((cy + offset_y) - yy) / scale
            inside = (x ** 2 + (y - np.abs(x) ** 0.5) ** 2) <= 2.3
            mask = inside.astype(np.uint8) * 255

        elif shape == "star":
            angles = np.arctan2(yy - cy, xx - cx)
            radius = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            outer_r = r_max
            inner_r = outer_r * 0.4
            points = 5
            angle_step = 2 * math.pi / points

            # Нормализуем углы
            angle_norm = angles % angle_step
            angle_ratio = angle_norm / angle_step

            # Граница звезды
            r_boundary = inner_r + (outer_r - inner_r) * np.where(
                angle_ratio < 0.5,
                2 * angle_ratio,
                2 * (1 - angle_ratio)
            )
            inside = radius <= r_boundary
            mask = inside.astype(np.uint8) * 255

        elif shape == "diamond":
            inside = np.abs(xx - cx) / r_max + np.abs(yy - cy) / r_max <= 1
            mask = inside.astype(np.uint8) * 255

        elif shape == "hexagon":
            # Правильный шестиугольник
            dx = np.abs(xx - cx) / r_max
            dy = np.abs(yy - cy) / r_max
            # Условие для шестиугольника
            inside = np.maximum(dx, dy) <= 1
            # Дополнительное ограничение для углов
            angle = np.arctan2(yy - cy, xx - cx)
            angle_deg = np.degrees(angle) % 60
            # Корректировка формы
            inside = inside & (np.abs(dx) * 0.866 + np.abs(dy) * 0.5 <= 1.1)
            mask = inside.astype(np.uint8) * 255

        # Применяем сглаживание если нужно
        if sigma > 0:
            mask_float = gaussian_filter(mask.astype(np.float32), sigma=sigma)
            mask = (mask_float / (mask_float.max() + 1e-6) * 255).astype(np.uint8)

        # Гарантируем, что маска имеет ненулевую область
        if np.sum(mask > 128) < size * 0.01:  # если меньше 1% пикселей
            # Запасной вариант: круг
            print(f"Warning: Mask for shape '{shape}' too small, using circle fallback")
            inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= r_max ** 2
            mask = inside.astype(np.uint8) * 255

        return mask

    def _get_bg_color_rgba(self):
        """Возвращает кортеж (R, G, B, A) для фона."""
        mode = self.config.get("bg_mode", 0)
        if mode == 0:
            return (0, 0, 0, 0)  # прозрачный
        else:
            hex_str = self.config.get("bg_custom_color", "#00000000")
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
                return (0, 0, 0, 255)
            return (
                int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16),
                int(hex_color[6:8], 16)
            )
        except Exception:
            return (0, 0, 0, 255)

    def create_collage(
            self,
            frames_rgba: List[bytes],
            widths: List[int],
            heights: List[int]
    ) -> Optional[Tuple[bytes, int, int]]:

        if not frames_rgba:
            return None

        shape = self.config.get("shape", "heart")
        canvas_size = self.config.get("canvas_size", 2000)
        padding = self.config.get("padding", 2)
        cell_size = self.config.get("cell_size", 0)
        sigma = self.config.get("smooth_sigma", 1.5)

        frame_w = widths[0]
        frame_h = heights[0]

        if cell_size <= 0:
            cell_size = max(frame_w, frame_h)

        # Масштабируем кадры
        scaled_frames = []
        for raw in frames_rgba:
            img = QImage(raw, frame_w, frame_h, QImage.Format_RGBA8888)
            img = img.scaled(cell_size, cell_size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            bits = img.bits()
            bits.setsize(img.byteCount())
            arr = np.array(bits, dtype=np.uint8).reshape((cell_size, cell_size, 4)).copy()
            scaled_frames.append(arr)

        count = len(scaled_frames)
        cols = max(1, int(math.sqrt(count)))
        rows = math.ceil(count / cols)

        cell_total = cell_size + padding
        grid_w = cols * cell_total - padding
        grid_h = rows * cell_total - padding

        mask = self.get_shape_mask(shape, canvas_size, sigma)

        # Находим ненулевые пиксели маски (где значение > порога)
        threshold = 128
        ys, xs = np.where(mask > threshold)

        if len(xs) == 0:
            print(f"Error: No pixels found in mask for shape '{shape}'")
            return None

        min_x, max_x = xs.min(), xs.max()
        min_y, max_y = ys.min(), ys.max()
        bbox_w = max_x - min_x + 1
        bbox_h = max_y - min_y + 1

        scale = min(bbox_w / grid_w, bbox_h / grid_h, 1.0)
        cell_scaled = max(1, int(cell_size * scale))
        grid_scaled_w = cols * (cell_scaled + padding) - padding
        grid_scaled_h = rows * (cell_scaled + padding) - padding

        offset_x = int(min_x + (bbox_w - grid_scaled_w) / 2)
        offset_y = int(min_y + (bbox_h - grid_scaled_h) / 2)

        # Создаём холст с нужным фоном
        bg_color = self._get_bg_color_rgba()
        canvas = np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)
        if bg_color[3] > 0:  # если не полностью прозрачный
            canvas[:, :] = bg_color

        placements = []

        for i, frame_arr in enumerate(scaled_frames):
            row = i // cols
            col = i % cols
            x0 = offset_x + col * (cell_scaled + padding)
            y0 = offset_y + row * (cell_scaled + padding)

            # Проверяем, что область влезает в холст
            if x0 + cell_scaled > canvas_size or y0 + cell_scaled > canvas_size:
                continue

            # Проверяем, что область не выходит за пределы отрицательных значений
            if x0 < 0 or y0 < 0:
                continue

            # Масштабируем кадр до нужного размера
            temp_img = QImage(frame_arr.data, cell_size, cell_size, QImage.Format_RGBA8888)
            temp_img = temp_img.scaled(cell_scaled, cell_scaled, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            bits = temp_img.bits()
            bits.setsize(temp_img.byteCount())
            cell_data = np.array(bits, dtype=np.uint8).reshape((cell_scaled, cell_scaled, 4))

            # Получаем область маски для этого кадра
            mask_region = mask[y0:y0 + cell_scaled, x0:x0 + cell_scaled]

            # Проверяем, что маска имеет правильную форму
            if mask_region.shape[0] != cell_scaled or mask_region.shape[1] != cell_scaled:
                continue

            # Нормализуем alpha и добавляем размерность
            alpha = (mask_region.astype(np.float32) / 255.0)[:, :, np.newaxis]

            # Создаем маску для FramePlacement (бинарная, 0 или 255)
            frame_mask = (mask_region > threshold).astype(np.uint8) * 255

            placements.append(FramePlacement(
                frame_index=i,
                x=x0, y=y0,
                width=cell_scaled, height=cell_scaled,
                mask=frame_mask.tobytes()
            ))

            # Накладываем кадр на холст с учетом маски
            region = canvas[y0:y0 + cell_scaled, x0:x0 + cell_scaled]

            # Безопасное наложение
            # Убеждаемся, что все массивы имеют одинаковую форму
            if cell_data.shape != region.shape:
                print(f"Shape mismatch: cell_data {cell_data.shape}, region {region.shape}")
                continue

            blended = cell_data * alpha + region * (1 - alpha)
            canvas[y0:y0 + cell_scaled, x0:x0 + cell_scaled] = blended.astype(np.uint8)

        self.collage_map = CollageMap(
            items=placements,
            canvas_width=canvas_size,
            canvas_height=canvas_size
        )

        return canvas.tobytes(), canvas_size, canvas_size


plugin = ShapeCollagePlugin()