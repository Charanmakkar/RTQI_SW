# Testing & Verification Guide

## 1. Automated Test Suite (`pytest`)
Run the full test suite from the repository root:
```bash
python -m pytest tests/ -v
```

### Test Coverage Breakdown
| Test File | Tests | What It Verifies |
|---|---|---|
| `tests/test_deduplication.py` | 5 | Single pothole counted once across 20 frames; multiple potholes in same frame counted accurately; single-frame flicker rejected; stale pending IDs pruned; refreshed confirmed IDs stay ordered by recency. |
| `tests/test_storage.py` | 3 | SQLite WAL insert & geographic area-range filtering; atomic `insert_events_batch()`; date-organized JPEG evidence saving. |
| `tests/test_sensors.py` | 3 | `static` and `mock_route`/`mock_vibration` sensor factories; `config/settings.yaml` loading & defaults. |
| `tests/test_pipeline_perf.py` | 3 | Bounded queue drop-oldest behavior; CSV export; multi-page PDF export (verifies >45 rows span pages without truncation). |
| `tests/test_version.py` | 3 | `VERSION` file sync; package `__version__` exports; `app_version` stored in SQLite `sessions`. |

## 2. Offline Video Verification (Windows 10 / RPi5)
1. Place a sample road video in `sample_inputs/` (e.g., `sample_inputs/road_test.mp4`).
2. Set `camera.source: "sample_inputs/road_test.mp4"` and `sensors.gps.mode: "mock_route"` in `config/settings.yaml`.
3. Run `python main.py`, start Live Detection, and confirm:
   - Video plays smoothly with real-time HUD overlay.
   - Confirmed potholes increment `Unique Potholes` once per physical pothole.
   - `results/images/` and `data/rtqi.db` only store confirmed detection frames.
   - Dashboard filters by Lat/Lon area and exports valid CSV and PDF reports.
