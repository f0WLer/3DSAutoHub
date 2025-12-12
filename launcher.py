"""
Launcher Hub - Central control panel for starting/stopping all automation components.
"""

import subprocess
import sys
import os
from pathlib import Path
import pygame
import threading
import queue
import socket
import time

from helpers.process_manager import (
    is_running,
    start_process,
    stop_process,
    proc_queues,
    proc_buffers,
    CONSOLE_MAX_LINES,
)
from helpers import console_forwarder

# Script paths
BASE_DIR = Path(__file__).resolve().parent
SCENEDETECT = BASE_DIR / "vision" / "scenedetect.py"
CONTROLLER_SERVER = BASE_DIR / "controllers" / "controller_server.py"
CONTROLLER_MANAGER = BASE_DIR / "controllers" / "controller_manager.py"

consoles_visible = False
CONSOLE_PORT = 60001
console_server = None
console_conn = None
console_proc = None

# process management is handled by helpers/process_manager

# Connection handling is managed by helpers.console_forwarder


def start_console_viewer(width, height):
    """Start the external console viewer process and TCP server for it to connect."""
    global console_server, console_proc, console_conn
    if console_proc is not None:
        return
    # start the forwarder server which will accept the viewer connection
    console_forwarder.start(CONSOLE_PORT, max_lines=CONSOLE_MAX_LINES)

    # spawn viewer process (it will connect back to the forwarder)
    viewer = subprocess.Popen(
        [
            sys.executable,
            str(BASE_DIR / "helpers" / "launcher_console.py"),
            str(CONSOLE_PORT),
            str(width),
            str(height * 2),
        ],
        cwd=str(BASE_DIR),
    )
    console_proc = viewer

    # note: start forwarder first so the viewer can connect promptly


def stop_console_viewer():
    global console_server, console_conn, console_proc
    # stop forwarder and close any connection
    try:
        console_forwarder.stop()
    except Exception:
        pass
    try:
        if console_proc:
            console_proc.terminate()
    except Exception:
        pass
    console_proc = None


# process lifecycle helpers are provided by helpers/process_manager


def run_gui():
    """Run the launcher GUI."""
    pygame.init()
    width, height = 400, 300
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("3DS Automation Hub")
    clock = pygame.time.Clock()

    font_title = pygame.font.SysFont(None, 32)
    font_normal = pygame.font.SysFont(None, 24)
    font_small = pygame.font.SysFont(None, 18)
    # Button layout (labels and scripts only; positions computed once)
    buttons = [
        {"label": "Scene Detect", "key": "scenedetect", "script": SCENEDETECT},
        {"label": "Controller Server", "key": "server", "script": CONTROLLER_SERVER},
        {"label": "Controller Manager", "key": "manager", "script": CONTROLLER_MANAGER},
    ]

    # compute positions once
    # button + indicator sizing
    btn_w = 200
    btn_h = 40
    # space between button right edge and indicator center
    indicator_offset = 30
    indicator_radius = 12
    # compute btn_x so the button+indicator group is horizontally centered
    btn_x = (width - (btn_w + indicator_offset + indicator_radius)) // 2
    gap = 20
    n = len(buttons)
    total_h = n * btn_h + (n - 1) * gap
    start_y = height // 2 - total_h // 2

    console_margin = 10
    console_btn_w = 90
    console_btn_h = 28
    console_btn_rect = pygame.Rect(
        width - console_margin - console_btn_w,
        height - console_margin - console_btn_h,
        console_btn_w,
        console_btn_h,
    )

    running = True
    global consoles_visible, console_conn
    while running:
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                running = False
            elif evt.type == pygame.MOUSEBUTTONDOWN and evt.button == 1:
                mx, my = evt.pos
                # console toggle button (bottom-right)
                if console_btn_rect.collidepoint(mx, my):
                    consoles_visible = not consoles_visible
                    if consoles_visible:
                        start_console_viewer(width, height)
                    else:
                        stop_console_viewer()
                    continue

                for i, btn in enumerate(buttons):
                    btn_y = start_y + i * (btn_h + gap)
                    if btn_x <= mx <= btn_x + btn_w and btn_y <= my <= btn_y + btn_h:
                        # Toggle: start if not running, stop if running
                        if is_running(btn["key"]):
                            ok, msg = stop_process(btn["key"])
                            print(f"{btn['label']}: {msg}")
                        else:
                            ok, msg = start_process(btn["key"], btn["script"])
                            print(f"{btn['label']}: {msg}")
                        break

        # Drain process queues into buffers
        for key, q in proc_queues.items():
            buf = proc_buffers.get(key)
            try:
                while True:
                    line = q.get_nowait()
                    # normalize line endings
                    if isinstance(line, bytes):
                        line = line.decode(errors="replace")
                    buf.append(line)
                    if len(buf) > CONSOLE_MAX_LINES:
                        buf.pop(0)
                    # forward to external console viewer via forwarder helper
                    try:
                        console_forwarder.send(key, line)
                    except Exception:
                        # if forwarder fails, keep buffering locally
                        pass
            except queue.Empty:
                pass

        # Draw
        screen.fill((20, 20, 25))

        # Title
        title = font_title.render("3DS Automation Hub", True, (220, 220, 220))
        screen.blit(title, (width // 2 - title.get_width() // 2, 20))

        # Consoles toggle button (bottom-right)
        c_color = (60, 120, 60) if consoles_visible else (80, 80, 80)
        pygame.draw.rect(screen, c_color, console_btn_rect)
        pygame.draw.rect(screen, (150, 150, 150), console_btn_rect, 2)
        c_label = font_small.render("Consoles", True, (240, 240, 240))
        screen.blit(
            c_label,
            (
                console_btn_rect.x
                + (console_btn_rect.width - c_label.get_width()) // 2,
                console_btn_rect.y
                + (console_btn_rect.height - c_label.get_height()) // 2,
            ),
        )

        # Buttons and indicators (centered)
        for i, btn in enumerate(buttons):
            btn_y = start_y + i * (btn_h + gap)

            running_state = is_running(btn["key"])

            # Button background
            btn_color = (60, 120, 60) if running_state else (80, 80, 80)
            pygame.draw.rect(screen, btn_color, (btn_x, btn_y, btn_w, btn_h))
            pygame.draw.rect(screen, (150, 150, 150), (btn_x, btn_y, btn_w, btn_h), 2)

            # Button label
            label_text = btn["label"]
            label = font_normal.render(label_text, True, (240, 240, 240))
            label_x = btn_x + btn_w // 2 - label.get_width() // 2
            label_y = btn_y + btn_h // 2 - label.get_height() // 2
            screen.blit(label, (label_x, label_y))

            # Status indicator (circle)
            indicator_x = btn_x + btn_w + 30
            indicator_y = btn_y + btn_h // 2
            indicator_radius = 12
            indicator_color = (80, 200, 80) if running_state else (200, 80, 80)
            pygame.draw.circle(
                screen, indicator_color, (indicator_x, indicator_y), indicator_radius
            )
            pygame.draw.circle(
                screen, (200, 200, 200), (indicator_x, indicator_y), indicator_radius, 2
            )

        # Instructions
        help_text = font_normal.render("Click to start/stop", True, (150, 150, 150))
        screen.blit(help_text, (width // 2 - help_text.get_width() // 2, height - 40))

        pygame.display.flip()
        clock.tick(10)  # Lower refresh rate for status monitoring

    # Cleanup: stop all running processes
    for key in list(proc_queues.keys()):
        if is_running(key):
            stop_process(key)
    # stop external console viewer if running
    try:
        stop_console_viewer()
    except Exception:
        pass
    pygame.quit()


if __name__ == "__main__":
    try:
        run_gui()
    except KeyboardInterrupt:
        pass
