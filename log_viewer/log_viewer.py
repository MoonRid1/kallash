# log_viewer.py
import sys
import mysql.connector
from datetime import datetime, timedelta
from collections import Counter

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QVBoxLayout, QWidget,
    QTableWidget, QTableWidgetItem, QPushButton, QHBoxLayout,
    QComboBox, QLabel, QDateEdit, QMessageBox, QFileDialog, QStatusBar
)
from PyQt5.QtCore import Qt, QDate
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# Параметры подключения (измените под свои)
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '',
    'database': 'framecraft_logs',
    'autocommit': True
}


class LogViewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Просмотр логов FrameCraft")
        self.setGeometry(100, 100, 1200, 800)
        self.conn = None
        self.connect_to_db()

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Вкладки
        self.init_events_tab()
        self.init_errors_tab()
        self.init_usage_tab()
        self.init_charts_tab()
        self.init_clear_tab()

        self.refresh_all()

    def connect_to_db(self):
        try:
            self.conn = mysql.connector.connect(**DB_CONFIG)
            self.statusBar().showMessage("Подключено к БД")
        except mysql.connector.Error as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось подключиться к БД:\n{e}")
            self.conn = None

    def query_table(self, table, order_by='timestamp DESC', limit=500):
        if not self.conn:
            return [], []
        try:
            cur = self.conn.cursor()
            cur.execute(f"SELECT * FROM {table} ORDER BY {order_by} LIMIT {limit}")
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            return columns, rows
        except mysql.connector.Error as e:
            QMessageBox.warning(self, "Ошибка", f"Ошибка запроса: {e}")
            return [], []

    def populate_table(self, table_widget, columns, rows):
        table_widget.setColumnCount(len(columns))
        table_widget.setHorizontalHeaderLabels(columns)
        table_widget.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                item = QTableWidgetItem(str(val) if val is not None else "")
                table_widget.setItem(i, j, item)
        table_widget.resizeColumnsToContents()

    def init_events_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Кнопки управления
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("Обновить")
        btn_refresh.clicked.connect(self.refresh_events)
        btn_clear = QPushButton("Очистить события")
        btn_clear.clicked.connect(lambda: self.clear_table("events"))
        btn_clear.setStyleSheet("background-color: #d9534f; color: white;")
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_clear)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.events_table = QTableWidget()
        layout.addWidget(self.events_table)
        tab.setLayout(layout)
        self.tabs.addTab(tab, "События")

    def init_errors_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Кнопки управления
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("Обновить")
        btn_refresh.clicked.connect(self.refresh_errors)
        btn_clear = QPushButton("Очистить ошибки")
        btn_clear.clicked.connect(lambda: self.clear_table("errors"))
        btn_clear.setStyleSheet("background-color: #d9534f; color: white;")
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_clear)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.errors_table = QTableWidget()
        layout.addWidget(self.errors_table)
        tab.setLayout(layout)
        self.tabs.addTab(tab, "Ошибки")

    def init_usage_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Кнопки управления
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("Обновить")
        btn_refresh.clicked.connect(self.refresh_usage)
        btn_clear = QPushButton("Очистить статистику")
        btn_clear.clicked.connect(lambda: self.clear_table("usage_stats"))
        btn_clear.setStyleSheet("background-color: #d9534f; color: white;")
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_clear)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.usage_table = QTableWidget()
        layout.addWidget(self.usage_table)
        tab.setLayout(layout)
        self.tabs.addTab(tab, "Статистика")

    def init_charts_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Кнопки для построения графиков
        btn_layout = QHBoxLayout()

        btn_pie = QPushButton("📊 Распределение типов событий")
        btn_pie.clicked.connect(self.plot_event_types_pie)
        btn_layout.addWidget(btn_pie)

        btn_bar = QPushButton("📈 Топ-10 действий")
        btn_bar.clicked.connect(self.plot_top_events_bar)
        btn_layout.addWidget(btn_bar)

        btn_heatmap = QPushButton("🔥 Активность по часам")
        btn_heatmap.clicked.connect(self.plot_hourly_activity)
        btn_layout.addWidget(btn_heatmap)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # Область для графиков
        self.chart_figure = Figure(figsize=(10, 6))
        self.chart_canvas = FigureCanvas(self.chart_figure)
        layout.addWidget(self.chart_canvas)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "Графики")

    def plot_event_types_pie(self):
        """Круговая диаграмма: распределение типов событий."""
        if not self.conn:
            return
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT event_type, COUNT(*) as cnt
                FROM events
                GROUP BY event_type
                ORDER BY cnt DESC
            """)
            data = cur.fetchall()
        except mysql.connector.Error as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not data:
            QMessageBox.information(self, "Нет данных", "События не найдены.")
            return

        labels, sizes = zip(*data)
        self.chart_figure.clear()
        ax = self.chart_figure.add_subplot(111)
        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=labels,
            autopct='%1.1f%%',
            startangle=90,
            colors=plt.cm.Set3.colors
        )
        for t in autotexts:
            t.set_fontsize(8)
        ax.set_title("Распределение типов событий")
        self.chart_figure.tight_layout()
        self.chart_canvas.draw()

    def plot_top_events_bar(self):
        """Столбчатая диаграмма: топ-10 самых частых событий."""
        if not self.conn:
            return
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT event_type, COUNT(*) as cnt
                FROM events
                GROUP BY event_type
                ORDER BY cnt DESC
                LIMIT 10
            """)
            data = cur.fetchall()
        except mysql.connector.Error as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not data:
            QMessageBox.information(self, "Нет данных", "События не найдены.")
            return

        labels, values = zip(*data)
        self.chart_figure.clear()
        ax = self.chart_figure.add_subplot(111)
        bars = ax.barh(range(len(labels)), values, color='steelblue')
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel("Количество")
        ax.set_title("Топ-10 событий")
        # Подписи значений
        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                    str(val), va='center', fontsize=8)
        self.chart_figure.tight_layout()
        self.chart_canvas.draw()

    def plot_hourly_activity(self):
        """Линейный график: активность событий по часам суток."""
        if not self.conn:
            return
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT HOUR(timestamp) as hour, COUNT(*) as cnt
                FROM events
                GROUP BY hour
                ORDER BY hour
            """)
            data = cur.fetchall()
        except mysql.connector.Error as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not data:
            QMessageBox.information(self, "Нет данных", "События не найдены.")
            return

        hours, counts = zip(*data)
        # Дополняем нулями отсутствующие часы
        full_hours = list(range(24))
        full_counts = [0] * 24
        for h, c in zip(hours, counts):
            full_counts[h] = c

        self.chart_figure.clear()
        ax = self.chart_figure.add_subplot(111)
        ax.plot(full_hours, full_counts, marker='o', color='coral', linewidth=2)
        ax.fill_between(full_hours, full_counts, alpha=0.3, color='coral')
        ax.set_xticks(range(0, 24, 2))
        ax.set_xlabel("Час суток")
        ax.set_ylabel("Количество событий")
        ax.set_title("Активность по часам суток")
        ax.grid(True, linestyle='--', alpha=0.6)
        self.chart_figure.tight_layout()
        self.chart_canvas.draw()

    def init_clear_tab(self):
        """Вкладка для полной очистки всех логов."""
        tab = QWidget()
        layout = QVBoxLayout()

        info_label = QLabel(
            "Внимание! Полная очистка логов удалит все записи из базы данных.\n"
            "Это действие необратимо. Рекомендуется сделать резервную копию."
        )
        info_label.setAlignment(Qt.AlignCenter)
        info_label.setStyleSheet("color: #d9534f; font-size: 14px; padding: 20px;")
        layout.addWidget(info_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_clear_all = QPushButton("Очистить ВСЕ логи")
        btn_clear_all.setMinimumSize(200, 50)
        btn_clear_all.setStyleSheet(
            "background-color: #d9534f; color: white; font-size: 16px; font-weight: bold;"
        )
        btn_clear_all.clicked.connect(self.clear_all_logs)
        btn_layout.addWidget(btn_clear_all)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # Статистика
        self.stats_label = QLabel()
        self.stats_label.setAlignment(Qt.AlignCenter)
        self.stats_label.setStyleSheet("font-size: 12px; color: #aaa; padding: 10px;")
        layout.addWidget(self.stats_label)

        layout.addStretch()
        tab.setLayout(layout)
        self.tabs.addTab(tab, "Очистка")
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def on_tab_changed(self, index):
        """Обновляет статистику при переключении на вкладку очистки."""
        if index == 4:  # Вкладка "Очистка"
            self.update_stats()

    def update_stats(self):
        """Обновляет статистику количества записей в таблицах."""
        if not self.conn:
            return
        try:
            cur = self.conn.cursor()
            stats_text = "Текущее количество записей:\n"
            for table in ["events", "errors", "usage_stats"]:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                count = cur.fetchone()[0]
                stats_text += f"• {table}: {count} записей\n"
            self.stats_label.setText(stats_text)
        except mysql.connector.Error as e:
            self.stats_label.setText(f"Ошибка получения статистики: {e}")

    def clear_table(self, table_name):
        """Очищает указанную таблицу и сбрасывает автоинкремент после подтверждения."""
        if not self.conn:
            QMessageBox.warning(self, "Ошибка", "Нет подключения к БД")
            return

        # Запрос подтверждения
        reply = QMessageBox.question(
            self,
            "Подтверждение очистки",
            f"Вы уверены, что хотите удалить ВСЕ записи из таблицы '{table_name}'?\n"
            "Это действие нельзя отменить!",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        try:
            cur = self.conn.cursor()
            # Очистка таблицы
            cur.execute(f"DELETE FROM {table_name}")
            # Сброс автоинкремента
            cur.execute(f"ALTER TABLE {table_name} AUTO_INCREMENT = 1")
            self.conn.commit()
            QMessageBox.information(self, "Успех", f"Таблица '{table_name}' очищена, счётчик ID сброшен")

            # Обновляем соответствующую вкладку
            if table_name == "events":
                self.refresh_events()
            elif table_name == "errors":
                self.refresh_errors()
            elif table_name == "usage_stats":
                self.refresh_usage()

            self.statusBar().showMessage(f"Таблица '{table_name}' очищена")
        except mysql.connector.Error as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось очистить таблицу:\n{e}")

    def clear_all_logs(self):
        """Очищает ВСЕ таблицы логов и сбрасывает автоинкремент после тройного подтверждения."""
        if not self.conn:
            QMessageBox.warning(self, "Ошибка", "Нет подключения к БД")
            return

        # Первое подтверждение
        reply1 = QMessageBox.question(
            self,
            "Подтверждение очистки",
            "Вы собираетесь удалить ВСЕ записи из ВСЕХ таблиц логов.\n"
            "Счётчики ID будут сброшены.\n"
            "Это действие НЕОБРАТИМО!\n\n"
            "Продолжить?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply1 != QMessageBox.Yes:
            return

        # Второе подтверждение (более строгое)
        reply2 = QMessageBox.warning(
            self,
            "Окончательное подтверждение",
            "ВНИМАНИЕ!\n\n"
            "Вы подтверждаете удаление ВСЕХ логов из базы данных.\n"
            "После этого действия восстановить данные будет НЕВОЗМОЖНО.\n\n"
            "Удалить все записи и сбросить счётчики ID?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply2 != QMessageBox.Yes:
            return

        try:
            cur = self.conn.cursor()
            tables = ["events", "errors", "usage_stats"]
            for table in tables:
                cur.execute(f"DELETE FROM {table}")
                cur.execute(f"ALTER TABLE {table} AUTO_INCREMENT = 1")
            self.conn.commit()

            QMessageBox.information(
                self,
                "Готово",
                "Все логи успешно удалены из базы данных.\n"
                "Счётчики ID сброшены. Новые записи начнутся с ID = 1."
            )

            # Обновляем все вкладки
            self.refresh_all()
            self.statusBar().showMessage("Все логи очищены, счётчики ID сброшены")
        except mysql.connector.Error as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось очистить таблицы:\n{e}")

    def refresh_all(self):
        self.refresh_events()
        self.refresh_errors()
        self.refresh_usage()

    def refresh_events(self):
        cols, rows = self.query_table("events")
        self.populate_table(self.events_table, cols, rows)

    def refresh_errors(self):
        cols, rows = self.query_table("errors")
        self.populate_table(self.errors_table, cols, rows)

    def refresh_usage(self):
        cols, rows = self.query_table("usage_stats")
        self.populate_table(self.usage_table, cols, rows)

    def plot_events_by_day(self):
        if not self.conn:
            return
        from_date = self.date_from.date().toString("yyyy-MM-dd")
        to_date = self.date_to.date().toString("yyyy-MM-dd")
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT DATE(timestamp) as day, COUNT(*) 
                FROM events 
                WHERE timestamp BETWEEN %s AND %s
                GROUP BY day
                ORDER BY day
            """, (from_date + " 00:00:00", to_date + " 23:59:59"))
            data = cur.fetchall()
        except mysql.connector.Error as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not data:
            QMessageBox.information(self, "Нет данных", "За выбранный период событий не найдено.")
            return

        days, counts = zip(*data)
        self.chart_figure.clear()
        ax = self.chart_figure.add_subplot(111)
        ax.bar(days, counts, color='skyblue')
        ax.set_title("Количество событий по дням")
        ax.set_xlabel("Дата")
        ax.set_ylabel("Число событий")
        ax.tick_params(axis='x', rotation=45)
        self.chart_figure.tight_layout()
        self.chart_canvas.draw()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = LogViewer()
    viewer.show()
    sys.exit(app.exec_())