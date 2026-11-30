# core/video_reader.py
import cv2
import numpy as np
from typing import Optional, Tuple


class VideoReader:
    def __init__(self, video_path: str):
        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            raise IOError(f"Cannot open video: {video_path}")
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)

    def get_frame(self, index: int) -> Optional[bytes]:
        if index < 0 or index >= self.total_frames:
            return None
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ret, frame = self.cap.read()
        if not ret:
            return None
        # Конвертируем BGR -> RGBA
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgba = np.dstack((frame_rgb, np.full((frame.shape[0], frame.shape[1]), 255, dtype=np.uint8)))
        return frame_rgba.tobytes()

    def get_frame_size(self) -> Tuple[int, int]:
        return self.width, self.height

    def close(self):
        self.cap.release()
