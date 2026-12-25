# Deployment & Testing Guide

![RTQI_SW Overview](../../html-doc/assets/rtqi_hero.jpg)

This page consolidates the **RTQI_SW** model deployment workflow (`YOLO11n` `.pt` → `NCNN`/`ONNX`), USB camera optimizations, launcher scripts (`rtqi.bat` / `rtqi.sh`), runtime logging, and verified test results for **Windows 10** (development) and **Raspberry Pi 5** (production).

---

## 1. Model Deployment Strategy (Master `.pt` → Exported Artifacts)

**Recommended rule:** Always keep `data/models/yolo11n_pothole.pt` as your master weights (training output / backup). Never rely on an exported NCNN folder as your only copy, and never run raw PyTorch `.pt` on the Raspberry Pi 5 in production.

```mermaid
flowchart LR
    PT["Master Weights\nyolo11n_pothole.pt"] --> EXP["scripts/export_model.py\n(--imgsz 416)"]
    EXP -->|"--format ncnn"| NCNN["yolo11n_pothole_ncnn_model/\n(Raspberry Pi 5 ARM)"]
    EXP -->|"--format onnx"| ONNX["yolo11n_pothole.onnx\n(Windows / x86 CPU)"]
    NCNN --> AUTO["PotholeDetector\nbackend: 'auto'"]
    ONNX --> AUTO
    PT -->|"CUDA GPU / Fallback"| AUTO
    AUTO --> RUN["Live RTQIPipeline\n+ ByteTrack + HUD"]
```

### Smart Auto-Resolution (`backend: "auto"`)
`detection/detector.py` (`resolve_model_path()`) automatically selects the fastest artifact available alongside `yolo11n_pothole.pt`:

| Platform / Device | Priority Order |
| :--- | :--- |
| **ARM / Raspberry Pi 5** (`aarch64`, CPU) | `_ncnn_model/` → `.onnx` → `.pt` |
| **x86 / Windows CPU** (no CUDA) | `.onnx` → `.pt` → `_ncnn_model/` |
| **CUDA GPU** | `.pt` → `.onnx` → `_ncnn_model/` |

- Setting an explicit `backend` (`"ncnn"`, `"onnx"`, or `"pytorch"`) always overrides auto-selection.
- If no weights exist on disk and `fallback_to_mock_if_missing: true`, `PotholeDetector` safely enters dry-run mode (`0` detections) so capture, sensors, UI, and logging can still be tested.

### Exporting from Master `.pt` (`scripts/export_model.py`)
```bash
# Export for Raspberry Pi 5 (ARM Cortex-A76)
python scripts/export_model.py --format ncnn --imgsz 416

# Export for Windows / x86 CPU
python scripts/export_model.py --format onnx --imgsz 416

# Optional: custom weights or smaller 320 input size for max FPS
python scripts/export_model.py --model data/models/yolo11n_pothole.pt --format ncnn --imgsz 320
```

> [!IMPORTANT]
> NCNN/ONNX exports bake in the static `imgsz`. Always match `detector.imgsz` in your YAML config to the size passed during export.

### Configuration Profiles
| Profile | Use Case | Key Defaults |
| :--- | :--- | :--- |
| `config/settings.yaml` | Windows 10 dev & auto-detect | `backend: "auto"`, `model_path: "data/models/yolo11n_pothole.pt"`, `imgsz: 416`, `camera: 640×480` |
| `config/settings.rpi5.yaml` | RPi5 headless production | `headless: true`, `backend: "ncnn"`, `model_path: "data/models/yolo11n_pothole_ncnn_model"`, `imgsz: 416` |

---

## 2. YOLO11n Benchmark & USB Camera Tuning

### Measured CPU Benchmark (`YOLO11n`, PyTorch FP32)
Measured on the Windows dev host (`Python 3.13.2`, `torch 2.11.0+cpu`, `ultralytics 8.4.41`, `640×480` input, 3 warmup + 15 timed frames):

```mermaid
xychart-beta
    title "YOLO11n CPU Throughput (FPS) & Latency (ms) — 416 vs 320"
    x-axis ["imgsz=416 (Selected)", "imgsz=320 (Max FPS)"]
    y-axis "FPS" 0 --> 25
    bar [15.6, 19.4]
```

| `imgsz` | Latency | Throughput | Pixels | Decision |
| :--- | :--- | :--- | :--- | :--- |
| **`416` (selected)** | **64.1 ms/frame** | **15.6 FPS** | **173,056** (+69%) | Best balance of recall, ByteTrack stability, and speed |
| `320` | 51.6 ms/frame | 19.4 FPS | 102,400 | Faster by 12.5 ms (+3.8 FPS), less detail for small potholes |

### USB Camera & Tracker Optimizations
- **Capture resolution**: `640×480` @ `30 FPS` lowers USB bandwidth and resize cost for `imgsz=416`.
- **Single-frame driver buffer**: `cv2.CAP_PROP_BUFFERSIZE` is set to `1` in `core/pipeline.py` to avoid stale frames.
- **Windows low-latency backend**: Integer USB camera indices try `cv2.CAP_DSHOW` first, falling back to OpenCV's default backend if unavailable.
- **Aligned thresholds**: `conf_threshold: 0.35`, `iou_threshold: 0.45`, and `config/bytetrack.yaml` (`track_high_thresh: 0.40`, `new_track_thresh: 0.45`).

---

## 3. Start / Stop / Restart Scripts & Runtime Logging

Two launcher scripts sit at the project root for easy operation and basic runtime logging:

```mermaid
flowchart LR
    CMD["rtqi.bat / rtqi.sh\nstart | status | restart | stop"] --> PID["results/logs/rtqi.pid\n(Tracks active PID)"]
    CMD --> MAIN["main.py\n(GUI or --headless)"]
    CMD --> RLOG["results/logs/runtime.log\n(START / STOP / RESTART)"]
    MAIN --> OUT["stdout.log & stderr.log\n(Windows) / runtime.log (RPi5)"]
    MAIN --> APP["results/logs/rtqi.log\n(Rotating App Log)"]
```

### Windows (`rtqi.bat`)
```bat
rtqi.bat start              :: Starts GUI mode (default) using config\settings.yaml
rtqi.bat start headless     :: Starts headless CLI mode
rtqi.bat status             :: Shows whether running + PID + log path
rtqi.bat restart            :: Stops, waits 2s, and starts again
rtqi.bat stop               :: Gracefully stops the tracked process
```
You can optionally pass a config path as the 3rd argument: `rtqi.bat start headless config\settings.yaml`.

### Linux / Raspberry Pi 5 (`rtqi.sh`)
```bash
chmod +x rtqi.sh            # One-time setup on Linux / RPi5
./rtqi.sh start             # Starts headless mode (default) using config/settings.rpi5.yaml
./rtqi.sh start gui         # Starts GUI mode using config/settings.yaml
./rtqi.sh status            # Shows whether running + PID + log path
./rtqi.sh restart           # Stops, waits 2s, and starts again
./rtqi.sh stop              # Sends SIGTERM (falls back to SIGKILL if needed)
```
Pass a custom config as the 3rd argument if needed: `./rtqi.sh start headless config/settings.yaml`.

### Runtime Logs & PID Tracking
- **`results/logs/runtime.log`**: Records timestamped `START`, `STOP`, `RESTART`, `STATUS` events, active Python executable, config path, and PID (plus redirected stdout/stderr on Linux/RPi5).
- **`results/logs/stdout.log` & `results/logs/stderr.log`** (`rtqi.bat` on Windows): Captures redirected stdout/stderr from the launched `main.py` process.
- **`results/logs/rtqi.pid`**: Tracks the active process ID so `stop` / `restart` / `status` manage the exact launched instance.
- **`results/logs/rtqi.log`** (app rotating log): Structured Python logs (`rtqi.pipeline`, `rtqi.detector`, sensors, watchdog).

> [!TIP]
> On Windows or Linux, if `venv/` or `.venv/` exists in the project root, the launcher script automatically uses its Python interpreter before falling back to system `python` / `python3`.

---

## 4. Verification & Test Results

Last verified on **2026-12-25** (`Windows 10/11`, `Python 3.13.2`, `torch 2.11.0+cpu`, `ultralytics 8.4.41`):

### Automated Unit Suite (`pytest`)
```bash
python -m pytest tests/ -v
```

```mermaid
xychart-beta
    title "Automated pytest Suite Breakdown (23/23 Passing)"
    x-axis ["detector_res", "dedup", "pipeline", "sensors", "storage", "version"]
    y-axis "Tests Passed" 0 --> 8
    bar [6, 5, 3, 3, 3, 3]
```

- **Result**: **23 passed**, 0 failed (`3.51s`)
- **Coverage highlights**:
  - `tests/test_deduplication.py` (5 tests): unique counting, multi-pothole frames, flicker filter, TTL eviction, ordering.
  - `tests/test_detector_resolution.py` (6 tests): ARM → NCNN, x86 CPU → ONNX, CUDA → `.pt`, fallback to `.pt`, explicit backend override, dry-run & `FileNotFoundError`.
  - `tests/test_pipeline_perf.py` (3 tests): drop-oldest bounded queue, CSV/PDF reports, multipage PDF.
  - `tests/test_sensors.py` (3 tests): static/mock GPS & IMU, YAML loading.
  - `tests/test_storage.py` (3 tests): SQLite insert, batch insert, area filter, image evidence writer.
  - `tests/test_version.py` (3 tests): `VERSION` sync, package versions, session version auditing.

### Live USB Camera Smoke Test (3.5s)
- Config loaded cleanly for both `config/settings.yaml` (`backend=auto`) and `config/settings.rpi5.yaml` (`backend=ncnn`).
- Detector safely entered dry-run mode (`mock_mode=True`) with no `.pt` weights present.
- Camera index `0` opened via `CAP_DSHOW` at `640×480`, SQLite session `session_id=1` created, **12 frames** received (**9.8 FPS** including startup), clean shutdown (`Unique potholes=0`).

### Export Helper Check
- `python scripts/export_model.py --format ncnn --imgsz 416` cleanly exited with code `1` and an actionable error when `data/models/yolo11n_pothole.pt` was not yet placed.

---

## 5. Pre-Deployment Checklist

![Raspberry Pi 5 Rig](../../html-doc/assets/rpi5_rig.jpg)

1. [ ] Place trained pothole weights at `data/models/yolo11n_pothole.pt` (verify `target_classes: ["pothole"]` matches the model's class label).
2. [ ] Export deployment artifact:
   - RPi5: `python scripts/export_model.py --format ncnn --imgsz 416`
   - Windows/x86 CPU: `python scripts/export_model.py --format onnx --imgsz 416`
3. [ ] Verify `config/settings.yaml` (or `config/settings.rpi5.yaml`):
   - `camera.source` (`0` for USB camera, `"picamera2"` for RPi5 CSI)
   - `sensors.gps.mode` and `sensors.imu.mode`
   - `detector.imgsz` matches export size
4. [ ] Run `python -m pytest tests/ -v` and confirm all tests pass.
5. [ ] Start with `rtqi.bat start` (Windows) or `./rtqi.sh start` (RPi5), then check `./rtqi.sh status` and `results/logs/runtime.log`.
6. [ ] Confirm active cooler is running on RPi5 and free disk > `500 MB` (`safety.min_free_disk_mb`).

---

## 6. Troubleshooting & Quick Recovery

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `[NO WEIGHTS - DRY RUN]` in HUD / log | `yolo11n_pothole.pt` (or exported artifact) missing from `data/models/` | Copy trained `.pt` into `data/models/` and re-run `scripts/export_model.py` |
| Camera opens slowly or lags | Wrong backend or driver buffer queue | Ensure `core/pipeline.py` uses `CAP_DSHOW` (Windows) and `CAP_PROP_BUFFERSIZE=1`; check USB port bandwidth |
| Lower FPS than expected on CPU | Running PyTorch `.pt` instead of ONNX/NCNN | Export with `scripts/export_model.py --format onnx` (x86) or `ncnn` (RPi5) |
| `rtqi.bat stop` / `./rtqi.sh stop` says not running | Stale PID file or app exited earlier | Check `results/logs/runtime.log` for exit errors; delete stale `results/logs/rtqi.pid` if needed |
| Thermal frame-skip triggered on RPi5 | SoC temp ≥ `80.0°C` | Verify active cooler fan, ventilation, and consider `imgsz: 320` |
| Rollback to PyTorch `.pt` | Exported artifact mismatch | Set `backend: "pytorch"` and `model_path: "data/models/yolo11n_pothole.pt"` in `config/settings.yaml`, then restart |
