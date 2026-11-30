import os
import cv2
import traceback
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QSlider, QMessageBox, QWidgetAction, QMenu
)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QIcon
from ui.widgets.video_widget_vlc import VideoWidgetVLC
from core.resources import resource_path


class MainPage(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window

        main_layout = QHBoxLayout(self)

        # ==================== ЛЕВАЯ КОЛОНКА ====================
        sidebar = QVBoxLayout()
        sidebar.setAlignment(Qt.AlignTop)

        # Сохраняем кнопки как атрибуты класса
        self.btn_collage_sidebar = QPushButton("Создать коллаж")
        self.btn_collage_sidebar.setIcon(QIcon(resource_path("resources/icons/collage.png")))
        self.btn_collage_sidebar.clicked.connect(self.go_wizard)
        self.btn_collage_sidebar.setToolTip("Автоматический отбор кадров с помощью ИИ")

        self.btn_styles_sidebar = QPushButton("Настройки стилей")
        self.btn_styles_sidebar.setIcon(QIcon(resource_path("resources/icons/styles.png")))
        self.btn_styles_sidebar.clicked.connect(self.go_styles)

        self.btn_manual = QPushButton("Ручной коллаж")
        self.btn_manual.setIcon(QIcon(resource_path("resources/icons/collage.png")))
        self.btn_manual.setFixedWidth(160)
        self.btn_manual.clicked.connect(self.go_manual_collage)

        # Добавляем кнопки в верхнюю часть
        for btn in (self.btn_collage_sidebar, self.btn_styles_sidebar, self.btn_manual):
            btn.setFixedWidth(160)
            sidebar.addWidget(btn)
            sidebar.addSpacing(10)

        main_layout.addLayout(sidebar)

        # ==================== ЦЕНТРАЛЬНАЯ ЧАСТЬ ====================
        content_layout = QVBoxLayout()

        self.video_widget = VideoWidgetVLC()
        content_layout.addWidget(self.video_widget, stretch=10)

        time_layout = QHBoxLayout()
        self.time_current = QLabel("00:00")
        self.time_total = QLabel("00:00")

        self.progress_slider = QSlider(Qt.Horizontal)
        self.progress_slider.setRange(0, 1000)
        self.progress_slider.sliderMoved.connect(self.slider_moved)
        self.progress_slider.mousePressEvent = self.progress_clicked

        time_layout.addWidget(self.time_current)
        time_layout.addWidget(self.progress_slider)
        time_layout.addWidget(self.time_total)
        content_layout.addLayout(time_layout)

        buttons_layout = QHBoxLayout()

        self.btn_open = QPushButton()
        self.btn_open.setIcon(self.get_icon("open"))
        self.btn_open.setFixedSize(64, 64)
        self.btn_open.setIconSize(QSize(48, 48))
        self.btn_open.setStyleSheet("border: none; background: none;")
        self.btn_open.clicked.connect(self.open_video)

        self.btn_back = QPushButton()
        self.btn_back.setIcon(self.get_icon("back"))
        self.btn_back.setFixedSize(64, 64)
        self.btn_back.setIconSize(QSize(48, 48))
        self.btn_back.setStyleSheet("border: none; background: none;")
        self.btn_back.clicked.connect(self.back_10)

        self.btn_play = QPushButton()
        self.btn_play.setIcon(self.get_icon("play"))
        self.btn_play.setFixedSize(64, 64)
        self.btn_play.setIconSize(QSize(48, 48))
        self.btn_play.setStyleSheet("border: none; background: none;")
        self.btn_play.clicked.connect(self.toggle_play)

        self.btn_forward = QPushButton()
        self.btn_forward.setIcon(self.get_icon("forward"))
        self.btn_forward.setFixedSize(64, 64)
        self.btn_forward.setIconSize(QSize(48, 48))
        self.btn_forward.setStyleSheet("border: none; background: none;")
        self.btn_forward.clicked.connect(self.forward_30)

        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.setFixedWidth(140)
        self.volume_slider.sliderReleased.connect(self.on_volume_changed)
        self.volume_slider.valueChanged.connect(self.update_volume_label)

        self.volume_label = QLabel("100%")
        self.volume_label.setFixedWidth(40)

        self.btn_info = QPushButton("Инфо")
        self.btn_info.setFixedSize(64, 64)
        self.btn_info.clicked.connect(self.show_info_menu)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.btn_open)
        buttons_layout.addWidget(self.btn_back)
        buttons_layout.addWidget(self.btn_play)
        buttons_layout.addWidget(self.btn_forward)
        buttons_layout.addWidget(QLabel("Громкость:"))
        buttons_layout.addWidget(self.volume_slider)
        buttons_layout.addWidget(self.volume_label)
        buttons_layout.addWidget(self.btn_info)
        buttons_layout.addStretch()

        content_layout.addLayout(buttons_layout)

        main_layout.addLayout(content_layout, stretch=1)

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_ui)
        self.timer.start(500)

        self.is_playing = False

    def go_license_info(self):
        """Переход на страницу информации о лицензии."""
        self.main.show_license_info()

    def get_icon(self, name):
        theme = self.main.current_theme

        if theme == "light":
            path = resource_path(f"resources/icons/{name}_.png")
        else:
            path = resource_path(f"resources/icons/{name}.png")

        return QIcon(path)

    def refresh_icons(self):
        self.btn_open.setIcon(self.get_icon("open"))
        self.btn_back.setIcon(self.get_icon("back"))
        self.btn_forward.setIcon(self.get_icon("forward"))

        if self.is_playing:
            self.btn_play.setIcon(self.get_icon("pause"))
        else:
            self.btn_play.setIcon(self.get_icon("play"))

    # ==================== ПРОГРЕСС ====================
    def progress_clicked(self, event):
        if event.button() == Qt.LeftButton:
            slider = self.progress_slider
            ratio = max(0, min(1, event.pos().x() / slider.width()))
            duration = self.video_widget.get_duration()
            if duration > 0:
                new_pos = int(duration * ratio)
                if new_pos >= duration:
                    self.video_widget.set_position(0)
                    slider.setValue(0)
                else:
                    self.video_widget.set_position(new_pos)
                    slider.setValue(int(ratio * 1000))
                # Логирование перемотки по ползунку
                try:
                    self.main.logger.log_event(
                        "video_seek",
                        f"Ползунок: позиция {self.format_time(new_pos)} / {self.format_time(duration)}",
                        details={"position_ms": new_pos, "duration_ms": duration}
                    )
                except Exception:
                    pass
        QSlider.mousePressEvent(self.progress_slider, event)

    def slider_moved(self, value):
        duration = self.video_widget.get_duration()
        if duration > 0:
            new_pos = int(duration * value / 1000)
            if new_pos >= duration:
                self.video_widget.set_position(0)
                self.progress_slider.setValue(0)
            else:
                self.video_widget.set_position(new_pos)
            # Логирование перемещения ползунка
            try:
                self.main.logger.log_event(
                    "video_slider_move",
                    f"Позиция {self.format_time(new_pos)}",
                    details={"position_ms": new_pos}
                )
            except Exception:
                pass

    def go_manual_collage(self):
        if not self.main.model.video_path or not self.main.model.frame_source:
            QMessageBox.warning(
                self,
                "Видео не загружено",
                "Для ручного коллажа загрузите видео."
            )
            # Логирование попытки перехода без видео
            try:
                self.main.logger.log_event("manual_collage_attempt", "Попытка ручного коллажа без видео")
            except Exception:
                pass
            return

        self.video_widget.pause()

        self.main.manual_collage_page.reset_view()

        self.main.stack.setCurrentWidget(
            self.main.manual_collage_page
        )

        # Логирование перехода
        try:
            self.main.logger.log_event("navigate", "Переход на страницу 'Ручной коллаж'")
        except Exception:
            pass

    # ==================== ВИДЕО ====================
    def open_video(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Открыть видео")

        if not file_path:
            return

        if self.video_widget.load_video(file_path):
            try:
                self.main.model.load_video(file_path)

                if self.main.model.frame_source:
                    total_frames = self.main.model.frame_source.get_total_frames()

                    first_frame = self.main.model.frame_source.get_frame(0)

                cap = cv2.VideoCapture(file_path)
                if cap.isOpened():
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    self.main.model.video_width = width
                    self.main.model.video_height = height
                    cap.release()
                else:
                    self.main.model.video_width = None
                    self.main.model.video_height = None

                self.main.model.video_format = os.path.splitext(file_path)[1].lower()

                # Успешная загрузка видео
                try:
                    self.main.logger.log_event(
                        "open_video",
                        f"Файл: {os.path.basename(file_path)}",
                        details={
                            "path": file_path,
                            "width": self.main.model.video_width,
                            "height": self.main.model.video_height,
                            "format": self.main.model.video_format,
                            "total_frames": self.main.model.frame_source.get_total_frames() if self.main.model.frame_source else None
                        }
                    )
                except Exception:
                    pass

            except Exception as e:
                # Ошибка при обработке видео (например, cv2 не может открыть)
                error_msg = f"Ошибка при загрузке видео: {str(e)}"
                try:
                    self.main.logger.log_error(
                        "video_open",
                        error_msg,
                        traceback.format_exc(),
                        context={"file_path": file_path}
                    )
                except Exception:
                    pass
                QMessageBox.critical(self, "Ошибка", error_msg)
        else:
            # Ошибка загрузки видео в плеер
            error_msg = "Не удалось загрузить видео в плеер"
            try:
                self.main.logger.log_error(
                    "video_open",
                    error_msg,
                    "",
                    context={"file_path": file_path}
                )
            except Exception:
                pass
            QMessageBox.critical(self, "Ошибка", error_msg)

    def toggle_play(self):
        duration = self.video_widget.get_duration()
        position = self.video_widget.get_position()

        # Если видео закончилось — начать заново
        if duration > 0 and position >= duration - 200:
            self.video_widget.stop()
            self.video_widget.set_position(0)
            self.is_playing = False
            self.btn_play.setIcon(self.get_icon("play"))
            # Логирование перезапуска с начала
            try:
                self.main.logger.log_event("playback_restart", "Воспроизведение с начала")
            except Exception:
                pass
            return

        if self.is_playing:
            self.video_widget.pause()
            self.btn_play.setIcon(self.get_icon("play"))
            self.is_playing = False
            try:
                self.main.logger.log_event("playback_pause", "Пауза")
            except Exception:
                pass
        else:
            if self.video_widget.get_position() <= 0:
                self.video_widget.set_position(0)
            self.video_widget.play()
            self.btn_play.setIcon(self.get_icon("pause"))
            self.is_playing = True
            try:
                self.main.logger.log_event("playback_play", "Воспроизведение")
            except Exception:
                pass

    def back_10(self):
        self.video_widget.set_position(
            max(0, self.video_widget.get_position() - 10000)
        )
        try:
            self.main.logger.log_event("video_seek_back", "Перемотка назад на 10 сек")
        except Exception:
            pass

    def forward_30(self):
        duration = self.video_widget.get_duration()
        if duration <= 0:
            return

        current_pos = self.video_widget.get_position()
        new_pos = current_pos + 30000

        if new_pos >= duration:
            self.video_widget.set_position(0)
        else:
            self.video_widget.set_position(new_pos)

        try:
            self.main.logger.log_event("video_seek_forward", "Перемотка вперёд на 30 сек")
        except Exception:
            pass

    def update_volume_label(self, value):
        """Обновляет только метку громкости (без логирования)."""
        self.video_widget.set_volume(value)
        self.volume_label.setText(f"{value}%")

    def on_volume_changed(self):
        """Вызывается при отпускании ползунка — логирует финальное значение."""
        value = self.volume_slider.value()
        try:
            self.main.logger.log_event(
                "volume_change",
                f"Громкость изменена: {value}%",
                details={"volume": value}
            )
        except Exception:
            pass

    def change_volume(self, value):
        pass

    # ==================== ИНФОРМАЦИЯ О ВИДЕО ====================
    def show_info_menu(self):
        """Показывает всплывающее меню с информацией о видео (закрывается кликом вне)"""
        model = self.main.model
        video_path = model.video_path

        if not video_path or not model.frame_source:
            QMessageBox.warning(
                self,
                "Информация о видео",
                "Видео не загружено.\nПожалуйста, откройте видеофайл."
            )
            return

        name = os.path.basename(video_path)
        total_frames = model.frame_source.get_total_frames()
        frames_str = f"{total_frames} кадров" if total_frames is not None else "неизвестно"

        duration_ms = self.video_widget.get_duration()
        if duration_ms > 0:
            seconds = duration_ms // 1000
            minutes = seconds // 60
            secs = seconds % 60
            duration_str = f"{minutes:02}:{secs:02}"
        else:
            duration_str = "неизвестно"

        width = getattr(model, "video_width", None)
        height = getattr(model, "video_height", None)
        if width and height:
            resolution_str = f"{width} x {height}"
        else:
            resolution_str = "неизвестно"

        video_format = getattr(model, "video_format", None)
        if video_format:
            format_str = video_format.upper().lstrip('.')
        else:
            format_str = "неизвестно"

        info_widget = QLabel()
        info_widget.setTextFormat(Qt.RichText)
        info_widget.setText(
            f"<div style='padding: 12px; min-width: 250px;'>"
            f"<b>Название:</b> {name}<br>"
            f"<b>Формат:</b> {format_str}<br>"
            f"<b>Разрешение:</b> {resolution_str}<br>"
            f"<b>Продолжительность:</b> {duration_str}<br>"
            f"<b>Количество кадров:</b> {frames_str}"
            f"</div>"
        )
        info_widget.setAlignment(Qt.AlignLeft)
        info_widget.setWordWrap(True)

        menu = QMenu(self)
        action = QWidgetAction(menu)
        action.setDefaultWidget(info_widget)
        menu.addAction(action)

        pos = self.btn_info.mapToGlobal(self.btn_info.rect().bottomLeft())
        menu.exec_(pos)

    # ==================== UI ====================
    def update_ui(self):
        duration = self.video_widget.get_duration()
        position = self.video_widget.get_position()

        if duration <= 0:
            return

        # =========================================================
        # КОНЕЦ ВИДЕО
        # =========================================================
        if position >= duration - 200:
            self.video_widget.stop()
            self.video_widget.set_position(0)
            self.progress_slider.setValue(0)
            self.time_current.setText("00:00")
            self.is_playing = False
            self.btn_play.setIcon(self.get_icon("play"))
            return

        if not self.progress_slider.isSliderDown():
            self.progress_slider.setValue(int(position * 1000 / duration))

        self.time_current.setText(self.format_time(position))
        self.time_total.setText(self.format_time(duration))

    def format_time(self, ms):
        seconds = ms // 1000
        return f"{seconds // 60:02}:{seconds % 60:02}"

    # ==================== НАВИГАЦИЯ ====================
    def go_wizard(self):
        if not self.main.model.video_path or not self.main.model.frame_source:
            QMessageBox.warning(
                self,
                "Видео не загружено",
                "Для создания коллажа необходимо сначала загрузить видеофайл."
            )
            try:
                self.main.logger.log_event("wizard_attempt", "Попытка запуска мастера без видео")
            except Exception:
                pass
            return
        self.main.stack.setCurrentWidget(self.main.wizard_page)
        try:
            self.main.logger.log_event("navigate", "Переход на страницу мастера коллажа")
        except Exception:
            pass

    def go_styles(self):
        self.main.stack.setCurrentWidget(self.main.styles_page)
        try:
            self.main.logger.log_event("navigate", "Переход на страницу настройки плагинов")
        except Exception:
            pass