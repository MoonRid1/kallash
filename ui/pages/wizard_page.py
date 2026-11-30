# wizard_page.py
from PyQt5.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QSpinBox, QToolButton, QMenu, QWidgetAction, QAction, QScrollArea,
    QPushButton, QLabel, QListWidget, QListWidgetItem, QButtonGroup, QGraphicsItem,
    QFormLayout, QFileDialog, QMessageBox, QProgressBar, QFrame, QGraphicsObject, QGraphicsTextItem,
    QCheckBox, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QShortcut,
    QGraphicsRectItem, QGraphicsPathItem, QColorDialog, QStyleOptionGraphicsItem, QWidget
)
from PyQt5.QtCore import QThread, pyqtSignal, QSize, QTimer, Qt, QRectF, QPointF, QLineF
from PyQt5.QtGui import (
    QPixmap, QImage, QIcon, QCursor, QKeySequence, QPen, QBrush, QColor,
    QPainter, QTransform, QFont, QPainterPath
)
import traceback


class ColorPickerButton(QPushButton):
    """Кнопка выбора цвета с палитрой."""
    colorChanged = pyqtSignal(str)

    def __init__(self, initial_color="#1e1e1e", parent=None):
        super().__init__(parent)
        self._color = QColor()
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._pick_color)
        self.setProperty("colorPicker", True)  # Добавляем свойство для CSS
        self.set_color(initial_color)
        self.setMinimumHeight(30)
        self.setMinimumWidth(120)
        self.setMaximumHeight(40)

    def set_color(self, hex_str):
        hex_str = self._normalize_hex(hex_str)
        color = QColor(hex_str)
        if not color.isValid():
            color = QColor("#1e1e1e")
        self._color = color
        display_hex = self._color.name()
        tooltip_hex = self._color.name(QColor.HexArgb)
        # Используем динамический стиль только для цвета фона и текста
        self.setStyleSheet(
            self.styleSheet() +  # Сохраняем стили из CSS
            f"QPushButton {{ background-color: {self._color.name()}; color: {self._get_text_color()}; }}"
        )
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
        color = QColorDialog.getColor(self._color, self, "Выберите цвет", QColorDialog.ShowAlphaChannel)
        if color.isValid():
            self.set_color(color.name())
            self.colorChanged.emit(color.name())


# ============================================================
# SimpleTextItem (без изменений)
# ============================================================
class SimpleTextItem(QGraphicsTextItem):
    """Текстовый элемент с возможностью ресайза через ручки."""
    HANDLE_SIZE = 6
    HANDLE_MARGIN = 2
    MIN_WIDTH = 50
    MIN_HEIGHT = 20
    MAX_WIDTH = 3000
    PADDING = 10

    def __init__(self, text="Текст", font=QFont("Arial", 28), color=QColor(255, 255, 255)):
        super().__init__()
        self.setPlainText(text)
        self.setFont(font)
        self.setDefaultTextColor(color)
        self.setTextWidth(400)
        self.setFlags(
            QGraphicsItem.ItemIsMovable |
            QGraphicsItem.ItemIsSelectable |
            QGraphicsItem.ItemIsFocusable |
            QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        self._editing = False
        self._drag_action = None
        self._drag_start_pos = QPointF()
        self._drag_start_rect = QRectF()
        self._drag_start_text_width = 400
        self.document().contentsChanged.connect(self._on_text_changed)

    def _on_text_changed(self):
        if not self._editing:
            return
        text_width = self.document().idealWidth() + self.PADDING
        new_width = max(self.MIN_WIDTH, min(text_width, self.MAX_WIDTH))
        if abs(new_width - self.textWidth()) > 5:
            self.blockSignals(True)
            self.setTextWidth(new_width)
            self.blockSignals(False)

    def boundingRect(self):
        r = super().boundingRect()
        return QRectF(r).adjusted(
            -self.HANDLE_SIZE - self.HANDLE_MARGIN,
            -self.HANDLE_SIZE - self.HANDLE_MARGIN,
            self.HANDLE_SIZE + self.HANDLE_MARGIN,
            self.HANDLE_SIZE + self.HANDLE_MARGIN
        )

    def paint(self, painter, option, widget):
        super().paint(painter, option, widget)
        if not self.isSelected():
            return
        r = super().boundingRect()
        pen = QPen(QColor(100, 150, 255), 1, Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(r)
        handles = self._get_handles(r)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(100, 150, 255))
        for pt in handles:
            painter.drawRect(QRectF(pt.x() - self.HANDLE_SIZE / 2, pt.y() - self.HANDLE_SIZE / 2,
                                    self.HANDLE_SIZE, self.HANDLE_SIZE))

    def _get_handles(self, rect):
        return [
            rect.topLeft(),
            QPointF(rect.center().x(), rect.top()),
            rect.topRight(),
            QPointF(rect.left(), rect.center().y()),
            QPointF(rect.right(), rect.center().y()),
            rect.bottomLeft(),
            QPointF(rect.center().x(), rect.bottom()),
            rect.bottomRight()
        ]

    def _get_handle_at(self, pos):
        r = super().boundingRect()
        handles = self._get_handles(r)
        for i, pt in enumerate(handles):
            if (pos - pt).manhattanLength() < self.HANDLE_SIZE * 2:
                return i
        return -1

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        pos = event.pos()
        r = super().boundingRect()
        handle_idx = self._get_handle_at(pos)
        if handle_idx >= 0:
            self._drag_action = 'resize'
            self._drag_handle_index = handle_idx
            self._drag_start_pos = pos
            self._drag_start_rect = r
            self._drag_start_text_width = self.textWidth()
            event.accept()
            return
        if r.contains(pos):
            if self.textInteractionFlags() & Qt.TextEditorInteraction:
                super().mousePressEvent(event)
                event.accept()
                return
            else:
                self._drag_action = 'move'
                self.setFlag(QGraphicsItem.ItemIsMovable, True)
                super().mousePressEvent(event)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_action is None:
            super().mouseMoveEvent(event)
            return
        pos = event.pos()
        if self._drag_action == 'move':
            super().mouseMoveEvent(event)
            return
        if self._drag_action == 'resize':
            dx = pos.x() - self._drag_start_pos.x()
            dy = pos.y() - self._drag_start_pos.y()
            hi = self._drag_handle_index
            if hi in (0, 3, 5):
                new_width = max(self.MIN_WIDTH, self._drag_start_text_width - dx)
                if new_width != self.textWidth():
                    self.moveBy(dx, 0)
                self.setTextWidth(new_width)
            elif hi in (2, 4, 7):
                new_width = max(self.MIN_WIDTH, self._drag_start_text_width + dx)
                self.setTextWidth(new_width)
            if hi in (5, 6, 7):
                scale_y = 1.0 + dy / max(1, self._drag_start_rect.height())
                if scale_y > 0.2:
                    self.setScale(scale_y)
            elif hi in (0, 1, 2):
                scale_y = 1.0 - dy / max(1, self._drag_start_rect.height())
                if scale_y > 0.2:
                    self.setScale(scale_y)
            self.prepareGeometryChange()
            event.accept()
            return

    def mouseReleaseEvent(self, event):
        if self._drag_action is not None:
            self._drag_action = None
            self._drag_handle_index = -1
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        pos = event.pos()
        r = super().boundingRect()
        if r.contains(pos):
            self._editing = True
            self.setTextInteractionFlags(Qt.TextEditorInteraction)
            self.setFocus()
            self.setFlag(QGraphicsItem.ItemIsMovable, False)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def focusOutEvent(self, event):
        self._editing = False
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            if self.textInteractionFlags() & Qt.TextEditorInteraction:
                self.clearFocus()
                return
        super().keyPressEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            if not self._editing:
                self.setFlag(QGraphicsItem.ItemIsMovable, True)
        return super().itemChange(change, value)


# ============================================================
# CellRectItem (без изменений)
# ============================================================
class CellRectItem(QGraphicsRectItem):
    """Прямоугольник, представляющий один кадр в коллаже."""
    def __init__(self, x, y, w, h, index, wizard_page):
        super().__init__(x, y, w, h)
        self._index = index
        self._wizard = wizard_page
        self.setPen(QPen(QColor(255, 255, 255, 40), 1))
        self.setBrush(QBrush(Qt.transparent))
        self.setAcceptHoverEvents(True)
        self.setZValue(9999)

    def hoverEnterEvent(self, event):
        self._wizard._cell_hover_enter(self)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._wizard._cell_hover_leave(self)
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._wizard._cell_clicked(self)
        super().mousePressEvent(event)

    @property
    def frame_index(self):
        return self._index


# ============================================================
# DraggableLabel (без изменений)
# ============================================================
class DraggableLabel(QLabel):
    zoom_requested = pyqtSignal(int)

    def __init__(self, scroll_area, parent=None):
        super().__init__(parent)
        self.scroll_area = scroll_area
        self.dragging = False
        self.last_pos = None

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            if delta != 0:
                self.zoom_requested.emit(delta)
            event.accept()
        else:
            self.scroll_area.wheelEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.last_pos = event.globalPos()
            self.setCursor(QCursor(Qt.ClosedHandCursor))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging:
            delta = event.globalPos() - self.last_pos
            self.last_pos = event.globalPos()
            h_bar = self.scroll_area.horizontalScrollBar()
            v_bar = self.scroll_area.verticalScrollBar()
            if h_bar:
                h_bar.setValue(h_bar.value() - delta.x())
            if v_bar:
                v_bar.setValue(v_bar.value() - delta.y())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            self.setCursor(QCursor(Qt.ArrowCursor))
            event.accept()
        else:
            super().mouseReleaseEvent(event)


# ============================================================
# SaveThread (без изменений)
# ============================================================
class SaveThread(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, pixmap, file_path, format):
        super().__init__()
        self.pixmap = pixmap
        self.file_path = file_path
        self.format = format

    def run(self):
        try:
            for i in range(0, 80, 10):
                self.msleep(50)
                self.progress.emit(i)
            success = self.pixmap.save(self.file_path, self.format)
            if not success:
                self.error.emit("Ошибка сохранения файла")
                return
            self.progress.emit(100)
            self.finished.emit(self.file_path)
        except Exception as e:
            self.error.emit(str(e))


# ============================================================
# FilterThread (без изменений)
# ============================================================
class FilterThread(QThread):
    progress = pyqtSignal(int)
    finished_signal = pyqtSignal(list, list)
    error = pyqtSignal(str)

    def __init__(self, plugin_wrapper, video_reader, params):
        super().__init__()
        self.plugin_wrapper = plugin_wrapper
        self.video_reader = video_reader
        self.params = params

    def run(self):
        try:
            self.plugin_wrapper.set_config(self.params)
            self.plugin_wrapper.set_video_info(
                total_frames=self.video_reader.total_frames,
                width=self.video_reader.width,
                height=self.video_reader.height,
                fps=self.video_reader.fps
            )
            if hasattr(self.plugin_wrapper, 'set_video_reader'):
                self.plugin_wrapper.set_video_reader(self.video_reader)
            indices = self.plugin_wrapper.get_selected_indices()
            if not indices:
                self.error.emit("Плагин не отобрал ни одного кадра.")
                return
            frames = []
            valid_indices = []
            total = len(indices)
            for i, idx in enumerate(indices):
                try:
                    frame_bytes = self.video_reader.get_frame(idx)
                    if frame_bytes is not None:
                        frames.append(frame_bytes)
                        valid_indices.append(idx)
                except Exception:
                    continue
                self.progress.emit(int((i + 1) / total * 100))
            if not frames:
                self.error.emit("Не удалось загрузить кадры из видео.")
                return
            self.finished_signal.emit(frames, valid_indices)
        except Exception as e:
            self.error.emit(f"Ошибка при фильтрации: {str(e)}")


# ============================================================
# ThumbnailListWidget (без изменений)
# ============================================================
class ThumbnailListWidget(QListWidget):
    """Список кадров в виде крупных миниатюр (режим иконок)"""
    def __init__(self, parent=None, thumb_width=160, thumb_height=90):
        super().__init__(parent)
        self.thumb_width = thumb_width
        self.thumb_height = thumb_height
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setIconSize(QSize(thumb_width, thumb_height))
        self.setSpacing(10)
        self.setResizeMode(QListWidget.Adjust)
        self.setWordWrap(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)

    def add_frame(self, pixmap, frame_index_in_video, data_index):
        item = QListWidgetItem()
        item.setIcon(QIcon(pixmap))
        item.setText(f"Кадр {frame_index_in_video}")
        item.setData(Qt.UserRole, data_index)
        item.setCheckState(Qt.Checked)
        item.setToolTip(f"Номер в видео: {frame_index_in_video}\nПозиция в списке: {data_index}")
        item.setSizeHint(QSize(self.thumb_width + 20, self.thumb_height + 40))
        self.addItem(item)

    def add_text_item(self, frame_index_in_video, data_index):
        item = QListWidgetItem(f"Кадр {frame_index_in_video} (индекс {frame_index_in_video})")
        item.setData(Qt.UserRole, data_index)
        item.setCheckState(Qt.Checked)
        self.addItem(item)

    def get_selected_data_indices(self):
        selected = []
        try:
            for i in range(self.count()):
                item = self.item(i)
                if item is not None:
                    try:
                        if item.checkState() == Qt.Checked:
                            data = item.data(Qt.UserRole)
                            if data is not None:
                                selected.append(data)
                    except RuntimeError:
                        continue
        except Exception as e:
            print(f"[ThumbnailListWidget] Error in get_selected_data_indices: {e}")
            return []
        return selected

    def clear_all(self):
        while self.count():
            self.takeItem(0)


# ============================================================
# CollageGraphicsView (без изменений)
# ============================================================
class CollageGraphicsView(QGraphicsView):
    def __init__(self, wizard, scene):
        super().__init__(scene)
        self.wizard = wizard
        self.setProperty("collageView", True)  # Добавляем свойство для CSS

    def mousePressEvent(self, event):
        scene_pos = self.mapToScene(event.pos())
        if self.wizard.tool_mode == "draw" and event.button() == Qt.LeftButton:
            self.wizard.drawing = True
            self.wizard.current_path = QPainterPath()
            self.wizard.current_path.moveTo(scene_pos)
            item = QGraphicsPathItem()
            item.setPen(QPen(self.wizard.draw_color, self.wizard.draw_size,
                             Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            item.setPath(self.wizard.current_path)
            item.setZValue(5000)
            self.scene().addItem(item)
            self.wizard.push_undo(item)
            self.wizard.current_path_item = item
            return
        if self.wizard.tool_mode == "text" and event.button() == Qt.LeftButton:
            text_item = SimpleTextItem(
                text="Текст",
                font=QFont("Arial", self.wizard.text_size),
                color=self.wizard.text_color
            )
            text_item.setPos(scene_pos)
            text_item.setZValue(6000)
            self.scene().addItem(text_item)
            self.wizard.push_undo(text_item)
            text_item.setTextInteractionFlags(Qt.TextEditorInteraction)
            text_item.setFocus()
            text_item._editing = True
            self.wizard.set_tool_mode("view")
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.wizard.tool_mode == "draw"
            and self.wizard.drawing
            and self.wizard.current_path):
            scene_pos = self.mapToScene(event.pos())
            self.wizard.current_path.lineTo(scene_pos)
            if self.wizard.current_path_item:
                self.wizard.current_path_item.setPath(self.wizard.current_path)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (self.wizard.tool_mode == "draw"
            and event.button() == Qt.LeftButton
            and self.wizard.drawing):
            self.wizard.drawing = False
            self.wizard.current_path = None
            self.wizard.current_path_item = None
            return
        super().mouseReleaseEvent(event)


# ================================================================
#  ОСНОВНОЙ КЛАСС МАСТЕРА (WizardPage) — 4 шага
# ================================================================
class WizardPage(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window

        # Шаги: 0..3
        self.step = 0

        # Селектор
        self.selection_plugin = None
        self.selection_params = {}

        # Коллаж-плагин
        self.collage_plugin = None
        self.collage_params = {}

        # Списки плагинов
        self.selection_plugins_list = self.main.plugin_manager.selection_plugins
        self.collage_plugins_list = self.main.plugin_manager.collage_plugins

        self.filtered_frames = []
        self.filtered_indices = []
        self.filter_thread = None

        self.graphics_view = None
        self.scene = None

        self.auto_fit_enabled = True
        self.current_zoom = 1.0

        self.selected_frames_order = []
        self.current_layout_positions = []
        self.frame_to_cell = {}
        self.frame_graphics_items = []

        self._max_allowed_frames = 0
        self.max_frames_label = None
        self.total_frames_label = None
        self.selected_count_label = None
        self.zoom_label = None

        self.tool_mode = "view"
        self.drawing = False
        self.current_path = None
        self.current_path_item = None
        self.draw_color = QColor(255, 0, 0)
        self.draw_size = 4
        self.text_color = QColor(255, 255, 255)
        self.text_size = 28
        self.undo_stack = []
        self.redo_stack = []
        self.swap_first_item = None
        self.swap_first_index = -1
        self.cell_items = []
        self.current_collage_pixmap = None

        # Главный layout
        self.main_layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self.btn_exit = QPushButton("Выход")
        self.btn_exit.clicked.connect(self.go_main)
        top_bar.addWidget(self.btn_exit)
        top_bar.addStretch()
        self.main_layout.addLayout(top_bar)

        self.steps_label = QLabel()
        self.steps_label.setAlignment(Qt.AlignCenter)
        self.main_layout.addWidget(self.steps_label)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.main_layout.addWidget(self.content, stretch=1)

        bottom_bar = QHBoxLayout()
        self.btn_back = QPushButton("Назад")
        self.btn_next = QPushButton("Далее")
        self.btn_back.clicked.connect(self.prev_step)
        self.btn_next.clicked.connect(self.next_step)
        bottom_bar.addWidget(self.btn_back)
        bottom_bar.addStretch()
        bottom_bar.addWidget(self.btn_next)
        self.main_layout.addLayout(bottom_bar)

        self.saved_selected_frames = []
        self.saved_selected_indices = []

        self.update_nav_buttons()
        self.update_ui()

        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo_action)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.redo_action)

    def menu_save_collage_png(self):
        """Сохранение в PNG через меню (с проверкой шага)."""
        if self.step != 3:
            QMessageBox.warning(
                self,
                "Недоступно",
                "Сохранение коллажа доступно только на последнем шаге (Шаг 4: Создание и редактирование коллажа).\n\n"
                "Перейдите к шагу 4, чтобы сохранить результат."
            )
            return
        if not self.current_collage_pixmap:
            QMessageBox.warning(self, "Ошибка", "Коллаж ещё не создан. Нажмите «Далее» для перехода к созданию.")
            return
        self.save_collage("PNG")

    def menu_save_collage_jpg(self):
        """Сохранение в JPG через меню (с проверкой шага)."""
        if self.step != 3:
            QMessageBox.warning(
                self,
                "Недоступно",
                "Сохранение коллажа доступно только на последнем шаге (Шаг 4: Создание и редактирование коллажа).\n\n"
                "Перейдите к шагу 4, чтобы сохранить результат."
            )
            return
        if not self.current_collage_pixmap:
            QMessageBox.warning(self, "Ошибка", "Коллаж ещё не создан. Нажмите «Далее» для перехода к созданию.")
            return
        self.save_collage("JPEG")

    def showEvent(self, event):
        """При показе страницы обновляем UI, чтобы лицензия была актуальна."""
        ai_search_allowed = self.main.is_ai_search_allowed()
        self.filtered_selection_plugins = []
        for p in self.selection_plugins_list:
            is_ai = hasattr(p, 'is_ai_plugin') and p.is_ai_plugin
            if is_ai and not ai_search_allowed:
                continue
            self.filtered_selection_plugins.append(p)

        if hasattr(self, 'sel_plugin_list') and self.sel_plugin_list:
            self.sel_plugin_list.clear()
            for p in self.filtered_selection_plugins:
                self.sel_plugin_list.addItem(p.name)
            if self.sel_plugin_list.count() == 0:
                self.sel_plugin_list.addItem("Нет доступных плагинов отбора")
                self.sel_plugin_list.setEnabled(False)

        super().showEvent(event)
        try:
            self.main.logger.log_event(
                "wizard_opened",
                "Открыта страница мастера коллажа",
                details={"step": self.step}
            )
        except Exception:
            pass

    # ============================================================
    #  ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ============================================================
    def clear_content(self):
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def update_nav_buttons(self):
        self.btn_back.setVisible(self.step > 0)
        self.btn_next.setVisible(self.step < 3)

    # ============================================================
    #  НАВИГАЦИЯ ПО ШАГАМ
    # ============================================================
    def update_ui(self):
        self.clear_content()
        if self.step == 0:
            self.steps_label.setText("Шаг 1: Выбор способа отбора кадров")
            self.build_selection_style_step()
        elif self.step == 1:
            self.steps_label.setText("Шаг 2: Отбор кадров")
            self.build_frames_step()
        elif self.step == 2:
            self.steps_label.setText("Шаг 3: Выбор стиля коллажа")
            self.build_collage_style_step()
        elif self.step == 3:
            self.steps_label.setText("Шаг 4: Создание и редактирование коллажа")
            self.build_result_step()
        self.update_nav_buttons()

    def next_step(self):
        if self.step == 0 and not self.selection_plugin:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите способ отбора кадров")
            return
        if self.step == 1:
            try:
                if hasattr(self, 'frames_list') and self.frames_list is not None:
                    selected_indices = self.frames_list.get_selected_data_indices()
                    self.saved_selected_indices = selected_indices.copy()
                    self.saved_selected_frames = []
                    for idx in selected_indices:
                        if 0 <= idx < len(self.filtered_frames):
                            self.saved_selected_frames.append(self.filtered_frames[idx])
                    selected = len(selected_indices)
                    if selected == 0:
                        QMessageBox.warning(self, "Ошибка", "Не выбрано ни одного кадра")
                        return
                    if hasattr(self, '_max_allowed_frames') and self._max_allowed_frames != float('inf'):
                        if selected > self._max_allowed_frames:
                            QMessageBox.warning(self, "Превышение лимита",
                                                f"Выбрано {selected} кадров — максимум {self._max_allowed_frames}")
                            return
                    if hasattr(self, 'filtered_frames'):
                        self.saved_filtered_frames = self.filtered_frames.copy()
            except Exception as e:
                print(f"[WizardPage] Error saving selected frames: {e}")
                return

        if self.step == 2 and not self.collage_plugin:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите стиль коллажа")
            return
        if self.step < 3:
            self.step += 1
            try:
                step_names = {
                    0: "Выбор селектора",
                    1: "Отбор кадров",
                    2: "Выбор стиля коллажа",
                    3: "Создание коллажа"
                }
                self.main.logger.log_event(
                    "wizard_step",
                    f"Переход на шаг {self.step}: {step_names.get(self.step, 'Неизвестно')}",
                    details={"step": self.step}
                )
            except Exception:
                pass
            self.update_ui()

    def prev_step(self):
        if self.step > 0:
            self.step -= 1
            try:
                self.main.logger.log_event(
                    "wizard_step_back",
                    f"Возврат на шаг {self.step}",
                    details={"step": self.step}
                )
            except Exception:
                pass
            self.update_ui()

    def go_to_step(self, step):
        self.step = step
        self.update_ui()

    def go_main(self):
        try:
            self.main.logger.log_event(
                "wizard_exit",
                f"Выход из мастера на шаге {self.step}",
                details={"step": self.step}
            )
        except Exception:
            pass
        self.main.stack.setCurrentWidget(self.main.main_page)

    # ============================================================
    #  ШАГ 0 — ВЫБОР СЕЛЕКТОРА
    # ============================================================
    def build_selection_style_step(self):
        step_layout = QHBoxLayout()

        # LEFT PANEL
        left_panel = QVBoxLayout()
        left_label = QLabel("Плагины отбора")
        left_label.setObjectName("section_label")
        left_panel.addWidget(left_label)

        self.sel_plugin_list = QListWidget()
        self.sel_plugin_list.setMinimumWidth(250)

        ai_search_allowed = self.main.is_ai_search_allowed()
        self.filtered_selection_plugins = []

        for p in self.selection_plugins_list:
            is_ai = hasattr(p, 'is_ai_plugin') and p.is_ai_plugin
            if is_ai and not ai_search_allowed:
                continue
            self.sel_plugin_list.addItem(p.name)
            self.filtered_selection_plugins.append(p)

        if self.sel_plugin_list.count() == 0:
            self.sel_plugin_list.addItem("Нет доступных плагинов отбора")
            self.sel_plugin_list.setEnabled(False)

        left_panel.addWidget(self.sel_plugin_list)

        right_panel = QVBoxLayout()

        self.sel_plugin_info = QLabel("Выберите плагин отбора")
        self.sel_plugin_info.setObjectName("plugin_info")
        self.sel_plugin_info.setWordWrap(True)
        self.sel_plugin_info.setAlignment(Qt.AlignTop)

        info_frame = QFrame()
        info_frame.setObjectName("card")
        info_layout = QVBoxLayout(info_frame)
        info_layout.addWidget(self.sel_plugin_info)
        right_panel.addWidget(info_frame)

        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.NoFrame)
        settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        settings_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        settings_container = QWidget()
        self.sel_params_form = QFormLayout(settings_container)
        self.sel_params_form.setContentsMargins(10, 10, 10, 10)
        self.sel_params_form.setSpacing(12)
        settings_scroll.setWidget(settings_container)

        settings_frame = QFrame()
        settings_frame.setObjectName("card")
        settings_frame_layout = QVBoxLayout(settings_frame)
        settings_frame_layout.setContentsMargins(0, 0, 0, 0)
        settings_frame_layout.addWidget(settings_scroll)

        self.sel_params_widgets = {}
        right_panel.addWidget(settings_frame, stretch=1)

        step_layout.addLayout(left_panel, 1)
        step_layout.addLayout(right_panel, 2)
        self.content_layout.addLayout(step_layout)

        self.sel_plugin_list.currentRowChanged.connect(self.on_selection_plugin_selected)

    def on_selection_plugin_selected(self, index):
        for i in reversed(range(self.sel_params_form.count())):
            item = self.sel_params_form.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()
        self.sel_params_widgets.clear()
        self.selection_params.clear()

        if index < 0:
            self.selection_plugin = None
            self.sel_plugin_info.setText("Выберите плагин отбора")
            return

        if not hasattr(self, 'filtered_selection_plugins') or not self.filtered_selection_plugins:
            ai_allowed = self.main.is_ai_search_allowed()
            self.filtered_selection_plugins = []
            for p in self.selection_plugins_list:
                if not ai_allowed and hasattr(p, 'is_ai_plugin') and p.is_ai_plugin:
                    continue
                self.filtered_selection_plugins.append(p)

        if index >= len(self.filtered_selection_plugins):
            return

        plugin = self.filtered_selection_plugins[index]
        self.selection_plugin = plugin

        self.sel_plugin_info.setText(f"""
            <div class="plugin">
                <div class="plugin-title">{plugin.name}</div>
                <div class="plugin-desc">{plugin.description}</div>
            </div>
        """)

        schema = plugin.ui_schema
        if not isinstance(schema, dict):
            return

        try:
            from ui.pages.styles_page import ParamWidgetBuilder

            all_params = schema.get('basic_params', []) + schema.get('advanced_params', [])
            if not all_params:
                all_params = schema.get('params', [])

            saved_config = self.main.plugin_settings.get_plugin_config(plugin.name)
            if saved_config:
                self.selection_params = saved_config.copy()
            else:
                self.selection_params = {}
                for param in all_params:
                    name = param['name']
                    default = param.get('default')
                    ptype = param.get('type')
                    if ptype == 'int':
                        self.selection_params[name] = default if default is not None else 0
                    elif ptype == 'float':
                        self.selection_params[name] = default if default is not None else 0.0
                    elif ptype == 'bool':
                        self.selection_params[name] = bool(default)
                    elif ptype == 'choice':
                        self.selection_params[name] = default if isinstance(default, int) else 0
                    elif ptype == 'combo':
                        if isinstance(default, int) and 'values' in param:
                            self.selection_params[name] = param['values'][default]
                        elif isinstance(default, str):
                            self.selection_params[name] = default
                        else:
                            self.selection_params[name] = ""
                    elif ptype == 'string':
                        self.selection_params[name] = default if default is not None else ""
                    elif ptype == 'color':
                        self.selection_params[name] = str(default) if default else "#1e1e1e"
                    else:
                        self.selection_params[name] = default

            ParamWidgetBuilder.build(schema, self.sel_params_form, self.sel_params_widgets, self.selection_params)
            plugin.set_config(self.selection_params)
            try:
                self.main.logger.log_event(
                    "wizard_plugin_selected",
                    f"Выбран плагин отбора: {plugin.name}",
                    details={
                        "plugin_name": plugin.name,
                        "plugin_version": plugin.version,
                        "plugin_type": "selection"
                    }
                )
            except Exception:
                pass
        except ImportError as e:
            print(f"[WizardPage] Ошибка импорта ParamWidgetBuilder: {e}")
            self.sel_params_form.addRow(QLabel("(Плагин не имеет настраиваемых параметров)"))
        except Exception as e:
            print(f"[WizardPage] Ошибка при загрузке настроек селектора: {e}")

    # ============================================================
    #  ШАГ 2 — ВЫБОР КОЛЛАЖ-ПЛАГИНА
    # ============================================================
    def build_collage_style_step(self):
        step_layout = QHBoxLayout()

        # LEFT PANEL
        left_panel = QVBoxLayout()
        left_label = QLabel("Плагины коллажа")
        left_label.setObjectName("section_label")
        left_panel.addWidget(left_label)

        self.col_plugin_list = QListWidget()
        self.col_plugin_list.setMinimumWidth(250)
        for p in self.collage_plugins_list:
            self.col_plugin_list.addItem(p.name)
        left_panel.addWidget(self.col_plugin_list)

        # RIGHT PANEL
        right_panel = QVBoxLayout()

        self.col_plugin_info = QLabel("Выберите стиль коллажа")
        self.col_plugin_info.setObjectName("plugin_info")
        self.col_plugin_info.setWordWrap(True)
        self.col_plugin_info.setAlignment(Qt.AlignTop)

        info_frame = QFrame()
        info_frame.setObjectName("card")
        info_layout = QVBoxLayout(info_frame)
        info_layout.addWidget(self.col_plugin_info)
        right_panel.addWidget(info_frame)

        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.NoFrame)
        settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        settings_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        settings_container = QWidget()
        self.col_params_form = QFormLayout(settings_container)
        self.col_params_form.setContentsMargins(10, 10, 10, 10)
        self.col_params_form.setSpacing(12)
        settings_scroll.setWidget(settings_container)

        settings_frame = QFrame()
        settings_frame.setObjectName("card")
        settings_frame_layout = QVBoxLayout(settings_frame)
        settings_frame_layout.setContentsMargins(0, 0, 0, 0)
        settings_frame_layout.addWidget(settings_scroll)

        self.col_params_widgets = {}
        right_panel.addWidget(settings_frame, stretch=1)

        step_layout.addLayout(left_panel, 1)
        step_layout.addLayout(right_panel, 2)
        self.content_layout.addLayout(step_layout)

        self.col_plugin_list.currentRowChanged.connect(self.on_collage_plugin_selected)

    def on_collage_plugin_selected(self, index):
        for i in reversed(range(self.col_params_form.count())):
            item = self.col_params_form.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()
        self.col_params_widgets.clear()
        self.collage_params.clear()

        if index < 0:
            self.collage_plugin = None
            self.col_plugin_info.setText("Выберите стиль коллажа")
            return

        plugin = self.collage_plugins_list[index]
        self.collage_plugin = plugin

        self.col_plugin_info.setText(f"""
               <div class="plugin">
                   <div class="plugin-title">{plugin.name}</div>
                   <div class="plugin-desc">{plugin.description}</div>
               </div>
           """)

        schema = plugin.ui_schema
        if not isinstance(schema, dict):
            return

        try:
            from ui.pages.styles_page import ParamWidgetBuilder

            all_params = schema.get('basic_params', []) + schema.get('advanced_params', [])
            if not all_params:
                all_params = schema.get('params', [])

            saved_config = self.main.plugin_settings.get_plugin_config(plugin.name)
            if saved_config:
                self.collage_params = saved_config.copy()
            else:
                self.collage_params = {}
                for param in all_params:
                    name = param['name']
                    default = param.get('default')
                    ptype = param.get('type')
                    if ptype == 'int':
                        self.collage_params[name] = default if default is not None else 0
                    elif ptype == 'float':
                        self.collage_params[name] = default if default is not None else 0.0
                    elif ptype == 'bool':
                        self.collage_params[name] = bool(default)
                    elif ptype == 'choice':
                        self.collage_params[name] = default if isinstance(default, int) else 0
                    elif ptype == 'combo':
                        if isinstance(default, int) and 'values' in param:
                            self.collage_params[name] = param['values'][default]
                        elif isinstance(default, str):
                            self.collage_params[name] = default
                        else:
                            self.collage_params[name] = ""
                    elif ptype == 'string':
                        self.collage_params[name] = default if default is not None else ""
                    elif ptype == 'color':
                        self.collage_params[name] = str(default) if default else "#1e1e1e"
                    else:
                        self.collage_params[name] = default

            is_advanced_visible = self.main.is_advanced_params_visible()

            ParamWidgetBuilder.build(
                schema,
                self.col_params_form,
                self.col_params_widgets,
                self.collage_params,
                is_advanced_visible
            )
            plugin.set_config(self.collage_params)
            try:
                self.main.logger.log_event(
                    "wizard_plugin_selected",
                    f"Выбран коллаж-плагин: {plugin.name}",
                    details={
                        "plugin_name": plugin.name,
                        "plugin_version": plugin.version,
                        "plugin_type": "collage"
                    }
                )
            except Exception:
                pass

        except ImportError as e:
            print(f"[WizardPage] Ошибка импорта ParamWidgetBuilder: {e}")
            self.col_params_form.addRow(QLabel("(Плагин не имеет настраиваемых параметров)"))
        except Exception as e:
            print(f"[WizardPage] Ошибка при загрузке настроек коллаж-плагина: {e}")

    # ============================================================
    #  ШАГ 1 — ОТБОР КАДРОВ (build_frames_step)
    # ============================================================
    def build_frames_step(self):
        if not self.selection_plugin:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите способ отбора кадров (Шаг 1)")
            self.go_to_step(0)
            return

        info_layout = QHBoxLayout()
        self.total_frames_label = QLabel("Всего кадров: 0")
        self.selected_count_label = QLabel("Выбрано: 0")
        self.max_frames_label = QLabel(".")
        # Убираем хардкод-стиль, оставляем объектное имя для CSS
        self.max_frames_label.setObjectName("maxFramesLabel")
        info_layout.addWidget(self.max_frames_label)
        info_layout.addWidget(self.selected_count_label)
        info_layout.addStretch()
        info_layout.addWidget(self.max_frames_label)
        self.content_layout.addLayout(info_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.content_layout.addWidget(self.progress_bar)

        self.frames_list = ThumbnailListWidget(thumb_width=160, thumb_height=90)
        self.frames_list.itemChanged.connect(self.update_selected_count)
        self.content_layout.addWidget(QLabel("Отобранные кадры (снимите галочки с ненужных):"))
        self.content_layout.addWidget(self.frames_list)

        btn_apply = QPushButton("Применить параметры селектора и отобрать кадры")

        if not self.main.is_ai_search_allowed():
            btn_apply.setEnabled(True)

        btn_apply.clicked.connect(self.apply_plugin_filter)
        self.content_layout.addWidget(btn_apply)

        btn_save_frame = QPushButton("Сохранить выбранный кадр")
        btn_save_frame.clicked.connect(self.save_selected_frame)
        self.content_layout.addWidget(btn_save_frame)

        self.info_label = QLabel()
        # Убираем хардкод-стиль
        self.info_label.setObjectName("infoLabel")
        self.content_layout.addWidget(self.info_label)

        self.update_max_frames_display()

        if self.filtered_frames:
            self.refresh_frames_list()

    def update_max_frames_display(self):
        if not self.selection_plugin:
            self.max_frames_label.setText(".")
            self._max_allowed_frames = 0
            return
        video_reader = self.main.model.video_reader
        if not video_reader:
            self.max_frames_label.setText(".")
            self._max_allowed_frames = 0
            return

        self.selection_plugin.set_config(self.selection_params)
        self.selection_plugin.set_video_info(
            video_reader.total_frames, video_reader.width, video_reader.height, video_reader.fps
        )
        max_frames = self.selection_plugin.get_max_frames()
        if max_frames is None:
            self.max_frames_label.setText(".")
            self._max_allowed_frames = float('inf')
        else:
            self.max_frames_label.setText(f"Макс. кадров для коллажа: {max_frames}")
            self._max_allowed_frames = max_frames

    def update_selected_count(self):
        if hasattr(self, 'selected_count_label') and self.selected_count_label:
            count = len(self.frames_list.get_selected_data_indices())
            self.selected_count_label.setText(f"Выбрано: {count}")
            # Динамическое обновление стиля при превышении лимита
            if hasattr(self, '_max_allowed_frames') and self._max_allowed_frames != float('inf'):
                if count > self._max_allowed_frames:
                    self.selected_count_label.setProperty("overLimit", True)
                else:
                    self.selected_count_label.setProperty("overLimit", False)
                # Принудительно обновляем стиль
                self.selected_count_label.style().unpolish(self.selected_count_label)
                self.selected_count_label.style().polish(self.selected_count_label)

    def save_selected_frame(self):
        selected_items = self.frames_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Ошибка", "Выберите кадр")
            return
        item = selected_items[0]
        data_index = item.data(Qt.UserRole)
        if data_index is None or data_index >= len(self.filtered_frames):
            QMessageBox.warning(self, "Ошибка", "Некорректный кадр")
            return
        frame_bytes = self.filtered_frames[data_index]
        video_reader = self.main.model.video_reader
        image = QImage(frame_bytes, video_reader.width, video_reader.height, QImage.Format_RGBA8888)
        if image.isNull():
            QMessageBox.warning(self, "Ошибка", "Не удалось создать изображение")
            return
        pixmap = QPixmap.fromImage(image)
        file_path, _ = QFileDialog.getSaveFileName(self, "Сохранить кадр", "", "PNG (*.png);;JPEG (*.jpg *.jpeg)")
        if file_path:
            if file_path.lower().endswith((".jpg", ".jpeg")):
                pixmap.save(file_path, "JPEG")
            else:
                pixmap.save(file_path, "PNG")
            QMessageBox.information(self, "Готово", f"Кадр сохранён: {file_path}")
            try:
                self.main.logger.log_event(
                    "wizard_frame_saved",
                    f"Сохранён отдельный кадр: {file_path}",
                    details={"path": file_path, "frame_index": self.filtered_indices[data_index] if data_index < len(self.filtered_indices) else "unknown"}
                )
            except Exception:
                pass

    def apply_plugin_filter(self):
        if not self.selection_plugin:
            QMessageBox.warning(self, "Ошибка", "Плагин отбора не выбран")
            return
        video_reader = self.main.model.video_reader
        if not video_reader:
            QMessageBox.warning(self, "Ошибка", "Видео не загружено. Откройте видео на главной странице.")
            return

        self.filtered_frames = []
        self.filtered_indices = []
        self.frames_list.clear_all()

        self.btn_back.setEnabled(False)
        self.btn_next.setEnabled(False)
        self.btn_exit.setEnabled(False)

        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.info_label.setText("Выполняется фильтрация кадров...")
        self.update_max_frames_display()

        try:
            self.main.logger.log_event(
                "wizard_filter_start",
                f"Запущена фильтрация кадров плагином: {self.selection_plugin.name}",
                details={
                    "plugin_name": self.selection_plugin.name,
                    "params_keys": list(self.selection_params.keys())
                }
            )
        except Exception:
            pass

        self.filter_thread = FilterThread(
            self.selection_plugin,
            video_reader,
            self.selection_params.copy()
        )
        self.filter_thread.progress.connect(self.update_progress)
        self.filter_thread.finished_signal.connect(self.on_filter_finished)
        self.filter_thread.error.connect(self.on_filter_error)
        self.filter_thread.start()

    def update_progress(self, value):
        self.progress_bar.setValue(value)

    def on_filter_finished(self, frames, indices):
        self.filtered_frames = frames
        self.filtered_indices = indices
        self.progress_bar.setVisible(False)
        self.refresh_frames_list()
        self.btn_back.setEnabled(True)
        self.btn_next.setEnabled(True)
        self.btn_exit.setEnabled(True)
        self.update_max_frames_display()
        self.info_label.setText(f"✓ Отобрано кадров: {len(self.filtered_frames)}")
        try:
            self.main.logger.log_event(
                "wizard_filter_done",
                f"Фильтрация завершена. Отобрано {len(self.filtered_frames)} кадров",
                details={
                    "total_frames": len(self.filtered_frames),
                    "indices_count": len(self.filtered_indices)
                }
            )
        except Exception:
            pass
        if len(self.filtered_frames) > 0:
            QMessageBox.information(self, "Готово", f"Отобрано кадров: {len(self.filtered_frames)}")
        else:
            QMessageBox.warning(self, "Предупреждение", "Не удалось загрузить ни одного кадра")

    def on_filter_error(self, error_msg):
        self.progress_bar.setVisible(False)
        self.btn_back.setEnabled(True)
        self.btn_next.setEnabled(True)
        self.btn_exit.setEnabled(True)
        self.info_label.setText("✗ Ошибка при фильтрации")
        try:
            self.main.logger.log_error(
                "wizard_filter_error",
                f"Ошибка фильтрации: {error_msg}",
                "",
                context={"error": error_msg}
            )
        except Exception:
            pass
        QMessageBox.critical(self, "Ошибка", error_msg)

    def refresh_frames_list(self):
        self.frames_list.clear_all()
        if not self.filtered_frames:
            if self.total_frames_label:
                self.total_frames_label.setText("Всего кадров: 0")
            self.update_selected_count()
            return
        video_reader = self.main.model.video_reader
        if not video_reader:
            if self.total_frames_label:
                self.total_frames_label.setText("Всего кадров: 0")
            self.update_selected_count()
            return
        frame_w = video_reader.width
        frame_h = video_reader.height
        self.info_label.setText(f"Формирование миниатюр ({len(self.filtered_frames)} шт)...")
        self.repaint()

        for i, frame_bytes in enumerate(self.filtered_frames):
            try:
                if not frame_bytes:
                    self.frames_list.add_text_item(self.filtered_indices[i], i)
                    continue
                image = QImage(frame_bytes, frame_w, frame_h, QImage.Format_RGBA8888)
                if image.isNull():
                    self.frames_list.add_text_item(self.filtered_indices[i], i)
                    continue
                scaled = image.scaled(160, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                pixmap = QPixmap.fromImage(scaled)
                self.frames_list.add_frame(pixmap, self.filtered_indices[i], i)
            except Exception as e:
                print(f"Ошибка миниатюры кадра {i}: {e}")
                self.frames_list.add_text_item(self.filtered_indices[i], i)

        if self.total_frames_label:
            self.total_frames_label.setText(f"Всего кадров: {len(self.filtered_frames)}")
        self.update_selected_count()
        self.info_label.setText(f"✓ Загружено миниатюр: {self.frames_list.count()}")
        self.frames_list.repaint()

    # ============================================================
    #  ШАГ 3 — СОЗДАНИЕ КОЛЛАЖА + SWAP КАДРОВ
    # ============================================================
    def build_result_step(self):
        if not self.collage_plugin:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите стиль коллажа (Шаг 3)")
            self.go_to_step(2)
            return

        self.graphics_view = None
        self.scene = None
        self.cell_items = []
        self.frame_graphics_items = []
        self.current_collage_items = []
        self.current_collage_pixmap = None
        self.current_layout_positions = []
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.swap_first_item = None
        self.swap_first_index = -1

        if hasattr(self, 'saved_selected_indices') and self.saved_selected_indices:
            selected_data_indices = self.saved_selected_indices
            if hasattr(self, 'saved_selected_frames') and self.saved_selected_frames:
                self.selected_frames_order = self.saved_selected_frames.copy()
            else:
                self.selected_frames_order = []
                filtered_frames_ref = self.saved_filtered_frames if hasattr(self, 'saved_filtered_frames') and self.saved_filtered_frames else self.filtered_frames
                for idx in selected_data_indices:
                    if 0 <= idx < len(filtered_frames_ref):
                        self.selected_frames_order.append(filtered_frames_ref[idx])
        else:
            if hasattr(self, 'frames_list') and self.frames_list is not None:
                try:
                    selected_data_indices = self.frames_list.get_selected_data_indices()
                    self.selected_frames_order = []
                    for idx in selected_data_indices:
                        if 0 <= idx < len(self.filtered_frames):
                            self.selected_frames_order.append(self.filtered_frames[idx])
                except Exception as e:
                    print(f"[DEBUG] Error: {e}")
                    QMessageBox.warning(self, "Ошибка", "Нет выбранных кадров для коллажа")
                    btn_back = QPushButton("Вернуться к выбору кадров")
                    btn_back.clicked.connect(lambda: self.go_to_step(1))
                    self.content_layout.addWidget(btn_back)
                    return
            else:
                QMessageBox.warning(self, "Ошибка", "Нет выбранных кадров для коллажа")
                btn_back = QPushButton("Вернуться к выбору кадров")
                btn_back.clicked.connect(lambda: self.go_to_step(1))
                self.content_layout.addWidget(btn_back)
                return

        if not self.selected_frames_order:
            QMessageBox.warning(self, "Ошибка", "Не удалось получить выбранные кадры")
            btn_back = QPushButton("Вернуться к выбору кадров")
            btn_back.clicked.connect(lambda: self.go_to_step(1))
            self.content_layout.addWidget(btn_back)
            return

        video_reader = self.main.model.video_reader
        if not video_reader:
            QMessageBox.warning(self, "Ошибка", "Видео не загружено")
            return

        self.frame_w = video_reader.width
        self.frame_h = video_reader.height

        try:
            self.collage_plugin.set_config(self.collage_params)
            if hasattr(self.collage_plugin, 'set_video_info'):
                self.collage_plugin.set_video_info(
                    video_reader.total_frames,
                    video_reader.width,
                    video_reader.height,
                    video_reader.fps
                )
        except Exception as e:
            print(f"[WizardPage] Ошибка при установке параметров плагина: {e}")
            import traceback
            traceback.print_exc()

        if not self.rebuild_collage():
            return

        if self.current_collage_pixmap is None:
            QMessageBox.critical(self, "Ошибка", "Коллаж не был создан")
            return

        print(f"[DEBUG] collage created: {self.current_collage_pixmap.width()}x{self.current_collage_pixmap.height()}")

        if not hasattr(self, "current_collage_items"):
            self.current_collage_items = []

        self.scene = QGraphicsScene()
        self.scene.setSceneRect(0, 0, self.current_collage_pixmap.width(), self.current_collage_pixmap.height())
        bg_color = self._get_bg_color_from_params()
        self.scene.setBackgroundBrush(QBrush(QColor(bg_color)))

        self.graphics_view = CollageGraphicsView(self, self.scene)
        self.graphics_view.setRenderHint(QPainter.Antialiasing)
        self.graphics_view.setRenderHint(QPainter.SmoothPixmapTransform)
        self.graphics_view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.graphics_view.setInteractive(True)
        self.graphics_view.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

        self.build_frame_items()

        if not self.frame_graphics_items and self.current_collage_pixmap:
            print("[DEBUG] adding whole collage as background")
            bg_item = QGraphicsPixmapItem(self.current_collage_pixmap)
            bg_item.setZValue(0)
            self.scene.addItem(bg_item)

        # Удалён хардкод PROF_TOOLBAR_QSS, стили теперь в CSS файлах

        toolbar_widget = QWidget()
        toolbar_widget.setObjectName("profToolbar")
        toolbar_widget.setFixedWidth(72)
        toolbar_layout = QVBoxLayout(toolbar_widget)
        toolbar_layout.setContentsMargins(0, 8, 0, 8)
        toolbar_layout.setSpacing(0)

        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)

        def make_tool_button(icon, text, tooltip, mode, menu=None):
            btn = QToolButton()
            btn.setObjectName("profToolBtn")
            btn.setCheckable(True)
            btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
            if icon:
                btn.setText(f"{icon}\n{text}")
            else:
                btn.setText(text)
            btn.setToolTip(tooltip)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedSize(64, 52)
            if menu:
                btn.setMenu(menu)
                btn.setPopupMode(QToolButton.MenuButtonPopup)
            self.tool_group.addButton(btn)
            btn.clicked.connect(lambda checked, m=mode: self.set_tool_mode(m) if checked else None)
            return btn

        nav_title = QLabel("НАВИГАЦИЯ")
        nav_title.setObjectName("profSectionTitle")
        toolbar_layout.addWidget(nav_title)

        self.btn_view = make_tool_button(self._make_icon("view"), "Вид", "Перемещение / панорамирование (V)", mode="view")
        toolbar_layout.addWidget(self.btn_view)

        self.btn_swap = make_tool_button(self._make_icon("swap"), "Обмен", "Поменять кадры местами (S)", mode="swap")
        toolbar_layout.addWidget(self.btn_swap)

        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setObjectName("profSeparator")
        toolbar_layout.addWidget(sep)

        draw_title = QLabel("РИСОВАНИЕ")
        draw_title.setObjectName("profSectionTitle")
        toolbar_layout.addWidget(draw_title)

        draw_menu = QMenu(self)
        draw_menu.setTitle("Настройки кисти")

        color_widget = QWidget()
        color_layout = QHBoxLayout(color_widget)
        color_layout.setContentsMargins(8, 4, 8, 4)
        color_layout.addWidget(QLabel("Цвет"))
        self.draw_color_preview = QLabel()
        self.draw_color_preview.setFixedSize(18, 18)
        self.draw_color_preview.setStyleSheet(
            "background: {}; border-radius: 8px; border: 1px solid #555;".format(self.draw_color.name()))
        btn_pick_draw = QPushButton("Выбрать")
        btn_pick_draw.clicked.connect(self.choose_draw_color)
        color_layout.addWidget(self.draw_color_preview)
        color_layout.addWidget(btn_pick_draw)
        color_action = QWidgetAction(self)
        color_action.setDefaultWidget(color_widget)
        draw_menu.addAction(color_action)

        size_widget = QWidget()
        size_layout = QHBoxLayout(size_widget)
        size_layout.setContentsMargins(8, 4, 8, 4)
        size_layout.addWidget(QLabel("Размер"))
        size_spin = QSpinBox()
        size_spin.setRange(1, 50)
        size_spin.setValue(self.draw_size)
        size_spin.valueChanged.connect(self.set_draw_size)
        size_layout.addWidget(size_spin)
        size_action = QWidgetAction(self)
        size_action.setDefaultWidget(size_widget)
        draw_menu.addAction(size_action)

        self.btn_draw = make_tool_button(self._make_icon("draw"), "Кисть", "Рисование (D)", mode="draw", menu=draw_menu)
        draw_default_action = QAction("Кисть", self)
        draw_default_action.triggered.connect(lambda: self.set_tool_mode("draw"))
        self.btn_draw.setDefaultAction(draw_default_action)
        self.btn_draw.setMenu(draw_menu)
        toolbar_layout.addWidget(self.btn_draw)

        text_title = QLabel("ТЕКСТ")
        text_title.setObjectName("profSectionTitle")
        toolbar_layout.addWidget(text_title)

        text_menu = QMenu(self)
        text_color_w = QWidget()
        tcl = QHBoxLayout(text_color_w)
        tcl.setContentsMargins(8, 4, 8, 4)
        tcl.addWidget(QLabel("Цвет"))
        self.text_color_preview = QLabel()
        self.text_color_preview.setFixedSize(18, 18)
        self.text_color_preview.setStyleSheet(
            "background: {}; border-radius: 8px; border: 1px solid #555;".format(self.text_color.name()))
        btn_pick_text = QPushButton("Выбрать")
        btn_pick_text.clicked.connect(self.choose_text_color)
        tcl.addWidget(self.text_color_preview)
        tcl.addWidget(btn_pick_text)
        text_color_action = QWidgetAction(self)
        text_color_action.setDefaultWidget(text_color_w)
        text_menu.addAction(text_color_action)

        text_size_w = QWidget()
        tsl = QHBoxLayout(text_size_w)
        tsl.setContentsMargins(8, 4, 8, 4)
        tsl.addWidget(QLabel("Размер"))
        text_size_spin = QSpinBox()
        text_size_spin.setRange(8, 128)
        text_size_spin.setValue(self.text_size)
        text_size_spin.valueChanged.connect(self.set_text_size)
        tsl.addWidget(text_size_spin)
        text_size_action = QWidgetAction(self)
        text_size_action.setDefaultWidget(text_size_w)
        text_menu.addAction(text_size_action)

        self.btn_text = make_tool_button(self._make_icon("text"), "Текст", "Добавить текст (T)", mode="text", menu=text_menu)
        text_default_action = QAction("Текст", self)
        text_default_action.triggered.connect(lambda: self.set_tool_mode("text"))
        self.btn_text.setDefaultAction(text_default_action)
        self.btn_text.setMenu(text_menu)
        toolbar_layout.addWidget(self.btn_text)

        separator = QFrame()
        separator.setFrameShape(QFrame.VLine)
        separator.setObjectName("profSeparator")
        toolbar_layout.addWidget(separator)

        hist_title = QLabel("ИСТОРИЯ")
        hist_title.setObjectName("profSectionTitle")
        toolbar_layout.addWidget(hist_title)

        undo_btn = QToolButton()
        undo_btn.setObjectName("profToolBtn")
        undo_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        undo_btn.setText("↶\nОтмена")
        undo_btn.setToolTip("Отменить (Ctrl+Z)")
        undo_btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        undo_btn.setCursor(Qt.PointingHandCursor)
        undo_btn.setFixedSize(64, 52)
        undo_btn.clicked.connect(self.undo_action)
        toolbar_layout.addWidget(undo_btn)

        redo_btn = QToolButton()
        redo_btn.setObjectName("profToolBtn")
        redo_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        redo_btn.setText("↷\nПовтор")
        redo_btn.setToolTip("Повторить (Ctrl+Y)")
        redo_btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        redo_btn.setCursor(Qt.PointingHandCursor)
        redo_btn.setFixedSize(64, 52)
        redo_btn.clicked.connect(self.redo_action)
        toolbar_layout.addWidget(redo_btn)

        toolbar_layout.addStretch()

        # Нижняя панель
        bottom_panel = QHBoxLayout()
        bottom_panel.setSpacing(10)

        self.btn_cancel_swap = QPushButton("✖ Отменить swap")
        self.btn_cancel_swap.setVisible(False)
        self.btn_cancel_swap.clicked.connect(self.cancel_swap_selection)
        bottom_panel.addWidget(self.btn_cancel_swap)
        bottom_panel.addStretch()

        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_out.setFixedWidth(36)
        self.btn_zoom_in.setFixedWidth(36)
        self.btn_zoom_out.clicked.connect(self.zoom_out)
        self.btn_zoom_in.clicked.connect(self.zoom_in)
        bottom_panel.addWidget(self.btn_zoom_out)
        bottom_panel.addWidget(self.btn_zoom_in)

        self.chk_auto_fit = QCheckBox("Автомасштаб")
        self.chk_auto_fit.setChecked(True)
        self.chk_auto_fit.toggled.connect(self.on_auto_fit_toggled)
        bottom_panel.addWidget(self.chk_auto_fit)
        bottom_panel.addStretch()

        btn_save_png = QPushButton("💾 PNG")
        btn_save_png.clicked.connect(lambda: self.save_collage("PNG"))
        btn_save_jpg = QPushButton("🖼 JPEG")
        btn_save_jpg.clicked.connect(lambda: self.save_collage("JPEG"))
        bottom_panel.addWidget(btn_save_png)
        bottom_panel.addWidget(btn_save_jpg)

        info_layout = QHBoxLayout()
        size_label = QLabel(f"Размер коллажа: {self.current_collage_pixmap.width()} x {self.current_collage_pixmap.height()} пикс.")
        self.zoom_label = QLabel("Масштаб: 100%")
        info_layout.addWidget(size_label)
        info_layout.addStretch()
        info_layout.addWidget(self.zoom_label)

        central_layout = QHBoxLayout()
        central_layout.addWidget(toolbar_widget)
        central_layout.addWidget(self.graphics_view, stretch=1)

        self.save_progress = QProgressBar()
        self.save_progress.setVisible(False)

        self.content_layout.addLayout(info_layout)
        self.content_layout.addLayout(central_layout)

        bottom_container = QWidget()
        bottom_container.setLayout(bottom_panel)
        self.content_layout.addWidget(bottom_container)
        self.content_layout.addWidget(self.save_progress)

        if not self.frame_graphics_items and self.current_collage_pixmap:
            bg_item = QGraphicsPixmapItem(self.current_collage_pixmap)
            bg_item.setZValue(0)
            self.scene.addItem(bg_item)

        print("[DEBUG] rebuilding cell overlays")
        self.cell_items = []
        self.rebuild_cell_overlays()
        self.set_tool_mode("view")

        print("[DEBUG] fitting to view")
        QTimer.singleShot(0, self.fit_collage_to_view)

        if self.scene:
            self.scene.update()

        print("[DEBUG] build_result_step finished")

    # ============================================================
    #  COLLAGE REBUILD — использует self.collage_plugin
    # ============================================================
    def rebuild_collage(self):

        if not self.collage_plugin:
            return False

        widths = [self.frame_w] * len(self.selected_frames_order)
        heights = [self.frame_h] * len(self.selected_frames_order)

        try:
            if not hasattr(self.collage_plugin, 'create_collage'):
                QMessageBox.critical(self, "Ошибка", "Плагин не поддерживает создание коллажа")
                return False

            result = self.collage_plugin.create_collage(
                self.selected_frames_order, widths, heights
            )

            if result is None:
                QMessageBox.critical(self, "Ошибка", "Плагин не смог создать коллаж")
                return False

            collage_bytes, total_w, total_h = result

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Ошибка DLL", str(e))
            return False

        if not collage_bytes or len(collage_bytes) == 0:
            QMessageBox.critical(self, "Ошибка", "Плагин вернул пустые данные")
            return False

        image = QImage(collage_bytes, total_w, total_h, QImage.Format_RGBA8888).copy()
        if image.isNull():
            QMessageBox.critical(self, "Ошибка", "Не удалось создать изображение")
            return False

        self.current_collage_pixmap = QPixmap.fromImage(image)
        self.current_layout_positions = []
        self.current_collage_items = []

        try:
            if hasattr(self.collage_plugin, 'get_collage_map'):
                collage_map = self.collage_plugin.get_collage_map()

                if collage_map is not None:
                    if hasattr(collage_map, 'items') and collage_map.items:
                        self.current_collage_items = collage_map.items
                        self.frame_to_cell = {i: item for i, item in enumerate(collage_map.items)}
                        for item in collage_map.items:
                            self.current_layout_positions.append((item.x, item.y, item.width, item.height))
                    else:
                        self.current_collage_items = []
                else:
                    self.current_collage_items = []
            else:
                self.current_collage_items = []
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.current_collage_items = []
        return True

    # ============================================================
    #  REBUILD OVERLAYS
    # ============================================================
    def rebuild_cell_overlays(self):

        for item in self.cell_items:
            try:
                if item and item.scene():
                    item.scene().removeItem(item)
            except (RuntimeError, AttributeError):
                pass
        self.cell_items.clear()

        if not hasattr(self, "current_collage_items") or not self.current_collage_items:
            return

        if self.scene is None:
            return


        for i, placement in enumerate(self.current_collage_items):
            try:
                if not hasattr(placement, 'x') or not hasattr(placement, 'y'):
                    continue

                x = int(placement.x)
                y = int(placement.y)
                w = int(placement.width) if hasattr(placement, 'width') else 0
                h = int(placement.height) if hasattr(placement, 'height') else 0

                if w <= 0 or h <= 0:
                    continue

                rect_item = CellRectItem(x, y, w, h, i, self)
                self.scene.addItem(rect_item)
                self.cell_items.append(rect_item)
            except Exception as e:
                continue

    def _cell_hover_enter(self, rect_item):
        if self.tool_mode == "swap":
            if rect_item == self.swap_first_item:
                return
            rect_item.setPen(QPen(QColor(255, 255, 0), 3))
            rect_item.setBrush(QBrush(QColor(255, 255, 0, 40)))
        else:
            rect_item.setPen(QPen(QColor(255, 255, 255, 120), 2))
            rect_item.setBrush(QBrush(QColor(255, 255, 255, 25)))

    def _cell_hover_leave(self, rect_item):
        if rect_item == self.swap_first_item:
            return
        rect_item.setPen(QPen(QColor(255, 255, 255, 40), 1))
        rect_item.setBrush(QBrush(Qt.transparent))

    def _cell_clicked(self, rect_item):
        if self.tool_mode != "swap":
            return
        index = rect_item.frame_index
        if self.swap_first_item is None:
            self.swap_first_item = rect_item
            self.swap_first_index = index
            self.btn_cancel_swap.setVisible(True)
            rect_item.setPen(QPen(QColor(0, 200, 0), 3))
            rect_item.setBrush(QBrush(QColor(0, 200, 0, 50)))
            self.btn_swap.setText("🔄 Выберите второй кадр")
        else:
            if rect_item == self.swap_first_item:
                return
            second_index = index
            self._swap_frames(self.swap_first_index, second_index)
            self.reset_swap_state()

    def _swap_frames(self, idx1, idx2):
        if idx1 == idx2:
            return
        if idx1 < 0 or idx2 < 0:
            return
        if idx1 >= len(self.selected_frames_order) or idx2 >= len(self.selected_frames_order):
            return
        (self.selected_frames_order[idx1], self.selected_frames_order[idx2]) = (
            self.selected_frames_order[idx2], self.selected_frames_order[idx1]
        )
        item1 = self.frame_graphics_items[idx1]
        item2 = self.frame_graphics_items[idx2]
        pix1 = item1.pixmap()
        pix2 = item2.pixmap()
        item1.setPixmap(pix2)
        item2.setPixmap(pix1)
        try:
            self.main.logger.log_event(
                "wizard_frames_swapped",
                f"Обмен кадров: позиция {idx1} ↔ позиция {idx2}",
                details={"index1": idx1, "index2": idx2}
            )
        except Exception:
            pass

    def reset_swap_state(self):
        if self.swap_first_item:
            self.swap_first_item.setPen(QPen(QColor(255, 255, 255, 40), 1))
            self.swap_first_item.setBrush(QBrush(Qt.transparent))
        self.swap_first_item = None
        self.swap_first_index = -1
        self.btn_cancel_swap.setVisible(False)
        if self.tool_mode == "swap":
            self.btn_swap.setText("🔄 Swap")

    def cancel_swap_selection(self):
        self.reset_swap_state()

    # ============================================================
    #  FIT / ZOOM
    # ============================================================
    def fit_collage_to_view(self):
        if not self.scene or not self.graphics_view:
            return
        self.graphics_view.resetTransform()
        self.graphics_view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        self.update_zoom_label_from_view()

    def update_zoom_label_from_view(self):
        if hasattr(self, 'zoom_label') and self.zoom_label and self.graphics_view:
            transform = self.graphics_view.transform()
            percent = int(transform.m11() * 100)
            self.zoom_label.setText(f"Масштаб: {percent}%")

    def zoom_in(self):
        if not self.graphics_view:
            return
        self.auto_fit_enabled = False
        self.chk_auto_fit.setChecked(False)
        self.graphics_view.scale(1.15, 1.15)
        self.update_zoom_label_from_view()

    def zoom_out(self):
        if not self.graphics_view:
            return
        self.auto_fit_enabled = False
        self.chk_auto_fit.setChecked(False)
        self.graphics_view.scale(0.85, 0.85)
        self.update_zoom_label_from_view()

    def on_auto_fit_toggled(self, checked):
        self.auto_fit_enabled = checked
        if checked:
            self.fit_collage_to_view()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier and self.scene:
            self.auto_fit_enabled = False
            if hasattr(self, "chk_auto_fit"):
                self.chk_auto_fit.setChecked(False)
            factor = 1.1 if event.angleDelta().y() > 0 else 0.9
            self.graphics_view.scale(factor, factor)
            self.update_zoom_label_from_view()
            event.accept()
        else:
            super().wheelEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.auto_fit_enabled and self.graphics_view and self.scene:
            QTimer.singleShot(0, self.fit_collage_to_view)

    # ============================================================
    #  TOOL MODES
    # ============================================================
    def set_tool_mode(self, mode):
        self.reset_swap_state()
        self.tool_mode = mode
        mapping = {
            "view": self.btn_view,
            "swap": self.btn_swap,
            "draw": self.btn_draw,
            "text": self.btn_text
        }
        for m, btn in mapping.items():
            btn.blockSignals(True)
            btn.setChecked(m == mode)
            btn.blockSignals(False)
        if self.graphics_view:
            if mode == "view":
                self.graphics_view.setDragMode(QGraphicsView.ScrollHandDrag)
            else:
                self.graphics_view.setDragMode(QGraphicsView.NoDrag)
        if mode != "draw":
            self.drawing = False
            self.current_path = None
            self.current_path_item = None

    def _make_icon(self, kind):
        icons = {
            "view": "✋", "swap": "🔄", "draw": "✏️", "text": "🅣", "undo": "↶", "redo": "↷"
        }
        return icons.get(kind, "•")

    def push_undo(self, item):
        self.undo_stack.append(item)
        self.redo_stack.clear()

    def undo_action(self):
        if not self.undo_stack:
            return
        item = self.undo_stack.pop()
        try:
            scene = item.scene()
            if scene is None:
                return
            if self.scene is not None and scene == self.scene:
                scene.removeItem(item)
            self.redo_stack.append(item)
        except RuntimeError:
            pass

    def redo_action(self):
        if not self.redo_stack:
            return
        if self.scene is None:
            return
        item = self.redo_stack.pop()
        try:
            if item.scene() is not None:
                return
            self.scene.addItem(item)
            self.undo_stack.append(item)
        except RuntimeError:
            pass

    def choose_draw_color(self):
        color = QColorDialog.getColor(self.draw_color, self, "Выбор цвета кисти")
        if color.isValid():
            self.draw_color = color
            self.draw_color_preview.setStyleSheet(f"""
                background: {color.name()};
                border-radius: 8px;
                border: 1px solid #555;
            """)

    def set_draw_size(self, value):
        self.draw_size = value

    def choose_text_color(self):
        color = QColorDialog.getColor(self.text_color, self, "Выбор цвета текста")
        if color.isValid():
            self.text_color = color
            self.text_color_preview.setStyleSheet(f"""
                background: {color.name()};
                border-radius: 8px;
                border: 1px solid #555;
            """)
            for item in self.scene.selectedItems():
                if isinstance(item, SimpleTextItem):
                    item.setDefaultTextColor(color)

    def set_text_size(self, value):
        self.text_size = value
        for item in self.scene.selectedItems():
            if isinstance(item, SimpleTextItem):
                font = item.font()
                font.setPointSize(value)
                item.setFont(font)

    def build_frame_items(self):
        print("[DEBUG] build_frame_items started")

        if hasattr(self, 'frame_graphics_items'):
            for item in self.frame_graphics_items:
                try:
                    if item and item.scene():
                        item.scene().removeItem(item)
                except (RuntimeError, AttributeError):
                    pass
        self.frame_graphics_items = []

        if self.current_collage_pixmap is None:
            print("[DEBUG] no collage pixmap")
            return

        if not self.current_collage_items:
            print("[DEBUG] no collage items, skipping frame items")
            return

        if self.scene is None:
            print("[DEBUG] scene is None, cannot add frame items")
            return

        print(f"[DEBUG] creating {len(self.current_collage_items)} frame items")

        for i, placement in enumerate(self.current_collage_items):
            try:
                if i >= len(self.selected_frames_order):
                    print(f"[DEBUG] placement {i} out of frames range")
                    continue

                if not hasattr(placement, 'x') or not hasattr(placement, 'y'):
                    print(f"[DEBUG] placement {i} missing x/y")
                    continue

                x = int(placement.x)
                y = int(placement.y)
                w = int(placement.width) if hasattr(placement, 'width') else 0
                h = int(placement.height) if hasattr(placement, 'height') else 0

                if w <= 0 or h <= 0:
                    print(f"[DEBUG] placement {i} invalid size: {w}x{h}")
                    continue

                if x + w > self.current_collage_pixmap.width() or y + h > self.current_collage_pixmap.height():
                    print(
                        f"[DEBUG] fragment {i} out of bounds: x={x}, y={y}, w={w}, h={h}, collage_size={self.current_collage_pixmap.width()}x{self.current_collage_pixmap.height()}")
                    continue

                fragment = self.current_collage_pixmap.copy(x, y, w, h)
                if fragment.isNull():
                    print(f"[DEBUG] fragment {i} is null")
                    continue

                item = QGraphicsPixmapItem(fragment)
                item.setPos(x, y)
                item.setZValue(0)
                self.scene.addItem(item)
                self.frame_graphics_items.append(item)
                print(f"[DEBUG] added frame item {i} at ({x},{y}) size {w}x{h}")
            except Exception as e:
                print(f"[DEBUG] error creating frame item {i}: {e}")
                continue

        print(f"[DEBUG] build_frame_items finished, created {len(self.frame_graphics_items)} items")

    # ============================================================
    #  СОХРАНЕНИЕ КОЛЛАЖА
    # ============================================================
    def save_collage(self, format_type):
        if self.main.license_mode == "demo":
            try:
                self.main.logger.log_event(
                    "wizard_export_blocked",
                    "Попытка сохранения коллажа мастера заблокирована (демо-режим)",
                    details={"license_mode": self.main.license_mode}
                )
            except Exception:
                pass
            QMessageBox.warning(self, "Демо-режим",
                                "Сохранение коллажа недоступно в демо-версии.\n"
                                "Приобретите полную лицензию для сохранения результатов.")
            return

        if not self.current_collage_pixmap:
            QMessageBox.warning(self, "Ошибка", "Нет коллажа для сохранения")
            return
        try:
            self.main.logger.log_event(
                f"wizard_export_{format_type.lower()}",
                f"Сохранение коллажа мастера в формате {format_type}",
                details={"format": format_type, "step": self.step}
            )
        except Exception:
            pass
        if format_type == "PNG":
            file_filter = "PNG (*.png)"
            default_ext = ".png"
            dialog_title = "Сохранить коллаж как PNG"
        else:
            file_filter = "JPEG (*.jpg *.jpeg)"
            default_ext = ".jpg"
            dialog_title = "Сохранить коллаж как JPEG"

        file_path, _ = QFileDialog.getSaveFileName(self, dialog_title, "", file_filter)
        if not file_path:
            return
        if not file_path.lower().endswith(('.png', '.jpg', '.jpeg')):
            file_path += default_ext

        self.btn_back.setEnabled(False)
        self.btn_next.setEnabled(False)
        self.btn_exit.setEnabled(False)

        self.save_progress.setVisible(True)
        self.save_progress.setValue(0)

        image = QImage(self.scene.sceneRect().size().toSize(), QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        self.scene.render(painter)
        painter.end()

        pixmap = QPixmap.fromImage(image)

        self.save_thread = SaveThread(pixmap, file_path, format_type)
        self.save_thread.progress.connect(self.save_progress.setValue)
        self.save_thread.finished.connect(self.on_save_finished)
        self.save_thread.error.connect(self.on_save_error)
        self.save_thread.start()

    def on_save_finished(self, file_path):
        self.save_progress.setVisible(False)
        self.btn_back.setEnabled(True)
        self.btn_next.setEnabled(True)
        self.btn_exit.setEnabled(True)
        try:
            self.main.logger.log_event(
                "wizard_export_success",
                f"Коллаж мастера сохранён: {file_path}",
                details={"path": file_path}
            )
        except Exception:
            pass
        QMessageBox.information(self, "Сохранено", f"Коллаж сохранён:\n{file_path}")

    def on_save_error(self, msg):
        self.save_progress.setVisible(False)
        self.btn_back.setEnabled(True)
        self.btn_next.setEnabled(True)
        self.btn_exit.setEnabled(True)
        try:
            self.main.logger.log_error(
                "wizard_export_error",
                f"Ошибка сохранения коллажа мастера: {msg}",
                "",
                context={"error": msg}
            )
        except Exception:
            pass
        QMessageBox.critical(self, "Ошибка", msg)

    def _get_bg_color_from_params(self):
        """Определяет цвет фона из параметров коллаж-плагина."""
        if not self.collage_params:
            return "#3a3a3a"

        bg_mode = self.collage_params.get("bg_mode")
        if bg_mode is not None:
            if bg_mode == 0:
                preset = self.collage_params.get("bg_preset", 0)
                preset_colors = {
                    0: "#1e1e1e", 1: "#f0f0f0", 2: "#808080", 3: "#3a3a3a"
                }
                return preset_colors.get(preset, "#1e1e1e")
            else:
                custom = self.collage_params.get("bg_custom_color", "#1e1e1e")
                return custom if custom.startswith('#') else f"#{custom}"

        bg = self.collage_params.get("background_color", "#3a3a3a")
        return bg if bg.startswith('#') else f"#{bg}"