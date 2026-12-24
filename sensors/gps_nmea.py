"""Phase 2: Serial NMEA GPS driver (NEO-6M / NEO-8M / USB GPS)."""

import logging
from typing import Optional

from core.config_loader import GPSConfig
from sensors.base import BaseGPSProvider, GPSReading

logger = logging.getLogger("rtqi.gps")


class SerialNMEAGPSProvider(BaseGPSProvider):
    """Reads NMEA sentences over UART/USB serial; falls back gracefully on error."""

    def __init__(self, cfg: GPSConfig) -> None:
        self._cfg = cfg
        self._serial = None
        self._last = GPSReading(
            latitude=cfg.static_lat,
            longitude=cfg.static_lon,
            speed_kmh=0.0,
            satellites=0,
            fix_valid=False,
            source="serial_nmea",
        )
        self._connect()

    def _connect(self) -> None:
        try:
            import serial  # type: ignore

            self._serial = serial.Serial(
                port=self._cfg.serial_port,
                baudrate=self._cfg.baud_rate,
                timeout=0.5,
            )
            logger.info("Connected to GPS serial port %s", self._cfg.serial_port)
        except Exception as exc:
            logger.warning("GPS serial unavailable (%s); using last known fix.", exc)
            self._serial = None

    def read(self) -> GPSReading:
        if self._serial is None:
            return self._last
        try:
            import pynmea2  # type: ignore

            # Drain queued sentences (up to 16 per cycle) so GPS never lags behind real time
            max_lines = 16
            lines_read = 0
            while lines_read < max_lines:
                in_waiting = getattr(self._serial, "in_waiting", 0)
                if lines_read > 0 and in_waiting <= 0:
                    break
                raw = self._serial.readline()
                if not raw:
                    break
                lines_read += 1
                line = raw.decode("ascii", errors="replace").strip()
                if line.startswith(("$GPRMC", "$GNRMC")):
                    msg = pynmea2.parse(line)
                    if getattr(msg, "status", "V") == "A" and msg.latitude and msg.longitude:
                        speed_knots = float(msg.spd_over_grnd or 0.0)
                        self._last = GPSReading(
                            latitude=round(float(msg.latitude), 6),
                            longitude=round(float(msg.longitude), 6),
                            speed_kmh=round(speed_knots * 1.852, 1),
                            satellites=self._last.satellites,
                            fix_valid=True,
                            source="serial_nmea",
                        )
                elif line.startswith(("$GPGGA", "$GNGGA")):
                    msg = pynmea2.parse(line)
                    sats = int(msg.num_sats or 0)
                    if msg.latitude and msg.longitude:
                        self._last = GPSReading(
                            latitude=round(float(msg.latitude), 6),
                            longitude=round(float(msg.longitude), 6),
                            speed_kmh=self._last.speed_kmh,
                            satellites=sats,
                            fix_valid=int(msg.gps_qual or 0) > 0,
                            source="serial_nmea",
                        )
        except Exception as exc:
            logger.debug("GPS parse/read error: %s", exc)
        return self._last

    def close(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None
