"""Simple TCP server that forwards incoming commands to a virtual gamepad.

This script implements a tiny protocol used by client helpers:
- PRESS <BUTTON>
- RELEASE <BUTTON>
- HOLD <BUTTON> <seconds>
- STICK <LX|RX> <x> <y>
- QUIT

It uses vgamepad to synthesize Xbox-style controller inputs on Windows.
"""

import socket
import time
import os
import sys
# Ensure project root is on sys.path when run directly.
try:
    from helpers.config import CONTROLLER_HOST, CONTROLLER_PORT
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.config import CONTROLLER_HOST, CONTROLLER_PORT

from vgamepad import VX360Gamepad, XUSB_BUTTON


ALIAS_MAP = {
    "A": "XUSB_GAMEPAD_A",
    "B": "XUSB_GAMEPAD_B",
    "X": "XUSB_GAMEPAD_X",
    "Y": "XUSB_GAMEPAD_Y",
    "LB": "XUSB_GAMEPAD_LEFT_SHOULDER",
    "RB": "XUSB_GAMEPAD_RIGHT_SHOULDER",
    "L3": "XUSB_GAMEPAD_LEFT_THUMB",
    "R3": "XUSB_GAMEPAD_RIGHT_THUMB",
    "BACK": "XUSB_GAMEPAD_BACK",
    "START": "XUSB_GAMEPAD_START",
    "HOME": "XUSB_GAMEPAD_RIGHT_THUMB",
}

def get_button(name):
    """Resolve a button name to the XUSB_BUTTON constant.

    Returns the attribute on failure prints a warning and returns None.
    """
    # map simple aliases to full XUSB names
    mapped = ALIAS_MAP.get(name.upper(), name)
    try:
        return getattr(XUSB_BUTTON, mapped)
    except AttributeError:
        print(f"[SERVER] Invalid button: {name}")
        return None


# Create controller
gamepad = VX360Gamepad()
print("[SERVER] Virtual controller initialized!")

HOST = CONTROLLER_HOST
PORT = CONTROLLER_PORT

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen(5)

print(f"[SERVER] Listening on {HOST}:{PORT}...")

running = True
while running:
    print("[SERVER] Waiting for a client...")
    conn, addr = server.accept()
    print(f"[SERVER] Connected by {addr}")

    while True:
        try:
            data = conn.recv(1024)
            if not data:
                print("[SERVER] Client disconnected.")
                conn.close()
                break
        except ConnectionResetError:
            print("[SERVER] Client forcibly closed connection.")
            conn.close()
            break

        raw = data.decode().strip()
        print("[SERVER] Received:", raw)
        parts = raw.split()
        if not parts:
            continue
        cmd = parts[0].upper()

        # PRESS
        if cmd == "PRESS":
            if len(parts) < 2:
                print("[SERVER] PRESS missing button name")
                continue
            btn = get_button(parts[1])
            if btn:
                gamepad.press_button(button=btn)
                gamepad.update()

        # RELEASE
        elif cmd == "RELEASE":
            if len(parts) < 2:
                print("[SERVER] RELEASE missing button name")
                continue
            btn = get_button(parts[1])
            if btn:
                gamepad.release_button(button=btn)
                gamepad.update()

        # HOLD
        elif cmd == "HOLD":
            if len(parts) < 3:
                print("[SERVER] HOLD missing args")
                continue
            btn = get_button(parts[1])
            try:
                time_amt = float(parts[2])
            except ValueError:
                print("[SERVER] HOLD invalid time")
                continue
            if btn:
                gamepad.press_button(button=btn)
                gamepad.update()
                time.sleep(time_amt)
                gamepad.release_button(button=btn)
                gamepad.update()

        # STICK
        elif cmd == "STICK":
            if len(parts) < 4:
                print("[SERVER] STICK missing args")
                continue
            stick = parts[1].upper()
            try:
                x = int(parts[2])
                y = int(parts[3])
            except ValueError:
                print("[SERVER] STICK invalid coordinates")
                continue

            if stick == "LX":
                gamepad.left_joystick(x_value=x, y_value=y)
            elif stick == "RX":
                gamepad.right_joystick(x_value=x, y_value=y)
            else:
                print("[SERVER] STICK invalid axis")
                continue
            gamepad.update()

        # QUIT (shuts server down)
        elif cmd == "QUIT":
            print("[SERVER] Quitting server.")
            try:
                conn.close()
            finally:
                server.close()
            running = False
            break
        else:
            print("[SERVER] Unknown command:", cmd)
