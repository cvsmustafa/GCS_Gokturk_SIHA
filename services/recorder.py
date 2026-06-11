"""
services/recorder.py
--------------------
Video + telemetri CSV kaydı.
"""

import csv
import os
import time
from datetime import datetime
from typing import Optional

import cv2
import numpy as np

from core.config import VIDEO_RECORD_FPS, VIDEO_RECORD_DIR
from core.system_state import TelemetryData


class DataRecorder:

    def __init__(self):
        self.is_recording = False
        self._video: Optional[cv2.VideoWriter] = None
        self._csv_file = None
        self._csv_writer = None
        self._base_path = ""

    def start(self, width: int, height: int):
        os.makedirs(VIDEO_RECORD_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._base_path = os.path.join(VIDEO_RECORD_DIR, f"FLIGHT_{ts}")

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._video = cv2.VideoWriter(
            f"{self._base_path}.mp4", fourcc, VIDEO_RECORD_FPS, (width, height)
        )
        self._csv_file = open(f"{self._base_path}.csv", "w", newline="", encoding="utf-8")
        self._csv_writer = csv.writer(self._csv_file)
        self._csv_writer.writerow([
            "timestamp", "lat", "lon", "alt",
            "roll", "pitch", "yaw", "heading",
            "groundspeed", "voltage", "battery_pct",
            "flight_mode", "is_armed",
        ])
        self.is_recording = True
        print(f"[REC] Kayıt başladı: {self._base_path}")

    def write(self, frame: np.ndarray, telem: TelemetryData):
        if not self.is_recording:
            return
        if self._video:
            self._video.write(frame)
        if self._csv_writer:
            self._csv_writer.writerow([
                time.time(),
                telem.lat, telem.lon, telem.alt,
                telem.roll, telem.pitch, telem.yaw, telem.heading,
                telem.groundspeed, telem.voltage, telem.battery_pct,
                telem.flight_mode, int(telem.is_armed),
            ])

    def stop(self):
        self.is_recording = False
        if self._video:
            self._video.release()
            self._video = None
        if self._csv_file:
            self._csv_file.close()
            self._csv_file = None
        print(f"[REC] Kayıt durduruldu: {self._base_path}")