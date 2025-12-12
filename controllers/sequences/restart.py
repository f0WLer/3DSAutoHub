"""Restart: HOME, suspend (Y), then press B periodically."""

import time
from helpers.controller_client import controller

# Go home then suspend game, finally spam B periodically
controller.press("XUSB_GAMEPAD_RIGHT_THUMB")
time.sleep(3)
controller.press("XUSB_GAMEPAD_Y")
time.sleep(2)

while True:
    controller.press("XUSB_GAMEPAD_B")
    time.sleep(2)
