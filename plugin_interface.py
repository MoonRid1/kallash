# plugin_interface.py
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple

# Импортируем из существующего файла collage_map
from core.collage_map import FramePlacement, CollageMap


class VideoCollagePlugin(ABC):
    """Базовый интерфейс для плагинов (универсальный — устаревший вариант)."""

    @abstractmethod
    def get_name(self) -> str:
        """Возвращает название плагина."""
        pass

    @abstractmethod
    def get_version(self) -> str:
        """Возвращает версию плагина."""
        pass

    @abstractmethod
    def get_author(self) -> str:
        """Возвращает имя автора."""
        pass

    @abstractmethod
    def get_description(self) -> str:
        """Возвращает описание плагина."""
        pass

    @abstractmethod
    def get_ui_schema(self) -> Dict[str, Any]:
        """Возвращает схему параметров для генерации UI."""
        pass

    def get_collage_map(self) -> Optional[CollageMap]:
        """Возвращает карту коллажа (опционально)."""
        return None

    @abstractmethod
    def set_config(self, config: Dict[str, Any]) -> None:
        """Устанавливает параметры плагина."""
        pass

    @abstractmethod
    def set_video_info(self, total_frames: int, width: int, height: int, fps: float) -> None:
        """Передаёт информацию о видео."""
        pass

    @abstractmethod
    def get_selected_indices(self) -> List[int]:
        """Возвращает список индексов отобранных кадров."""
        pass

    @abstractmethod
    def create_collage(self, frames_rgba: List[bytes], widths: List[int], heights: List[int]) -> Optional[Tuple[bytes, int, int]]:
        """
        Создаёт коллаж из переданных кадров.
        Возвращает кортеж (bytes_rgba, width, height) или None в случае ошибки.
        """
        pass


# ===================================================================
# КЛАССЫ ДЛЯ РАЗДЕЛЕНИЯ ОТВЕТСТВЕННОСТИ
# ===================================================================

class FrameSelectorPlugin(VideoCollagePlugin):
    """
    Плагин только для отбора кадров.
    Не умеет создавать коллаж — только отбирает индексы кадров.
    """
    def create_collage(self, frames_rgba: List[bytes], widths: List[int], heights: List[int]) -> Optional[Tuple[bytes, int, int]]:
        raise NotImplementedError(
            "Selector cannot create collage. "
            "Use a CollagePlugin instead."
        )

    def get_collage_map(self) -> Optional[CollageMap]:
        raise NotImplementedError(
            "Selector has no collage map."
        )


class CollagePlugin(VideoCollagePlugin):
    """
    Плагин только для создания коллажа.
    Не отбирает кадры — получает уже готовый список кадров.
    """
    def get_selected_indices(self) -> List[int]:
        raise NotImplementedError(
            "Collage plugin does not select frames. "
            "Use a FrameSelectorPlugin instead."
        )