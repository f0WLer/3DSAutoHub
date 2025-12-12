"""Process management helpers for starting/stopping subprocesses.

This module centralizes subprocess lifecycle, reader threads and
per-process output queues so other modules (e.g. `launcher.py`) can
reuse a single implementation.
"""

import subprocess
import sys
import os
import threading
import queue
from pathlib import Path

# Track running processes
processes = {
    "scenedetect": None,
    "server": None,
    "manager": None,
}

# Per-process console queues/reader threads
proc_readers = {"scenedetect": None, "server": None, "manager": None}
proc_queues = {k: queue.Queue() for k in proc_readers.keys()}
# in-memory buffers for small UIs that render console text
proc_buffers = {k: [] for k in proc_queues.keys()}

CONSOLE_MAX_LINES = 300


def is_running(key: str) -> bool:
    """Return True if the named process is running.

    The `key` is one of the keys in `processes`.
    """
    proc = processes.get(key)
    return proc is not None and proc.poll() is None


def _reader_thread(proc, out_queue: queue.Queue, key: str):
    try:
        for line in proc.stdout:
            out_queue.put(line)
    except Exception as e:
        out_queue.put(f"[reader-error] {e}\n")
    finally:
        out_queue.put(f"[process-exited] {key}\n")


def start_process(key: str, script_path: Path):
    """Start a script as a subprocess and attach a reader thread.

    Returns (True, "Started") on success or (False, error_str).
    """
    if is_running(key):
        return False, "Already running"
    if not script_path.exists():
        return False, f"Script not found: {script_path}"
    try:
        env = os.environ.copy()
        env.setdefault("PYTHONUNBUFFERED", "1")
        proc = subprocess.Popen(
            [sys.executable, "-u", str(script_path)],
            cwd=str(script_path.parent),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
            env=env,
        )
        processes[key] = proc
        # start reader thread
        q = proc_queues.get(key)
        t = threading.Thread(target=_reader_thread, args=(proc, q, key), daemon=True)
        proc_readers[key] = t
        t.start()
        return True, "Started"
    except Exception as e:
        return False, str(e)


def stop_process(key: str):
    """Stop a running process identified by `key`.

    Returns (True, "Stopped") on success or (False, error_str).
    """
    proc = processes.get(key)
    if proc is None or proc.poll() is not None:
        processes[key] = None
        return False, "Not running"
    try:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()
        processes[key] = None
        proc_readers[key] = None
        return True, "Stopped"
    except Exception as e:
        return False, str(e)
