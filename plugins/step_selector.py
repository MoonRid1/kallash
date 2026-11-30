# step_selector.py
from typing import List
from plugin_interface import FrameSelectorPlugin


class StepSelectorPlugin(FrameSelectorPlugin):
    """Отбирает кадры с постоянным шагом, начиная с указанного номера."""

    def __init__(self):
        self.config = {}
        self.total_frames = 0

    def get_name(self) -> str:
        return "По шагу"

    def get_version(self) -> str:
        return "1.0"

    def get_author(self) -> str:
        return "Danil"

    def get_description(self) -> str:
        return "Отбирает кадры с постоянным шагом, начиная с заданного. Подходит для равномерного охвата всего видео."

    def get_ui_schema(self):
        return {
            "params": [
                {
                    "type": "int",
                    "name": "start",
                    "label": "Начальный кадр",
                    "default": 0,
                    "min": 0,
                    "max": 999999
                },
                {
                    "type": "int",
                    "name": "step",
                    "label": "Шаг кадров",
                    "default": 30,
                    "min": 1,
                    "max": 999999
                }
            ]
        }

    def set_config(self, config):
        self.config = config

    def set_video_info(self, total_frames: int, width: int, height: int, fps: float):
        self.total_frames = total_frames

    def get_selected_indices(self) -> List[int]:
        start = max(0, self.config.get("start", 0))
        step = max(1, self.config.get("step", 30))
        return list(range(start, self.total_frames, step))

    def get_max_frames(self):
        return None  # без ограничений


plugin = StepSelectorPlugin()