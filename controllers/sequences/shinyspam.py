"""Shiny spam: tilt down, then press B periodically."""

import time
from helpers.controller_client import controller

# Move stick down then spam B to advance frames
controller.stick_down(5)
while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(1)
