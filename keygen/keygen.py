import sys
import os
from license_utils import generate_license, get_removable_drives
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit,
                             QDateEdit, QCheckBox, QPushButton, QComboBox,
                             QVBoxLayout, QFileDialog, QMessageBox)
from PyQt5.QtCore import QDate


class KeygenWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Генератор ключа FrameCraft")
        self.resize(500, 520)
        layout = QVBoxLayout()

        layout.addWidget(QLabel("Имя пользователя:"))
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_edit)

        layout.addWidget(QLabel("Организация:"))
        self.org_edit = QLineEdit()
        layout.addWidget(self.org_edit)

        layout.addWidget(QLabel("Дата окончания:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate().addYears(1))
        layout.addWidget(self.date_edit)

        layout.addWidget(QLabel("Ограничения (заблокированные функции):"))
        self.func1_check = QCheckBox("ИИ отбор (ИИ поиск)")
        self.func2_check = QCheckBox("Панель инструментов (ручной коллаж)")
        self.func3_check = QCheckBox("Настройка и загрузка плагинов")
        layout.addWidget(self.func1_check)
        layout.addWidget(self.func2_check)
        layout.addWidget(self.func3_check)

        # Информационная метка
        info_label = QLabel(
            "Примечание:\n"
            "• Если ни одна функция не заблокирована → Полная версия\n"
            "• Если заблокированы функции 1 и 2 → Триал-версия\n"
            "• Демо-версия используется при отсутствии/невалидности ключа"
        )
        info_label.setStyleSheet("color: #888; font-size: 10px; margin-top: 10px;")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        layout.addWidget(QLabel("USB-накопитель (привязка):"))
        self.usb_combo = QComboBox()
        refresh_btn = QPushButton("Обновить список USB")
        refresh_btn.clicked.connect(self.refresh_usb)
        layout.addWidget(self.usb_combo)
        layout.addWidget(refresh_btn)

        gen_btn = QPushButton("Сгенерировать ключ")
        gen_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 8px;")
        gen_btn.clicked.connect(self.generate)
        layout.addWidget(gen_btn)

        layout.addStretch()
        self.setLayout(layout)
        self.refresh_usb()

    def refresh_usb(self):
        self.usb_combo.clear()
        drives = get_removable_drives()
        if not drives:
            self.usb_combo.addItem("Нет USB-устройств", None)
        else:
            for d in drives:
                # Сокращаем отображение серийного номера для читаемости
                serial_short = d['serial'][:30] + "..." if len(d['serial']) > 30 else d['serial']
                self.usb_combo.addItem(f"{d['letter']}: - {serial_short}", d['serial'])

    def generate(self):
        name = self.name_edit.text().strip()
        org = self.org_edit.text().strip()
        if not name or not org:
            QMessageBox.warning(self, "Ошибка", "Заполните имя и организацию")
            return
        expiry = self.date_edit.date().toString("yyyy-MM-dd")
        usb_serial = self.usb_combo.currentData()
        if not usb_serial:
            QMessageBox.warning(self, "Ошибка", "Выберите USB-накопитель")
            return

        restrictions = []
        if self.func1_check.isChecked():
            restrictions.append(1)
        if self.func2_check.isChecked():
            restrictions.append(2)
        if self.func3_check.isChecked():
            restrictions.append(3)

        license_data = {
            "licensee": {"name": name, "organization": org},
            "expiry": expiry,
            "usb_serial": usb_serial,
            "restrictions": restrictions
        }

        path, _ = QFileDialog.getSaveFileName(self, "Сохранить ключ", "license.key", "Key files (*.key)")
        if path:
            try:
                generate_license(license_data, path)
                QMessageBox.information(
                    self,
                    "Успех",
                    f"Ключ сохранён:\n{path}\n\n"
                    f"Режим: {'Триал' if restrictions else 'Полная'}\n"
                    f"Заблокированные функции: {restrictions if restrictions else 'нет'}"
                )
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить ключ:\n{str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = KeygenWindow()
    w.show()
    sys.exit(app.exec_())