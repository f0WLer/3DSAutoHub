"""Helpers for sending simple commands to the controller manager.

This module wraps a short TCP request/response protocol used to
control the `controller_manager` process (start/stop sequences,
query status, etc.).
"""

import socket
from helpers.config import MANAGER_HOST, MANAGER_PORT


def send_manager_cmd(
    cmd: str,
    host: str = MANAGER_HOST,
    port: int = MANAGER_PORT,
    timeout: float = 2.0,
    retries: int = 1,
    retry_delay: float = 0.2,
):
    """Send a single-line command to the manager and return (ok, response).

    Returns (True, response) on success or (False, error_str) on failure.
    Performs up to `retries` reconnect attempts with `retry_delay` between them.
    """
    attempt = 0
    last_err = None
    while attempt <= retries:
        try:
            with socket.create_connection((host, port), timeout=timeout) as s:
                s.sendall((cmd + "\n").encode())
                resp = s.recv(1024).decode().strip()
                return True, resp
        except Exception as e:
            last_err = e
            attempt += 1
            if attempt <= retries:
                try:
                    import time as _t

                    _t.sleep(retry_delay)
                except Exception:
                    pass
    return False, str(last_err) if last_err else "Unknown error"
