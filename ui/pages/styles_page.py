import sys

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QListWidget,
    QPushButton, QFormLayout, QSpinBox, QCheckBox,
    QComboBox, QLineEdit, QHBoxLayout, QFrame, QDoubleSpinBox,
    QMessageBox, QFileDialog, QScrollArea, QColorDialog,
    QTabWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
import shutil
import os
import traceback
from typing import Optional
from plugin_interface import VideoCollagePlugin, FrameSelectorPlugin, CollagePlugin


class ColorPickerButton(QPushButton):
    """Кнопка выбора цвета с палитрой."""
    colorChanged = pyqtSignal(str)

    def __init__(self, initial_color="#1e1e1e", parent=None):
        super().__init__(parent)
        self._color = QColor()
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._pick_color)
        self.set_color(initial_color)
        self.setMinimumHeight(30)
        self.setMinimumWidth(120)
        self.setMaximumHeight(40)
        self.setProperty("colorPicker", True)

    def set_color(self, hex_str):
        """Установить цвет из HEX-строки."""
        hex_str = self._normalize_hex(hex_str)
        color = QColor(hex_str)
        if not color.isValid():
            color = QColor("#1e1e1e")
        self._color = color

        display_hex = self._color.name()
        tooltip_hex = self._color.name(QColor.HexArgb)

        # Динамический CSS только для цвета фона (меняется при выборе)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._color.name()};
                border: 2px solid #555;
                border-radius: 6px;
                padding: 6px 12px;
                text-align: center;
                color: {self._get_text_color()};
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                border-color: #4da3ff;
            }}
            QPushButton:pressed {{
                border-color: #2d7bd5;
            }}
        """)

        self.setText(display_hex)
        self.setToolTip(f"Цвет: {tooltip_hex}\nНажмите для выбора")

    def _normalize_hex(self, hex_str):
        if not hex_str:
            return "#1e1e1e"
        hex_str = str(hex_str).strip()
        if not hex_str.startswith('#'):
            hex_str = '#' + hex_str
        return hex_str

    def _get_text_color(self):
        r, g, b = self._color.red(), self._color.green(), self._color.blue()
        brightness = (r * 299 + g * 587 + b * 114) / 1000
        return "#000000" if brightness > 128 else "#ffffff"

    def color_hex(self):
        return self._color.name()

    def _pick_color(self):
        color = QColorDialog.getColor(
            self._color,
            self,
            "Выберите цвет",
            QColorDialog.ShowAlphaChannel
        )
        if color.isValid():
            self.set_color(color.name())
            self.colorChanged.emit(color.name())


class ParamWidgetBuilder:
    """Построитель виджетов параметров на основе UI-схемы."""

    @staticmethod
    def build(schema: dict,
              parent_layout: QFormLayout,
              param_widgets: dict,
              config: dict,
              is_advanced_visible=True):  # добавить параметр

        basic_params = schema.get('basic_params', [])
        advanced_params = schema.get('advanced_params', [])

        if not basic_params and not advanced_params:
            basic_params = schema.get('params', [])

        # Базовые параметры (всегда показываем)
        for param in basic_params:
            ParamWidgetBuilder._build_single_param(
                param, parent_layout, param_widgets, config
            )

        # Расширенные параметры (скрываем если is_advanced_visible=False)
        if advanced_params and is_advanced_visible:
            toggle_btn = QPushButton("▶ Расширенные настройки")
            toggle_btn.setCheckable(True)
            toggle_btn.setCursor(Qt.PointingHandCursor)
            toggle_btn.setObjectName("advancedToggle")

            advanced_container = QWidget()
            advanced_layout = QFormLayout(advanced_container)
            advanced_container.setVisible(False)

            for param in advanced_params:
                ParamWidgetBuilder._build_single_param(
                    param, advanced_layout, param_widgets, config
                )

            def toggle_advanced(checked):
                advanced_container.setVisible(checked)
                if checked:
                    toggle_btn.setText("▼ Расширенные настройки")
                else:
                    toggle_btn.setText("▶ Расширенные настройки")

            toggle_btn.toggled.connect(toggle_advanced)

            btn_wrapper = QWidget()
            btn_layout = QHBoxLayout(btn_wrapper)
            btn_layout.setContentsMargins(0, 0, 0, 0)
            btn_layout.addStretch()
            btn_layout.addWidget(toggle_btn)
            btn_layout.addStretch()

            parent_layout.addRow(btn_wrapper)
            parent_layout.addRow(advanced_container)
        elif advanced_params and not is_advanced_visible:
            # Показываем информационную метку о скрытых параметрах
            info_label = QLabel("⚙️ Расширенные параметры скрыты в демо-версии")
            info_label.setStyleSheet("color: orange; font-size: 11px; padding: 5px;")
            info_label.setAlignment(Qt.AlignCenter)
            parent_layout.addRow(info_label)

    @staticmethod
    def _build_single_param(param: dict, parent_layout: QFormLayout,
                            param_widgets: dict, config: dict):
        """Построение одного параметра."""
        name = param['name']
        label = param.get('label', name)
        visible_when = param.get('visible_when')

        widget = ParamWidgetBuilder._create_widget(param, config)
        parent_layout.addRow(label, widget)
        param_widgets[name] = widget

        # Настройка видимости
        if visible_when:
            dep_param = visible_when['param']
            dep_value = visible_when['value']

            if dep_param in param_widgets:
                dep_widget = param_widgets[dep_param]

                def make_updater(w=widget, d_w=dep_widget, val=dep_value):
                    def updater():
                        current_val = ParamWidgetBuilder._get_widget_value(d_w)
                        is_visible = (current_val == val)
                        w.setVisible(is_visible)
                        for row in range(parent_layout.rowCount()):
                            field_item = parent_layout.itemAt(row, QFormLayout.FieldRole)
                            if field_item and field_item.widget() == w:
                                label_item = parent_layout.itemAt(row, QFormLayout.LabelRole)
                                if label_item and label_item.widget():
                                    label_item.widget().setVisible(is_visible)
                                break
                    return updater

                updater = make_updater()
                if isinstance(dep_widget, QComboBox):
                    dep_widget.currentIndexChanged.connect(updater)
                elif isinstance(dep_widget, QCheckBox):
                    dep_widget.stateChanged.connect(updater)
                elif isinstance(dep_widget, (QSpinBox, QDoubleSpinBox)):
                    dep_widget.valueChanged.connect(updater)
                elif isinstance(dep_widget, QLineEdit):
                    dep_widget.textChanged.connect(updater)
                updater()

    @staticmethod
    def _create_widget(param: dict, config: dict):
        """Создаёт виджет на основе параметра и устанавливает значение из config."""
        ptype = param.get('type')
        name = param['name']
        default = param.get('default')
        value = config.get(name, default)

        if ptype == 'int':
            widget = QSpinBox()
            widget.setRange(param.get('min', 0), param.get('max', 100))
            try:
                widget.setValue(int(value) if value is not None else 0)
            except (ValueError, TypeError):
                widget.setValue(default if default is not None else 0)
            widget.valueChanged.connect(lambda v, n=name: config.update({n: v}))

        elif ptype == 'float':
            widget = QDoubleSpinBox()
            widget.setRange(param.get('min', -1e6), param.get('max', 1e6))
            widget.setSingleStep(param.get('step', 0.1))
            widget.setDecimals(param.get('decimals', 3))
            try:
                widget.setValue(float(value) if value is not None else 0.0)
            except (ValueError, TypeError):
                widget.setValue(default if default is not None else 0.0)
            widget.valueChanged.connect(lambda v, n=name: config.update({n: v}))

        elif ptype == 'bool':
            widget = QCheckBox()
            widget.setChecked(bool(value))
            widget.stateChanged.connect(lambda state, n=name: config.update({n: bool(state)}))

        elif ptype == 'combo':
            widget = QComboBox()
            values = param.get('values', [])
            labels = param.get('labels', values)
            widget.addItems(labels)
            default_value = str(default) if default is not None else ''
            current_value = str(value) if value is not None else default_value
            if current_value in values:
                idx = values.index(current_value)
                widget.setCurrentIndex(idx)
            elif values:
                widget.setCurrentIndex(0)
            widget.currentIndexChanged.connect(
                lambda idx, n=name, vals=values: config.update(
                    {n: vals[idx] if 0 <= idx < len(vals) else vals[0]}
                )
            )

        elif ptype == 'choice':
            widget = QComboBox()
            options = param.get('options', [])
            widget.addItems(options)
            try:
                value = int(value)
            except (ValueError, TypeError):
                value = 0
            try:
                default = int(default)
            except (ValueError, TypeError):
                default = 0
            if 0 <= value < len(options):
                widget.setCurrentIndex(value)
            elif 0 <= default < len(options):
                widget.setCurrentIndex(default)
            else:
                widget.setCurrentIndex(0)
            widget.currentIndexChanged.connect(
                lambda idx, n=name: config.update({n: idx})
            )

        elif ptype == 'color':
            initial_hex = str(value) if value else default if default else "#1e1e1e"
            widget = ColorPickerButton(initial_hex)
            widget.colorChanged.connect(lambda hex_str, n=name: config.update({n: hex_str}))

        elif ptype == 'string':
            widget = QLineEdit()
            if value is not None:
                widget.setText(str(value))
            elif default is not None:
                widget.setText(str(default))
            else:
                widget.setText("")
            widget.textChanged.connect(lambda text, n=name: config.update({n: text}))

        else:
            widget = QLabel(f"Unsupported type: {ptype}")

        return widget

    @staticmethod
    def _get_widget_value(widget):
        if isinstance(widget, QSpinBox):
            return widget.value()
        elif isinstance(widget, QDoubleSpinBox):
            return widget.value()
        elif isinstance(widget, QCheckBox):
            return widget.isChecked()
        elif isinstance(widget, QComboBox):
            return widget.currentIndex()
        elif isinstance(widget, QLineEdit):
            return widget.text()
        elif isinstance(widget, ColorPickerButton):
            return widget.color_hex()
        return None


class StylesPage(QWidget):
    """Страница настроек плагинов с двумя вкладками: Отбор и Генерация."""

    def __init__(self, main_window):
        super().__init__()
        self.main = main_window

        # Главный layout
        main_layout = QVBoxLayout(self)

        # ===== TOP BAR =====
        top_bar = QHBoxLayout()

        self.btn_back = QPushButton("← Назад")
        self.btn_back.clicked.connect(self.go_back)
        self.btn_back.setFixedWidth(120)

        title = QLabel("Настройки плагинов")
        title.setObjectName("page_title")

        self.btn_import = QPushButton("📂 Загрузить плагин")
        self.btn_import.clicked.connect(self.import_plugin)

        top_bar.addWidget(self.btn_back)
        top_bar.addWidget(title)
        top_bar.addStretch()
        top_bar.addWidget(self.btn_import)

        main_layout.addLayout(top_bar)

        # ===== ВКЛАДКИ: ОТБОР / ГЕНЕРАЦИЯ =====
        self.tab_widget = QTabWidget()

        # --- Вкладка "Отбор" ---
        self.selection_tab = QWidget()
        self.selection_tab_layout = self._create_tab_layout(
            self.main.plugin_manager.selection_plugins,
            "селекторов"
        )
        self.selection_tab.setLayout(self.selection_tab_layout)

        # --- Вкладка "Генерация" ---
        self.collage_tab = QWidget()
        self.collage_tab_layout = self._create_tab_layout(
            self.main.plugin_manager.collage_plugins,
            "коллажей"
        )
        self.collage_tab.setLayout(self.collage_tab_layout)

        # Добавляем вкладки
        self.tab_widget.addTab(self.selection_tab, "🎯 Отбор кадров")
        self.tab_widget.addTab(self.collage_tab, "🖼 Генерация коллажа")

        main_layout.addWidget(self.tab_widget)

    # =========================
    # СОЗДАНИЕ ВКЛАДКИ
    # =========================
    def _create_tab_layout(self, plugins_list, plugin_type_name):
        """Создаёт layout для вкладки с заданным списком плагинов."""
        tab_layout = QVBoxLayout()

        # Если плагинов нет — показываем сообщение
        if not plugins_list:
            empty_label = QLabel(
                f"Нет загруженных {plugin_type_name}.\n"
                f"Нажмите «📂 Загрузить плагин», чтобы добавить."
            )
            empty_label.setAlignment(Qt.AlignCenter)
            empty_label.setProperty("emptyLabel", True)
            tab_layout.addWidget(empty_label)
            return tab_layout

        # Основной контент: список + настройки
        content = QHBoxLayout()

        # Левая панель — список плагинов
        left_panel = QVBoxLayout()
        left_label = QLabel("Плагины")
        left_label.setObjectName("section_label")

        plugin_list_widget = QListWidget()
        plugin_list_widget.setMinimumWidth(250)

        # ФИЛЬТРУЕМ ПЛАГИНЫ в зависимости от версии
        ai_allowed = self.main.is_ai_search_allowed()

        # Сохраняем отфильтрованный список для использования в выборе
        filtered_plugins = []

        for p in plugins_list:
            # Если ИИ недоступен и это ИИ-плагин - пропускаем
            if not ai_allowed and hasattr(p, 'is_ai_plugin') and p.is_ai_plugin:
                continue
            item = QListWidgetItem(p.name)
            item.setData(Qt.UserRole, p)
            plugin_list_widget.addItem(item)
            filtered_plugins.append(p)

        # Сохраняем отфильтрованный список в виджете для последующего использования
        plugin_list_widget.filtered_plugins = filtered_plugins

        # Если после фильтрации список пуст, показываем сообщение
        if plugin_list_widget.count() == 0:
            empty_item = QListWidgetItem("Нет доступных плагинов")
            empty_item.setFlags(Qt.NoItemFlags)
            plugin_list_widget.addItem(empty_item)

        left_panel.addWidget(left_label)
        left_panel.addWidget(plugin_list_widget)

        # Правая панель — информация и настройки
        right_panel = QVBoxLayout()

        # Информация о плагине
        plugin_info_label = QLabel("Выберите плагин")
        plugin_info_label.setObjectName("plugin_info")
        plugin_info_label.setWordWrap(True)
        plugin_info_label.setAlignment(Qt.AlignTop)

        info_frame = QFrame()
        info_frame.setObjectName("card")
        info_layout = QVBoxLayout(info_frame)
        info_layout.addWidget(plugin_info_label)

        # Настройки с прокруткой
        settings_scroll_area = QScrollArea()
        settings_scroll_area.setWidgetResizable(True)
        settings_scroll_area.setFrameShape(QFrame.NoFrame)
        settings_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        settings_scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        settings_container = QWidget()
        settings_form_layout = QFormLayout(settings_container)
        settings_form_layout.setContentsMargins(10, 10, 10, 10)
        settings_scroll_area.setWidget(settings_container)

        settings_frame = QFrame()
        settings_frame.setObjectName("card")
        settings_frame_layout = QVBoxLayout(settings_frame)
        settings_frame_layout.setContentsMargins(0, 0, 0, 0)
        settings_frame_layout.addWidget(settings_scroll_area)

        # Кнопка сохранить
        btn_save = QPushButton("💾 Сохранить")
        btn_save.setObjectName("primary")

        right_panel.addWidget(info_frame)
        right_panel.addWidget(settings_frame, 1)
        right_panel.addWidget(btn_save)

        content.addLayout(left_panel, 1)
        content.addLayout(right_panel, 2)

        tab_layout.addLayout(content)

        # Данные для этой вкладки
        tab_data = {
            'plugin_list': plugin_list_widget,
            'plugin_info': plugin_info_label,
            'settings_layout': settings_form_layout,
            'settings_container': settings_container,
            'btn_save': btn_save,
            'param_widgets': {},
            'current_config': {},
            'active_plugin': None
        }

        # Подключаем сигналы
        plugin_list_widget.itemSelectionChanged.connect(
            lambda: self._on_plugin_selected(tab_data)
        )
        btn_save.clicked.connect(
            lambda: self._save_settings(tab_data)
        )

        # Сохраняем данные в самой вкладке для доступа
        plugin_list_widget.tab_data = tab_data

        return tab_layout

    # =========================
    # ВЫБОР ПЛАГИНА
    # =========================
    def _on_plugin_selected(self, tab_data):
        """Обработчик выбора плагина из списка."""
        plugin_list = tab_data['plugin_list']
        items = plugin_list.selectedItems()
        if not items:
            return

        item = items[0]

        # Получаем плагин из отфильтрованного списка
        if hasattr(plugin_list, 'filtered_plugins'):
            # Используем индекс из отфильтрованного списка
            row = plugin_list.row(item)
            if row < len(plugin_list.filtered_plugins):
                plugin = plugin_list.filtered_plugins[row]
            else:
                plugin = item.data(Qt.UserRole)
        else:
            plugin = item.data(Qt.UserRole)

        if not plugin:
            return

        tab_data['active_plugin'] = plugin

        # Информация о плагине (без встроенных стилей)
        info_html = f"""
        <div class="plugin">
            <div class="plugin-title">{plugin.name}</div>
            <div class="plugin-meta">Версия: {plugin.version}</div>
            <div class="plugin-meta">Автор: {plugin.author}</div>
            <div class="plugin-desc">Описание: {plugin.description}</div>
        </div>
        """
        tab_data['plugin_info'].setText(info_html)

        # Очистка старых виджетов
        settings_layout = tab_data['settings_layout']
        while settings_layout.count() > 0:
            item_layout = settings_layout.takeAt(0)
            if item_layout.widget():
                item_layout.widget().deleteLater()
            elif item_layout.layout():
                self._clear_layout(item_layout.layout())

        tab_data['param_widgets'].clear()
        tab_data['current_config'].clear()

        # Построение UI
        schema = plugin.ui_schema
        if not isinstance(schema, dict):
            return

        saved_config = self.main.plugin_settings.get_plugin_config(plugin.name)
        if saved_config is None:
            saved_config = {}

        all_params = schema.get('basic_params', []) + schema.get('advanced_params', [])
        if not all_params:
            all_params = schema.get('params', [])

        full_config = {}
        for param in all_params:
            param_name = param['name']
            default = param.get('default')
            ptype = param.get('type')

            if param_name in saved_config:
                full_config[param_name] = saved_config[param_name]
            else:
                if ptype == 'int':
                    full_config[param_name] = default if default is not None else 0
                elif ptype == 'float':
                    full_config[param_name] = default if default is not None else 0.0
                elif ptype == 'bool':
                    full_config[param_name] = bool(default)
                elif ptype == 'choice':
                    full_config[param_name] = default if isinstance(default, int) else 0
                elif ptype == 'combo':
                    if isinstance(default, str):
                        full_config[param_name] = default
                    elif isinstance(default, int) and 'values' in param:
                        full_config[param_name] = param['values'][default]
                    else:
                        full_config[param_name] = default if default is not None else ""
                elif ptype == 'string':
                    full_config[param_name] = default if default is not None else ""
                elif ptype == 'color':
                    full_config[param_name] = str(default) if default else "#1e1e1e"
                else:
                    full_config[param_name] = default

        tab_data['current_config'] = full_config.copy()

        # Определяем видимость расширенных параметров
        is_advanced_visible = self.main.is_advanced_params_visible()

        ParamWidgetBuilder.build(
            schema,
            settings_layout,
            tab_data['param_widgets'],
            tab_data['current_config'],
            is_advanced_visible  # добавить этот параметр
        )

        plugin.set_config(tab_data['current_config'])
        print(f"[StylesPage] Загружены настройки для {plugin.name}")
        # Логирование выбора плагина
        try:
            self.main.logger.log_event(
                "plugin_selected",
                f"Выбран плагин: {plugin.name}",
                details={
                    "plugin_name": plugin.name,
                    "plugin_version": plugin.version,
                    "plugin_author": plugin.author
                }
            )
        except Exception:
            pass

    # =========================
    # СОХРАНЕНИЕ НАСТРОЕК
    # =========================
    def _save_settings(self, tab_data):
        """Сохранение настроек текущего плагина."""
        plugin = tab_data.get('active_plugin')
        if not plugin:
            return

        config = {}
        for name, widget in tab_data['param_widgets'].items():
            if isinstance(widget, QSpinBox):
                config[name] = widget.value()
            elif isinstance(widget, QDoubleSpinBox):
                config[name] = widget.value()
            elif isinstance(widget, QCheckBox):
                config[name] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                config[name] = widget.currentIndex()
            elif isinstance(widget, QLineEdit):
                config[name] = widget.text()
            elif isinstance(widget, ColorPickerButton):
                config[name] = widget.color_hex()

        tab_data['current_config'] = config.copy()
        plugin.set_config(config)

        self.main.plugin_settings.set_plugin_config(plugin.name, config)
        self.main.plugin_manager.apply_settings(plugin.name, config)

        QMessageBox.information(self, "Успех", f"Настройки плагина '{plugin.name}' сохранены")
        print(f"[StylesPage] Настройки сохранены для {plugin.name}")
        # Логирование сохранения настроек
        try:
            self.main.logger.log_event(
                "plugin_settings_saved",
                f"Сохранены настройки плагина: {plugin.name}",
                details={
                    "plugin_name": plugin.name,
                    "config_keys": list(config.keys())
                }
            )
        except Exception:
            pass

    # =========================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # =========================
    def _clear_layout(self, layout):
        """Рекурсивно очищает layout от всех виджетов."""
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def go_back(self):
        try:
            self.main.logger.log_event("navigate", "Возврат со страницы настройки плагинов на главную")
        except Exception:
            pass
        self.main.stack.setCurrentWidget(self.main.main_page)

    # =========================
    # ИМПОРТ ПЛАГИНА
    # =========================
    def import_plugin(self):
        """Открыть диалог выбора .py файла, проверить тип плагина и скопировать в папку."""
        # Проверка лицензии
        if self.main.license_mode == "demo":
            try:
                self.main.logger.log_event(
                    "plugin_import_blocked",
                    "Попытка импорта плагина заблокирована: demo",
                    details={"license_mode": self.main.license_mode}
                )
            except Exception:
                pass
            QMessageBox.warning(self, "Демо-режим",
                                "Загрузка новых плагинов недоступна в демо-версии.\n"
                                "Вы можете просматривать и настраивать существующие плагины.")
            return

        if self.main.license_mode == "trial" and 3 in self.main.license_restrictions:
            try:
                self.main.logger.log_event(
                    "plugin_import_blocked",
                    "Попытка импорта плагина заблокирована: trial",
                    details={
                        "license_mode": self.main.license_mode,
                        "restrictions": self.main.license_restrictions
                    }
                )
            except Exception:
                pass
            QMessageBox.warning(self, "Триал-режим",
                                "Загрузка новых плагинов заблокирована в вашей лицензии.\n"
                                "Вы можете просматривать и настраивать существующие плагины.")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл плагина",
            "",
            "Python files (*.py)"
        )
        if not file_path:
            return

        # Проверяем тип плагина перед копированием
        plugin_type = self._check_plugin_type(file_path)

        if plugin_type is None:
            QMessageBox.warning(
                self,
                "Неверный плагин",
                "Выбранный файл не является корректным плагином VideoCollage.\n\n"
                "Плагин должен:\n"
                "• Содержать переменную 'plugin'\n"
                "• Быть наследником VideoCollagePlugin\n"
                "• Реализовывать get_selected_indices() ИЛИ create_collage()"
            )
            return

        if plugin_type not in ['selector', 'collage']:
            QMessageBox.warning(
                self,
                "Неподдерживаемый тип плагина",
                "Плагин должен быть одного из типов:\n\n"
                "• Селектор кадров (FrameSelectorPlugin)\n"
                "• Генератор коллажа (CollagePlugin)\n\n"
                "Универсальные плагины (старого типа) не поддерживаются.\n"
                "Обновите плагин или используйте новый формат."
            )
            return

        # Копируем файл
        plugins_dir = self.main.plugin_manager.plugins_dir
        os.makedirs(plugins_dir, exist_ok=True)

        base_name = os.path.basename(file_path)
        dest_path = os.path.join(plugins_dir, base_name)

        if os.path.exists(dest_path):
            reply = QMessageBox.question(
                self,
                "Файл уже существует",
                f"Плагин '{base_name}' уже существует. Заменить?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        try:
            # Копируем файл
            shutil.copy2(file_path, dest_path)

            # Перезагружаем плагины
            self.main.plugin_manager.load_plugins()

            # Логирование
            try:
                self.main.logger.log_event(
                    "plugin_imported",
                    f"Импортирован плагин: {base_name}",
                    details={
                        "file_name": base_name,
                        "plugin_type": plugin_type,
                        "source_path": file_path,
                        "dest_path": dest_path
                    }
                )
            except Exception:
                pass

            # Безопасно перестраиваем вкладки
            self.safe_rebuild_tabs()

            # Обновляем wizard если нужно
            if hasattr(self.main, 'wizard_page') and self.main.wizard_page is not None:
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(100, self.main._update_wizard_plugins)

            type_name = "Селектор кадров" if plugin_type == "selector" else "Генератор коллажа"
            QMessageBox.information(
                self,
                "Успех",
                f"Плагин успешно загружен!\n\n"
                f"📁 Файл: {base_name}\n"
                f"📋 Тип: {type_name}"
            )

        except Exception as e:
            try:
                self.main.logger.log_error(
                    "plugin_import",
                    f"Ошибка импорта плагина: {base_name}",
                    traceback.format_exc(),
                    context={
                        "file_name": base_name,
                        "source_path": file_path,
                        "dest_path": dest_path
                    }
                )
            except Exception:
                pass

            QMessageBox.critical(self, "Ошибка", f"Не удалось скопировать плагин:\n{str(e)}")

    def _check_plugin_type(self, file_path: str) -> Optional[str]:
        temp_module_name = None

        try:
            import importlib.util
            import uuid

            # Уникальное имя для временного модуля
            temp_module_name = f"temp_check_{uuid.uuid4().hex[:8]}"

            # Загружаем для проверки
            spec = importlib.util.spec_from_file_location(temp_module_name, file_path)
            if not spec or not spec.loader:
                return None

            module = importlib.util.module_from_spec(spec)

            try:
                spec.loader.exec_module(module)
            except Exception as e:
                print(f"[PluginCheck] Ошибка выполнения {os.path.basename(file_path)}: {e}")
                return None

            # Проверяем наличие переменной plugin
            if not hasattr(module, 'plugin'):
                print(f"[PluginCheck] {os.path.basename(file_path)}: отсутствует 'plugin'")
                return None

            plugin_instance = module.plugin

            # Проверяем базовый класс
            if not isinstance(plugin_instance, VideoCollagePlugin):
                print(f"[PluginCheck] {os.path.basename(file_path)}: не VideoCollagePlugin")
                return None

            # Проверяем тип плагина
            is_frame_selector = isinstance(plugin_instance, FrameSelectorPlugin)
            is_collage = isinstance(plugin_instance, CollagePlugin)

            # Проверяем наличие методов
            has_get_indices = hasattr(plugin_instance, 'get_selected_indices')
            has_create_collage = hasattr(plugin_instance, 'create_collage')

            # Определяем тип
            if is_frame_selector:
                return 'selector'

            if is_collage:
                return 'collage'

            # Если есть оба метода - это старый универсальный плагин
            if has_get_indices and has_create_collage:
                print(f"[PluginCheck] {os.path.basename(file_path)}: старый универсальный плагин")
                return 'universal'

            # Если есть только один метод - определяем по нему
            if has_get_indices and not has_create_collage:
                return 'selector'

            if has_create_collage and not has_get_indices:
                return 'collage'

            print(f"[PluginCheck] {os.path.basename(file_path)}: не удалось определить тип")
            return None

        except Exception as e:
            print(f"[PluginCheck] Ошибка проверки {os.path.basename(file_path)}: {e}")
            return None
        finally:
            # Очищаем временный модуль из sys.modules
            if temp_module_name and temp_module_name in sys.modules:
                del sys.modules[temp_module_name]

    def safe_rebuild_tabs(self):
        """Безопасно перестраивает вкладки после обновления плагинов."""
        from PyQt5.QtCore import QTimer
        # Отложенное выполнение для безопасности
        QTimer.singleShot(0, self._rebuild_tabs)

    def _rebuild_tabs(self):
        """Перестраивает обе вкладки после импорта нового плагина."""
        # Блокируем сигналы таб-виджета на время перестроения
        self.tab_widget.blockSignals(True)

        try:
            # Отключаем сигналы у всех дочерних виджетов
            for i in range(self.tab_widget.count()):
                widget = self.tab_widget.widget(i)
                if widget:
                    self._disconnect_all_signals(widget)

            # Удаляем старые вкладки
            while self.tab_widget.count() > 0:
                widget = self.tab_widget.widget(0)
                self.tab_widget.removeTab(0)
                if widget:
                    widget.hide()  # Скрываем перед удалением
                    widget.deleteLater()

            # Создаём новые вкладки
            self.selection_tab = QWidget()
            self.selection_tab_layout = self._create_tab_layout(
                self.main.plugin_manager.selection_plugins,
                "селекторов"
            )
            self.selection_tab.setLayout(self.selection_tab_layout)

            self.collage_tab = QWidget()
            self.collage_tab_layout = self._create_tab_layout(
                self.main.plugin_manager.collage_plugins,
                "коллажей"
            )
            self.collage_tab.setLayout(self.collage_tab_layout)

            # Добавляем вкладки в правильном порядке
            self.tab_widget.addTab(self.selection_tab, "🎯 Отбор кадров")
            self.tab_widget.addTab(self.collage_tab, "🖼 Генерация коллажа")

            # Восстанавливаем активную вкладку (если была выбрана)
            current_index = self.tab_widget.currentIndex()
            if current_index < 0:
                self.tab_widget.setCurrentIndex(0)

            print("[StylesPage] Вкладки успешно перестроены")

        except Exception as e:
            print(f"[StylesPage] Ошибка при перестроении вкладок: {e}")
            import traceback
            traceback.print_exc()

        finally:
            # Всегда разблокируем сигналы
            self.tab_widget.blockSignals(False)

    def _disconnect_all_signals(self, widget):
        """Рекурсивно отключает все сигналы виджета."""
        try:
            widget.blockSignals(True)

            # Отключаем сигналы у всех дочерних виджетов
            for child in widget.findChildren(QWidget):
                try:
                    child.blockSignals(True)
                except RuntimeError:
                    # Виджет уже удалён
                    pass
        except RuntimeError:
            # Виджет уже удалён
            pass