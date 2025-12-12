"""Console forwarding server.

This module manages a local TCP server that an external console viewer
connects to. Call `start(port, max_lines)` before spawning the viewer
process; use `send(key, line)` to forward lines to the connected
viewer. Lines are buffered per-key while no client is connected.
"""

import socket
import threading
import queue
import time
from typing import Dict, List

_server = None
_conn = None
_accept_thread = None
_lock = threading.Lock()
_running = False
_buffers: Dict[str, List[str]] = {}  # per-key buffers while viewer is not connected
_max_lines = 1000


def _accept_loop(host: str, port: int):
    global _server, _conn, _running
    while _running:
        try:
            _server.settimeout(1.0)
            conn, addr = _server.accept()
        except socket.timeout:
            continue
        except Exception:
            break
        conn.setblocking(True)
        with _lock:
            _conn = conn
        # flush buffers
        with _lock:
            for key, lines in list(_buffers.items()):
                for ln in lines:
                    try:
                        _conn.sendall(f"{key}|{ln}\n".encode())
                    except Exception:
                        try:
                            _conn.close()
                        except Exception:
                            pass
                        _conn = None
                        break
                _buffers[key] = []


def start(port: int, host: str = "127.0.0.1", max_lines: int = 1000):
    """Start the TCP server and prepare buffers.

    This call returns immediately; acceptance of the viewer connection
    happens in a background thread.
    """
    global _server, _accept_thread, _running, _max_lines
    if _running:
        return
    _max_lines = max_lines
    _server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    _server.bind((host, port))
    _server.listen(1)
    _running = True
    _accept_thread = threading.Thread(
        target=_accept_loop, args=(host, port), daemon=True
    )
    _accept_thread.start()


def stop():
    """Stop the server and drop any active connection."""
    global _server, _conn, _running
    _running = False
    try:
        if _conn:
            _conn.close()
    except Exception:
        pass
    try:
        if _server:
            _server.close()
    except Exception:
        pass
    _conn = None
    _server = None


def send(key: str, line: str):
    """Forward a single line to the viewer, buffering if necessary.

    Buffering is bounded by `_max_lines` per key.
    """
    global _conn
    data = f"{key}|{line}\n"
    with _lock:
        if _conn:
            try:
                _conn.sendall(data.encode())
                return
            except Exception:
                try:
                    _conn.close()
                except Exception:
                    pass
                _conn = None
        # buffer if no connection
        buf = _buffers.setdefault(key, [])
        buf.append(line)
        if len(buf) > _max_lines:
            # drop oldest
            buf.pop(0)
