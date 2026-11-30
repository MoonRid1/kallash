# core/plugin_settings.py
import json
import os
from typing import Dict, Any


class PluginSettings:
    """Класс для сохранения и загрузки настроек плагинов."""

    def __init__(self, settings_file: str = "plugin_settings.json"):
        self.settings_file = settings_file
        self.data: Dict[str, Dict[str, Any]] = {}
        self.load()

    def load(self):
        """Загружает настройки из файла."""
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
                print(f"[PluginSettings] Загружены настройки из {self.settings_file}")
            except Exception as e:
                print(f"[PluginSettings] Ошибка загрузки: {e}")
                self.data = {}
        else:
            print(f"[PluginSettings] Файл настроек {self.settings_file} не найден, создаём новый")

    def save(self):
        """Сохраняет настройки в файл."""
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            print(f"[PluginSettings] Настройки сохранены в {self.settings_file}")
        except Exception as e:
            print(f"[PluginSettings] Ошибка сохранения: {e}")

    def get_plugin_config(self, plugin_name: str) -> Dict[str, Any]:
        """Возвращает сохранённую конфигурацию для указанного плагина."""
        return self.data.get(plugin_name, {})

    def set_plugin_config(self, plugin_name: str, config: Dict[str, Any]):
        """Сохраняет конфигурацию для указанного плагина."""
        self.data[plugin_name] = config
        self.save()
