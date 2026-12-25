# Raspberry Pi 5 Setup & Performance Tuning

## 1. OS & System Dependencies
Use **Raspberry Pi OS (64-bit Bookworm)** with active cooling recommended.

```bash
sudo apt update && sudo apt install -y python3-venv python3-opencv python3-picamera2 i2c-tools
python3 -m venv venv --system-site-packages
source venv/bin/activate
pip install -r requirements-rpi5.txt
```

> [!NOTE]
> `--system-site-packages` allows the virtual environment to access `apt`-installed `python3-picamera2` cleanly.

## 2. Enable Hardware Interfaces (I2C & UART)
```bash
sudo raspi-config
```
Navigate to **Interface Options**:
- Enable **I2C** (for MPU6050 / MPU9250 IMU).
- Enable **Serial Port**: disable login shell over serial, enable serial port hardware (for UART GPS).

## 3. YOLO11n Resolution Benchmark & USB Camera Tuning

### Measured CPU Benchmark (`YOLO11n`, PyTorch FP32)
Measured on the Windows development host (`Python 3.13.2`, `torch 2.11.0+cpu`, `ultralytics 8.4.41`, `640×480` input, 3 warmup + 15 timed frames):

| `imgsz` | Latency | Throughput | Input Pixels | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **`416` (default)** | **64.1 ms/frame** | **15.6 FPS** | **173,056** (+69%) | Best balance of recall, bounding-box stability, and speed for potholes |
| `320` | 51.6 ms/frame | 19.4 FPS | 102,400 | Maximum FPS option (+3.8 FPS) with reduced detail for small/distant potholes |

**Why `416` was selected:** `416` is only **12.5 ms** slower per frame than `320` on CPU while preserving **69% more pixel detail**, improving detection of small, low-contrast road defects and keeping ByteTrack IDs steadier. Switch `detector.imgsz` to `320` if you need maximum FPS on constrained hardware.

### USB Camera Optimizations (`core/pipeline.py`, `config/settings.yaml`)
- **Capture resolution**: `640×480` @ `30 FPS` reduces USB bandwidth and resize overhead when feeding `imgsz=416`.
- **Low-latency capture**: `cv2.CAP_PROP_BUFFERSIZE` is set to `1` to prevent stale queued frames.
- **Windows backend**: Integer USB camera indices try `cv2.CAP_DSHOW` first for faster startup and lower latency, falling back to OpenCV's default backend if unavailable.
- **Aligned detection/tracking thresholds**: `conf_threshold: 0.35`, `iou_threshold: 0.45`, and `config/bytetrack.yaml` (`track_high_thresh: 0.40`, `new_track_thresh: 0.45`) improve recall at `416`/`320` without losing tracks.

## 4. Export YOLO11n to NCNN / ONNX for Edge Speed
Keep `data/models/yolo11n_pothole.pt` as your master weights, and export deployment artifacts using `scripts/export_model.py`:
```bash
# NCNN (recommended for Raspberry Pi 5 ARM Cortex-A76)
python scripts/export_model.py --format ncnn --imgsz 416

# ONNX (fast cross-platform x86 CPU inference)
python scripts/export_model.py --format onnx --imgsz 416
```
With `backend: "auto"` in `config/settings.yaml`, `PotholeDetector` automatically selects:
- **ARM / RPi5**: `_ncnn_model` → `.onnx` → `.pt`
- **x86 / Windows CPU**: `.onnx` → `.pt` → `_ncnn_model`
- **CUDA GPU**: `.pt` → `.onnx` → `_ncnn_model`

For headless Raspberry Pi 5 production (explicit NCNN), run with the dedicated profile:
```bash
python main.py --headless --config config/settings.rpi5.yaml
```

## 5. Thermal & Storage Protections
- `SystemWatchdog` reads `/sys/class/thermal/thermal_zone0/temp` every 2 seconds.
- Above `75.0°C` (`rpi_temp_warn_c`), a thermal warning is flagged.
- Above `80.0°C` (`rpi_temp_throttle_c`), `InferenceWorker` skips frames according to `throttle_frame_skip` to prevent hard OS throttling.
- Below `500 MB` free disk (`min_free_disk_mb`), `StorageWorker` pauses JPEG writes to protect the OS partition.

## 6. Auto-Start on Boot (`systemd`)
Create `/etc/systemd/system/rtqi.service`:
```ini
[Unit]
Description=RTQI_SW Pothole Detection Service
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/RTQI_SW
ExecStart=/home/pi/RTQI_SW/venv/bin/python main.py --headless
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable with `sudo systemctl enable --now rtqi.service`.
