class FrameManager:
    def __init__(self, model):
        self.model = model

    def add_frame(self, pixmap):
        self.model.frames.append(pixmap)
        print(f"[FrameManager] Добавлен кадр, всего: {len(self.model.frames)}")

    def remove_frame(self, index):
        if 0 <= index < len(self.model.frames):
            del self.model.frames[index]

    def clear(self):
        self.model.frames.clear()
