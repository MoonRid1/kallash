from PyQt5.QtWidgets import QListWidget, QListWidgetItem
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon


class ThumbnailListWidget(QListWidget):
    def __init__(self, parent=None, thumbnail_width=160, thumbnail_height=90):
        super().__init__(parent)
        self.thumbnail_width = thumbnail_width
        self.thumbnail_height = thumbnail_height

        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setIconSize(QSize(thumbnail_width, thumbnail_height))
        self.setSpacing(10)
        self.setResizeMode(QListWidget.Adjust)
        self.setWordWrap(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setDragDropMode(QListWidget.NoDragDrop)

    def add_frame(self, pixmap, frame_index_in_video, data_index):
        item = QListWidgetItem()
        item.setIcon(QIcon(pixmap))
        item.setText(f"Кадр {frame_index_in_video}")
        item.setData(Qt.UserRole, data_index)
        item.setCheckState(Qt.Checked)
        item.setToolTip(f"Номер в видео: {frame_index_in_video}\nПозиция в списке: {data_index}")
        item.setSizeHint(QSize(self.thumbnail_width + 20, self.thumbnail_height + 40))
        self.addItem(item)

    # Совместимость со старым именем метода
    def add_frame_with_thumbnail(self, pixmap, frame_index, frame_number):
        self.add_frame(pixmap, frame_number, frame_index)

    def add_text_item(self, frame_index, frame_number, data_index):
        item = QListWidgetItem(f"Кадр {frame_number} (индекс {frame_index})")
        item.setData(Qt.UserRole, data_index)
        item.setCheckState(Qt.Checked)
        self.addItem(item)

    def get_selected_data_indices(self):
        selected = []
        for i in range(self.count()):
            item = self.item(i)
            if item and item.checkState() == Qt.Checked:
                selected.append(item.data(Qt.UserRole))
        return selected

    def clear_all(self):
        while self.count():
            self.takeItem(0)