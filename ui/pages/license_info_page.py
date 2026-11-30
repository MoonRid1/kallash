from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QGridLayout
)
from PyQt5.QtCore import Qt


class LicenseInfoPage(QWidget):
    """Страница с подробной информацией о текущей лицензии."""

    def __init__(self, main_window):
        super().__init__()
        self.main = main_window

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # ===== ВЕРХНЯЯ ПАНЕЛЬ =====
        top_bar = QHBoxLayout()

        self.btn_back = QPushButton("← Назад")
        self.btn_back.clicked.connect(self.go_back)
        self.btn_back.setFixedWidth(120)

        title = QLabel("Информация о лицензии")
        title.setObjectName("page_title")
        title.setAlignment(Qt.AlignCenter)

        top_bar.addWidget(self.btn_back)
        top_bar.addStretch()
        top_bar.addWidget(title)
        top_bar.addStretch()

        main_layout.addLayout(top_bar)

        # ===== КОНТЕНТ (с прокруткой) =====
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(20)

        # --- Карточка статуса лицензии ---
        status_card = QFrame()
        status_card.setObjectName("card")
        status_layout = QVBoxLayout(status_card)

        self.status_icon = QLabel()
        self.status_icon.setAlignment(Qt.AlignCenter)
        self.status_icon.setFixedHeight(60)

        self.status_title = QLabel()
        self.status_title.setAlignment(Qt.AlignCenter)
        self.status_title.setStyleSheet("font-size: 18px; font-weight: bold;")

        status_layout.addWidget(self.status_icon)
        status_layout.addWidget(self.status_title)

        content_layout.addWidget(status_card)

        # --- Детали лицензии ---
        details_card = QFrame()
        details_card.setObjectName("card")
        details_layout = QVBoxLayout(details_card)

        details_title = QLabel("📄 Детали лицензии")
        details_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 10px;")
        details_layout.addWidget(details_title)

        # Сетка для деталей
        details_grid = QGridLayout()
        details_grid.setSpacing(10)
        details_grid.setColumnStretch(1, 1)

        self.licensee_label = QLabel()
        self.organization_label = QLabel()
        self.expiry_label = QLabel()
        self.usb_label = QLabel()
        self.usb_label.setWordWrap(True)

        details_grid.addWidget(QLabel("👤 Владелец:"), 0, 0)
        details_grid.addWidget(self.licensee_label, 0, 1)
        details_grid.addWidget(QLabel("🏢 Организация:"), 1, 0)
        details_grid.addWidget(self.organization_label, 1, 1)
        details_grid.addWidget(QLabel("📅 Действительна до:"), 2, 0)
        details_grid.addWidget(self.expiry_label, 2, 1)
        details_grid.addWidget(QLabel("💾 USB-накопитель:"), 3, 0)
        details_grid.addWidget(self.usb_label, 3, 1)

        details_layout.addLayout(details_grid)

        content_layout.addWidget(details_card)

        blocked_card = QFrame()
        blocked_card.setObjectName("card")
        blocked_layout = QVBoxLayout(blocked_card)

        blocked_title = QLabel("🚫 Заблокированные функции")
        blocked_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 10px;")
        blocked_layout.addWidget(blocked_title)

        # Контейнер для списка заблокированных функций
        self.blocked_container = QWidget()
        self.blocked_layout = QVBoxLayout(self.blocked_container)
        self.blocked_layout.setSpacing(8)
        self.blocked_layout.setContentsMargins(0, 0, 0, 0)
        blocked_layout.addWidget(self.blocked_container)

        content_layout.addWidget(blocked_card)

        # --- Информация ---
        info_card = QFrame()
        info_card.setObjectName("card")
        info_layout = QVBoxLayout(info_card)

        info_title = QLabel("ℹ️ Информация")
        info_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 10px;")
        info_layout.addWidget(info_title)

        self.info_text = QLabel()
        self.info_text.setWordWrap(True)
        self.info_text.setStyleSheet("color: #888; font-size: 11px;")
        info_layout.addWidget(self.info_text)

        content_layout.addWidget(info_card)

        content_layout.addStretch()

        scroll.setWidget(content_widget)
        main_layout.addWidget(scroll)

        # Обновляем информацию
        self.update_license_info()

    def update_license_info(self):
        """Обновляет всю информацию о лицензии."""
        mode = self.main.license_mode
        restrictions = self.main.license_restrictions
        errors = self.main.license_errors

        # === СТАТУС ===
        if mode == "full":
            self.status_icon.setText("✅")
            self.status_icon.setStyleSheet("font-size: 48px;")
            self.status_title.setText("Полная лицензия")
            self.status_title.setStyleSheet("color: green; font-size: 18px; font-weight: bold;")
        elif mode == "trial":
            self.status_icon.setText("⚠️")
            self.status_icon.setStyleSheet("font-size: 48px;")
            self.status_title.setText("Триал-версия")
            self.status_title.setStyleSheet("color: orange; font-size: 18px; font-weight: bold;")
        else:  # demo
            self.status_icon.setText("❌")
            self.status_icon.setStyleSheet("font-size: 48px;")
            self.status_title.setText("Демо-версия")
            self.status_title.setStyleSheet("color: red; font-size: 18px; font-weight: bold;")

        # === ДЕТАЛИ ЛИЦЕНЗИИ ===
        license_data = None
        if mode != "demo" and not errors:
            import os
            from core.license_utils import load_license
            if os.path.exists(self.main.license_file):
                license_data = load_license(self.main.license_file)

        if license_data:
            licensee = license_data.get('licensee', {})
            self.licensee_label.setText(licensee.get('name', '—'))
            self.organization_label.setText(licensee.get('organization', '—'))
            self.expiry_label.setText(license_data.get('expiry', '—'))
            usb_serial = license_data.get('usb_serial', '—')
            self.usb_label.setText(usb_serial)
            self.usb_label.setWordWrap(True)
        else:
            self.licensee_label.setText("—")
            self.organization_label.setText("—")
            self.expiry_label.setText("—")
            self.usb_label.setText("—")

        if errors:
            self.usb_label.setText(f"Ошибка: {', '.join(errors)}")
            self.usb_label.setStyleSheet("color: red;")
        else:
            self.usb_label.setStyleSheet("")

        # === ОПРЕДЕЛЯЕМ ЗАБЛОКИРОВАННЫЕ ФУНКЦИИ ===
        blocked_functions = []

        # Словарь всех функций
        functions_map = {
            1: "ИИ-алгоритмы отбора кадров (автоматический коллаж)",
            2: "Панель инструментов (рисование/текст в ручном коллаже)",
            3: "Загрузка новых плагинов",
            "advanced": "Расширенные параметры плагинов",
            "save": "Сохранение коллажа"
        }

        if mode == "full":
            # В полной версии нет заблокированных функций
            blocked_functions = []

        elif mode == "trial":
            # В триале блокируем только то, что указано в restrictions
            for key, name in functions_map.items():
                if key == "advanced":
                    # Расширенные параметры в триале НЕ блокируются
                    pass
                elif key == "save":
                    # Сохранение в триале НЕ блокируется
                    pass
                elif isinstance(key, int) and key in restrictions:
                    blocked_functions.append(name)

        else:  # demo
            # В демо блокируем всё, кроме ручного отбора и создания коллажа
            blocked_functions = [
                "ИИ-алгоритмы отбора кадров (автоматический коллаж)",
                "Панель инструментов (рисование/текст в ручном коллаже)",
                "Расширенные параметры плагинов",
                "Загрузка новых плагинов",
                "Сохранение коллажа"
            ]

        # === ОТОБРАЖАЕМ ЗАБЛОКИРОВАННЫЕ ФУНКЦИИ ===
        # Очищаем контейнер
        while self.blocked_layout.count():
            item = self.blocked_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if blocked_functions:
            for func in blocked_functions:
                func_label = QLabel(f"❌ {func}")
                func_label.setStyleSheet("color: red; padding: 5px;")
                func_label.setWordWrap(True)
                self.blocked_layout.addWidget(func_label)
        else:
            no_blocked = QLabel("✅ Нет заблокированных функций")
            no_blocked.setStyleSheet("color: green; padding: 5px;")
            self.blocked_layout.addWidget(no_blocked)

        # === ИНФОРМАЦИОННЫЙ ТЕКСТ ===
        if mode == "full":
            self.info_text.setText(
                "У вас активна полная лицензия. Все функции приложения доступны без ограничений."
            )
        elif mode == "trial":
            if restrictions:
                blocked_names = []
                for r in restrictions:
                    if r == 1:
                        blocked_names.append("ИИ-алгоритмы")
                    elif r == 2:
                        blocked_names.append("панель инструментов")
                    elif r == 3:
                        blocked_names.append("загрузку плагинов")
                self.info_text.setText(
                    f"У вас активна триал-версия. Заблокированы: {', '.join(blocked_names)}.\n\n"
                    f"Чтобы получить полный доступ, приобретите полную лицензию."
                )
            else:
                self.info_text.setText(
                    "У вас активна триал-версия без дополнительных ограничений.\n\n"
                    "Все функции доступны, но лицензия имеет ограниченный срок действия."
                )
        else:  # demo
            self.info_text.setText(
                "У вас активна демо-версия.\n\n"
                "Доступно:\n"
                "• Ручной отбор кадров\n"
                "• Создание базового коллажа\n\n"
                "Для получения полного доступа:\n"
                "1. Приобретите лицензию\n"
                "2. Поместите файл license.key в папку с программой\n"
                "3. Подключите USB-накопитель, к которому привязан ключ"
            )

    def go_back(self):
        """Возврат на главную страницу."""
        self.main.stack.setCurrentWidget(self.main.main_page)

    def showEvent(self, event):
        """При показе страницы обновляем информацию."""
        self.update_license_info()
        super().showEvent(event)