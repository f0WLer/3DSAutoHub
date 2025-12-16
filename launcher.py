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
from helpers import ui_components as ui
import helpers.config as config

# Script paths
BASE_DIR = Path(__file__).resolve().parent
SCENEDETECT = BASE_DIR / "vision" / "scenedetect.py"
CONTROLLER_SERVER = BASE_DIR / "controllers" / "controller_server.py"
CONTROLLER_MANAGER = BASE_DIR / "controllers" / "controller_manager.py"

# UI Constants
UI_WIDTH = 420
UI_HEIGHT = 300
UI_BUTTON_WIDTH = 200
UI_BUTTON_HEIGHT = 40
UI_BUTTON_GAP = 20
UI_INDICATOR_RADIUS = 12
UI_INDICATOR_OFFSET = 30
UI_CONSOLE_MARGIN = 10
UI_CONSOLE_BTN_WIDTH = 90
UI_CONSOLE_BTN_HEIGHT = 28
UI_CAM_BOX_WIDTH = 35
UI_CAM_BOX_HEIGHT = 28
UI_CAM_BOX_MARGIN = 8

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


def _build_button_configs():
    """Build list of button configurations."""
    return [
        {"label": "Scene Detect", "key": "scenedetect", "script": SCENEDETECT},
        {"label": "Controller Server", "key": "server", "script": CONTROLLER_SERVER},
        {"label": "Controller Manager", "key": "manager", "script": CONTROLLER_MANAGER},
    ]


def _compute_button_layout(buttons):
    """Compute button positions for centered layout."""
    btn_x = (UI_WIDTH - (UI_BUTTON_WIDTH + UI_INDICATOR_OFFSET + UI_INDICATOR_RADIUS)) // 2
    n = len(buttons)
    total_h = n * UI_BUTTON_HEIGHT + (n - 1) * UI_BUTTON_GAP
    start_y = UI_HEIGHT // 2 - total_h // 2
    return btn_x, start_y


def _compute_console_button_rect():
    """Compute console toggle button rectangle."""
    return pygame.Rect(
        UI_WIDTH - UI_CONSOLE_MARGIN - UI_CONSOLE_BTN_WIDTH,
        UI_HEIGHT - UI_CONSOLE_MARGIN - UI_CONSOLE_BTN_HEIGHT,
        UI_CONSOLE_BTN_WIDTH,
        UI_CONSOLE_BTN_HEIGHT,
    )


def _drain_process_queues():
    """Drain process output queues into buffers and forward to console."""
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


def _draw_title(screen, font_title):
    """Draw the main title centered at top."""
    ui.draw_centered_text(screen, "3DS Automation Hub", UI_WIDTH // 2, 20, font_title)


def _draw_console_button(screen, font_small, console_btn_rect):
    """Draw the console toggle button."""
    c_color = ui.COLOR_BUTTON_ACTIVE if consoles_visible else ui.COLOR_BUTTON_INACTIVE
    c_label = "Consoles"
    ui.draw_button(screen, console_btn_rect, c_label, font_small, c_color, ui.COLOR_TEXT)


def _draw_process_button(screen, font_normal, btn, btn_x, btn_y):
    """Draw a single process button with indicator."""
    running_state = is_running(btn["key"])

    # Button
    btn_color = ui.COLOR_BUTTON_ACTIVE if running_state else ui.COLOR_BUTTON_INACTIVE
    btn_rect = pygame.Rect(btn_x, btn_y, UI_BUTTON_WIDTH, UI_BUTTON_HEIGHT)
    ui.draw_button(screen, btn_rect, btn["label"], font_normal, btn_color, ui.COLOR_TEXT)

    # Status indicator (circle)
    indicator_x = btn_x + UI_BUTTON_WIDTH + 30
    indicator_y = btn_y + UI_BUTTON_HEIGHT // 2
    ui.draw_indicator(screen, (indicator_x, indicator_y), UI_INDICATOR_RADIUS, running_state)


def _draw_camera_index_box(screen, font_small, btn_x, scene_btn_y):
    """Draw camera device index box next to Scene Detect button."""
    box_x = btn_x + UI_BUTTON_WIDTH + UI_INDICATOR_OFFSET + UI_INDICATOR_RADIUS * 2 + UI_CAM_BOX_MARGIN
    box_y = scene_btn_y + (UI_BUTTON_HEIGHT - UI_CAM_BOX_HEIGHT) // 2
    box_rect = pygame.Rect(box_x, box_y, UI_CAM_BOX_WIDTH, UI_CAM_BOX_HEIGHT)
    
    # Draw box
    ui.draw_button(screen, box_rect, str(config.CAMERA_DEVICE_INDEX), font_small, ui.COLOR_BUTTON, ui.COLOR_TEXT)
    return box_rect


def _draw_help_text(screen, font_normal):
    """Draw help/instruction text at bottom."""
    ui.draw_centered_text(screen, "Click to start/stop", UI_WIDTH // 2, UI_HEIGHT - 40, font_normal, ui.COLOR_TEXT_DIM)


def _handle_console_button_click():
    """Toggle console visibility."""
    global consoles_visible
    consoles_visible = not consoles_visible
    if consoles_visible:
        start_console_viewer(UI_WIDTH, UI_HEIGHT)
    else:
        stop_console_viewer()


def _handle_process_button_click(btn):
    """Toggle process state (start/stop)."""
    if is_running(btn["key"]):
        ok, msg = stop_process(btn["key"])
        print(f"{btn['label']}: {msg}")
    else:
        ok, msg = start_process(btn["key"], btn["script"])
        print(f"{btn['label']}: {msg}")


def _handle_camera_index_click(increment=True):
    """Change camera device index (left click = increment, right click = decrement)."""
    if increment:
        config.CAMERA_DEVICE_INDEX = (config.CAMERA_DEVICE_INDEX + 1) % 10
    else:
        config.CAMERA_DEVICE_INDEX = (config.CAMERA_DEVICE_INDEX - 1) % 10
    print(f"Camera device index: {config.CAMERA_DEVICE_INDEX}")


def _cleanup_all_processes(buttons):
    """Stop all running processes on shutdown."""
    for key in list(proc_queues.keys()):
        if is_running(key):
            stop_process(key)
    try:
        stop_console_viewer()
    except Exception:
        pass


def _draw_help_text(screen, font):
    """Draw help text at bottom."""
    ui.draw_centered_text(screen, "Click to start/stop processes", UI_WIDTH // 2, UI_HEIGHT - 30, font, ui.COLOR_TEXT_DIM)

# process lifecycle helpers are provided by helpers/process_manager

def run_gui():
    """Run the launcher GUI."""
    screen, clock = ui.create_window(UI_WIDTH, UI_HEIGHT, "3DS Automation Hub")

    font_title = ui.init_font(32)
    font_normal = ui.init_font(22)
    font_small = ui.init_font(18)
    
    # Build button configs and compute layout
    buttons = _build_button_configs()
    btn_x, start_y = _compute_button_layout(buttons)
    console_btn_rect = _compute_console_button_rect()

    running = True
    cam_box_rect = None
    while running:
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                running = False
            elif evt.type == pygame.MOUSEBUTTONDOWN:
                mx, my = evt.pos
                
                # Check console toggle button
                if evt.button == 1 and console_btn_rect.collidepoint(mx, my):
                    _handle_console_button_click()
                    continue
                
                # Check camera index box
                if cam_box_rect and cam_box_rect.collidepoint(mx, my):
                    _handle_camera_index_click(increment=(evt.button == 1))
                    continue

                # Check process buttons
                if evt.button == 1:
                    for i, btn in enumerate(buttons):
                        btn_y = start_y + i * (UI_BUTTON_HEIGHT + UI_BUTTON_GAP)
                        if btn_x <= mx <= btn_x + UI_BUTTON_WIDTH and btn_y <= my <= btn_y + UI_BUTTON_HEIGHT:
                            _handle_process_button_click(btn)
                            break

        # Drain process queues and forward to console
        _drain_process_queues()

        # Draw
        screen.fill(ui.COLOR_BG)
        _draw_title(screen, font_title)
        _draw_console_button(screen, font_small, console_btn_rect)
        
        # Draw all process buttons
        for i, btn in enumerate(buttons):
            btn_y = start_y + i * (UI_BUTTON_HEIGHT + UI_BUTTON_GAP)
            _draw_process_button(screen, font_normal, btn, btn_x, btn_y)
            
            # Draw camera index box next to Scene Detect button
            if i == 0:
                cam_box_rect = _draw_camera_index_box(screen, font_small, btn_x, btn_y)
        
        _draw_help_text(screen, font_normal)
        
        pygame.display.flip()
        clock.tick(10)  # Lower refresh rate for status monitoring

    # Cleanup
    _cleanup_all_processes(buttons)
    pygame.quit()


if __name__ == "__main__":
    try:
        run_gui()
    except KeyboardInterrupt:
        pass
