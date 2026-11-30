import math
from collections import OrderedDict
import traceback
from PyQt5.QtCore import (
    Qt, QRectF, QPointF, pyqtSignal, QThread, QLineF, QTime
)
from PyQt5.QtGui import (
    QColor, QBrush, QPen, QPainter, QPixmap, QImage, QPainterPath, QFont, QKeySequence, QTransform, QIcon
)
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFileDialog, QMessageBox, QColorDialog,
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsObject, QGraphicsPathItem, QToolButton,
    QGraphicsTextItem, QButtonGroup, QShortcut, QDialog, QDialogButtonBox, QFormLayout, QSpinBox,
    QFontComboBox, QStackedWidget, QMenu, QUndoStack, QUndoCommand, QScrollArea, QSplitter, QLineEdit, QTimeEdit,
    QCheckBox, QWidgetAction
)


# =========================================================
# THUMB BUTTON
# =========================================================

class ThumbnailButton(QPushButton):

    hovered = pyqtSignal(int, QPointF)

    unhovered = pyqtSignal()

    def __init__(self, frame_index, thumb_pixmap, parent=None):
        super().__init__(parent)
        self.frame_index = frame_index
        self.setIcon(QIcon(thumb_pixmap))
        self.setIconSize(thumb_pixmap.size())
        self.setFixedSize(84, 50)
        self.setMouseTracking(True)
        self.setProperty("thumbButton", True)

    def enterEvent(self, event):

        if not self.isVisible():
            return

        try:

            global_pos = self.mapToGlobal(
                self.rect().center()
            )

            self.hovered.emit(
                self.frame_index,
                QPointF(global_pos)
            )

        except RuntimeError:
            return

        super().enterEvent(event)

    def leaveEvent(self, event):

        self.unhovered.emit()

        super().leaveEvent(event)


# =========================================================
# HOVER PREVIEW
# =========================================================

class HoverPreview(QLabel):

    def __init__(self, frame_source, video_width, video_height, parent=None):
        super().__init__(parent)
        self.frame_source = frame_source
        self.video_width = video_width
        self.video_height = video_height
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setProperty("hoverPreview", True)
        self.hide()
        self.preview_cache = OrderedDict()
        self.max_cache = 30

    def get_preview_pixmap(self, frame_idx):

        if frame_idx in self.preview_cache:

            pixmap = self.preview_cache.pop(frame_idx)

            self.preview_cache[frame_idx] = pixmap

            return pixmap

        raw = self.frame_source.get_frame(frame_idx)

        if raw is None:
            return None

        buffer = bytes(raw)

        image = QImage(
            buffer,
            self.video_width,
            self.video_height,
            self.video_width * 4,
            QImage.Format_RGBA8888
        ).copy()

        pixmap = QPixmap.fromImage(image)

        self.preview_cache[frame_idx] = pixmap

        while len(self.preview_cache) > self.max_cache:
            self.preview_cache.popitem(last=False)

        return pixmap

    def show_frame(self, frame_idx, global_pos):

        pixmap = self.get_preview_pixmap(frame_idx)

        if pixmap is None:
            return

        scaled = pixmap.scaled(
            320,
            180,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )

        self.setPixmap(scaled)

        self.adjustSize()

        x = global_pos.x() - self.width() // 2

        y = global_pos.y() - self.height() - 20

        self.move(x, y)

        self.show()


# =========================================================
# THUMBNAIL GENERATOR
# =========================================================

class ThumbnailGenerator(QThread):

    thumb_ready = pyqtSignal(int, QPixmap, int)

    finished_all = pyqtSignal()

    def __init__(
        self,
        frame_source,
        indices,
        video_width,
        video_height,
        generation_id,
        thumb_width=80,
        thumb_height=45
    ):
        super().__init__()

        self.frame_source = frame_source

        self.indices = indices

        self.video_width = video_width

        self.video_height = video_height

        self.thumb_width = thumb_width

        self.thumb_height = thumb_height

        self.generation_id = generation_id

        self.running = True

    def stop(self):
        self.running = False
        self.requestInterruption()

    def run(self):

        for idx in self.indices:

            if not self.running:
                break

            try:

                raw = self.frame_source.get_frame(idx)

                if raw is None:
                    continue

                buffer = bytes(raw)

                image = QImage(
                    buffer,
                    self.video_width,
                    self.video_height,
                    self.video_width * 4,
                    QImage.Format_RGBA8888
                ).copy()

                pixmap = QPixmap.fromImage(image)

                thumb = pixmap.scaled(
                    self.thumb_width,
                    self.thumb_height,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )

                if not self.running:
                    break

                self.thumb_ready.emit(
                    idx,
                    thumb,
                    self.generation_id
                )

            except Exception as e:

                print(f"Thumbnail error {idx}: {e}")

        self.finished_all.emit()


# =========================================================
# FILMSTRIP
# =========================================================

class FilmstripWidget(QWidget):

    frameSelected = pyqtSignal(int)

    THUMBNAILS_PER_PAGE = 100

    def __init__(self, parent=None):
        super().__init__(parent)

        self.frame_source = None
        self.loading_thumbs = False
        self.generation_id = 0
        self.fps = 30
        self.total_frames = 0
        self.video_width = 1920
        self.video_height = 1080
        self.current_page = 0
        self.page_duration_sec = 20
        self.generator_thread = None
        self.thumb_buttons = []
        self.init_ui()

    def init_ui(self):
        self.setMaximumHeight(120)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        # NAV BAR
        nav = QHBoxLayout()
        self.prev_btn = QPushButton("←")
        self.next_btn = QPushButton("→")
        self.range_label = QLabel("00:00 - 00:00")
        self.prev_btn.clicked.connect(self.prev_page)
        self.next_btn.clicked.connect(self.next_page)
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.range_label)
        nav.addWidget(self.next_btn)

        self.timecode_input = QTimeEdit()
        self.timecode_input.setDisplayFormat("HH:mm:ss")
        self.timecode_input.setTime(QTime(0, 0, 0))
        self.timecode_input.setFixedWidth(110)
        self.timecode_input.setKeyboardTracking(False)
        self.timecode_input.editingFinished.connect(self.jump_to_timecode)

        jump_btn = QPushButton("Перейти")
        jump_btn.clicked.connect(self.jump_to_timecode)
        nav.addWidget(self.timecode_input)
        nav.addWidget(jump_btn)
        nav.addStretch()
        root.addLayout(nav)

        # SCROLL
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFixedHeight(82)
        self.thumb_widget = QWidget()
        self.thumb_layout = QHBoxLayout(self.thumb_widget)
        self.thumb_layout.setContentsMargins(4, 4, 4, 4)
        self.thumb_layout.setSpacing(2)
        self.thumb_layout.setAlignment(Qt.AlignLeft)
        self.scroll_area.setWidget(self.thumb_widget)
        root.addWidget(self.scroll_area)

    # =====================================================
    # LOAD
    # =====================================================

    def load_thumbnails(self, frame_source, fps, total_frames, video_width, video_height):
        self.frame_source = frame_source
        self.fps = fps
        self.total_frames = total_frames
        self.video_width = video_width
        self.video_height = video_height

        if fps >= 100:
            self.page_duration_sec = 15
        elif fps >= 60:
            self.page_duration_sec = 20
        else:
            self.page_duration_sec = 30

        self.preview_popup = HoverPreview(frame_source, video_width, video_height)
        self.current_page = 0
        self.load_current_page()

    # =====================================================
    # PAGE
    # =====================================================

    def load_current_page(self):
        self.generation_id += 1
        current_generation = self.generation_id
        self.clear_thumbnails()

        if self.generator_thread:
            self.generator_thread.stop()
            self.generator_thread.wait()
            self.generator_thread.deleteLater()
            self.generator_thread = None

        start_sec = self.current_page * self.page_duration_sec
        end_sec = start_sec + self.page_duration_sec
        start_frame = int(start_sec * self.fps)
        end_frame = int(end_sec * self.fps)
        end_frame = min(end_frame, self.total_frames)
        frame_count = end_frame - start_frame

        if frame_count <= 0:
            return

        step = max(1, frame_count // self.THUMBNAILS_PER_PAGE)
        indices = list(range(start_frame, end_frame, step))
        self.update_range_label(start_sec, end_sec)
        self.loading_thumbs = True

        self.generator_thread = ThumbnailGenerator(
            self.frame_source, indices, self.video_width, self.video_height, generation_id=current_generation
        )
        self.generator_thread.thumb_ready.connect(self.on_thumb_ready)
        self.generator_thread.finished_all.connect(self.on_generation_finished)
        self.generator_thread.start()

    # =====================================================
    # RANGE LABEL
    # =====================================================

    def format_time(self, sec):
        minutes = int(sec // 60)
        seconds = int(sec % 60)
        return f"{minutes:02}:{seconds:02}"

    def update_range_label(self, start_sec, end_sec):
        total_sec = int(self.total_frames / self.fps)
        self.range_label.setText(f"{self.format_time(start_sec)} - {self.format_time(end_sec)} / {self.format_time(total_sec)}")

    def next_page(self):
        max_pages = int((self.total_frames / self.fps) // self.page_duration_sec)
        if self.current_page < max_pages:
            self.current_page += 1
            self.load_current_page()

    def prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self.load_current_page()

    def jump_to_timecode(self):
        try:
            time_value = self.timecode_input.time()
            total_sec = time_value.hour() * 3600 + time_value.minute() * 60 + time_value.second()
            max_sec = int(self.total_frames / self.fps)
            total_sec = max(0, min(total_sec, max_sec))
            self.current_page = int(total_sec // self.page_duration_sec)
            self.load_current_page()
        except Exception as e:
            print("Jump error:", e)
    # =====================================================
    # CLEAR
    # =====================================================

    def clear_thumbnails(self):
        self.hide_preview()
        while self.thumb_layout.count():
            item = self.thumb_layout.takeAt(0)
            widget = item.widget()
            if widget:
                try:
                    widget.hovered.disconnect()
                    widget.unhovered.disconnect()
                except:
                    pass
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.thumb_buttons.clear()

    def on_thumb_ready(self, frame_idx, thumb_pixmap, generation_id):
        if generation_id != self.generation_id:
            return

        btn = ThumbnailButton(frame_idx, thumb_pixmap)
        btn.clicked.connect(lambda checked=False, idx=frame_idx: self.frameSelected.emit(idx))
        btn.hovered.connect(self.show_preview)
        btn.unhovered.connect(self.hide_preview)
        btn.setAttribute(Qt.WA_Hover, False)
        self.thumb_layout.addWidget(btn)
        self.thumb_buttons.append(btn)

    # =====================================================
    # PREVIEW
    # =====================================================

    def show_preview(self, frame_idx, global_pos):
        if self.loading_thumbs or not self.preview_popup:
            return
        if self.generator_thread and self.generator_thread.isRunning():
            return
        try:
            self.preview_popup.show_frame(frame_idx, global_pos.toPoint())
        except RuntimeError:
            pass

    def hide_preview(self):
        self.preview_popup.hide()

    def on_generation_finished(self):
        self.loading_thumbs = False
        for btn in self.thumb_buttons:
            if btn:
                btn.setEnabled(True)
                btn.setAttribute(Qt.WA_Hover, True)


# =========================================================
# UNDO / REDO COMMANDS
# =========================================================
class AddItemCommand(QUndoCommand):
    def __init__(self, scene, item):
        super().__init__("Добавить элемент")
        self.scene = scene
        self.item = item

    def undo(self):
        self.scene.removeItem(self.item)

    def redo(self):
        self.scene.addItem(self.item)


class RemoveItemCommand(QUndoCommand):
    def __init__(self, scene, item):
        super().__init__("Удалить элемент")
        self.scene = scene
        self.item = item

    def undo(self):
        self.scene.addItem(self.item)

    def redo(self):
        self.scene.removeItem(self.item)


class MoveItemCommand(QUndoCommand):
    def __init__(self, item, oldPos, newPos):
        super().__init__("Переместить элемент")
        self.item = item
        self.oldPos = oldPos
        self.newPos = newPos

    def undo(self):
        self.item.setPos(self.oldPos)

    def redo(self):
        self.item.setPos(self.newPos)


class ScaleItemCommand(QUndoCommand):
    def __init__(self, item, oldScale, newScale):
        super().__init__("Изменить размер")
        self.item = item
        self.oldScale = oldScale
        self.newScale = newScale

    def undo(self):
        self.item.item_scale = self.oldScale
        self.item.prepareGeometryChange()

        self.item.update()

    def redo(self):
        self.item.item_scale = self.newScale
        self.item.prepareGeometryChange()
        self.item.update()


class RotateItemCommand(QUndoCommand):
    def __init__(self, item, oldAngle, newAngle):
        super().__init__("Повернуть")
        self.item = item
        self.oldAngle = oldAngle
        self.newAngle = newAngle

    def undo(self):
        self.item.setRotation(self.oldAngle)

    def redo(self):
        self.item.setRotation(self.newAngle)


# =========================================================
# COLOR BUTTON
# =========================================================
class ColorPickerButton(QPushButton):
    colorChanged = pyqtSignal(str)

    def __init__(self, initial="#333333", parent=None):
        super().__init__(parent)
        self._color = QColor(initial)
        self.clicked.connect(self.pick_color)
        self.update_style()

    def pick_color(self):
        color = QColorDialog.getColor(self._color, self, "Выберите цвет")
        if color.isValid():
            self._color = color
            self.update_style()
            self.colorChanged.emit(color.name())

    def update_style(self):
        self.setText(self._color.name())

    def color(self):
        return self._color


# =========================================================
# TEXT ITEM
# =========================================================
class EditableTextItem(QGraphicsTextItem):
    def __init__(self, text="Текст", font=None, color=QColor("white")):
        super().__init__(text)
        if font is None:
            font = QFont("Arial", 28)
        self.setFont(font)
        self.setDefaultTextColor(color)
        self.setFlags(
            QGraphicsItem.ItemIsSelectable |
            QGraphicsItem.ItemIsMovable |
            QGraphicsItem.ItemIsFocusable |
            QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        self._moving = False
        self._start_pos = QPointF()

    def mouseDoubleClickEvent(self, event):
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.setFocus()
        super().mouseDoubleClickEvent(event)

    def focusOutEvent(self, event):
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        if self.textInteractionFlags() == Qt.NoTextInteraction:
            self._moving = True
            self._start_pos = self.pos()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._moving:
            if self.pos() != self._start_pos:
                page = None
                if self.scene():
                    page = self.scene().parent()
                if page and hasattr(page, "undo_stack"):
                    cmd = MoveItemCommand(self, self._start_pos, self.pos())
                    page.undo_stack.push(cmd)
            self._moving = False
        super().mouseReleaseEvent(event)

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.isSelected():
            painter.setPen(QPen(QColor(80, 160, 255), 1, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.boundingRect())

    def clone(self):
        new_item = EditableTextItem(
            text=self.toPlainText(),
            font=self.font(),
            color=self.defaultTextColor()
        )
        new_item.setPos(self.pos())
        new_item.setRotation(self.rotation())
        new_item.setScale(self.scale())
        return new_item

    def set_font_family(self, family):
        f = self.font()
        f.setFamily(family)
        self.setFont(f)

    def set_font_size(self, size):
        f = self.font()
        f.setPointSize(size)
        self.setFont(f)

    def set_text_color(self, color):
        self.setDefaultTextColor(color)

    def set_bold(self, enabled):
        f = self.font()
        f.setBold(enabled)
        self.setFont(f)

    def set_italic(self, enabled):
        f = self.font()
        f.setItalic(enabled)
        self.setFont(f)

    def set_underline(self, enabled):
        f = self.font()
        f.setUnderline(enabled)
        self.setFont(f)


# =========================================================
# PIXMAP ITEM (улучшенный)
# =========================================================
class EditablePixmapItem(QGraphicsObject):
    # Добавлено свойство для хранения исходного pixmap и радиуса скругления
    HANDLE_SIZE = 10
    MIN_SIZE = 40
    ROTATE_HANDLE_OFFSET = 30

    def __init__(self, pixmap):
        super().__init__()
        self.original_pixmap = pixmap  # для отмены эффектов
        self.pixmap = pixmap
        self.item_scale = 1.0
        self.corner_radius = 0  # радиус скругления
        self.setFlags(
            QGraphicsItem.ItemIsMovable |
            QGraphicsItem.ItemIsSelectable |
            QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.drag_mode = None
        self.drag_start = QPointF()
        self.rotation_start_vector_angle = 0.0
        self.start_scale = 1.0
        self.start_angle = 0.0
        self._opposite_corner = QPointF()

    def boundingRect(self):
        w = self.pixmap.width() * self.item_scale
        h = self.pixmap.height() * self.item_scale
        extra = self.ROTATE_HANDLE_OFFSET + self.HANDLE_SIZE
        return QRectF(
            -self.HANDLE_SIZE,
            -extra,
            w + self.HANDLE_SIZE * 2,
            h + self.HANDLE_SIZE + extra
        )

    def apply_rounded_corners(self, radius):
        """Применяет скругление к текущему pixmap"""
        if radius <= 0:
            self.pixmap = QPixmap(self.original_pixmap)
            self.corner_radius = 0
        else:
            src = self.original_pixmap
            rounded = QPixmap(src.size())
            rounded.fill(Qt.transparent)  # весь фон прозрачный

            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)

            # Создаём скруглённый путь и обрезаем по нему
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, src.width(), src.height()), radius, radius)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, src)
            painter.end()

            self.pixmap = rounded
            self.corner_radius = radius
        self.update()

    def apply_grayscale(self):
        img = self.original_pixmap.toImage()
        for y in range(img.height()):
            for x in range(img.width()):
                pixel = img.pixelColor(x, y)
                gray = int(0.299 * pixel.red() + 0.587 * pixel.green() + 0.114 * pixel.blue())
                img.setPixelColor(x, y, QColor(gray, gray, gray, pixel.alpha()))
        self.pixmap = QPixmap.fromImage(img)
        self.update()

    def image_rect(self):
        return QRectF(0, 0,
                      self.pixmap.width() * self.item_scale,
                      self.pixmap.height() * self.item_scale)

    def paint(self, painter, option, widget=None):
        if self.pixmap.isNull():
            return

        rect = self.image_rect()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.drawPixmap(rect, self.pixmap, QRectF(0, 0, self.pixmap.width(), self.pixmap.height()))

        if self.isSelected():
            painter.setPen(QPen(QColor(80, 160, 255), 1, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect)
            painter.setBrush(QColor(80, 160, 255))
            for p in self.handle_points():
                painter.drawRect(QRectF(p.x() - 4, p.y() - 4, 8, 8))
            top_center = (rect.topLeft() + rect.topRight()) / 2
            rotate_handle = QPointF(top_center.x(), top_center.y() - self.ROTATE_HANDLE_OFFSET)
            painter.setBrush(QColor(255, 200, 0))
            painter.drawEllipse(rotate_handle, 6, 6)

    def handle_points(self):
        rect = self.image_rect()
        return [rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()]

    def rotate_handle_pos(self):
        rect = self.image_rect()
        top_center = (rect.topLeft() + rect.topRight()) / 2
        return QPointF(top_center.x(), top_center.y() - self.ROTATE_HANDLE_OFFSET)

    def mousePressEvent(self, event):
        scene = self.scene()
        if scene and getattr(scene, "tool", "") == "pan":
            event.ignore()
            return
        pos = event.pos()
        if (pos - self.rotate_handle_pos()).manhattanLength() < 12:
            self.drag_mode = "rotate"
            center = self.mapToScene(self.image_rect().center())
            vector = event.scenePos() - center
            self.rotation_start_vector_angle = math.degrees(math.atan2(vector.y(), vector.x()))
            self.start_angle = self.rotation()
            event.accept()
            return
        for handle in self.handle_points():
            if (pos - handle).manhattanLength() < 14:
                self.drag_mode = "resize"
                self.drag_start = pos
                self.start_scale = self.item_scale
                corners = self.handle_points()
                idx = corners.index(handle)
                opposite_idx = {0: 3, 3: 0, 1: 2, 2: 1}
                self._opposite_corner = corners[opposite_idx[idx]]
                event.accept()
                return

        self.drag_mode = "move"
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_mode == "resize":
            opposite = self.mapToScene(self._opposite_corner)
            start_vec = self.drag_start - opposite
            current_vec = event.scenePos() - opposite
            start_dist = math.hypot(start_vec.x(), start_vec.y())
            current_dist = math.hypot(current_vec.x(), current_vec.y())
            if start_dist > 1:
                factor = current_dist / start_dist
                self.item_scale = max(0.1, self.start_scale * factor)
                self.prepareGeometryChange()
                self.update()
                # Обновляем сцену
                if self.scene():
                    self.scene().update(self.sceneBoundingRect())
            event.accept()
            return

        elif self.drag_mode == "rotate":
            center = self.mapToScene(self.image_rect().center())
            vector = event.scenePos() - center
            current_angle = math.degrees(math.atan2(vector.y(), vector.x()))
            angle_delta = current_angle - self.rotation_start_vector_angle
            new_angle = self.start_angle + angle_delta
            if abs(new_angle - self.rotation()) > 0.1:
                self.setRotation(new_angle)
                # Обновляем сцену
                if self.scene():
                    self.scene().update(self.sceneBoundingRect())
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drag_mode == "resize":
            cmd = ScaleItemCommand(self, self.start_scale, self.item_scale)
            if self.scene() and isinstance(self.scene().parent(), ManualCollagePage):
                self.scene().parent().undo_stack.push(cmd)
        self.drag_mode = None
        super().mouseReleaseEvent(event)

    def itemChange(self, change, value):
        return super().itemChange(change, value)


# =========================================================
# SCENE
# =========================================================
class CollageScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tool = "select"
        self.draw_color = QColor("red")
        self.draw_size = 4
        self.current_path = None
        self.current_path_item = None
        self._move_start_pos = {}
        self._rubber_band_start = None
        self._rubber_band_item = None

    def force_update(self):
        """Принудительно обновляет всю сцену и viewport'ы."""
        self.update(self.sceneRect())
        for view in self.views():
            view.viewport().update()

    def set_tool(self, tool):
        self.tool = tool
        # При смене инструмента сбрасываем рамку
        self.cancel_rubber_band()

    def cancel_rubber_band(self):
        if self._rubber_band_item:
            self.removeItem(self._rubber_band_item)
            self._rubber_band_item = None
        self._rubber_band_start = None

    def mousePressEvent(self, event):
        pos = event.scenePos()
        # Рисование
        if self.tool == "draw" and event.button() == Qt.LeftButton:
            self.current_path = QPainterPath()
            self.current_path.moveTo(pos)
            item = QGraphicsPathItem()
            item.setPen(QPen(self.draw_color, self.draw_size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            item.setPath(self.current_path)
            # ДОБАВИТЬ: разрешаем выделение и перемещение
            item.setFlag(QGraphicsItem.ItemIsSelectable, True)
            item.setFlag(QGraphicsItem.ItemIsMovable, True)
            item.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
            self.addItem(item)
            self.current_path_item = item
            event.accept()
            return
        # Текст
        elif self.tool == "text" and event.button() == Qt.LeftButton:
            page = self.parent()
            if isinstance(page, ManualCollagePage):
                font = page.current_text_font()
                color = page.current_text_color()
                text = "Текст"
            else:
                font = QFont("Arial", 28)
                color = QColor("white")
            item = EditableTextItem(text=text, font=font, color=color)
            item.setPos(pos)
            self.addItem(item)
            if isinstance(page, ManualCollagePage):
                page.undo_stack.push(AddItemCommand(self, item))
            item.setTextInteractionFlags(Qt.TextEditorInteraction)
            item.setFocus()
            event.accept()
            return
        # Выделение рамкой
        if self.tool == "select" and event.button() == Qt.LeftButton:
            clicked_item = self.itemAt(pos, QTransform())
            if clicked_item is None or not (isinstance(clicked_item, (EditablePixmapItem, EditableTextItem, QGraphicsPathItem))):
                # Начинаем рамку
                self._rubber_band_start = pos
                self._rubber_band_item = QGraphicsPathItem()
                pen = QPen(QColor(100, 150, 255), 1, Qt.DashLine)
                self._rubber_band_item.setPen(pen)
                self.addItem(self._rubber_band_item)
                event.accept()
                return
            # Иначе клик по объекту – обрабатываем ниже через super
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.tool == "draw" and self.current_path:
            self.current_path.lineTo(event.scenePos())
            self.current_path_item.setPath(self.current_path)
            event.accept()
            return
        if self._rubber_band_item and self._rubber_band_start:
            rect = QRectF(self._rubber_band_start, event.scenePos()).normalized()
            path = QPainterPath()
            path.addRect(rect)
            self._rubber_band_item.setPath(path)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.tool == "draw" and self.current_path:
            # Добавляем флаги перед сохранением в undo
            if self.current_path_item:
                self.current_path_item.setFlag(QGraphicsItem.ItemIsSelectable, True)
                self.current_path_item.setFlag(QGraphicsItem.ItemIsMovable, True)
                self.current_path_item.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
            page = self.parent()
            if isinstance(page, ManualCollagePage) and self.current_path_item:
                page.undo_stack.push(AddItemCommand(self, self.current_path_item))
            self.current_path = None
            self.current_path_item = None
            event.accept()
            return
        if self._rubber_band_item and self._rubber_band_start:
            rect = QRectF(self._rubber_band_start, event.scenePos()).normalized()
            self.removeItem(self._rubber_band_item)
            self._rubber_band_item = None
            self._rubber_band_start = None
            # Выделяем объекты внутри прямоугольника
            modifiers = event.modifiers()
            if not (modifiers & Qt.ControlModifier) and not (modifiers & Qt.ShiftModifier):
                self.clearSelection()
            for item in self.items(rect, Qt.IntersectsItemBoundingRect):
                if isinstance(item, (EditablePixmapItem, EditableTextItem, QGraphicsPathItem)):
                    if modifiers & Qt.ControlModifier:
                        item.setSelected(not item.isSelected())
                    else:
                        item.setSelected(True)
            # Принудительно обновляем сцену после выделения
            self.update(self.sceneRect())
            event.accept()
            return
        # Запоминаем начальные позиции для перемещения (undo)
        if event.button() == Qt.LeftButton:
            for it in self.selectedItems():
                if isinstance(it, (EditablePixmapItem, EditableTextItem, QGraphicsPathItem)):
                    self._move_start_pos[it] = it.pos()
        super().mouseReleaseEvent(event)
        # Проверка перемещения для undo
        for item, start_pos in self._move_start_pos.items():
            if item.pos() != start_pos:
                cmd = MoveItemCommand(item, start_pos, item.pos())
                if isinstance(self.parent(), ManualCollagePage):
                    self.parent().undo_stack.push(cmd)
        self._move_start_pos.clear()


# ===================== VIEW =====================
class CollageGraphicsView(QGraphicsView):
    def __init__(self, scene, parent=None):
        super().__init__(parent)
        self.setScene(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        # Изменяем режим обновления для предотвращения артефактов
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.NoDrag)
        # Оптимизация
        self.setOptimizationFlag(QGraphicsView.DontAdjustForAntialiasing, False)

    def wheelEvent(self, event):
        factor = 1.15
        if event.angleDelta().y() > 0:
            self.scale(factor, factor)
        else:
            self.scale(1 / factor, 1 / factor)

    def keyPressEvent(self, event):
        # Стрелки для перемещения выделенных объектов
        if event.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            step = 1 if event.modifiers() & Qt.ShiftModifier else 10
            dx, dy = 0, 0
            if event.key() == Qt.Key_Left: dx = -step
            elif event.key() == Qt.Key_Right: dx = step
            elif event.key() == Qt.Key_Up: dy = -step
            elif event.key() == Qt.Key_Down: dy = step
            for item in self.scene().selectedItems():
                item.moveBy(dx, dy)
            event.accept()
            return
        super().keyPressEvent(event)


# =========================================================
# SAVE THREAD
# =========================================================
class SaveThread(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    def __init__(self, image, path, fmt):
        super().__init__()
        self.image = image
        self.path = path
        self.fmt = fmt
    def run(self):
        try:
            ok = self.image.save(self.path, self.fmt)
            if not ok:
                raise Exception("Ошибка сохранения")
            self.finished.emit(self.path)
        except Exception as e:
            self.error.emit(str(e))


# =========================================================
# MAIN PAGE
# =========================================================
# ========== ОСНОВНАЯ СТРАНИЦА (исправленная) ==========
class ManualCollagePage(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self.canvas_width = 1920
        self.canvas_height = 1080
        self.bg_color = QColor(0, 0, 0, 0)
        self.transparent_background = True
        self.undo_stack = QUndoStack(self)
        self.is_saving = False
        self.modified = False
        self.save_thread = None
        self.filmstrip = None
        self.filmstrip_loaded = False
        # Настройки инструментов (сохраняются между вызовами)
        self.text_bold = False
        self.text_italic = False
        self.text_underline = False
        self.draw_color = QColor("#ff0000")
        self.draw_size = 4
        self.text_font = QFont("Arial", 28)
        self.text_color = QColor("#ffffff")
        self.init_ui()
        self.setup_undo_redo()
        self.connect_signals()

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # TOP BAR
        top = QHBoxLayout()
        back_btn = QPushButton("← Назад")
        back_btn.clicked.connect(self.go_back)
        top.addWidget(back_btn)
        top.addStretch()

        self.undo_btn = QPushButton("↩")
        self.undo_btn.clicked.connect(self.undo_stack.undo)
        self.redo_btn = QPushButton("↪")
        self.redo_btn.clicked.connect(self.undo_stack.redo)
        top.addWidget(self.undo_btn)
        top.addWidget(self.redo_btn)

        save_png = QPushButton("PNG")
        save_png.clicked.connect(lambda: self.save_collage("PNG"))
        save_jpg = QPushButton("JPEG")
        save_jpg.clicked.connect(lambda: self.save_collage("JPEG"))
        top.addWidget(save_png)
        top.addWidget(save_jpg)

        canvas_btn = QPushButton("Холст")
        canvas_btn.clicked.connect(self.edit_canvas)
        top.addWidget(canvas_btn)
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self.clear_scene)
        top.addWidget(clear_btn)
        root.addLayout(top)

        # MAIN SPLITTER
        main_splitter = QSplitter(Qt.Vertical)
        self.workspace = QWidget()
        self.workspace_layout = QHBoxLayout(self.workspace)
        self.workspace_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace_layout.setSpacing(6)

        # TOOLBAR (всплывающие меню)
        self.toolbar = self.build_toolbar()

        self.workspace_layout.addWidget(self.toolbar)

        # SCENE
        self.scene = CollageScene(self)
        self.scene.setSceneRect(0, 0, self.canvas_width, self.canvas_height)
        self.update_scene_background()
        self.view = CollageGraphicsView(self.scene)
        self.view.setMinimumSize(400, 300)
        self.view.setProperty("collageView", True)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.show_context_menu)
        self.workspace_layout.addWidget(self.view, 5)

        # FILMSTRIP
        self.filmstrip = FilmstripWidget()
        self.filmstrip.frameSelected.connect(self.add_frame_at_index)
        main_splitter.addWidget(self.workspace)
        main_splitter.addWidget(self.filmstrip)
        main_splitter.setStretchFactor(0, 10)
        main_splitter.setStretchFactor(1, 1)
        main_splitter.setSizes([900, 90])
        root.addWidget(main_splitter)

        # STATUS
        self.status = QLabel("Готов")
        self.status.setProperty("statusBar", True)
        root.addWidget(self.status)

        # SHORTCUTS
        QShortcut(QKeySequence.Delete, self, self.delete_selected)
        QShortcut(QKeySequence("Ctrl+D"), self, self.duplicate_selected)
        QShortcut(QKeySequence.Undo, self, self.undo_stack.undo)
        QShortcut(QKeySequence.Redo, self, self.undo_stack.redo)
        self.scene.changed.connect(lambda: setattr(self, 'modified', True))

    def update_scene_background(self):
        if self.transparent_background:
            self.scene.setBackgroundBrush(QBrush(Qt.NoBrush))
        else:
            self.scene.setBackgroundBrush(QBrush(self.bg_color))

    # ---------- Панель инструментов с меню ----------
    def build_toolbar(self):
        widget = QWidget()
        widget.setFixedWidth(56)
        widget.setProperty("collageToolbar", True)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        group = QButtonGroup(self)
        group.setExclusive(True)

        def make_tool(icon, mode, menu, tooltip):
            btn = QToolButton()
            btn.setText(icon)
            btn.setToolTip(tooltip)
            btn.setCheckable(True)
            btn.setFixedSize(40, 40)
            btn.setProperty("collageToolBtn", True)
            btn.clicked.connect(lambda checked, m=mode: self.set_tool(m))
            if menu is not None:
                btn.setMenu(menu)
                btn.setPopupMode(QToolButton.MenuButtonPopup)
            layout.addWidget(btn)
            group.addButton(btn)
            return btn

        # Инструмент "Select" (без меню)
        select_btn = make_tool("🖱", "select", None, "Выделение")
        select_btn.setChecked(True)

        # Инструмент "Draw" с меню настроек
        draw_menu = QMenu(self)
        draw_menu.setTitle("Кисть")
        draw_widget = self.create_draw_menu_widget()
        draw_action = QWidgetAction(draw_menu)
        draw_action.setDefaultWidget(draw_widget)
        draw_menu.addAction(draw_action)
        make_tool("✏", "draw", draw_menu, "Рисование")

        # Инструмент "Text" с динамическим меню
        self.text_menu = QMenu(self)
        self.text_menu.setTitle("Текст")
        self.text_widget = self.create_text_settings_widget()   # сохраняем виджет
        text_action = QWidgetAction(self.text_menu)
        text_action.setDefaultWidget(self.text_widget)
        self.text_menu.addAction(text_action)
        self.text_menu.addSeparator()
        self.edit_text_action = self.text_menu.addAction("✎ Изменить текст...")
        self.edit_text_action.triggered.connect(self.edit_selected_text)
        # Обновление меню перед показом
        self.text_menu.aboutToShow.connect(self.update_text_menu_from_selection)
        make_tool("🅣", "text", self.text_menu, "Текст")

        # Инструмент "Pan" (без меню)
        make_tool("🤚", "pan", None, "Перемещение холста")

        layout.addStretch()
        return widget

    def create_draw_menu_widget(self):
        w = QWidget()
        lay = QFormLayout(w)
        color_btn = ColorPickerButton(self.draw_color.name())
        color_btn.colorChanged.connect(lambda c: setattr(self, 'draw_color', QColor(c)) or self.scene.__setattr__('draw_color', QColor(c)))
        size_spin = QSpinBox()
        size_spin.setRange(1, 50)
        size_spin.setValue(self.draw_size)
        size_spin.valueChanged.connect(lambda v: setattr(self, 'draw_size', v) or self.scene.__setattr__('draw_size', v))
        lay.addRow("Цвет:", color_btn)
        lay.addRow("Толщина:", size_spin)
        return w

    def create_text_settings_widget(self):
        w = QWidget()
        lay = QFormLayout(w)

        self.text_font_combo = QFontComboBox()
        self.text_font_combo.setCurrentFont(self.text_font)
        self.text_font_combo.currentFontChanged.connect(self.on_text_param_changed)

        self.text_size_spin = QSpinBox()
        self.text_size_spin.setRange(8, 200)
        self.text_size_spin.setValue(self.text_font.pointSize())
        self.text_size_spin.valueChanged.connect(self.on_text_param_changed)

        self.text_color_btn = ColorPickerButton(self.text_color.name())
        self.text_color_btn.colorChanged.connect(self.on_text_param_changed)

        self.bold_check = QCheckBox("Bold")
        self.bold_check.setChecked(self.text_bold)
        self.bold_check.toggled.connect(self.on_text_param_changed)

        self.italic_check = QCheckBox("Italic")
        self.italic_check.setChecked(self.text_italic)
        self.italic_check.toggled.connect(self.on_text_param_changed)

        self.underline_check = QCheckBox("Underline")
        self.underline_check.setChecked(self.text_underline)
        self.underline_check.toggled.connect(self.on_text_param_changed)

        lay.addRow("Шрифт:", self.text_font_combo)
        lay.addRow("Размер:", self.text_size_spin)
        lay.addRow("Цвет:", self.text_color_btn)
        lay.addRow(self.bold_check)
        lay.addRow(self.italic_check)
        lay.addRow(self.underline_check)

        return w

    # ---------- Применение изменений из меню ----------
    def on_text_param_changed(self):
        """Вызывается при изменении любого параметра в виджете текста."""
        # Применяем к выделенным текстовым элементам
        items = [it for it in self.scene.selectedItems() if isinstance(it, EditableTextItem)]
        if items:
            for item in items:
                item.set_font_family(self.text_font_combo.currentFont().family())
                item.set_font_size(self.text_size_spin.value())
                item.set_text_color(self.text_color_btn.color())
                item.set_bold(self.bold_check.isChecked())
                item.set_italic(self.italic_check.isChecked())
                item.set_underline(self.underline_check.isChecked())
            self.modified = True

        # Сохраняем как параметры по умолчанию
        self.text_font = QFont(
            self.text_font_combo.currentFont().family(),
            self.text_size_spin.value()
        )
        self.text_font.setBold(self.bold_check.isChecked())
        self.text_font.setItalic(self.italic_check.isChecked())
        self.text_font.setUnderline(self.underline_check.isChecked())
        self.text_color = self.text_color_btn.color()
        self.text_bold = self.bold_check.isChecked()
        self.text_italic = self.italic_check.isChecked()
        self.text_underline = self.underline_check.isChecked()

    def update_text_menu_from_selection(self):
        """Считывает параметры из первого выделенного текстового элемента."""
        items = [it for it in self.scene.selectedItems() if isinstance(it, EditableTextItem)]
        if items:
            item = items[0]
            font = item.font()
            color = item.defaultTextColor()
            self.text_font_combo.setCurrentFont(font)
            self.text_size_spin.setValue(font.pointSize())
            self.text_color_btn._color = color
            self.text_color_btn.update_style()
            self.bold_check.setChecked(font.bold())
            self.italic_check.setChecked(font.italic())
            self.underline_check.setChecked(font.underline())
        else:
            # Нет выделенного текста – показываем сохранённые значения по умолчанию
            self.text_font_combo.setCurrentFont(self.text_font)
            self.text_size_spin.setValue(self.text_font.pointSize())
            self.text_color_btn._color = self.text_color
            self.text_color_btn.update_style()
            self.bold_check.setChecked(self.text_bold)
            self.italic_check.setChecked(self.text_italic)
            self.underline_check.setChecked(self.text_underline)

    def set_tool(self, tool):
        self.scene.set_tool(tool)

        is_pan = (tool == "pan")

        # Режим перемещения холста
        if is_pan:
            self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        else:
            self.view.setDragMode(QGraphicsView.NoDrag)

        # Запрещаем/разрешаем перетаскивание элементов
        for item in self.scene.items():
            if isinstance(item, (EditablePixmapItem, EditableTextItem, QGraphicsPathItem)):
                item.setFlag(QGraphicsItem.ItemIsMovable, not is_pan)

    # ---------- Текущие настройки для текста (из меню) ----------
    def edit_selected_text(self):
            """Открывает диалог для изменения текста выделенного элемента."""
            items = [it for it in self.scene.selectedItems() if isinstance(it, EditableTextItem)]
            if not items:
                QMessageBox.information(self, "Текст", "Выделите текстовый элемент для редактирования.")
                return
            item = items[0]
            dlg = QDialog(self)
            dlg.setWindowTitle("Редактировать текст")
            layout = QFormLayout(dlg)
            text_edit = QLineEdit(item.toPlainText())
            layout.addRow("Текст:", text_edit)
            buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            buttons.accepted.connect(dlg.accept)
            buttons.rejected.connect(dlg.reject)
            layout.addWidget(buttons)
            if dlg.exec_() == QDialog.Accepted:
                new_text = text_edit.text()
                if new_text:
                    item.setPlainText(new_text)
                    self.modified = True

        # ---------- Текущие параметры текста (для новых вставок) ----------
    def current_text_font(self):
            font = QFont(self.text_font)
            font.setBold(self.text_bold)
            font.setItalic(self.text_italic)
            font.setUnderline(self.text_underline)
            return font

    def current_text_color(self):
            return self.text_color

    # ---------- Undo/Redo ----------
    def setup_undo_redo(self):
        self.undo_stack.canUndoChanged.connect(lambda can: self.undo_btn.setEnabled(can))
        self.undo_stack.canRedoChanged.connect(lambda can: self.redo_btn.setEnabled(can))
        self.undo_btn.setEnabled(False)
        self.redo_btn.setEnabled(False)

    # ---------- Добавление кадра ----------
    def showEvent(self, event):
        """При показе страницы обновляем видимость тулбара и загружаем filmstrip."""

        # Сначала обновляем видимость тулбара (ДО вызова super)
        if hasattr(self, 'toolbar'):
            if self.main.is_toolbar_visible():
                # Показываем тулбар
                self.toolbar.setVisible(True)
                # Удаляем информационную метку, если она есть
                for child in self.workspace_layout.findChildren(QLabel):
                    if child.text() == "Панель инструментов\n недоступна в\nвашей версии":
                        child.deleteLater()
            else:
                # Скрываем тулбар
                self.toolbar.setVisible(False)
                # Проверяем, есть ли уже информационная метка в workspace_layout
                has_info = False
                for child in self.workspace_layout.findChildren(QLabel):
                    if child.text() == "Панель инструментов\n недоступна в\nвашей версии":
                        has_info = True
                        break
                if not has_info:
                    info_label = QLabel("Панель инструментов\n недоступна в\nвашей версии")
                    info_label.setStyleSheet("color: orange; font-weight: bold; padding: 10px;")
                    info_label.setAlignment(Qt.AlignCenter)
                    # Вставляем метку в начало workspace_layout
                    self.workspace_layout.insertWidget(0, info_label)

        # Вызываем родительский showEvent
        super().showEvent(event)

        # Загружаем filmstrip (только один раз)
        if self.filmstrip_loaded:
            return
        if not hasattr(self, 'filmstrip') or not self.filmstrip:
            return
        if not hasattr(self.main, 'model') or not self.main.model:
            return
        if not self.main.model.frame_source:
            return
        try:
            video_widget = self.main.main_page.video_widget
            if hasattr(video_widget, 'player') and video_widget.player:
                if video_widget.player.is_playing():
                    video_widget.player.pause()
            video_reader = self.main.model.video_reader
            if not video_reader:
                return
            fps = video_reader.fps if video_reader.fps > 0 else 30.0
            duration_ms = 0
            if hasattr(video_reader, 'duration_ms') and video_reader.duration_ms > 0:
                duration_ms = video_reader.duration_ms
            if duration_ms <= 0 and hasattr(video_widget, 'player') and video_widget.player:
                vlc_duration = video_widget.player.get_length()
                if vlc_duration > 0:
                    duration_ms = vlc_duration
            if duration_ms <= 0 and hasattr(video_reader, 'total_frames') and video_reader.total_frames > 0:
                duration_ms = int(video_reader.total_frames / fps * 1000)
            if duration_ms <= 0:
                return
            total_frames = int(duration_ms / 1000 * fps)
            if total_frames > 0:
                video_width = getattr(self.main.model, 'video_width', 1920)
                video_height = getattr(self.main.model, 'video_height', 1080)
                self.filmstrip.load_thumbnails(
                    self.main.model.frame_source, fps, total_frames, video_width, video_height)
                self.filmstrip_loaded = True
                # Логирование загрузки filmstrip
                try:
                    self.main.logger.log_event(
                        "manual_collage_loaded",
                        "Загружена страница ручного коллажа",
                        details={
                            "fps": fps,
                            "total_frames": total_frames,
                            "video_width": video_width,
                            "video_height": video_height
                        }
                    )
                except Exception:
                    pass
        except Exception as e:
            print(f"Ошибка в showEvent ManualCollagePage: {e}")

    def add_frame_at_index(self, frame_idx):
        if self.filmstrip.loading_thumbs:
            return
        try:
            frame_bytes = self.main.model.frame_source.get_frame(frame_idx)
            if frame_bytes is None:
                raise Exception("Не удалось получить кадр")
            buffer = bytes(frame_bytes)
            image = QImage(buffer, self.main.model.video_width,
                           self.main.model.video_height, QImage.Format_RGBA8888).copy()
            pixmap = QPixmap.fromImage(image)
            item = EditablePixmapItem(pixmap)
            center = self.view.mapToScene(self.view.viewport().rect().center())
            item.setPos(center)
            self.undo_stack.push(AddItemCommand(self.scene, item))
            self.modified = True
            self.status.setText(f"Добавлен кадр {frame_idx}")
            # Логирование добавления кадра
            try:
                self.main.logger.log_event(
                    "frame_added",
                    f"Добавлен кадр {frame_idx} на холст",
                    details={"frame_index": frame_idx}
                )
            except Exception:
                pass
        except Exception as e:
            # Логирование ошибки добавления кадра
            try:
                self.main.logger.log_error(
                    "frame_add",
                    f"Ошибка добавления кадра {frame_idx}",
                    traceback.format_exc(),
                    context={"frame_index": frame_idx}
                )
            except Exception:
                pass
            QMessageBox.critical(self, "Ошибка", str(e))

    def duplicate_selected(self):
        new_items = []
        for item in self.scene.selectedItems():
            new_item = None
            if isinstance(item, EditablePixmapItem):
                new_item = EditablePixmapItem(QPixmap(item.original_pixmap))
                new_item.item_scale = item.item_scale
                new_item.corner_radius = item.corner_radius
                new_item.pixmap = QPixmap(item.pixmap)  # копируем текущий pixmap с эффектами
                new_item.setRotation(item.rotation())
                new_item.setPos(item.pos() + QPointF(30, 30))
                new_item.setZValue(item.zValue())
            elif isinstance(item, EditableTextItem):
                new_item = item.clone()
                new_item.setPos(item.pos() + QPointF(30, 30))
            elif isinstance(item, QGraphicsPathItem):
                new_item = QGraphicsPathItem()
                new_item.setPath(item.path())
                new_item.setPen(item.pen())
                new_item.setBrush(item.brush())
                new_item.setPos(item.pos() + QPointF(30, 30))
                new_item.setZValue(item.zValue())
                new_item.setRotation(item.rotation())
                new_item.setScale(item.scale())
                # Копируем флаги
                new_item.setFlag(QGraphicsItem.ItemIsSelectable, True)
                new_item.setFlag(QGraphicsItem.ItemIsMovable, True)
                new_item.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
            if new_item:
                self.scene.addItem(new_item)
                new_items.append(new_item)
                self.undo_stack.push(AddItemCommand(self.scene, new_item))

        # Выделяем новые элементы
        self.scene.clearSelection()
        for new_item in new_items:
            new_item.setSelected(True)

        self.modified = True
        self.status.setText(f"Дублировано {len(new_items)} элемент(ов)")
        # Логирование дублирования
        try:
            self.main.logger.log_event(
                "items_duplicated",
                f"Дублировано {len(new_items)} элементов",
                details={"count": len(new_items)}
            )
        except Exception:
            pass

    # =========================================================
    # УДАЛЕНИЕ
    # =========================================================
    def delete_selected(self):
        items = self.scene.selectedItems()
        if not items:
            return
        count = len(items)
        for item in items:
            self.scene.removeItem(item)
            self.undo_stack.push(RemoveItemCommand(self.scene, item))
        self.modified = True
        self.status.setText(f"Удалено {count} элемент(ов)")
        # Логирование удаления
        try:
            self.main.logger.log_event(
                "items_deleted",
                f"Удалено {count} элементов",
                details={"count": count}
            )
        except Exception:
            pass
        # Принудительно обновляем сцену
        self.scene.force_update()

    # ---------- Очистка сцены ----------
    def clear_scene(self):
        if not self.scene.items():
            return
        res = QMessageBox.question(self, "Очистить", "Удалить все объекты?",
                                   QMessageBox.Yes | QMessageBox.No)
        if res == QMessageBox.Yes:
            for item in self.scene.items():
                self.scene.removeItem(item)
            self.undo_stack.clear()
            # Логирование очистки сцены
            try:
                self.main.logger.log_event(
                    "scene_cleared",
                    "Сцена полностью очищена"
                )
            except Exception:
                pass
            self.modified = True

    # ---------- Контекстное меню (расширено эффектами) ----------
    def show_context_menu(self, pos):
        scene_pos = self.view.mapToScene(pos)
        item = self.scene.itemAt(scene_pos, QTransform())
        if not item:
            return

        # Получаем все выделенные элементы для массовых операций
        selected = self.scene.selectedItems()

        # Если кликнули по невыделенному элементу — выделяем только его
        if item not in selected:
            self.scene.clearSelection()
            item.setSelected(True)
            selected = [item]

        # Определяем типы выделенных элементов
        has_pixmap = any(isinstance(it, EditablePixmapItem) for it in selected)
        has_text = any(isinstance(it, EditableTextItem) for it in selected)
        has_path = any(isinstance(it, QGraphicsPathItem) for it in selected)

        # Считаем количество элементов по типам
        pixmap_items = [it for it in selected if isinstance(it, EditablePixmapItem)]
        text_items = [it for it in selected if isinstance(it, EditableTextItem)]

        menu = QMenu(self)

        # Основные действия
        delete_action = menu.addAction(f"Удалить ({len(selected)})")
        duplicate_action = menu.addAction(f"Дублировать ({len(selected)})")
        menu.addSeparator()

        # Порядок
        to_front_action = menu.addAction("На передний план")
        to_back_action = menu.addAction("На задний план")
        menu.addSeparator()

        # ========== ПОДМЕНЮ ПОВОРОТА (только для pixmap) ==========
        rotate_cw_90 = None
        rotate_ccw_90 = None
        rotate_cw_45 = None
        rotate_ccw_45 = None
        rotate_custom = None

        if has_pixmap:
            rotate_menu = menu.addMenu(f"🔄 Поворот ({len(pixmap_items)} шт.)")
            rotate_cw_90 = rotate_menu.addAction("По часовой на 90°")
            rotate_ccw_90 = rotate_menu.addAction("Против часовой на 90°")
            rotate_menu.addSeparator()
            rotate_cw_45 = rotate_menu.addAction("По часовой на 45°")
            rotate_ccw_45 = rotate_menu.addAction("Против часовой на 45°")
            rotate_menu.addSeparator()
            rotate_custom = rotate_menu.addAction("Произвольный угол...")

        # ========== ЭФФЕКТЫ (только для pixmap) ==========
        round_action = grayscale_action = reset_action = None
        if has_pixmap:
            effects_menu = menu.addMenu("🎨 Эффекты")
            round_action = effects_menu.addAction("Скруглить углы...")
            grayscale_action = effects_menu.addAction("Чёрно-белый")
            reset_action = effects_menu.addAction("Сбросить эффекты")
            effects_menu.addSeparator()
            effects_info = effects_menu.addAction(
                f"Применить к {len(pixmap_items)} элемент(ам)"
            )
            effects_info.setEnabled(False)

        # ========== РЕДАКТИРОВАНИЕ ТЕКСТА ==========
        edit_text_action = None
        if has_text:
            if len(text_items) == 1:
                edit_text_action = menu.addAction("Редактировать текст...")
            else:
                edit_text_action = menu.addAction(f"Редактировать текст ({len(text_items)} шт.)...")

        # Показываем меню
        action = menu.exec_(self.view.mapToGlobal(pos))
        if not action:
            return

        # === ОБРАБОТКА ДЕЙСТВИЙ ===

        if action == delete_action:
            self.delete_selected()

        elif action == duplicate_action:
            self.duplicate_selected()

        elif action == to_front_action:
            for it in selected:
                it.setZValue(it.zValue() + 1)
            self.modified = True

        elif action == to_back_action:
            for it in selected:
                it.setZValue(it.zValue() - 1)
            self.modified = True

        # ========== ПОВОРОТЫ ==========
        elif rotate_cw_90 and action == rotate_cw_90:
            self.rotate_selected_items(pixmap_items, 90)

        elif rotate_ccw_90 and action == rotate_ccw_90:
            self.rotate_selected_items(pixmap_items, -90)

        elif rotate_cw_45 and action == rotate_cw_45:
            self.rotate_selected_items(pixmap_items, 45)

        elif rotate_ccw_45 and action == rotate_ccw_45:
            self.rotate_selected_items(pixmap_items, -45)

        elif rotate_custom and action == rotate_custom:
            self.rotate_selected_items_custom(pixmap_items)

        # ========== ЭФФЕКТЫ ==========
        elif round_action and action == round_action:
            self.apply_rounded_corners_to_selected(pixmap_items)

        elif grayscale_action and action == grayscale_action:
            for it in pixmap_items:
                it.apply_grayscale()
            self.modified = True
            self.status.setText(f"Ч/Б эффект применён к {len(pixmap_items)} элементу(ам)")
            # Логирование Ч/Б эффекта
            try:
                self.main.logger.log_event(
                    "effect_grayscale",
                    f"Ч/Б эффект применён к {len(pixmap_items)} элементам",
                    details={"count": len(pixmap_items)}
                )
            except Exception:
                pass
        elif reset_action and action == reset_action:
            for it in pixmap_items:
                it.pixmap = QPixmap(it.original_pixmap)
                it.corner_radius = 0
                it.update()
            self.modified = True
            self.status.setText(f"Эффекты сброшены для {len(pixmap_items)} элементу(ам)")
            # Логирование сброса эффектов
            try:
                self.main.logger.log_event(
                    "effects_reset",
                    f"Эффекты сброшены для {len(pixmap_items)} элементов",
                    details={"count": len(pixmap_items)}
                )
            except Exception:
                pass

        # ========== ТЕКСТ ==========
        elif edit_text_action and action == edit_text_action:
            if text_items:
                text_items[0].setTextInteractionFlags(Qt.TextEditorInteraction)
                text_items[0].setFocus()

    # =========================================================
    # МЕТОДЫ ПОВОРОТА
    # =========================================================
    def rotate_selected_items(self, items, angle_delta):
        """Поворачивает выделенные элементы на заданный угол."""
        if not items:
            return
        for it in items:
            old_angle = it.rotation()
            new_angle = old_angle + angle_delta
            it.setRotation(new_angle)
            self.undo_stack.push(RotateItemCommand(it, old_angle, new_angle))
        self.modified = True
        self.status.setText(f"Поворот на {angle_delta}° применён к {len(items)} элементу(ам)")
        # Логирование поворота
        try:
            self.main.logger.log_event(
                "items_rotated",
                f"Поворот {len(items)} элементов на {angle_delta}°",
                details={"count": len(items), "angle": angle_delta}
            )
        except Exception:
            pass

    def rotate_selected_items_custom(self, items):
        """Открывает диалог для ввода произвольного угла поворота."""
        if not items:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Произвольный поворот ({len(items)} элементов)")

        layout = QFormLayout(dlg)

        angle_spin = QSpinBox()
        angle_spin.setRange(-360, 360)
        angle_spin.setValue(0)
        angle_spin.setSuffix("°")
        angle_spin.setToolTip("Положительное значение — по часовой, отрицательное — против часовой")
        layout.addRow("Угол поворота:", angle_spin)

        info_label = QLabel(f"Будет применено к {len(items)} элементу(ам)")
        info_label.setStyleSheet("color: #888; font-size: 11px;")
        layout.addRow(info_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        if dlg.exec_() == QDialog.Accepted:
            angle = angle_spin.value()
            if angle != 0:
                for it in items:
                    old_angle = it.rotation()
                    new_angle = old_angle + angle
                    it.setRotation(new_angle)
                    self.undo_stack.push(RotateItemCommand(it, old_angle, new_angle))
                self.modified = True
                # Логирование изменения холста
                try:
                    self.main.logger.log_event(
                        "canvas_changed",
                        f"Изменены настройки холста: {self.canvas_width}x{self.canvas_height}",
                        details={
                            "width": self.canvas_width,
                            "height": self.canvas_height,
                            "transparent": self.transparent_background
                        }
                    )
                except Exception:
                    pass
                self.status.setText(f"Поворот на {angle}° применён к {len(items)} элементу(ам)")

    def apply_rounded_corners_to_selected(self, pixmap_items):
        """Применяет скругление углов к группе выделенных элементов."""
        if not pixmap_items:
            return

        # Определяем текущий радиус по первому элементу
        current_radius = pixmap_items[0].corner_radius if pixmap_items else 0

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Скругление углов ({len(pixmap_items)} элементов)")

        form = QFormLayout(dlg)

        radius_spin = QSpinBox()
        radius_spin.setRange(0, 200)
        radius_spin.setValue(current_radius)
        radius_spin.setSuffix(" px")
        form.addRow("Радиус скругления:", radius_spin)

        # Информация о количестве
        info_label = QLabel(f"Будет применено к {len(pixmap_items)} элементу(ам)")
        info_label.setStyleSheet("color: #888; font-size: 11px;")
        form.addRow(info_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addWidget(buttons)

        if dlg.exec_() == QDialog.Accepted:
            radius = radius_spin.value()
            for it in pixmap_items:
                it.apply_rounded_corners(radius)
            self.modified = True
            self.status.setText(f"Скругление {radius}px применено к {len(pixmap_items)} элементу(ам)")
            # Логирование скругления
            try:
                self.main.logger.log_event(
                    "corners_rounded",
                    f"Скругление {radius}px применено к {len(pixmap_items)} элементам",
                    details={"count": len(pixmap_items), "radius": radius}
                )
            except Exception:
                pass

    # ---------- Холст ----------
    def edit_canvas(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Настройки холста")
        form = QFormLayout(dlg)
        w_spin = QSpinBox()
        w_spin.setRange(100, 10000)
        w_spin.setValue(self.canvas_width)
        h_spin = QSpinBox()
        h_spin.setRange(100, 10000)
        h_spin.setValue(self.canvas_height)
        color_btn = ColorPickerButton(self.bg_color.name())
        transparent_check = QCheckBox("Прозрачный фон")
        transparent_check.setChecked(self.transparent_background)
        form.addRow("Ширина:", w_spin)
        form.addRow("Высота:", h_spin)
        form.addRow("Фон:", color_btn)
        form.addRow("", transparent_check)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addWidget(buttons)
        if dlg.exec_() == QDialog.Accepted:
            self.canvas_width = w_spin.value()
            self.canvas_height = h_spin.value()
            self.bg_color = color_btn.color()
            self.transparent_background = transparent_check.isChecked()
            self.scene.setSceneRect(0, 0, self.canvas_width, self.canvas_height)
            self.update_scene_background()
            self.modified = True

    # ---------- Сохранение ----------
    def save_collage(self, fmt):
        # Блокировка сохранения в демо-версии
        if self.main.license_mode == "demo":
            # Логирование блокировки сохранения в демо-режиме
            try:
                self.main.logger.log_event(
                    "export_blocked",
                    f"Попытка сохранения ручного коллажа заблокирована (демо-режим)",
                    details={"license_mode": self.main.license_mode, "format": fmt}
                )
            except Exception:
                pass
            QMessageBox.warning(self, "Демо-режим",
                                "Сохранение коллажа недоступно в демо-версии.\n"
                                "Приобретите полную лицензию для сохранения результатов.")
            return

        if self.is_saving:
            QMessageBox.information(self, "Подождите", "Идёт сохранение...")
            return

        # Логирование попытки сохранения
        try:
            self.main.logger.log_event(
                f"export_manual_{fmt.lower()}",
                f"Сохранение ручного коллажа в формате {fmt}",
                details={"format": fmt}
            )
        except Exception:
            pass

        filt = "PNG (*.png)" if fmt == "PNG" else "JPEG (*.jpg *.jpeg)"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить", "", filt)

        if not path:
            # Логирование отмены сохранения
            try:
                self.main.logger.log_event(
                    "export_cancelled",
                    f"Сохранение ручного коллажа отменено пользователем",
                    details={"format": fmt}
                )
            except Exception:
                pass
            return

        self.is_saving = True
        self.set_buttons_enabled(False)
        self.status.setText("Сохранение...")

        # Размер текущего viewport (как на экране)
        viewport = self.view.viewport()
        size = viewport.size()

        image = QImage(size, QImage.Format_ARGB32)
        if self.transparent_background and fmt == "PNG":
            image.fill(Qt.transparent)
        else:
            image.fill(self.bg_color)

        painter = QPainter(image)

        # Рендерим именно viewport
        viewport.render(painter)

        painter.end()

        self.save_thread = SaveThread(image, path, fmt)
        self.save_thread.finished.connect(self.on_save_finished)
        self.save_thread.error.connect(self.on_save_error)
        self.save_thread.start()

    def on_save_finished(self, path):
        self.is_saving = False
        self.set_buttons_enabled(True)
        self.status.setText("Сохранено")
        # Логирование успешного сохранения
        try:
            self.main.logger.log_event(
                "export_success",
                f"Ручной коллаж сохранён: {path}",
                details={"path": path}
            )
        except Exception:
            pass
        QMessageBox.information(self, "Готово", f"Сохранено:\n{path}")

    def on_save_error(self, msg):
        self.is_saving = False
        self.set_buttons_enabled(True)
        self.status.setText("Ошибка сохранения")
        # Логирование ошибки сохранения
        try:
            self.main.logger.log_error(
                "export_error",
                f"Ошибка сохранения ручного коллажа: {msg}",
                "",
                context={"error": msg}
            )
        except Exception:
            pass
        QMessageBox.critical(self, "Ошибка", msg)

    def set_buttons_enabled(self, enabled):
        for btn in self.findChildren(QPushButton):
            btn.setEnabled(enabled)

    def go_back(self):
        # Логирование попытки возврата
        try:
            self.main.logger.log_event(
                "manual_collage_back",
                "Возврат с ручного коллажа на главную",
                details={"modified": self.modified}
            )
        except Exception:
            pass
        if self.modified:
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Несохранённые изменения")
            msg_box.setText("Есть несохранённые изменения. Выйти без сохранения?")
            msg_box.setIcon(QMessageBox.Question)
            yes_button = QPushButton("Да")
            no_button = QPushButton("Нет")
            msg_box.addButton(yes_button, QMessageBox.AcceptRole)
            msg_box.addButton(no_button, QMessageBox.RejectRole)
            msg_box.exec_()
            if msg_box.clickedButton() == no_button:
                return
        if self.filmstrip and self.filmstrip.generator_thread:
            if self.filmstrip.generator_thread.isRunning():
                self.filmstrip.generator_thread.quit()
                self.filmstrip.generator_thread.wait(1000)
        self.filmstrip_loaded = False
        self.main.stack.setCurrentWidget(self.main.main_page)

    def reset_view(self):
        self.view.resetTransform()
        self.view.centerOn(self.scene.sceneRect().center())

    def connect_signals(self):
        pass

    # =====================================================
    # TEXT STYLE CHANGES
    # =====================================================

    def selected_text_items(self):

        return [
            item for item in self.scene.selectedItems()
            if isinstance(item, EditableTextItem)
        ]

