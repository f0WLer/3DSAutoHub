"""
Simple controller client for sending inputs to the controller server.

Usage:
    from helpers.controller_client import controller
    controller.stick_down(5)
    controller.press("XUSB_GAMEPAD_B")
"""

import socket
import time
from helpers.config import CONTROLLER_HOST, CONTROLLER_PORT


class Controller:
    def __init__(self, host: str = CONTROLLER_HOST, port: int = CONTROLLER_PORT):
        self._host = host
        self._port = port
        self._sock: socket.socket | None = None

    def _ensure_conn(self):
        if self._sock is None:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((self._host, self._port))
            self._sock = s

    def _send(self, cmd: str):
        try:
            self._ensure_conn()
            assert self._sock is not None
            self._sock.sendall(cmd.encode())
            print("[CLIENT] Sent:", cmd)
        except OSError:
            # reconnect once, then retry
            try:
                if self._sock is not None:
                    self._sock.close()
            finally:
                self._sock = None
            self._ensure_conn()
            assert self._sock is not None
            self._sock.sendall(cmd.encode())
            print("[CLIENT] Sent (after reconnect):", cmd)

    def press(self, btn: str):
        self._send(f"PRESS {btn}")
        time.sleep(0.05)
        self._send(f"RELEASE {btn}")

    def hold(self, btn: str, seconds: float):
        self._send(f"HOLD {btn} {seconds}")

    def stick_down(self, duration: float):
        self._send("STICK LX 0 -32767")
        time.sleep(duration)
        self._send("STICK LX 0 0")

    def close(self):
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None


# Single instance for one-import usage
controller = Controller()

__all__ = ["controller", "Controller"]
