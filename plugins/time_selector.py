# time_selector.py
from typing import List, Optional
from plugin_interface import FrameSelectorPlugin


class TimeSelectorPlugin(FrameSelectorPlugin):
    """
    Отбирает кадры через заданные интервалы времени.
    Позволяет указать начальное смещение и интервал в секундах.
    """

    def __init__(self):
        self.config = {}
        self.total_frames = 0
        self.video_width = 0
        self.video_height = 0
        self.fps = 0.0

    def get_name(self) -> str:
        return "По времени"

    def get_version(self) -> str:
        return "1.0"

    def get_author(self) -> str:
        return "Danil"

    def get_description(self) -> str:
        return (
            "Отбирает кадры через заданные интервалы времени. "
            "Укажите интервал в секундах и начальное смещение. "
            "Удобно для создания превью длинных видео."
        )

    def get_ui_schema(self):
        return {
            "params": [
                {
                    "type": "float",
                    "name": "interval_seconds",
                    "label": "Интервал (секунды)",
                    "default": 5.0,
                    "min": 0.1,
                    "max": 3600.0,
                    "step": 0.1
                },
                {
                    "type": "float",
                    "name": "start_offset_seconds",
                    "label": "Начальное смещение (секунды)",
                    "default": 0.0,
                    "min": 0.0,
                    "max": 3600.0,
                    "step": 0.1
                }
            ]
        }

    def set_config(self, config):
        self.config = config

    def set_video_info(self, total_frames: int, width: int, height: int, fps: float):
        self.total_frames = total_frames
        self.video_width = width
        self.video_height = height
        self.fps = fps

    def get_selected_indices(self) -> List[int]:
        if self.fps <= 0:
            return []

        interval_sec = self.config.get("interval_seconds", 5.0)
        start_offset_sec = self.config.get("start_offset_seconds", 0.0)

        # Переводим секунды в кадры
        step_frames = max(1, int(round(self.fps * interval_sec)))
        start_frame = int(round(self.fps * start_offset_sec))

        # Ограничиваем начальный кадр
        start_frame = max(0, min(start_frame, self.total_frames - 1))

        return list(range(start_frame, self.total_frames, step_frames))

    def get_max_frames(self) -> Optional[int]:
        # Без ограничений
        return None


plugin = TimeSelectorPlugin()