
import time
import os
from typing import List, Dict, Any, Optional, Callable

import numpy as np
import cv2

from core.resources import resource_path
from plugin_interface import FrameSelectorPlugin


class AISearchSelectorPlugin(FrameSelectorPlugin):

    # Классы COCO dataset (80 объектов)
    COCO_CLASSES = [
        'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train',
        'truck', 'boat', 'traffic light', 'fire hydrant', 'stop sign',
        'parking meter', 'bench', 'bird', 'cat', 'dog', 'horse', 'sheep',
        'cow', 'elephant', 'bear', 'zebra', 'giraffe', 'backpack', 'umbrella',
        'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard',
        'sports ball', 'kite', 'baseball bat', 'baseball glove', 'skateboard',
        'surfboard', 'tennis racket', 'bottle', 'wine glass', 'cup', 'fork',
        'knife', 'spoon', 'bowl', 'banana', 'apple', 'sandwich', 'orange',
        'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake', 'chair',
        'couch', 'potted plant', 'bed', 'dining table', 'toilet', 'tv',
        'laptop', 'mouse', 'remote', 'keyboard', 'cell phone', 'microwave',
        'oven', 'toaster', 'sink', 'refrigerator', 'book', 'clock', 'vase',
        'scissors', 'teddy bear', 'hair drier', 'toothbrush'
    ]

    def __init__(self) -> None:
        self.config: Dict[str, Any] = {}
        self.total_frames: int = 0
        self.video_width: int = 0
        self.video_height: int = 0
        self.fps: float = 0.0
        self.video_reader = None
        self.log_callback: Optional[Callable[[str], None]] = None
        self.is_ai_plugin: bool = True

        # OpenCV DNN модель
        self._net: Optional[cv2.dnn.Net] = None
        # ИСПРАВЛЕННЫЙ ПУТЬ:
        self._model_path: str = resource_path(
            os.path.join("models", "yolo", "yolov8n.onnx")
        )

    # ------------------------------------------------------------------
    # Метаданные плагина
    # ------------------------------------------------------------------
    def get_name(self) -> str:
        return "AI поиск"

    def get_version(self) -> str:
        return "1.0"

    def get_author(self) -> str:
        return "Danil"

    def get_description(self) -> str:
        return (
            "Отбирает кадры из видео на основе текстового описания с помощью нейросети. "
            "Укажите, что искать (например, 'собака', 'закат', 'автомобиль'), и плагин отберёт "
            "наиболее подходящие кадры. Только отбор — коллаж создаётся отдельным плагином."
        )

    def get_ui_schema(self) -> Dict[str, Any]:
        return {
            "params": [
                {
                    "type": "string",
                    "name": "query",
                    "label": "Текстовый запрос",
                    "default": "person"
                },
                {
                    "type": "float",
                    "name": "confidence",
                    "label": "Порог сходства (0..1)",
                    "default": 0.25,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.05,
                },
                {
                    "type": "int",
                    "name": "max_scan",
                    "label": "Макс. число проверяемых кадров (0 = все)",
                    "default": 5000,
                    "min": 0,
                    "max": 100000,
                },
                {
                    "type": "int",
                    "name": "max_frames_limit",
                    "label": "Максимум отбираемых кадров",
                    "default": 200,
                    "min": 1,
                    "max": 1000,
                },
            ]
        }

    # ------------------------------------------------------------------
    # Служебные методы
    # ------------------------------------------------------------------
    def _log(self, msg: str) -> None:
        """Выводит сообщение в лог."""
        line = f"[AI_SELECTOR_OPENCV] {msg}"
        print(line, flush=True)
        if self.log_callback is not None:
            try:
                self.log_callback(line)
            except Exception:
                pass

    def get_max_frames(self) -> Optional[int]:
        return self.config.get("max_frames_limit", 200)

    def set_config(self, config: Dict[str, Any]) -> None:
        self.config = config

    def set_video_info(
            self, total_frames: int, width: int, height: int, fps: float
    ) -> None:
        self.total_frames = total_frames
        self.video_width = width
        self.video_height = height
        self.fps = fps

    def set_video_reader(self, reader) -> None:
        self.video_reader = reader

    def set_log_callback(self, callback: Callable[[str], None]) -> None:
        """Устанавливает callback для передачи логов."""
        self.log_callback = callback

    # ------------------------------------------------------------------
    # Загрузка модели
    # ------------------------------------------------------------------
    def _load_model(self) -> None:
        """Загружает YOLOv8n через OpenCV DNN."""
        if self._net is not None:
            return

        if not os.path.exists(self._model_path):
            error_msg = (
                f"ONNX модель не найдена: {self._model_path}\n\n")
            self._log(error_msg)
            raise FileNotFoundError(error_msg)

        self._log(f"Загрузка модели YOLOv8n...")

        # Загружаем модель через OpenCV DNN
        self._net = cv2.dnn.readNetFromONNX(self._model_path)
        self._net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self._net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

        self._log("Модель YOLOv8n (OpenCV DNN) загружена успешно")

    # ------------------------------------------------------------------
    # Декодирование кадра
    # ------------------------------------------------------------------
    def _frame_to_numpy(self, frame_bytes) -> Optional[np.ndarray]:
        """
        Конвертирует сырые байты кадра (RGBA8888) в numpy array (BGR).
        OpenCV работает с BGR форматом.
        """
        try:
            if frame_bytes is None:
                return None

            buf = np.frombuffer(frame_bytes, dtype=np.uint8)
            expected_size = self.video_width * self.video_height * 4
            if buf.size < expected_size:
                return None

            rgba = buf[:expected_size].reshape(
                (self.video_height, self.video_width, 4)
            )
            # Конвертируем RGBA -> BGR (формат OpenCV)
            bgr = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)

            return bgr

        except Exception as e:
            self._log(f"Ошибка декодирования кадра: {e}")
            return None

    # ------------------------------------------------------------------
    # Детекция объектов
    # ------------------------------------------------------------------
    def _detect_objects(
            self, frame_bgr: np.ndarray, conf_threshold: float
    ) -> List[Dict[str, Any]]:

        # Получаем размеры кадра
        h, w = frame_bgr.shape[:2]

        # Создаем blob (4D tensor для OpenCV DNN)
        # YOLOv8 ожидает: [1, 3, 640, 640] с нормализацией [0, 1]
        blob = cv2.dnn.blobFromImage(
            frame_bgr,
            scalefactor=1 / 255.0,
            size=(640, 640),
            swapRB=True,  # BGR -> RGB (YOLO обучена на RGB)
            crop=False
        )

        # Устанавливаем вход сети
        self._net.setInput(blob)

        # Выполняем инференс (прямой проход)
        outputs = self._net.forward()

        # Postprocessing
        # outputs shape: [1, 84, 8400]
        # 84 = 4 (bbox координаты) + 80 (классы)
        # 8400 = количество anchor boxes

        outputs = outputs[0]  # Убираем batch dimension: [84, 8400]
        outputs = outputs.T  # Транспонируем: [8400, 84]

        # Разделяем bounding boxes и scores
        bboxes = outputs[:, :4]  # [8400, 4] - cx, cy, w, h
        scores = outputs[:, 4:]  # [8400, 80] - вероятности классов

        # Для каждого детекта находим максимальную уверенность и класс
        max_scores = np.max(scores, axis=1)  # [8400]
        class_ids = np.argmax(scores, axis=1)  # [8400]

        # Фильтруем по порогу уверенности
        mask = max_scores >= conf_threshold
        bboxes = bboxes[mask]
        scores = max_scores[mask]
        class_ids = class_ids[mask]

        if len(bboxes) == 0:
            return []

        # Преобразуем координаты из нормализованных в пиксели
        # YOLO возвращает: cx, cy, w, h в масштабе 640x640
        # Нужно: x1, y1, x2, y2 в масштабе оригинального изображения
        detections = []
        for i in range(len(bboxes)):
            cx, cy, bw, bh = bboxes[i]

            # Конвертируем из 640x640 в оригинальные координаты
            x1 = int((cx - bw / 2) * w / 640)
            y1 = int((cy - bh / 2) * h / 640)
            x2 = int((cx + bw / 2) * w / 640)
            y2 = int((cy + bh / 2) * h / 640)

            # Ограничиваем в пределах изображения
            x1 = max(0, x1)
            y1 = max(0, y1)
            x2 = min(w, x2)
            y2 = min(h, y2)

            detections.append({
                'x1': x1,
                'y1': y1,
                'x2': x2,
                'y2': y2,
                'confidence': float(scores[i]),
                'class_id': int(class_ids[i])
            })

        # Применяем NMS (Non-Maximum Suppression) для удаления дубликатов
        detections = self._nms(detections, iou_threshold=0.45)

        return detections

    def _nms(self, detections: List[Dict], iou_threshold: float) -> List[Dict]:
        """
        Non-Maximum Suppression — удаляет перекрывающиеся детекты.

        Args:
            detections: Список детекций
            iou_threshold: Порог IoU для удаления дубликатов

        Returns:
            Список детекций после NMS
        """
        if not detections:
            return []

        # Сортируем по уверенности (от большей к меньшей)
        detections = sorted(
            detections,
            key=lambda d: d['confidence'],
            reverse=True
        )

        keep = []
        while detections:
            # Берем детект с максимальной уверенностью
            best = detections.pop(0)
            keep.append(best)

            # Удаляем все детекты, которые сильно пересекаются с best
            remaining = []
            for det in detections:
                if self._iou(best, det) < iou_threshold:
                    remaining.append(det)
            detections = remaining

        return keep

    def _iou(self, det1: Dict, det2: Dict) -> float:
        """
        Вычисляет IoU (Intersection over Union) между двумя детектами.

        IoU = Area(Intersection) / Area(Union)
        """
        # Координаты пересечения
        x1 = max(det1['x1'], det2['x1'])
        y1 = max(det1['y1'], det2['y1'])
        x2 = min(det1['x2'], det2['x2'])
        y2 = min(det1['y2'], det2['y2'])

        # Площадь пересечения
        inter_width = max(0, x2 - x1)
        inter_height = max(0, y2 - y1)
        inter_area = inter_width * inter_height

        # Площади детектов
        area1 = (det1['x2'] - det1['x1']) * (det1['y2'] - det1['y1'])
        area2 = (det2['x2'] - det2['x1']) * (det2['y2'] - det2['y1'])

        # Площадь объединения
        union_area = area1 + area2 - inter_area

        # IoU
        return inter_area / union_area if union_area > 0 else 0.0

    # ------------------------------------------------------------------
    # Поиск классов по запросу
    # ------------------------------------------------------------------
    def _find_matching_classes(self, query: str) -> List[int]:
        """
        Находит индексы классов COCO, соответствующих запросу.
        Поддерживает русский и английский язык.
        """
        query_lower = query.lower().strip()
        matching = []

        # Точное совпадение
        for i, cls in enumerate(self.COCO_CLASSES):
            if cls == query_lower:
                return [i]

        # Частичное совпадение
        for i, cls in enumerate(self.COCO_CLASSES):
            if query_lower in cls or cls in query_lower:
                matching.append(i)

        # Синонимы на русском
        synonyms = {
            'человек': ['person'],
            'люди': ['person'],
            'машина': ['car'],
            'автомобиль': ['car'],
            'авто': ['car'],
            'собака': ['dog'],
            'пёс': ['dog'],
            'кот': ['cat'],
            'кошка': ['cat'],
            'велосипед': ['bicycle'],
            'мотоцикл': ['motorcycle'],
            'автобус': ['bus'],
            'грузовик': ['truck'],
            'птица': ['bird'],
            'лошадь': ['horse'],
        }

        if query_lower in synonyms:
            for syn in synonyms[query_lower]:
                for i, cls in enumerate(self.COCO_CLASSES):
                    if cls == syn and i not in matching:
                        matching.append(i)

        return list(set(matching))

    # ------------------------------------------------------------------
    # Основная логика отбора кадров
    # ------------------------------------------------------------------
    def get_selected_indices(self) -> List[int]:
        """
        Основной метод отбора кадров.
        Возвращает список индексов кадров, содержащих искомые объекты.
        """
        if self.video_reader is None:
            raise RuntimeError("video_reader не установлен")

        # Загружаем модель
        self._load_model()

        # Получаем параметры
        query = (self.config.get("query") or "").strip()
        if not query:
            self._log("Пустой запрос — отбор невозможен")
            return []

        confidence = float(self.config.get("confidence", 0.25))
        max_scan = int(self.config.get("max_scan", 5000))
        max_out = self.get_max_frames() or 200

        # Находим классы для поиска
        class_indices = self._find_matching_classes(query)
        if not class_indices:
            self._log(f"Класс '{query}' не найден в COCO dataset")
            self._log(f"Доступные классы: {', '.join(self.COCO_CLASSES[:20])}...")
            return []

        class_names = [self.COCO_CLASSES[i] for i in class_indices]
        self._log(f"Поиск объектов: {', '.join(class_names)}")

        # Формируем список кадров для проверки
        total = self.total_frames
        if max_scan <= 0 or max_scan >= total:
            step = 1
        else:
            step = max(1, total // max_scan)
        candidates = list(range(0, total, step))
        self._log(f"Проверка {len(candidates)} кадров (шаг {step})...")

        # Обрабатываем кадры
        scored: List[tuple] = []
        t0 = time.time()
        processed = 0

        for idx in candidates:
            frame = self.video_reader.get_frame(idx)
            if frame is None:
                continue

            frame_bgr = self._frame_to_numpy(frame)
            if frame_bgr is None:
                continue

            try:
                # Детектируем объекты
                detections = self._detect_objects(frame_bgr, confidence)

                # Фильтруем по нужным классам
                matching_dets = [
                    d for d in detections
                    if d['class_id'] in class_indices
                ]

                # Если найдены объекты, добавляем в список
                if matching_dets:
                    # Score = количество объектов * максимальная уверенность
                    num_objects = len(matching_dets)
                    max_conf = max(d['confidence'] for d in matching_dets)
                    score = num_objects * max_conf
                    scored.append((score, idx))

            except Exception as e:
                self._log(f"Ошибка детекции на кадре {idx}: {e}")
                continue

            processed += 1
            if processed % 500 == 0:
                elapsed = time.time() - t0
                self._log(
                    f"Обработано {processed}/{len(candidates)} "
                    f"кадров ({elapsed:.1f}s)"
                )

        # Сортируем по score (убывание)
        scored.sort(key=lambda x: x[0], reverse=True)
        selected = [idx for _, idx in scored[:max_out]]

        elapsed = time.time() - t0
        self._log(
            f"Найдено {len(scored)} кадров с объектами, "
            f"выбрано {len(selected)} (время: {elapsed:.1f}s)"
        )

        return selected


plugin = AISearchSelectorPlugin()