"""Slow spam: press B every few seconds."""

import time, os, sys
try:
    from helpers.controller_client import controller
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.controller_client import controller

# Control loop: spam B periodically
while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(6)
