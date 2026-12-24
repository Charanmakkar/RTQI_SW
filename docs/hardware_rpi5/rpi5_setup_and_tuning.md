# Raspberry Pi 5 Setup & Performance Tuning

## 1. OS & Dependencies
```bash
sudo apt update && sudo apt install -y python3-venv python3-opencv python3-picamera2 i2c-tools
python3 -m venv venv --system-site-packages
source venv/bin/activate
pip install -r requirements-rpi5.txt
```

## 2. Enable I2C & UART (for IMU & GPS)
```bash
sudo raspi-config  # Interface Options -> Enable I2C and Serial Port (disable login shell, enable hardware)
```

## 3. Export YOLOv12 to NCNN / ONNX for High FPS
```bash
yolo export model=data/models/yolov12n_pothole.pt format=ncnn imgsz=416
```
Update `config/settings.yaml`:
- `detector.model_path: "data/models/yolov12n_pothole_ncnn_model"`
- `detector.backend: "ncnn"`
- `detector.imgsz: 416`
- `app.device_name: "rpi5-unit-01"`
