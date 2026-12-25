# RTQI_SW — System Architecture

## 1. Parallel Producer-Consumer Design
To guarantee zero-delay live video display and protect Raspberry Pi 5 CPU/memory:
1. **CaptureWorker (`core/pipeline.py`)**: Reads frames from USB/CSI camera or video file into a bounded `queue.Queue(maxsize=2)` using a **drop-oldest** policy. Inference always receives the freshest frame.
2. **SensorWorker (`sensors/base.py`)**: Polls GPS and 6/9-axis IMU at `poll_rate_hz` (default 10 Hz) and updates a lock-protected `TelemetrySnapshot`.
3. **InferenceWorker (`core/pipeline.py`)**: Pulls the latest frame, runs `YOLO11n + ByteTrack`, passes detections through `PotholeDeduplicator`, burns the telemetry HUD onto the frame, emits a `LiveFramePacket` to the GUI, and pushes **only newly confirmed unique potholes** to `StorageWorker`.
4. **StorageWorker (`core/pipeline.py`)**: Saves JPEG evidence to `results/images/YYYY-MM-DD/` and inserts rows into local SQLite (`data/rtqi.db`) in **WAL mode**.
5. **SystemWatchdog (`core/watchdog.py`)**: Monitors CPU, RAM, free disk space, and RPi5 SoC temperature (`/sys/class/thermal/thermal_zone0/temp`), enabling adaptive frame-skip if thermal throttling is approached.
