# Pipeline & SQLite Schema Reference

## Zero-Duplicate Counting Algorithm (`detection/tracker.py`)
1. `YOLOv12` + `ByteTrack` assigns each detected pothole a persistent `track_id`.
2. `PotholeDeduplicator` counts consecutive/total appearances per `track_id`.
3. Once `seen_count >= min_confirm_frames` (default `3`), the `track_id` is promoted to `counted_ids` (an `OrderedDict` bounded by `dedup_cache_size` and `dedup_ttl_sec`).
4. Subsequent frames containing the same `track_id` are ignored for counting/storage, while multiple distinct `track_id`s in the same frame are all counted accurately.

## SQLite WAL Schema (`storage/database.py`)
- **`sessions`**: `id`, `started_at`, `ended_at`, `device_name`, `gps_mode`, `imu_mode`, `total_unique_potholes`
- **`pothole_events`**: `id`, `session_id`, `track_id`, `timestamp_utc`, `latitude`, `longitude`, `speed_kmh`, `accel_x`, `accel_y`, `accel_z`, `gyro_x`, `gyro_y`, `gyro_z`, `impact_g`, `confidence`, `bbox_x1..bbox_y2`, `severity_score`, `image_path`
- Indexed on `(latitude, longitude)` and `(timestamp_utc)` for fast Dashboard area-range queries.
