"""Slow spam: press B every few seconds."""

import time
from helpers.controller_client import controller

# Control loop: spam B periodically
while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(3)
