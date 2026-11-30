from core.video_reader import VideoReader


class ProjectModel:
    def __init__(self):
        self.video_path = None
        self.frame_source = None

    def load_video(self, path):
        self.video_path = path
        self.video_reader = VideoReader(path)
        try:
            from core.frame_source import VideoFrameSource

            self.frame_source = VideoFrameSource(path)

            if not self.frame_source:
                raise Exception("FrameSource не создан")

            print(f"[DEBUG ProjectModel] FrameSource OK: {self.frame_source}")

            total = self.frame_source.get_total_frames()

            if total <= 0:
                raise Exception("Видео не содержит кадров")

            print(f"[DEBUG ProjectModel] Всего кадров: {total}")

        except Exception as e:
            print(f"[DEBUG ProjectModel] ОШИБКА: {e}")

            import traceback
            traceback.print_exc()

            self.frame_source = None