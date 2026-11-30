import cv2


class VideoFrameSource:
    def __init__(self, video_path):
        self.cap = cv2.VideoCapture(video_path)

        if not self.cap.isOpened():
            raise Exception("Не удалось открыть видео")

        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))

    def get_total_frames(self):
        return self.total_frames

    def get_frame(self, index):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, index)

        ret, frame = self.cap.read()
        if not ret:
            return None

        # BGR → RGBA
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)

        return frame
