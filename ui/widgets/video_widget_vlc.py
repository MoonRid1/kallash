# video_widget.py
import os
from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtWidgets import QFrame, QMessageBox


class VideoWidgetVLC(QFrame):
    """Виджет для отображения видео через встроенный VLC."""

    positionChanged = pyqtSignal(int)
    durationChanged = pyqtSignal(int)

    def __init__(self, parent=None, vlc_instance=None):
        super().__init__(parent)
        self.setMinimumSize(640, 360)
        self.setStyleSheet("""
            background-color: #000000; 
            border-radius: 8px;
        """)

        if vlc_instance is None:
            from vlc_setup import vlc_instance as default_instance
            vlc_instance = default_instance

        self.instance = vlc_instance
        self.player = self.instance.media_player_new() if self.instance else None

        self.timer = QTimer()
        self.timer.timeout.connect(self._update_position)
        self.timer.start(100)

        self._duration = 0
        self.current_file = None

    def showEvent(self, event):
        super().showEvent(event)
        if self.player and hasattr(self, 'winId'):
            self.player.set_hwnd(int(self.winId()))

    def is_valid_video_format(self, file_path):
        """Проверяет, является ли файл видео в поддерживаемом формате."""
        # Поддерживаемые форматы видео
        valid_extensions = (
        '.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv', '.webm', '.m4v', '.mpg', '.mpeg', '.3gp', '.ts')

        file_ext = os.path.splitext(file_path)[1].lower()

        if file_ext not in valid_extensions:
            return False, f"Неподдерживаемый формат видео: {file_ext}\n\nПоддерживаемые форматы: {', '.join(valid_extensions)}"

        # Проверка существования файла
        if not os.path.exists(file_path):
            return False, "Файл не существует"

        # Проверка размера файла (не пустой)
        if os.path.getsize(file_path) == 0:
            return False, "Файл пуст (0 байт)"

        return True, "OK"

    def load_video(self, file_path):
        """Загрузить видеофайл с проверкой формата."""
        # Проверка формата файла
        is_valid, error_msg = self.is_valid_video_format(file_path)
        if not is_valid:
            QMessageBox.warning(self.parent(), "Ошибка загрузки видео", error_msg)
            return False

        if not self.player:
            return False

        # Пробуем загрузить медиа через VLC
        try:
            media = self.instance.media_new(file_path)

            # Проверяем, что медиа не повреждено
            # Получаем продолжительность как индикатор корректности
            media.parse()

            # Небольшая задержка для парсинга медиа
            import time
            time.sleep(0.1)

            duration = media.get_duration()
            if duration <= 0:
                QMessageBox.warning(self.parent(), "Ошибка загрузки видео",
                                    "Видеофайл повреждён или не содержит видеодорожку.\n"
                                    "Попробуйте другой файл.")
                return False

            self.player.set_media(media)
            self.current_file = file_path

            self.player.play()
            self.player.pause()

            QTimer.singleShot(200, self._emit_duration)
            return True

        except Exception as e:
            QMessageBox.warning(self.parent(), "Ошибка загрузки видео",
                                f"Не удалось загрузить видео: {str(e)}")
            return False

    def _emit_duration(self):
        if self.player:
            duration = self.player.get_length()
            if duration > 0:
                self._duration = duration
                self.durationChanged.emit(duration)

    def _update_position(self):
        if self.player and self.player.is_playing():
            self.positionChanged.emit(self.player.get_time())

    def play(self):
        if self.player:
            self.player.play()

    def pause(self):
        if self.player:
            self.player.pause()

    def stop(self):
        if self.player:
            self.player.stop()

    def set_position(self, ms):
        if self.player:
            self.player.set_time(ms)
            self.positionChanged.emit(ms)

    def get_position(self):
        return self.player.get_time() if self.player else 0

    def get_duration(self):
        return self._duration

    def capture_frame(self):
        """Захват текущего кадра для коллажа."""
        return self.grab()

    def set_volume(self, value: int):
        """Установить громкость 0-100."""
        if self.player:
            self.player.audio_set_volume(value)

    def close(self):
        if self.timer.isActive():
            self.timer.stop()
        if self.player:
            self.player.stop()
        super().close()