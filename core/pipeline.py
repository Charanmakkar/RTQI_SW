"""Multi-threaded zero-delay pipeline orchestrator for RTQI_SW."""

from dataclasses import dataclass
import logging
import queue
import sys
import threading
import time
from typing import Callable, Optional
import cv2
import numpy as np

from core.config_loader import Settings
from core.watchdog import HealthStatus, SystemWatchdog
from detection.annotator import FrameAnnotator
from detection.detector import DetectionBox, PotholeDetector
from detection.tracker import PotholeDeduplicator
from sensors.base import SensorManager, TelemetrySnapshot
from sensors.mock_sensors import build_sensor_providers
from storage.database import DatabaseManager, PotholeEventRecord
from storage.image_writer import ImageEvidenceWriter

logger = logging.getLogger("rtqi.pipeline")


@dataclass
class StorageTask:
    session_id: int
    detections: list[DetectionBox]
    telemetry: TelemetrySnapshot
    annotated_frame: np.ndarray
    raw_frame: Optional[np.ndarray]


@dataclass
class LiveFramePacket:
    frame: np.ndarray
    telemetry: TelemetrySnapshot
    unique_count: int
    frame_detections: int
    fps: float
    health: Optional[HealthStatus]


def _put_drop_oldest(q: queue.Queue, item: object) -> None:
    """Push item into a bounded queue, dropping the oldest entry if full."""
    try:
        q.put_nowait(item)
    except queue.Full:
        try:
            q.get_nowait()
        except queue.Empty:
            pass
        try:
            q.put_nowait(item)
        except queue.Full:
            pass


class RTQIPipeline:
    """Coordinates parallel camera capture, sensor polling, YOLO11n inference, and async storage."""

    def __init__(
        self,
        settings: Settings,
        db: Optional[DatabaseManager] = None,
        on_frame: Optional[Callable[[LiveFramePacket], None]] = None,
    ) -> None:
        self._cfg = settings
        self._db = db or DatabaseManager(settings.storage.db_path)
        self._owns_db = db is None
        self._on_frame = on_frame

        self._capture_q: queue.Queue = queue.Queue(maxsize=max(1, settings.safety.queue_max_frames))
        self._storage_q: queue.Queue = queue.Queue(maxsize=max(16, settings.safety.storage_queue_max))
        self._stop_event = threading.Event()

        gps_provider, imu_provider = build_sensor_providers(settings.sensors)
        self._sensors = SensorManager(settings.sensors, gps_provider, imu_provider)
        self._detector = PotholeDetector(settings.detector, settings.tracker)
        self._dedup = PotholeDeduplicator(settings.tracker)
        self._annotator = FrameAnnotator()
        self._writer = ImageEvidenceWriter(settings.storage)
        self._watchdog = SystemWatchdog(settings.safety, settings.storage.results_dir)

        self._session_id: Optional[int] = None
        self._threads: list[threading.Thread] = []
        self._latest_health: Optional[HealthStatus] = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def database(self) -> DatabaseManager:
        return self._db

    def start(self) -> None:
        if self._running:
            return
        self._stop_event.clear()
        self._dedup.reset()
        self._detector.reset_tracker()
        self._session_id = self._db.create_session(
            device_name=self._cfg.app.device_name,
            gps_mode=self._cfg.sensors.gps.mode,
            imu_mode=self._cfg.sensors.imu.mode,
            app_version=self._cfg.app.version,
        )
        self._sensors.start()

        self._capture_thread = threading.Thread(target=self._capture_loop, name="CaptureWorker", daemon=True)
        self._inference_thread = threading.Thread(target=self._inference_loop, name="InferenceWorker", daemon=True)
        self._storage_thread = threading.Thread(target=self._storage_loop, name="StorageWorker", daemon=True)
        self._threads = [self._capture_thread, self._inference_thread, self._storage_thread]
        for t in self._threads:
            t.start()
        self._running = True
        logger.info("RTQIPipeline started (session_id=%s)", self._session_id)

    def stop(self) -> None:
        if not self._running:
            return
        self._stop_event.set()
        # Wait for producers first so storage finishes draining every confirmed event
        for t in (getattr(self, "_capture_thread", None), getattr(self, "_inference_thread", None)):
            if t and t.is_alive():
                t.join(timeout=3.0)
        storage_t = getattr(self, "_storage_thread", None)
        if storage_t and storage_t.is_alive():
            storage_t.join(timeout=5.0)
        self._sensors.stop()
        if self._session_id is not None:
            self._db.end_session(self._session_id, self._dedup.total_unique_count)
        if self._owns_db:
            self._db.close()
        self._running = False
        logger.info("RTQIPipeline stopped. Unique potholes=%d", self._dedup.total_unique_count)

    def _open_picamera2(self):
        try:
            from picamera2 import Picamera2  # type: ignore

            picam = Picamera2()
            cfg = picam.create_video_configuration(
                main={"size": (self._cfg.camera.width, self._cfg.camera.height), "format": "RGB888"}
            )
            picam.configure(cfg)
            picam.start()
            logger.info("Opened Raspberry Pi Camera via Picamera2")
            return picam
        except Exception as exc:
            logger.error("Picamera2 unavailable (%s)", exc)
            return None

    def _open_capture(self) -> Optional[cv2.VideoCapture]:
        src = self._cfg.camera.source
        cap: Optional[cv2.VideoCapture] = None
        if isinstance(src, int) and sys.platform == "win32":
            cap = cv2.VideoCapture(src, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = None
        if cap is None:
            cap = cv2.VideoCapture(src)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._cfg.camera.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._cfg.camera.height)
            cap.set(cv2.CAP_PROP_FPS, self._cfg.camera.target_fps)
            return cap
        return None

    def _capture_loop(self) -> None:
        use_picam = str(self._cfg.camera.source).lower() == "picamera2"
        picam = self._open_picamera2() if use_picam else None
        cap = None if use_picam else self._open_capture()
        is_file = (
            not use_picam
            and isinstance(self._cfg.camera.source, str)
            and not str(self._cfg.camera.source).startswith("rtsp")
        )

        while not self._stop_event.is_set():
            if use_picam:
                if picam is None:
                    logger.warning("Picamera2 unavailable; retrying in %.1fs...", self._cfg.camera.reconnect_delay_sec)
                    time.sleep(self._cfg.camera.reconnect_delay_sec)
                    picam = self._open_picamera2()
                    continue
                try:
                    rgb = picam.capture_array()
                    frame = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
                    _put_drop_oldest(self._capture_q, frame)
                except Exception as exc:
                    logger.warning("Picamera2 read failed (%s); reconnecting.", exc)
                    try:
                        picam.stop()
                    except Exception:
                        pass
                    picam = None
                continue

            if cap is None or not cap.isOpened():
                logger.warning("Camera unavailable; retrying in %.1fs...", self._cfg.camera.reconnect_delay_sec)
                time.sleep(self._cfg.camera.reconnect_delay_sec)
                cap = self._open_capture()
                continue

            ok, frame = cap.read()
            if not ok or frame is None:
                if is_file and self._cfg.camera.loop_video_file:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                cap.release()
                cap = None
                continue

            _put_drop_oldest(self._capture_q, frame)
            if is_file:
                time.sleep(1.0 / max(1, self._cfg.camera.target_fps))

        if cap is not None:
            cap.release()
        if picam is not None:
            try:
                picam.stop()
            except Exception:
                pass

    def _inference_loop(self) -> None:
        frame_idx = 0
        last_health_check = 0.0
        fps_timer = time.perf_counter()
        fps_frames = 0
        current_fps = 0.0

        while not self._stop_event.is_set():
            try:
                frame = self._capture_q.get(timeout=0.2)
            except queue.Empty:
                continue

            now = time.perf_counter()
            if now - last_health_check >= 2.0:
                self._latest_health = self._watchdog.check()
                last_health_check = now

            frame_idx += 1
            if (
                self._latest_health
                and self._latest_health.thermal_throttle
                and (frame_idx % max(2, self._cfg.safety.throttle_frame_skip) != 0)
            ):
                continue

            telemetry = self._sensors.get_latest()
            detections = self._detector.detect_and_track(frame)
            newly_confirmed = self._dedup.update(detections)

            fps_frames += 1
            elapsed = now - fps_timer
            if elapsed >= 0.5:
                current_fps = fps_frames / elapsed
                fps_frames = 0
                fps_timer = now

            annotated = self._annotator.annotate(
                frame=frame,
                detections=detections,
                total_unique=self._dedup.total_unique_count,
                telemetry=telemetry,
                fps=current_fps,
                mock_detector=self._detector.is_mock_mode,
            )

            # Enqueue newly confirmed unique potholes as ONE batch per frame (avoids duplicate JPEGs)
            if newly_confirmed and self._session_id is not None:
                disk_low = self._latest_health.disk_low if self._latest_health else False
                if not disk_low:
                    raw_copy = frame.copy() if self._cfg.storage.save_raw_alongside else None
                    task = StorageTask(
                        session_id=self._session_id,
                        detections=newly_confirmed,
                        telemetry=telemetry,
                        annotated_frame=annotated.copy(),
                        raw_frame=raw_copy,
                    )
                    try:
                        self._storage_q.put_nowait(task)
                    except queue.Full:
                        ids_str = ",".join(str(d.track_id) for d in newly_confirmed)
                        logger.warning("Storage queue full; dropping evidence batch for track_ids=[%s]", ids_str)

            if self._on_frame is not None:
                packet = LiveFramePacket(
                    frame=annotated,
                    telemetry=telemetry,
                    unique_count=self._dedup.total_unique_count,
                    frame_detections=len(detections),
                    fps=current_fps,
                    health=self._latest_health,
                )
                self._on_frame(packet)

    def _storage_loop(self) -> None:
        while not self._stop_event.is_set() or not self._storage_q.empty():
            try:
                task: StorageTask = self._storage_q.get(timeout=0.2)
            except queue.Empty:
                continue

            try:
                primary_tid = task.detections[0].track_id
                img_path = self._writer.save_evidence(
                    annotated_frame=task.annotated_frame,
                    raw_frame=task.raw_frame,
                    session_id=task.session_id,
                    track_id=primary_tid,
                )
                imu = task.telemetry.imu
                gps = task.telemetry.gps
                bump_bonus = max(0.0, imu.impact_g - 1.0) * 0.5

                records = [
                    PotholeEventRecord(
                        session_id=task.session_id,
                        track_id=det.track_id,
                        timestamp_utc=task.telemetry.timestamp_utc,
                        latitude=gps.latitude,
                        longitude=gps.longitude,
                        speed_kmh=gps.speed_kmh,
                        accel_x=imu.accel_x,
                        accel_y=imu.accel_y,
                        accel_z=imu.accel_z,
                        gyro_x=imu.gyro_x,
                        gyro_y=imu.gyro_y,
                        gyro_z=imu.gyro_z,
                        impact_g=imu.impact_g,
                        confidence=det.confidence,
                        bbox_x1=det.bbox[0],
                        bbox_y1=det.bbox[1],
                        bbox_x2=det.bbox[2],
                        bbox_y2=det.bbox[3],
                        severity_score=round(min(1.0, det.confidence * 0.7 + bump_bonus), 3),
                        image_path=img_path,
                    )
                    for det in task.detections
                ]
                self._db.insert_events_batch(records)
            except Exception as exc:
                logger.error("Failed to persist pothole event batch: %s", exc)
