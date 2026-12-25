"""Export the master YOLO11n .pt model to NCNN (RPi5) or ONNX (x86 CPU).

Best practice: keep ``data/models/yolo11n_pothole.pt`` as the master model and
export deployment artifacts for each target device. ``PotholeDetector`` with
``backend: "auto"`` will automatically pick up the exported artifact.

Examples:
    python scripts/export_model.py --format ncnn
    python scripts/export_model.py --format onnx --imgsz 416
    python scripts/export_model.py --model data/models/yolo11n_pothole.pt --format ncnn --imgsz 320
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Ensure project root is importable when executed directly as `python scripts/export_model.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config_loader import load_settings  # noqa: E402


def parse_args() -> argparse.Namespace:
    settings = load_settings(PROJECT_ROOT / "config" / "settings.yaml")
    parser = argparse.ArgumentParser(
        description="Export master YOLO11n .pt weights to NCNN or ONNX for deployment."
    )
    parser.add_argument(
        "--model",
        default=settings.detector.model_path,
        help=f"Path to master .pt weights (default: {settings.detector.model_path})",
    )
    parser.add_argument(
        "--format",
        choices=("ncnn", "onnx"),
        default="ncnn",
        help="Target export format (default: ncnn for Raspberry Pi 5)",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=settings.detector.imgsz,
        help=f"Static export image size (default: {settings.detector.imgsz})",
    )
    parser.add_argument(
        "--half",
        action="store_true",
        help="Export with FP16 half precision where supported (e.g. NCNN on ARM)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    model_path = Path(args.model)
    if not model_path.is_absolute():
        model_path = PROJECT_ROOT / model_path

    if not model_path.exists():
        print(
            f"[ERROR] Master weights not found: {model_path}\n"
            "Place your pothole-trained YOLO11n weights (.pt) at that path before exporting.",
            file=sys.stderr,
        )
        return 1

    if model_path.suffix.lower() != ".pt":
        print(
            f"[ERROR] Expected a master PyTorch .pt file, got: {model_path.name}",
            file=sys.stderr,
        )
        return 1

    from ultralytics import YOLO  # type: ignore

    print(
        f"Exporting {model_path} -> format={args.format}, imgsz={args.imgsz}, half={args.half}..."
    )
    model = YOLO(str(model_path), task="detect")
    exported_path = model.export(format=args.format, imgsz=args.imgsz, half=args.half)
    print(f"[OK] Exported artifact: {exported_path}")
    print(
        "Tip: With `backend: \"auto\"` in config/settings.yaml, RTQI_SW automatically "
        "selects this exported model on the matching platform."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
