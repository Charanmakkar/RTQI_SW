"""SQLite WAL database manager for pothole events and area-range Dashboard queries."""

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading
from typing import Any, Dict, List, Optional

from core.version import __version__


@dataclass
class PotholeEventRecord:
    session_id: int
    track_id: int
    timestamp_utc: str
    latitude: float
    longitude: float
    speed_kmh: float
    accel_x: float
    accel_y: float
    accel_z: float
    gyro_x: float
    gyro_y: float
    gyro_z: float
    impact_g: float
    confidence: float
    bbox_x1: int
    bbox_y1: int
    bbox_x2: int
    bbox_y2: int
    severity_score: float
    image_path: str


class DatabaseManager:
    """Thread-safe SQLite manager using WAL mode for concurrent writes and Dashboard reads."""

    def __init__(self, db_path: str = "data/rtqi.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.Lock()
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._write_lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    device_name TEXT NOT NULL,
                    app_version TEXT DEFAULT '1.0.0',
                    gps_mode TEXT NOT NULL,
                    imu_mode TEXT NOT NULL,
                    total_unique_potholes INTEGER DEFAULT 0
                );
                """
            )
            # Safe migration for existing databases created before app_version existed
            cols = {row[1] for row in cur.execute("PRAGMA table_info(sessions);").fetchall()}
            if "app_version" not in cols:
                cur.execute("ALTER TABLE sessions ADD COLUMN app_version TEXT DEFAULT '1.0.0';")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pothole_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    track_id INTEGER NOT NULL,
                    timestamp_utc TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    speed_kmh REAL DEFAULT 0.0,
                    accel_x REAL DEFAULT 0.0,
                    accel_y REAL DEFAULT 0.0,
                    accel_z REAL DEFAULT 9.81,
                    gyro_x REAL DEFAULT 0.0,
                    gyro_y REAL DEFAULT 0.0,
                    gyro_z REAL DEFAULT 0.0,
                    impact_g REAL DEFAULT 1.0,
                    confidence REAL NOT NULL,
                    bbox_x1 INTEGER NOT NULL,
                    bbox_y1 INTEGER NOT NULL,
                    bbox_x2 INTEGER NOT NULL,
                    bbox_y2 INTEGER NOT NULL,
                    severity_score REAL DEFAULT 0.0,
                    image_path TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                );
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_lat_lon ON pothole_events(latitude, longitude);"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_ts ON pothole_events(timestamp_utc);"
            )
            self._conn.commit()

    def create_session(
        self,
        device_name: str,
        gps_mode: str,
        imu_mode: str,
        app_version: str = __version__,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._write_lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO sessions (started_at, device_name, app_version, gps_mode, imu_mode)
                VALUES (?, ?, ?, ?, ?)
                """,
                (now, device_name, app_version, gps_mode, imu_mode),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def end_session(self, session_id: int, total_unique_potholes: int) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._write_lock:
            self._conn.execute(
                """
                UPDATE sessions
                SET ended_at = ?, total_unique_potholes = ?
                WHERE id = ?
                """,
                (now, total_unique_potholes, session_id),
            )
            self._conn.commit()

    def insert_event(self, event: PotholeEventRecord) -> int:
        with self._write_lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO pothole_events (
                    session_id, track_id, timestamp_utc, latitude, longitude, speed_kmh,
                    accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z, impact_g,
                    confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, severity_score, image_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.session_id,
                    event.track_id,
                    event.timestamp_utc,
                    event.latitude,
                    event.longitude,
                    event.speed_kmh,
                    event.accel_x,
                    event.accel_y,
                    event.accel_z,
                    event.gyro_x,
                    event.gyro_y,
                    event.gyro_z,
                    event.impact_g,
                    event.confidence,
                    event.bbox_x1,
                    event.bbox_y1,
                    event.bbox_x2,
                    event.bbox_y2,
                    event.severity_score,
                    event.image_path,
                ),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def insert_events_batch(self, events: List[PotholeEventRecord]) -> int:
        """Atomically insert multiple pothole events from the same frame batch."""
        if not events:
            return 0
        rows = [
            (
                ev.session_id,
                ev.track_id,
                ev.timestamp_utc,
                ev.latitude,
                ev.longitude,
                ev.speed_kmh,
                ev.accel_x,
                ev.accel_y,
                ev.accel_z,
                ev.gyro_x,
                ev.gyro_y,
                ev.gyro_z,
                ev.impact_g,
                ev.confidence,
                ev.bbox_x1,
                ev.bbox_y1,
                ev.bbox_x2,
                ev.bbox_y2,
                ev.severity_score,
                ev.image_path,
            )
            for ev in events
        ]
        with self._write_lock:
            cur = self._conn.cursor()
            cur.executemany(
                """
                INSERT INTO pothole_events (
                    session_id, track_id, timestamp_utc, latitude, longitude, speed_kmh,
                    accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z, impact_g,
                    confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, severity_score, image_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            self._conn.commit()
            return len(rows)

    def query_events(
        self,
        min_lat: Optional[float] = None,
        max_lat: Optional[float] = None,
        min_lon: Optional[float] = None,
        max_lon: Optional[float] = None,
        start_utc: Optional[str] = None,
        end_utc: Optional[str] = None,
        min_conf: float = 0.0,
        min_impact_g: float = 0.0,
        limit: int = 1000,
    ) -> List[Dict[str, Any]]:
        """Query pothole events filtered by geographic area range, time, and severity."""
        clauses = ["confidence >= ?", "impact_g >= ?"]
        params: List[Any] = [min_conf, min_impact_g]

        if min_lat is not None:
            clauses.append("latitude >= ?")
            params.append(min_lat)
        if max_lat is not None:
            clauses.append("latitude <= ?")
            params.append(max_lat)
        if min_lon is not None:
            clauses.append("longitude >= ?")
            params.append(min_lon)
        if max_lon is not None:
            clauses.append("longitude <= ?")
            params.append(max_lon)
        if start_utc:
            clauses.append("timestamp_utc >= ?")
            params.append(start_utc)
        if end_utc:
            clauses.append("timestamp_utc <= ?")
            params.append(end_utc)

        sql = f"""
            SELECT * FROM pothole_events
            WHERE {' AND '.join(clauses)}
            ORDER BY id DESC
            LIMIT ?
        """
        params.append(limit)

        with self._write_lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Return recent detection sessions including software version metadata."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT * FROM sessions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        with self._write_lock:
            self._conn.close()
