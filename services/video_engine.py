"""
services/video_engine.py
-------------------------
UDP üzerinden paketlenmiş JPEG video akışını alır.
GStreamer pipeline da kullanılabilir (RTSP/H264 için).
"""

import socket
import struct
import threading
import time
from collections import defaultdict
from typing import Optional

import cv2
import numpy as np

from core.config import VIDEO_PORT


class VideoEngine:

    def __init__(self):
        self._sock: Optional[socket.socket] = None
        self._running = False
        self._lock = threading.Lock()
        self._frame: Optional[np.ndarray] = None
        self._frame_count = 0
        self._last_frame_time = 0.0
        self._fps = 0.0
        self._frame_times = []

        # Paket birleştirme tamponu
        self._buffer: defaultdict = defaultdict(dict)

    # ── Başlat ────────────────────────────────────────────────

    def start(self, port: int = VIDEO_PORT) -> bool:
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
            self._sock.bind(("0.0.0.0", port))
            self._sock.settimeout(1.0)
            self._running = True
            threading.Thread(target=self._run, daemon=True).start()
            print(f"[VIDEO] UDP dinleniyor → port {port}")
            return True
        except Exception as e:
            print(f"[VIDEO] Başlatma hatası: {e}")
            return False

    def start_gstreamer(self, pipeline: str) -> bool:
        """
        GStreamer pipeline ile başlat.
        Örnek: "udpsrc port=5600 ! application/x-rtp,encoding-name=H264 ! rtph264depay ! avdec_h264 ! videoconvert ! appsink"
        """
        try:
            cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
            if not cap.isOpened():
                print("[VIDEO] GStreamer pipeline açılamadı")
                return False
            self._running = True
            threading.Thread(target=self._run_gst, args=(cap,), daemon=True).start()
            print("[VIDEO] GStreamer pipeline aktif")
            return True
        except Exception as e:
            print(f"[VIDEO] GStreamer hatası: {e}")
            return False

    def stop(self):
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass

    # ── Alma döngüleri ────────────────────────────────────────

    def _run(self):
        """UDP paket birleştirme döngüsü."""
        while self._running:
            try:
                data, _ = self._sock.recvfrom(65536)
                if len(data) < 12:
                    continue
                frame_id, pkt_id, total = struct.unpack("III", data[:12])
                self._buffer[frame_id][pkt_id] = data[12:]

                if len(self._buffer[frame_id]) == total:
                    raw = b"".join(self._buffer[frame_id][i] for i in range(total))
                    frame = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        self._push_frame(frame)
                    del self._buffer[frame_id]
                    # Eski tamponları temizle
                    stale = [fid for fid in self._buffer if fid < frame_id - 30]
                    for fid in stale:
                        del self._buffer[fid]

            except socket.timeout:
                continue
            except Exception as e:
                if self._running:
                    print(f"[VIDEO] Paket hatası: {e}")

    def _run_gst(self, cap: cv2.VideoCapture):
        """GStreamer yakalama döngüsü."""
        while self._running:
            ret, frame = cap.read()
            if ret:
                self._push_frame(frame)
            else:
                time.sleep(0.01)
        cap.release()

    def _push_frame(self, frame: np.ndarray):
        now = time.time()
        self._frame_times.append(now)
        if len(self._frame_times) > 60:
            self._frame_times.pop(0)
        if len(self._frame_times) >= 2:
            dt = self._frame_times[-1] - self._frame_times[0]
            self._fps = (len(self._frame_times) - 1) / max(dt, 1e-6)
        with self._lock:
            self._frame = frame
            self._frame_count += 1
            self._last_frame_time = now

    # ── Dışa arayüz ──────────────────────────────────────────

    def get_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    def get_fps(self) -> float:
        return round(self._fps, 1)

    def is_receiving(self) -> bool:
        return (time.time() - self._last_frame_time) < 2.0