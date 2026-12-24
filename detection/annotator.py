"""OpenCV HUD overlay for bounding boxes, pothole counts, GPS, and IMU telemetry."""

from typing import List
import cv2
import numpy as np

from detection.detector import DetectionBox
from sensors.base import TelemetrySnapshot


class FrameAnnotator:
    """Draws bounding boxes, track IDs, and side-by-side GPS/IMU telemetry on frames."""

    def annotate(
        self,
        frame: np.ndarray,
        detections: List[DetectionBox],
        total_unique: int,
        telemetry: TelemetrySnapshot,
        fps: float = 0.0,
        mock_detector: bool = False,
    ) -> np.ndarray:
        out = frame.copy()
        h, w = out.shape[:2]

        # Draw bounding boxes & track IDs
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            color = (0, 60, 255)  # Red-orange highlight
            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
            label = f"ID#{det.track_id} {det.class_name} {det.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            cv2.rectangle(out, (x1, max(0, y1 - th - 8)), (x1 + tw + 6, y1), color, -1)
            cv2.putText(
                out,
                label,
                (x1 + 3, max(15, y1 - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        # Semi-transparent top telemetry banner (blend ROI slice only for RPi5 speed)
        banner_h = min(84, h)
        if banner_h > 0:
            roi = out[:banner_h, :]
            bg = np.full_like(roi, (18, 22, 28), dtype=np.uint8)
            cv2.addWeighted(bg, 0.72, roi, 0.28, 0, dst=roi)

        gps = telemetry.gps
        imu = telemetry.imu

        line1 = (
            f"RTQI_SW | Unique Potholes: {total_unique} | Frame: {len(detections)} | "
            f"FPS: {fps:.1f}" + (" [NO WEIGHTS - DRY RUN]" if mock_detector else "")
        )
        line2 = (
            f"GPS ({gps.source}): {gps.latitude:.6f}, {gps.longitude:.6f} | "
            f"Speed: {gps.speed_kmh:.1f} km/h | Sats: {gps.satellites}"
        )
        line3 = (
            f"IMU ({imu.source}): Ax={imu.accel_x:+.2f} Ay={imu.accel_y:+.2f} Az={imu.accel_z:+.2f} m/s^2 | "
            f"Impact: {imu.impact_g:.2f} G | UTC: {telemetry.timestamp_utc[:19]}"
        )

        cv2.putText(out, line1, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 230, 118), 2, cv2.LINE_AA)
        cv2.putText(out, line2, (12, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (235, 240, 245), 1, cv2.LINE_AA)
        cv2.putText(out, line3, (12, 74), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (180, 220, 255), 1, cv2.LINE_AA)
        return out
