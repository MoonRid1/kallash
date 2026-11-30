import json
import traceback
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow, QStackedWidget, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QMenu, QAction, QMessageBox,
    QApplication, QListWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt, QPoint, QTimer
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtWidgets import QDialog, QScrollArea, QFrame

import os

from ui.pages.main_page import MainPage
from ui.pages.wizard_page import WizardPage
from ui.pages.styles_page import StylesPage
from ui.pages.manual_collage_page import ManualCollagePage
from ui.pages.license_info_page import LicenseInfoPage

from core.project_model import ProjectModel
from core.frame_manager import FrameManager
from core.plugin_manager import PluginManager
from core.plugin_settings import PluginSettings
from core.resources import resource_path, external_path

from core.license_utils import load_license, validate_license_data, get_usb_serial
from core.db_logger import DatabaseLogger


class CustomTitleBar(QWidget):
    """Кастомная верхняя полоса с кнопками Файл и Справка"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent

        self.setFixedHeight(50)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(5)

        # ===== КНОПКА ФАЙЛ =====
        self.file_btn = QPushButton("Файл")
        self.file_btn.setFixedHeight(40)
        self.file_btn.setObjectName("title_btn")
        layout.addWidget(self.file_btn)

        # ===== МЕНЮ ФАЙЛ =====
        self.file_menu = QMenu(self)

        # Действия, присущие каждой странице
        self.save_png_action = QAction("Сохранить в PNG", self)
        self.save_jpg_action = QAction("Сохранить в JPG", self)
        self.load_video_action = QAction("Загрузить видео", self)
        self.import_plugin_action = QAction("Загрузить плагин", self)
        self.video_info_action = QAction("О видео", self)

        self.file_menu.addAction(self.load_video_action)
        self.file_menu.addAction(self.video_info_action)
        self.file_menu.addAction(self.save_png_action)
        self.file_menu.addAction(self.save_jpg_action)
        self.file_menu.addAction(self.import_plugin_action)

        # Действие "Выход"
        self.exit_action = QAction("Выход", self)
        self.file_menu.addAction(self.exit_action)

        # По умолчанию скрываем все контекстные действия
        self.save_png_action.setVisible(False)
        self.save_jpg_action.setVisible(False)
        self.load_video_action.setVisible(False)
        self.video_info_action.setVisible(False)
        self.import_plugin_action.setVisible(False)

        self.file_btn.clicked.connect(self.show_file_menu)

        # ===== КНОПКА СПРАВКА =====
        self.help_btn = QPushButton("Справка")
        self.help_btn.setFixedHeight(40)
        self.help_btn.setObjectName("title_btn")
        layout.addWidget(self.help_btn)

        # ===== МЕНЮ СПРАВКА =====
        self.help_menu = QMenu(self)

        self.about_action = QAction("О программе", self)
        self.plugins_info_action = QAction("О плагинах", self)
        self.license_info_action = QAction("О лицензии", self)

        self.help_menu.addAction(self.about_action)
        self.help_menu.addAction(self.plugins_info_action)
        self.help_menu.addAction(self.license_info_action)

        self.help_btn.clicked.connect(self.show_help_menu)

        # ===== КНОПКА ТЕМЫ =====
        self.theme_btn = QPushButton("Сменить тему")
        self.theme_btn.setFixedHeight(40)
        self.theme_btn.setObjectName("win_btn")
        layout.addWidget(self.theme_btn)

        # ===== ЗАГОЛОВОК =====
        self.setObjectName("titlebar")
        title_label = QLabel("FrameCraft")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label, stretch=1)
        title_label.setObjectName("title_label")

        # ===== КНОПКИ ОКНА =====
        self.minimize_btn = QPushButton("─")
        self.minimize_btn.setFixedSize(40, 40)
        self.minimize_btn.clicked.connect(self.parent_window.showMinimized)
        self.minimize_btn.setObjectName("win_btn")
        layout.addWidget(self.minimize_btn)

        self.maximize_btn = QPushButton("□")
        self.maximize_btn.setFixedSize(40, 40)
        self.maximize_btn.clicked.connect(self.toggle_maximize)
        self.maximize_btn.setObjectName("win_btn")
        layout.addWidget(self.maximize_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(40, 40)
        self.close_btn.clicked.connect(self.parent_window.close)
        self.close_btn.setObjectName("close_btn")
        layout.addWidget(self.close_btn)

    def update_context_actions(self, page_index):
        # Скрываем все контекстные пункты
        self.load_video_action.setVisible(False)
        self.video_info_action.setVisible(False)
        self.save_png_action.setVisible(False)
        self.save_jpg_action.setVisible(False)
        self.import_plugin_action.setVisible(False)

        # Главная страница (индекс 0)
        if page_index == 0:
            self.load_video_action.setVisible(True)
            self.video_info_action.setVisible(True)

        # Страница мастера (индекс 1)
        elif page_index == 1:
            self.save_png_action.setVisible(True)
            self.save_jpg_action.setVisible(True)

        # Страница стилей/плагинов (индекс 2)
        elif page_index == 2:
            self.import_plugin_action.setVisible(True)

        # Страница ручного коллажа (индекс 3)
        elif page_index == 3:
            self.save_png_action.setVisible(True)
            self.save_jpg_action.setVisible(True)

    def show_file_menu(self):
        """Показывает выпадающее меню Файл"""
        pos = self.file_btn.mapToGlobal(self.file_btn.rect().bottomLeft())
        self.file_menu.exec_(pos)

    def show_help_menu(self):
        """Показывает выпадающее меню Справка"""
        pos = self.help_btn.mapToGlobal(self.help_btn.rect().bottomLeft())
        self.help_menu.exec_(pos)

    def toggle_maximize(self):
        """Переключает между полноэкранным и обычным режимом"""
        if self.parent_window.isMaximized():
            self.parent_window.showNormal()
            self.maximize_btn.setText("□")
        else:
            self.parent_window.showMaximized()
            self.maximize_btn.setText("❐")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_theme = "dark"
        self.setWindowTitle("FrameCraft")
        self.resize(1200, 700)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumSize(800, 600)

        # Инициализация лицензионных переменных (только переменные, без вызовов методов)
        self.license_mode = "demo"
        self.license_restrictions = []
        self.license_errors = []
        self.license_file = "license.key"
        self.last_license_mtime = 0

        # ==================== ИНИЦИАЛИЗАЦИЯ ПЛАГИНОВ И МОДЕЛИ ====================
        self.plugin_timer = QTimer()
        self.plugin_timer.timeout.connect(self.check_plugins_update)
        self.plugin_timer.start(2000)

        self.plugin_settings = PluginSettings(
            external_path("plugin_settings.json")
        )

        self.plugin_manager = PluginManager(external_path("plugins"), self.plugin_settings)
        self.plugin_manager.load_plugins()

        self.model = ProjectModel()
        self.frame_manager = FrameManager(self.model)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Инициализация логгера
        self.logger = DatabaseLogger(
            host='localhost',
            user='root',
            password='',
            database='framecraft_logs'
        )

        # ==================== КАСТОМНАЯ ВЕРХНЯЯ ПОЛОСА ====================
        self.title_bar = CustomTitleBar(self)

        self.title_bar.about_action.triggered.connect(self.show_about_dialog)
        self.title_bar.plugins_info_action.triggered.connect(self.show_plugins_info_dialog)
        self.title_bar.license_info_action.triggered.connect(self.show_license_info)

        self.title_bar.exit_action.triggered.connect(self.confirm_exit)

        self.title_bar.theme_btn.clicked.connect(self.toggle_theme)
        main_layout.addWidget(self.title_bar)
        # Создаём статусбар и добавляем метку лицензии
        self.statusBar().showMessage("")  # инициализируем статусбар
        self.license_label = QLabel()
        self.statusBar().addPermanentWidget(self.license_label)
        self.update_license_label()  # вызываем метод обновления

        # ==================== STACK ====================
        self.stack = QStackedWidget()
        self.stack.currentChanged.connect(self.on_page_changed)
        main_layout.addWidget(self.stack)

        # ==================== СОЗДАНИЕ СТРАНИЦ ====================
        self.main_page = MainPage(self)
        self.wizard_page = WizardPage(self)
        self.styles_page = StylesPage(self)
        self.manual_collage_page = ManualCollagePage(self)
        self.license_info_page = LicenseInfoPage(self)

        # Новый код
        self.title_bar.load_video_action.triggered.connect(self.main_page.btn_open.click)
        self.title_bar.video_info_action.triggered.connect(self.main_page.btn_info.click)
        self.title_bar.save_png_action.triggered.connect(self.on_save_action_triggered)
        self.title_bar.save_jpg_action.triggered.connect(lambda: self.on_save_action_triggered("JPEG"))
        self.title_bar.import_plugin_action.triggered.connect(self.styles_page.import_plugin)

        self.stack.addWidget(self.main_page)
        self.stack.addWidget(self.wizard_page)
        self.stack.addWidget(self.styles_page)
        self.stack.addWidget(self.manual_collage_page)
        self.stack.addWidget(self.license_info_page)

        self.stack.setCurrentWidget(self.main_page)

        # ==================== ИНИЦИАЛИЗАЦИЯ ЛИЦЕНЗИИ (ПОСЛЕ СОЗДАНИЯ СТРАНИЦ) ====================
        self.init_license()
        self.setup_license_timer()

        # ==================== ПЕРЕМЕННЫЕ ДЛЯ ПЕРЕТАСКИВАНИЯ ====================
        self.dragging = False
        self.drag_position = None
        self.resizing = False
        self.resize_edge = None
        self.resize_margin = 8

        self.setMouseTracking(True)
        self.centralWidget().setMouseTracking(True)
        self.title_bar.setMouseTracking(True)

        self.on_page_changed(self.stack.currentIndex())

        # Логирование запуска приложения
        try:
            self.logger.log_event(
                "app_start",
                "Приложение FrameCraft запущено",
                details={"theme": self.current_theme, "license_mode": self.license_mode}
            )
        except Exception:
            pass

    def update_license_label(self):
        """Обновляет отображение статуса лицензии."""
        if self.license_mode == "full":
            color = "green"
            text = "✓ Полная лицензия"
        elif self.license_mode == "trial":
            color = "orange"
            text = "⚡ Триал-версия"
        elif self.license_mode == "demo":
            color = "red"
            text = "⚠ Демо-версия"
        else:
            color = "white"
            text = "Лицензия не определена"

        self.license_label.setStyleSheet(f"color: {color}; font-weight: bold; padding: 0 8px;")
        self.license_label.setText(text)

    def confirm_exit(self):
        """Показывает диалог подтверждения выхода через меню"""
        self.close()

    def on_save_action_triggered(self, format_override=None):
        """Обработчик сохранения из меню Файл для любой страницы"""
        current_widget = self.stack.currentWidget()
        fmt = "PNG" if format_override is None else format_override

        if current_widget == self.manual_collage_page:
            self.log_and_save_manual(fmt)
        elif current_widget == self.wizard_page:
            if fmt == "PNG":
                self.wizard_page.menu_save_collage_png()
            else:
                self.wizard_page.menu_save_collage_jpg()

    def log_and_save_manual(self, fmt):
        """Обёртка для сохранения из ручного коллажа с логированием."""
        try:
            self.logger.log_event(
                f"export_manual_{fmt.lower()}",
                f"Сохранение ручного коллажа в формате {fmt}"
            )
        except Exception:
            pass
        self.manual_collage_page.save_collage(fmt)

    # === новый метод класса MainWindow ===
    def on_page_changed(self, index):
        """Обновляет контекстные пункты меню 'Свойства' при смене страницы."""
        page_names = {
            0: "main_page",
            1: "wizard_page",
            2: "styles_page",
            3: "manual_collage_page",
            4: "license_info_page"
        }
        page_name = page_names.get(index, f"unknown_page_{index}")
        try:
            self.logger.log_event(
                "page_changed",
                f"Переход на страницу: {page_name}",
                details={"page_index": index, "page_name": page_name}
            )
        except Exception:
            pass
        self.title_bar.update_context_actions(index)

    # main_window.py (фрагмент)

    def check_plugins_update(self):
        """Проверяет обновления плагинов и безопасно обновляет UI."""
        changed = self.plugin_manager.reload_if_changed()
        if changed:
            print("[MainWindow] Плагины обновлены")
            try:
                self.logger.log_event(
                    "plugins_updated",
                    "Плагины автоматически обновлены",
                    details={"plugins_count": len(self.plugin_manager.plugins)}
                )
            except Exception:
                pass

            # Используем отложенное обновление UI через QTimer
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, self._safe_update_ui_after_plugin_reload)

    def _safe_update_ui_after_plugin_reload(self):
        """Безопасно обновляет UI после перезагрузки плагинов."""
        try:
            # Обновляем страницу стилей (если она существует и видна)
            if hasattr(self, 'styles_page') and self.styles_page is not None:
                try:
                    self.styles_page.safe_rebuild_tabs()
                except Exception as e:
                    print(f"[MainWindow] Ошибка обновления styles_page: {e}")
                    import traceback
                    traceback.print_exc()

            # Обновляем страницу мастера (wizard)
            if hasattr(self, 'wizard_page') and self.wizard_page is not None:
                try:
                    self._update_wizard_plugins()
                except Exception as e:
                    print(f"[MainWindow] Ошибка обновления wizard_page: {e}")
                    import traceback
                    traceback.print_exc()

        except Exception as e:
            print(f"[MainWindow] Общая ошибка обновления UI: {e}")
            import traceback
            traceback.print_exc()

    def _update_wizard_plugins(self):
        """Безопасно обновляет список плагинов в мастере."""
        if not hasattr(self.wizard_page, "plugin_list"):
            return

        wizard_list = self.wizard_page.plugin_list

        # Блокируем сигналы на время обновления
        wizard_list.blockSignals(True)

        try:
            # Сохраняем текущий выбранный элемент
            current_selection = None
            if wizard_list.currentItem():
                current_selection = wizard_list.currentItem().text()

            wizard_list.clear()

            # Добавляем только валидные плагины
            for p in self.plugin_manager.plugins:
                if p.is_valid():
                    item_text = f"{p.name} v{p.version} ({p.author})"
                    wizard_list.addItem(item_text)

                    # Восстанавливаем выбор если был
                    if current_selection and item_text == current_selection:
                        wizard_list.setCurrentRow(wizard_list.count() - 1)

            # Если ничего не выбрано, выбираем первый
            if wizard_list.count() > 0 and not wizard_list.currentItem():
                wizard_list.setCurrentRow(0)

        finally:
            # Разблокируем сигналы
            wizard_list.blockSignals(False)

    def apply_theme(self, theme_name: str):
        path = resource_path(f"resources/{theme_name}.qss")
        with open(path, "r", encoding="utf-8") as f:
            self.setStyleSheet(f.read())
        self.current_theme = theme_name

    def toggle_theme(self):
        old_theme = self.current_theme
        if self.current_theme == "dark":
            self.apply_theme("light")
        else:
            self.apply_theme("dark")
        self.main_page.refresh_icons()
        try:
            self.logger.log_event(
                "theme_changed",
                f"Тема изменена: {old_theme} -> {self.current_theme}",
                details={"old_theme": old_theme, "new_theme": self.current_theme}
            )
        except Exception:
            pass

    def closeEvent(self, event):
        """Логирование закрытия приложения с подтверждением"""

        reply = QMessageBox.question(
            self,
            "Подтверждение выхода",
            "Вы действительно хотите выйти из программы?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                self.logger.log_event(
                    "app_close",
                    "Приложение FrameCraft закрыто",
                    details={"license_mode": self.license_mode}
                )
            except Exception:
                pass
            event.accept()  # Разрешаем закрытие
        else:
            try:
                self.logger.log_event(
                    "app_close_cancel",
                    "Закрытие приложения отменено пользователем"
                )
            except Exception:
                pass
            event.ignore()  # Отменяем закрытие

    def enterEvent(self, event):
        self.setMouseTracking(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)

    # ==================== МЕТОДЫ ДЛЯ РЕСАЙЗА ====================
    def mousePressEvent(self, event: QMouseEvent):
        """Обработка нажатия мыши для перетаскивания или ресайза"""
        if event.button() == Qt.LeftButton:
            pos = event.pos()

            edge = self._get_resize_edge(pos)

            if edge:
                self.resizing = True
                self.resize_edge = edge
                self.drag_position = event.globalPos()

                QApplication.setOverrideCursor(self._resize_cursor(self.resize_edge))

                event.accept()

            elif pos.y() <= self.title_bar.height():
                self.dragging = True
                self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
                event.accept()

            else:
                super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.resizing and event.buttons() == Qt.LeftButton:

            delta = event.globalPos() - self.drag_position
            self._perform_resize(delta)

            self.drag_position = event.globalPos()
            event.accept()
            return

        elif self.dragging and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_position)
            event.accept()
            return

        # ❗ обычный hover курсор (без override)
        pos = event.pos()
        edge = self._get_resize_edge(pos)

        if edge:
            self.setCursor(self._resize_cursor(edge))
        else:
            self.setCursor(Qt.ArrowCursor)

        super().mouseMoveEvent(event)

    def _resize_cursor(self, edge):
        if edge in ('left', 'right'):
            return Qt.SizeHorCursor
        if edge in ('top', 'bottom'):
            return Qt.SizeVerCursor
        if edge in ('topleft', 'bottomright'):
            return Qt.SizeFDiagCursor
        if edge in ('topright', 'bottomleft'):
            return Qt.SizeBDiagCursor
        return Qt.ArrowCursor

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:

            self.dragging = False
            self.resizing = False
            self.resize_edge = None

            while QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

            self.setCursor(Qt.ArrowCursor)

            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Двойной клик по заголовку разворачивает/восстанавливает окно"""
        if event.button() == Qt.LeftButton and event.y() <= self.title_bar.height():
            self.title_bar.toggle_maximize()
            event.accept()

    def _get_resize_edge(self, pos: QPoint):
        """Определяет, на какой границе или углу находится курсор"""
        rect = self.rect()
        x, y = pos.x(), pos.y()
        w, h = rect.width(), rect.height()

        left = x <= self.resize_margin
        right = x >= w - self.resize_margin
        top = y <= self.resize_margin
        bottom = y >= h - self.resize_margin

        if top and left:
            return 'topleft'
        if top and right:
            return 'topright'
        if bottom and left:
            return 'bottomleft'
        if bottom and right:
            return 'bottomright'
        if left:
            return 'left'
        if right:
            return 'right'
        if top:
            return 'top'
        if bottom:
            return 'bottom'
        return None

    def _perform_resize(self, delta: QPoint):
        geom = self.geometry()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()

        x, y, w, h = geom.x(), geom.y(), geom.width(), geom.height()

        if 'left' in self.resize_edge:
            new_x = x + delta.x()
            new_w = w - delta.x()
            if new_w >= min_w:
                x = new_x
                w = new_w

        if 'right' in self.resize_edge:
            w = max(min_w, w + delta.x())

        if 'top' in self.resize_edge:
            new_y = y + delta.y()
            new_h = h - delta.y()
            if new_h >= min_h:
                y = new_y
                h = new_h

        if 'bottom' in self.resize_edge:
            h = max(min_h, h + delta.y())

        self.setGeometry(x, y, w, h)

    # ==================== ОСТАЛЬНЫЕ МЕТОДЫ ====================
    def show_about_dialog(self):
        about_text = """
        <h2>FrameCraft</h2>
        <p><b>Версия:</b> 1.0</p>
        <p><b>Разработчик:</b> Цветков Данил</p>
        <p><b>Описание:</b> Приложение для создания коллажей из кадров видео.</p>
        <p><b>Возможности:</b></p>
        <ul>
            <li>Загрузка видеофайлов различных форматов</li>
            <li>Создание коллажей с помощью подключаемых плагинов</li>
            <li>Гибкая настройка параметров коллажа</li>
            <li>Предпросмотр и сохранение результата</li>
        </ul>
        """
        msg = QMessageBox(self)
        msg.setWindowTitle("О программе")
        msg.setTextFormat(Qt.RichText)
        msg.setText(about_text)
        msg.setIcon(QMessageBox.Information)
        msg.setObjectName("aboutDialog")
        msg.exec_()
        try:
            self.logger.log_event("dialog_about", "Открыто окно 'О программе'")
        except Exception:
            pass

    def show_license_info(self):
        """Открывает страницу с информацией о текущей лицензии."""
        self.stack.setCurrentWidget(self.license_info_page)
        try:
            self.logger.log_event(
                "navigate_license",
                "Переход на страницу информации о лицензии",
                details={"license_mode": self.license_mode}
            )
        except Exception:
            pass

    def show_plugins_info_dialog(self):
        plugins = self.plugin_manager.plugins
        try:
            self.logger.log_event(
                "dialog_plugins",
                "Открыто окно 'О плагинах'",
                details={"plugins_count": len(plugins)}
            )
        except Exception:
            pass

        dialog = QDialog(self)
        dialog.setWindowTitle("О плагинах")
        dialog.setMinimumSize(550, 400)
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(dialog)

        # Список плагинов
        dialog.plugins_list = QListWidget()
        for plugin in plugins:
            item = QListWidgetItem(f"{plugin.name} v{plugin.version}")
            item.setData(Qt.UserRole, plugin)  # сохраняем объект плагина
            dialog.plugins_list.addItem(item)
        layout.addWidget(dialog.plugins_list)

        # Область с информацией о выбранном плагине (с прокруткой)
        dialog.plugin_info_label = QLabel()
        dialog.plugin_info_label.setWordWrap(True)
        dialog.plugin_info_label.setTextFormat(Qt.RichText)
        dialog.plugin_info_label.setAlignment(Qt.AlignTop)
        dialog.plugin_info_label.setMinimumHeight(100)

        scroll_info = QScrollArea()
        scroll_info.setWidgetResizable(True)
        scroll_info.setFrameShape(QFrame.NoFrame)
        scroll_info.setWidget(dialog.plugin_info_label)
        layout.addWidget(scroll_info)

        # Кнопка OK
        btn_ok = QPushButton("OK")
        btn_ok.clicked.connect(dialog.accept)
        layout.addWidget(btn_ok, alignment=Qt.AlignRight)

        # Обработчик выбора плагина в списке
        def on_plugin_selected(current, previous):
            if current is not None:
                plugin = current.data(Qt.UserRole)
                if plugin:
                    info = (
                        f"<b>Название:</b> {plugin.name}<br>"
                        f"<b>Версия:</b> {plugin.version}<br>"
                        f"<b>Автор:</b> {plugin.author}<br>"
                        f"<b>Описание:</b> {plugin.description}"
                    )
                    dialog.plugin_info_label.setText(info)
                else:
                    dialog.plugin_info_label.clear()
            else:
                dialog.plugin_info_label.clear()

        dialog.plugins_list.currentItemChanged.connect(on_plugin_selected)

        # При открытии автоматически выделяем первый плагин (если есть)
        if dialog.plugins_list.count() > 0:
            dialog.plugins_list.setCurrentRow(0)

        dialog.exec_()

    def changeEvent(self, event):
        """Отслеживаем изменение состояния окна для обновления интерфейса"""
        if event.type() == event.WindowStateChange:
            # При восстановлении из свёрнутого состояния обновляем всё
            if not self.isMinimized():
                self.update()
                self.repaint()
                self.title_bar.update()
                # Принудительно обновляем текущую страницу в стеке
                current_widget = self.stack.currentWidget()
                if current_widget:
                    current_widget.update()
                    current_widget.repaint()
        super().changeEvent(event)

    def init_license(self):
        self.check_license(initial=True)
        self.apply_license_restrictions()
        self.send_status_to_monitor()

    def check_license(self, initial=False):
        import os
        old_mode = self.license_mode if hasattr(self, 'license_mode') else None
        if os.path.exists(self.license_file):
            mtime = os.path.getmtime(self.license_file)
            if mtime != self.last_license_mtime or initial:
                self.last_license_mtime = mtime
                data = load_license(self.license_file)
                print(f"[DEBUG] Лицензия загружена: {data}")
                if data is None:
                    self.license_mode = "demo"
                    self.license_errors = ["Файл повреждён"]
                    self.license_restrictions = []
                else:
                    valid, errors = validate_license_data(data)
                    print(f"[DEBUG] Валидна: {valid}, ошибки: {errors}")
                    if valid:
                        self.license_errors = []
                        self.license_restrictions = data.get('restrictions', [])
                        self.license_mode = "trial" if self.license_restrictions else "full"
                        print(f"[DEBUG] Режим: {self.license_mode}, ограничения: {self.license_restrictions}")
                    else:
                        self.license_mode = "demo"
                        self.license_errors = errors
                        self.license_restrictions = []
        else:
            self.license_mode = "demo"
            self.license_errors = ["Файл отсутствует"]
            self.license_restrictions = []

        self.update_license_label()

        # Логирование изменения лицензии
        if old_mode and old_mode != self.license_mode:
            try:
                self.logger.log_event(
                    "license_changed",
                    f"Режим лицензии изменён: {old_mode} -> {self.license_mode}",
                    details={
                        "old_mode": old_mode,
                        "new_mode": self.license_mode,
                        "restrictions": self.license_restrictions,
                        "errors": self.license_errors
                    }
                )
            except Exception:
                pass

    def setup_license_timer(self):
        self.license_timer = QTimer()
        self.license_timer.timeout.connect(self.dynamic_license_check)
        self.license_timer.start(3000)

    def dynamic_license_check(self):
        old_mode = self.license_mode
        old_restrictions = self.license_restrictions.copy()
        self.check_license()
        if old_mode != self.license_mode or old_restrictions != self.license_restrictions:
            self.apply_license_restrictions()
            self.send_status_to_monitor()

    def apply_license_restrictions(self):
        # Проверяем, что main_page существует
        if not hasattr(self, 'main_page'):
            return

        # Определяем режимы
        is_demo = (self.license_mode == "demo")
        is_trial = (self.license_mode == "trial")
        is_full = (self.license_mode == "full")

        ai_search_allowed = is_full or (is_trial and 1 not in self.license_restrictions)
        self.main_page.btn_collage_sidebar.setEnabled(True)
        self.main_page.btn_collage_sidebar.setToolTip("Мастер создания коллажа (ручной отбор кадров доступен всегда)")

        self.main_page.btn_manual.setEnabled(True)
        if is_demo:
            self.main_page.btn_manual.setToolTip("Ручной коллаж (демо: макс. 3 кадра, панель инструментов скрыта)")
        elif is_trial and 2 in self.license_restrictions:
            self.main_page.btn_manual.setToolTip("Ручной коллаж (триал: панель инструментов скрыта)")
        else:
            self.main_page.btn_manual.setToolTip("Ручной коллаж")

        # ========== НАСТРОЙКА ПЛАГИНОВ ==========
        # В демо можно просматривать настройки, но нельзя загружать новые
        self.main_page.btn_styles_sidebar.setEnabled(True)
        if is_demo:
            self.main_page.btn_styles_sidebar.setToolTip("Настройка плагинов (демо: просмотр без загрузки новых)")
        elif is_trial and 3 in self.license_restrictions:
            self.main_page.btn_styles_sidebar.setToolTip("Настройка плагинов (триал: просмотр без загрузки новых)")
        else:
            self.main_page.btn_styles_sidebar.setToolTip("Настройка и загрузка плагинов")

        # ========== ОБНОВЛЕНИЕ ИНДИКАТОРА ==========
        if hasattr(self.main_page, 'license_label'):
            if is_full:
                self.main_page.license_label.setText("Полная лицензия")
                self.main_page.license_label.setStyleSheet("color: green;")
            elif is_trial:
                restrictions_text = ""
                if 1 in self.license_restrictions:
                    restrictions_text += "• ИИ-алгоритмы отбора\n"
                if 2 in self.license_restrictions:
                    restrictions_text += "• Панель инструментов\n"
                if 3 in self.license_restrictions:
                    restrictions_text += "• Загрузка новых плагинов\n"
                if not restrictions_text:
                    restrictions_text = "• Нет ограничений\n"
                self.main_page.license_label.setText(f"Триал-версия")
                self.main_page.license_label.setStyleSheet("color: orange;")
            else:  # demo
                self.main_page.license_label.setText(
                    "Демо-режим"
                )
                self.main_page.license_label.setStyleSheet("color: red;")
                self.update_license_label()

    def send_status_to_monitor(self):
        try:
            import ctypes
            WM_COPYDATA = 0x004A

            class COPYDATASTRUCT(ctypes.Structure):
                _fields_ = [("dwData", ctypes.c_ulong),
                            ("cbData", ctypes.c_ulong),
                            ("lpData", ctypes.c_void_p)]

            hwnd = ctypes.windll.user32.FindWindowW(None, "Монитор лицензий FrameCraft")
            if hwnd:
                data = json.dumps({
                    "type": "license_check",
                    "timestamp": datetime.now().isoformat(),
                    "mode": self.license_mode,
                    "errors": self.license_errors,
                    "restrictions": self.license_restrictions
                }).encode('utf-8')
                buf = ctypes.create_string_buffer(data)
                cds = COPYDATASTRUCT()
                cds.dwData = 200
                cds.cbData = len(data)
                cds.lpData = ctypes.cast(buf, ctypes.c_void_p)
                ctypes.windll.user32.SendMessageTimeoutW(hwnd, WM_COPYDATA, 0, ctypes.byref(cds), 0x0002, 1000, None)
        except Exception:
            pass

    def is_ai_search_allowed(self):
        """Проверка доступа к ИИ поиску (автоматический коллаж)"""
        if self.license_mode == "demo":
            return False
        if self.license_mode == "trial" and 1 in self.license_restrictions:
            return False
        return True

    def is_toolbar_visible(self):
        """Проверка видимости тулбара в ручном коллаже"""
        if self.license_mode == "demo":
            return False
        if self.license_mode == "trial" and 2 in self.license_restrictions:
            return False
        return True

    def is_advanced_params_visible(self):
        """Проверка видимости расширенных параметров плагинов"""
        if self.license_mode == "demo":
            return False
        return True