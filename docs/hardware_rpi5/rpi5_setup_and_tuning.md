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

## 3. Export YOLOv12 to NCNN / ONNX for Edge Speed
PyTorch `.pt` inference on ARM CPUs is slower than NCNN/ONNX. Export on PC or RPi5:
```bash
yolo export model=data/models/yolov12n_pothole.pt format=ncnn imgsz=416
```
Update `config/settings.yaml` for RPi5 production:
```yaml
app:
  device_name: "rpi5-unit-01"
  headless: true
camera:
  source: "picamera2"   # Or 0 for USB camera
  width: 1280
  height: 720
detector:
  model_path: "data/models/yolov12n_pothole_ncnn_model"
  backend: "ncnn"
  imgsz: 416
```

## 4. Thermal & Storage Protections
- `SystemWatchdog` reads `/sys/class/thermal/thermal_zone0/temp` every 2 seconds.
- Above `75.0°C` (`rpi_temp_warn_c`), a thermal warning is flagged.
- Above `80.0°C` (`rpi_temp_throttle_c`), `InferenceWorker` skips frames according to `throttle_frame_skip` to prevent hard OS throttling.
- Below `500 MB` free disk (`min_free_disk_mb`), `StorageWorker` pauses JPEG writes to protect the OS partition.

## 5. Auto-Start on Boot (`systemd`)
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
