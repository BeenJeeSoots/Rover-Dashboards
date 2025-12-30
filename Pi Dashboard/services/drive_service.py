from typing import Any, Dict
from .base import BaseService

class DriveService(BaseService):
    name = "drive"

    def __init__(self):
        self._last_cmd = {"lx": 0.0, "az": 0.0}
        self._estop = False

    async def handle_cmd(self, lx: float, az: float) -> None:
        if self._estop:
            return
        self._last_cmd["lx"] = float(lx)
        self._last_cmd["az"] = float(az)
        # TODO: send to motor controller or ROS topic

    async def handle_estop(self, value: bool) -> None:
        self._estop = bool(value)
        if self._estop:
            # TODO: force motor stop
            self._last_cmd["lx"] = 0.0
            self._last_cmd["az"] = 0.0

    async def poll(self) -> Dict[str, Any]:
        # Expose last applied command for debug
        return {"cmd_echo": dict(self._last_cmd), "estop": self._estop}
