"""Restart: HOME, suspend (Y), then press B periodically."""

import time, os, sys
try:
    from helpers.controller_client import controller
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.controller_client import controller

# Go home then suspend game, finally spam B periodically
controller.press("XUSB_GAMEPAD_RIGHT_THUMB")
time.sleep(3)
controller.press("XUSB_GAMEPAD_Y")
time.sleep(2)

while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(2)
