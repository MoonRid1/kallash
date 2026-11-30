# core/db_logger.py
import mysql.connector
import json
from mysql.connector import Error


class DatabaseLogger:
    """Класс для протоколирования событий, ошибок и статистики в MySQL."""

    def __init__(self, host='localhost', port=3306, user='root', password='', database='framecraft_logs'):
        self.config = {
            'host': host,
            'port': port,
            'user': user,
            'password': password,
            'database': database,
            'autocommit': True
        }
        self._init_db()

    def _get_connection(self):
        """Возвращает новое соединение с MySQL."""
        try:
            conn = mysql.connector.connect(**self.config)
            return conn
        except Error as e:
            print(f"[DBLogger] Ошибка подключения к MySQL: {e}")
            return None

    def _init_db(self):
        """Создаёт таблицы, если они отсутствуют (хотя предполагается, что база уже создана)."""
        conn = self._get_connection()
        if conn is None:
            return
        try:
            cur = conn.cursor()
            # Создаём таблицы (только если их ещё нет)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    event_type  VARCHAR(50) NOT NULL,
                    description VARCHAR(512),
                    user_action VARCHAR(256),
                    details     JSON,
                    INDEX idx_events_timestamp (timestamp),
                    INDEX idx_events_type (event_type)
                ) ENGINE=InnoDB;
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS errors (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    error_type  VARCHAR(50) NOT NULL,
                    message     TEXT,
                    traceback   TEXT,
                    context     JSON,
                    INDEX idx_errors_timestamp (timestamp),
                    INDEX idx_errors_type (error_type)
                ) ENGINE=InnoDB;
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usage_stats (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    tool_name   VARCHAR(50) NOT NULL,
                    duration_sec DECIMAL(7,2),
                    extra_info  JSON,
                    INDEX idx_usage_timestamp (timestamp),
                    INDEX idx_usage_tool (tool_name)
                ) ENGINE=InnoDB;
            """)
            conn.close()
            print("[DBLogger] Подключение к MySQL установлено, таблицы проверены.")
        except Error as e:
            print(f"[DBLogger] Ошибка инициализации БД: {e}")

    def log_event(self, event_type, description="", details=None):
        conn = self._get_connection()
        if conn is None:
            return
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO events (event_type, description, details) VALUES (%s, %s, %s)",
                (event_type, description, json.dumps(details) if details else None)
            )
            conn.close()
        except Error as e:
            print(f"[DBLogger] Ошибка записи события: {e}")

    def log_error(self, error_type, message, traceback="", context=None):
        conn = self._get_connection()
        if conn is None:
            return
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO errors (error_type, message, traceback, context) VALUES (%s, %s, %s, %s)",
                (error_type, message, traceback, json.dumps(context) if context else None)
            )
            conn.close()
        except Error as e:
            print(f"[DBLogger] Ошибка записи ошибки: {e}")

    def log_tool_usage(self, tool_name, duration_sec, extra_info=None):
        conn = self._get_connection()
        if conn is None:
            return
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO usage_stats (tool_name, duration_sec, extra_info) VALUES (%s, %s, %s)",
                (tool_name, duration_sec, json.dumps(extra_info) if extra_info else None)
            )
            conn.close()
        except Error as e:
            print(f"[DBLogger] Ошибка записи статистики: {e}")