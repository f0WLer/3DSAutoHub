"""Shiny spam: tilt down, then press B periodically."""

import time, os, sys
try:
    from helpers.controller_client import controller
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.controller_client import controller

# Move stick down then spam B to advance frames
controller.stick_down(5)
while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(1)
