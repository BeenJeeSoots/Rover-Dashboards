# pi_dashboard/services/camera_service.py
import threading, time, math
from collections import deque
from typing import Any, Dict, Optional

import cv2
import numpy as np

from .base import BaseService

try:
    import pyrealsense2 as rs
    _RS_OK = True
except Exception:
    _RS_OK = False


class CameraService(BaseService):
    """
    Camera service for Pi:
      - Captures frames in background thread
      - Provides latest JPEG bytes for MJPEG streaming
      - poll() returns health + fps (small telemetry)
    """
    name = "cam"

    def __init__(self, width=640, height=480, fps=15, show_depth=False, jpeg_quality=70):
        self.width, self.height, self.fps = width, height, fps
        self.show_depth = show_depth
        self.jpeg_quality = int(jpeg_quality)

        self._run = False
        self._lock = threading.Lock()
        self._last_jpeg: Optional[bytes] = None
        self._frame_times = deque(maxlen=60)

        self._rs_ok = _RS_OK
        self._use_synthetic = False

        self.pipeline = None
        self.config = None
        self.align = None
        self.colorizer = None

    async def start(self) -> None:
        # init RealSense config lazily here so constructor stays “pure”
        if self._rs_ok:
            try:
                ctx = rs.context()
                devices = ctx.query_devices()
                if len(devices) == 0:
                    print("[CameraService] No RealSense found. Using synthetic.")
                    self._use_synthetic = True
                else:
                    dev = devices[0]
                    name = dev.get_info(rs.camera_info.name)
                    sn = dev.get_info(rs.camera_info.serial_number)
                    print(f"[CameraService] Found device: {name} (S/N {sn})")

                    self.pipeline = rs.pipeline(ctx)
                    self.config = rs.config()
                    self.config.enable_device(sn)
                    self.config.enable_stream(rs.stream.color, self.width, self.height, rs.format.bgr8, self.fps)

                    if self.show_depth:
                        self.config.enable_stream(rs.stream.depth, self.width, self.height, rs.format.z16, self.fps)
                        self.align = rs.align(rs.stream.color)
                        self.colorizer = rs.colorizer()
            except Exception as e:
                print(f"[CameraService] Init error: {e}. Using synthetic.")
                self._use_synthetic = True
        else:
            print("[CameraService] pyrealsense2 not available. Using synthetic.")
            self._use_synthetic = True

        self._run = True
        threading.Thread(target=self._loop, daemon=True).start()

    async def stop(self) -> None:
        self._run = False

    def latest_jpeg(self) -> Optional[bytes]:
        with self._lock:
            return self._last_jpeg

    async def poll(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "synthetic": bool(self._use_synthetic),
            "fps": float(self._compute_fps(tick=False)),
        }

    def _loop(self):
        if self._use_synthetic:
            self._synthetic_loop()
            return

        try:
            self.pipeline.start(self.config)
        except Exception as e:
            print(f"[CameraService] pipeline.start failed: {e}. Using synthetic.")
            self._use_synthetic = True
            self._synthetic_loop()
            return

        try:
            while self._run:
                frames = self.pipeline.wait_for_frames()
                if self.show_depth and self.align is not None:
                    frames = self.align.process(frames)

                color = frames.get_color_frame()
                if not color:
                    continue

                frame_bgr = np.asanyarray(color.get_data())

                if self.show_depth:
                    depth = frames.get_depth_frame()
                    if depth and self.colorizer:
                        depth_color = np.asanyarray(self.colorizer.colorize(depth).get_data())
                        frame_bgr = np.hstack([frame_bgr, depth_color])

                fps = self._compute_fps(tick=True)
                cv2.putText(frame_bgr, f"FPS:{fps:.1f}", (10, 24),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1, cv2.LINE_AA)

                ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
                if ok:
                    with self._lock:
                        self._last_jpeg = buf.tobytes()
        finally:
            try:
                self.pipeline.stop()
            except Exception:
                pass

    def _synthetic_loop(self):
        w, h = self.width, self.height
        phase = 0.0
        while self._run:
            img = np.zeros((h, w, 3), np.uint8)
            cx = int((math.sin(phase) * 0.4 + 0.5) * w)
            cy = int((math.cos(phase) * 0.4 + 0.5) * h)
            cv2.circle(img, (cx, cy), 40, (0, 180, 255), -1)

            fps = self._compute_fps(tick=True)
            cv2.putText(img, f"SYNTH | FPS:{fps:.1f}", (10, 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

            ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
            if ok:
                with self._lock:
                    self._last_jpeg = buf.tobytes()

            phase += 0.08
            time.sleep(1.0 / max(5, self.fps))

    def _compute_fps(self, tick: bool = False) -> float:
        now = time.time()
        if tick:
            self._frame_times.append(now)
        if len(self._frame_times) < 2:
            return 0.0
        dt = (self._frame_times[-1] - self._frame_times[0]) / max(1, len(self._frame_times) - 1)
        return 1.0 / dt if dt > 0 else 0.0
