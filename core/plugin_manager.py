# plugin_manager.py
import os
import sys
import importlib.util
import uuid
from typing import List, Dict, Any, Optional
from plugin_interface import VideoCollagePlugin, FrameSelectorPlugin, CollagePlugin
from core.plugin_settings import PluginSettings


class PythonPlugin:
    """Обёртка вокруг экземпляра плагина."""

    def __init__(self, module, plugin_instance: VideoCollagePlugin, filepath: str):
        self.module = module
        self._plugin = plugin_instance
        self.filepath = filepath
        self.name = plugin_instance.get_name()
        self.version = plugin_instance.get_version()
        self.author = plugin_instance.get_author()
        self.description = plugin_instance.get_description()
        self.ui_schema = plugin_instance.get_ui_schema()
        self._config: Dict[str, Any] = {}
        self._video_info: Optional[Dict] = None
        self._is_valid = True

        self.is_ai_plugin = getattr(plugin_instance, 'is_ai_plugin', False)

        if isinstance(plugin_instance, FrameSelectorPlugin):
            self.plugin_type = "selector"
        elif isinstance(plugin_instance, CollagePlugin):
            self.plugin_type = "collage"
        else:
            self.plugin_type = "universal"

    def invalidate(self):
        """Помечает плагин как недействительный."""
        self._is_valid = False
        # Разрываем ссылку на модуль, чтобы помочь сборщику мусора
        self.module = None

    def is_valid(self) -> bool:
        return self._is_valid

    # ------------------- делегирование методов -------------------

    def set_video_reader(self, video_reader):
        if not self._is_valid or self._plugin is None:
            return
        if hasattr(self._plugin, 'set_video_reader'):
            try:
                self._plugin.set_video_reader(video_reader)
            except Exception:
                pass

    def get_max_frames(self) -> Optional[int]:
        if not self._is_valid or self._plugin is None:
            return None
        if self.plugin_type == "collage":
            return None
        if hasattr(self._plugin, 'get_max_frames'):
            try:
                return self._plugin.get_max_frames()
            except Exception:
                return None
        return None

    def set_config(self, config: Dict[str, Any]) -> None:
        self._config = config
        if self._is_valid and self._plugin is not None:
            try:
                self._plugin.set_config(config)
            except Exception:
                pass

    def set_video_info(self, total_frames: int, width: int, height: int, fps: float) -> None:
        self._video_info = {
            'total_frames': total_frames,
            'width': width,
            'height': height,
            'fps': fps
        }
        if self._is_valid and self._plugin is not None:
            try:
                self._plugin.set_video_info(total_frames, width, height, fps)
            except Exception:
                pass

    def get_selected_indices(self) -> List[int]:
        if not self._is_valid or self._plugin is None:
            raise RuntimeError("Plugin is invalidated")
        if self.plugin_type == "collage":
            raise RuntimeError("Collage plugin does not select frames")
        if self._video_info is None:
            raise RuntimeError("Video info not set")
        return self._plugin.get_selected_indices()

    def create_collage(self, frames_rgba, widths, heights):
        if not self._is_valid or self._plugin is None:
            raise RuntimeError("Plugin is invalidated")
        if self.plugin_type == "selector":
            raise RuntimeError("Selector plugin cannot create collage")
        return self._plugin.create_collage(frames_rgba, widths, heights)

    def get_collage_map(self):
        if not self._is_valid or self._plugin is None:
            return None
        if self.plugin_type == "selector":
            return None
        if hasattr(self._plugin, 'get_collage_map'):
            try:
                return self._plugin.get_collage_map()
            except Exception:
                return None
        return None


class PluginManager:
    """Менеджер плагинов с разделением на селекторы и коллажи."""

    def __init__(self, plugins_dir: str, settings: PluginSettings):
        self.plugins_dir = plugins_dir
        self.settings = settings

        self.plugins: List[PythonPlugin] = []
        self.selection_plugins: List[PythonPlugin] = []
        self.collage_plugins: List[PythonPlugin] = []
        self.universal_plugins: List[PythonPlugin] = []

        self._last_state = {}
        self._module_counter = 0

        # Список колбэков для уведомления UI об обновлении
        self._update_callbacks = []

        if self.plugins_dir not in sys.path:
            sys.path.insert(0, self.plugins_dir)

    def add_update_callback(self, callback):
        """Добавляет колбэк, вызываемый при обновлении плагинов."""
        self._update_callbacks.append(callback)

    def remove_update_callback(self, callback):
        """Удаляет колбэк."""
        if callback in self._update_callbacks:
            self._update_callbacks.remove(callback)

    def _notify_update(self):
        """Уведомляет UI об обновлении (безопасно, через проверку)."""
        for callback in self._update_callbacks:
            try:
                callback()
            except Exception as e:
                print(f"[PluginManager] Ошибка в колбэке обновления: {e}")

    # ------------------------------------------------------------
    # ЗАГРУЗКА
    # ------------------------------------------------------------

    def load_plugins(self):
        """Загружает все плагины из папки и сортирует по типам."""
        print("[PluginManager] Начало загрузки плагинов...")

        # Инвалидируем старые плагины
        for plugin in self.plugins:
            plugin.invalidate()

        # Очищаем списки
        self.plugins.clear()
        self.selection_plugins.clear()
        self.collage_plugins.clear()
        self.universal_plugins.clear()

        # Принудительный сбор мусора
        import gc
        gc.collect()

        self._scan_plugins()

        # Сортируем плагины по типам
        for plugin in self.plugins:
            if plugin.plugin_type == "selector":
                self.selection_plugins.append(plugin)
            elif plugin.plugin_type == "collage":
                self.collage_plugins.append(plugin)
            else:
                self.universal_plugins.append(plugin)

        print(f"[PluginManager] Загружено: {len(self.selection_plugins)} селекторов, "
              f"{len(self.collage_plugins)} коллаж-плагинов, "
              f"{len(self.universal_plugins)} универсальных")

    # ------------------------------------------------------------
    # ПОИСК (только валидные плагины)
    # ------------------------------------------------------------

    def get_plugin_by_name(self, name: str) -> Optional[PythonPlugin]:
        for p in self.plugins:
            if p.name == name and p.is_valid():
                return p
        return None

    def get_selection_plugin_by_name(self, name: str) -> Optional[PythonPlugin]:
        for p in self.selection_plugins:
            if p.name == name and p.is_valid():
                return p
        return None

    def get_collage_plugin_by_name(self, name: str) -> Optional[PythonPlugin]:
        for p in self.collage_plugins:
            if p.name == name and p.is_valid():
                return p
        return None

    # ------------------------------------------------------------
    # ПРИМЕНЕНИЕ НАСТРОЕК
    # ------------------------------------------------------------

    def apply_settings(self, plugin_name: str, config: dict):
        plugin = self.get_plugin_by_name(plugin_name)
        if plugin and plugin.is_valid():
            plugin.set_config(config)

    # ------------------------------------------------------------
    # ПРОВЕРКА ОБНОВЛЕНИЙ
    # ------------------------------------------------------------

    def reload_if_changed(self) -> bool:
        """Перезагружает плагины, если файлы изменились."""
        current_state = self._get_plugins_state()

        if current_state != self._last_state:
            print("[PluginManager] Обнаружены изменения в папке плагинов")
            self.load_plugins()
            self._last_state = current_state
            return True

        return False

    # ------------------------------------------------------------
    # ВНУТРЕННИЕ МЕТОДЫ
    # ------------------------------------------------------------

    def _scan_plugins(self):
        """Сканирует папку плагинов и загружает все .py файлы."""
        if not os.path.isdir(self.plugins_dir):
            print(f"[PluginManager] Папка не найдена: {self.plugins_dir}")
            return

        for root, _, files in os.walk(self.plugins_dir):
            for file in files:
                if file.endswith(".py") and not file.startswith("__"):
                    path = os.path.join(root, file)
                    self._load_plugin_from_file(path)

        # Применяем сохранённые настройки
        for plugin in self.plugins:
            saved = self.settings.get_plugin_config(plugin.name)
            if saved:
                plugin.set_config(saved)

        self._last_state = self._get_plugins_state()

    def _get_plugins_state(self) -> dict:
        """Возвращает состояние файлов (mtime + size)."""
        state = {}
        if not os.path.isdir(self.plugins_dir):
            return state

        for root, _, files in os.walk(self.plugins_dir):
            for file in files:
                if file.endswith(".py"):
                    path = os.path.join(root, file)
                    try:
                        stat = os.stat(path)
                        state[path] = (stat.st_mtime, stat.st_size)
                    except OSError:
                        pass
        return state

    def _load_plugin_from_file(self, filepath: str):
        """Загружает один плагин из файла."""
        try:
            # Проверяем, не загружен ли уже плагин с таким путём (валидный)
            for p in self.plugins:
                if p.filepath == filepath and p.is_valid():
                    print(f"[PluginManager] Плагин из {os.path.basename(filepath)} уже загружен")
                    return

            # Уникальное имя модуля
            self._module_counter += 1
            module_name = f"dynamic_plugin_{self._module_counter}_{uuid.uuid4().hex[:8]}"

            # Очищаем sys.modules от старых версий этого файла
            keys_to_remove = []
            for existing_name, existing_module in sys.modules.items():
                if hasattr(existing_module, '__spec__') and existing_module.__spec__:
                    if existing_module.__spec__.origin == filepath:
                        keys_to_remove.append(existing_name)

            for key in keys_to_remove:
                del sys.modules[key]
                print(f"[PluginManager] Удалён старый модуль {key} из кэша")

            spec = importlib.util.spec_from_file_location(module_name, filepath)
            if not spec or not spec.loader:
                print(f"[PluginManager] Не удалось создать spec для {filepath}")
                return

            module = importlib.util.module_from_spec(spec)

            try:
                spec.loader.exec_module(module)
            except Exception as e:
                print(f"[PluginManager] Ошибка выполнения модуля {os.path.basename(filepath)}: {e}")
                return

            if not hasattr(module, "plugin"):
                print(f"[PluginManager] {os.path.basename(filepath)}: отсутствует атрибут 'plugin'")
                return

            plugin_instance = module.plugin

            if not isinstance(plugin_instance, VideoCollagePlugin):
                print(
                    f"[PluginManager] {os.path.basename(filepath)}: plugin не является наследником VideoCollagePlugin")
                return

            # Проверка обязательных методов
            required = [
                'get_name', 'get_version', 'get_author',
                'get_description', 'get_ui_schema',
                'set_config', 'set_video_info'
            ]

            for m in required:
                if not hasattr(plugin_instance, m):
                    print(f"[PluginManager] {os.path.basename(filepath)} не содержит метод {m}")
                    return

            # Проверка наличия create_collage ИЛИ get_selected_indices
            has_selector = hasattr(plugin_instance, 'get_selected_indices')
            has_collage = hasattr(plugin_instance, 'create_collage')

            if not has_selector and not has_collage:
                print(f"[PluginManager] {os.path.basename(filepath)}: плагин должен иметь хотя бы один из методов: "
                      f"get_selected_indices или create_collage")
                return

            name = plugin_instance.get_name()

            # Проверка на дубликаты по имени
            if any(p.name == name and p.is_valid() for p in self.plugins):
                print(f"[PluginManager] Плагин '{name}' уже загружен — пропуск")
                return

            wrapper = PythonPlugin(module, plugin_instance, filepath)
            self.plugins.append(wrapper)

            print(
                f"[PluginManager] Загружен: {wrapper.name} (тип: {wrapper.plugin_type}, файл: {os.path.basename(filepath)})")

        except Exception as e:
            import traceback
            print(f"[PluginManager] Ошибка загрузки {os.path.basename(filepath)}: {e}")
            traceback.print_exc()