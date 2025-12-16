"""Controller manager: control server and simple pygame UI.

This module exposes a small TCP control server used to start/stop
sequence scripts and provides a lightweight pygame-based controller
UI for manual button presses and status monitoring.
"""

import socket
import threading
import subprocess
import sys
import os
import pygame
# Ensure project root is on sys.path when run directly.
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from helpers import ui_components as ui
from helpers.config import (
    MANAGER_HOST,
    MANAGER_PORT,
    CONTROLLER_HOST,
    CONTROLLER_PORT,
    CONTROL_DEFAULT_HOLD,
)

HOST = MANAGER_HOST
PORT = MANAGER_PORT  # control port for start/stop/status

# UI Constants
UI_WIDTH = 400
UI_HEIGHT = 300
UI_BUTTON_RADIUS = 20
UI_CENTER_CIRCLE_RADIUS = 44
UI_HOME_OFFSET = 44
UI_HOME_WIDTH = 88
UI_HOME_HEIGHT = 34
UI_CLUTCH_WIDTH = 80
UI_CLUTCH_HEIGHT = 20
UI_AUTORESET_WIDTH = 80
UI_AUTORESET_HEIGHT = 26
UI_BOT_BUTTON_WIDTH = 100
UI_BOT_BUTTON_HEIGHT = 26

# Only one active sequence at a time
active_proc = None
active_name = None
lock = threading.Lock()
# Clutch: when True, prevent sending to the controller and starting sequences
clutch_enabled = False
state_lock = threading.Lock()


def _project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_script_path(script_path: str) -> str:
    """Resolve a sequence script path relative to project root if needed."""
    if os.path.isabs(script_path):
        return script_path
    return os.path.join(_project_root(), script_path)


def start_sequence(script_path):
    global active_proc, active_name
    with state_lock:
        if clutch_enabled:
            return False, "Clutch engaged"
    with lock:
        if active_proc is not None and active_proc.poll() is None:
            return False, f"Already running: {active_name}"
        try:
            # Run sequences from the project root so package imports like
            # `helpers.controller_client` resolve without sys.path hacks.
            project_root = _project_root()
            # Resolve relative script paths against project root
            script_full = _resolve_script_path(script_path)
            if not os.path.exists(script_full):
                return False, f"Script not found: {script_full}"
            proc = subprocess.Popen([sys.executable, script_full], cwd=project_root)
            active_proc = proc
            active_name = os.path.basename(script_full)
            return True, f"Started: {active_name}"
        except Exception as e:
            return False, str(e)


def stop_sequence():
    global active_proc, active_name
    with lock:
        if active_proc is None:
            return False, "No active sequence"
        if active_proc.poll() is not None:
            # already exited
            active_proc = None
            active_name = None
            return False, "No active sequence"
        try:
            active_proc.terminate()
            try:
                active_proc.wait(timeout=2)
            except Exception:
                active_proc.kill()
            name = active_name
            active_proc = None
            active_name = None
            return True, f"Stopped: {name}"
        except Exception as e:
            return False, str(e)


def status():
    with lock:
        if active_proc is None or active_proc.poll() is not None:
            return "IDLE"
        return f"ACTIVE {active_name}"


def _handle_start(arg: str) -> str:
    if not arg:
        return "ERR missing script"
    ok, msg = start_sequence(arg)
    return f"{'OK' if ok else 'ERR'} {msg}"


def _handle_stop_and_start(arg: str) -> str:
    if not arg:
        return "ERR missing script"
    stop_sequence()
    ok, msg = start_sequence(arg)
    return f"{'OK' if ok else 'ERR'} {msg}"


def _handle_control(arg: str) -> str:
    if not arg:
        return "ERR missing button"
    parts = arg.split()
    button = parts[0].upper()
    hold = float(parts[1]) if len(parts) > 1 else CONTROL_DEFAULT_HOLD
    ok, msg = press_button_once(button, hold_time=hold)
    return f"{'OK' if ok else 'ERR'} {msg}"


def handle_client(conn, addr):
    with conn:
        data = conn.recv(1024).decode().strip()
        if not data:
            return
        parts = data.split(maxsplit=1)
        cmd = parts[0].upper()
        arg = parts[1] if len(parts) > 1 else None

        if cmd == "STATUS":
            resp = status()
        elif cmd == "STOP":
            ok, msg = stop_sequence()
            resp = f"{'OK' if ok else 'ERR'} {msg}"
        elif cmd == "START":
            resp = _handle_start(arg)
        elif cmd == "STOP_AND_START":
            resp = _handle_stop_and_start(arg)
        elif cmd == "CONTROL":
            resp = _handle_control(arg)
        else:
            resp = "ERR unknown command"

        try:
            conn.sendall((resp + "\n").encode())
        except Exception:
            pass


def run_server():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(5)
    print(f"[MANAGER] Control server listening on {HOST}:{PORT}")
    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(
                target=handle_client, args=(conn, addr), daemon=True
            ).start()
    except Exception as e:
        print("[MANAGER] Server stopped:", e)
    finally:
        srv.close()


def send_to_controller(command, timeout=1.0):
    with state_lock:
        if clutch_enabled:
            return False, "Clutch engaged"
    try:
        with socket.create_connection(
            (CONTROLLER_HOST, CONTROLLER_PORT), timeout=timeout
        ) as s:
            s.sendall((command + "\n").encode())
            return True, "SENT"
    except Exception as e:
        return False, str(e)


def press_button_once(button_name, hold_time=0.08):
    # Send PRESS then RELEASE after hold_time (in seconds)
    with state_lock:
        if clutch_enabled:
            return False, "Clutch engaged"
    ok, msg = send_to_controller(f"PRESS {button_name}")
    if not ok:
        return False, msg

    # schedule release in a short timer so GUI remains responsive
    def _release():
        send_to_controller(f"RELEASE {button_name}")

    t = threading.Timer(hold_time, _release)
    t.daemon = True
    t.start()
    return True, "OK"


def _build_button_positions(cx, cy):
    """Build button position map for X/Y/A/B/HOME."""
    r = UI_CENTER_CIRCLE_RADIUS
    return {
        "X": (cx, cy - r, "XUSB_GAMEPAD_Y"),
        "A": (cx + r, cy, "XUSB_GAMEPAD_B"),
        "B": (cx, cy + r, "XUSB_GAMEPAD_A"),
        "Y": (cx - r, cy, "XUSB_GAMEPAD_X"),
        "HOME": (cx, cy + r + UI_HOME_OFFSET, "XUSB_GAMEPAD_RIGHT_THUMB"),
    }


def _build_ui_rects():
    """Build all UI control rectangles."""
    return {
        "clutch": pygame.Rect(UI_WIDTH - 10 - UI_CLUTCH_WIDTH, 10, UI_CLUTCH_WIDTH, UI_CLUTCH_HEIGHT),
        "autoreset": pygame.Rect(UI_WIDTH - 10 - UI_AUTORESET_WIDTH, UI_HEIGHT - 10 - UI_AUTORESET_HEIGHT, UI_AUTORESET_WIDTH, UI_AUTORESET_HEIGHT),
        "bot": pygame.Rect(10, UI_HEIGHT - 10 - UI_BOT_BUTTON_HEIGHT, UI_BOT_BUTTON_WIDTH, UI_BOT_BUTTON_HEIGHT),
    }


def _draw_game_button(screen, font, label, x, y, btn_name):
    """Draw a single game button (circle)."""
    ui.draw_circular_button(screen, (x, y), UI_BUTTON_RADIUS, label, font)


def _draw_home_button(screen, font, x, y):
    """Draw the HOME button (rounded rectangle)."""
    rect = pygame.Rect(
        x - UI_HOME_WIDTH // 2,
        y - UI_HOME_HEIGHT // 2,
        UI_HOME_WIDTH,
        UI_HOME_HEIGHT
    )
    ui.draw_button(screen, rect, "HOME", font)


def _draw_clutch_checkbox(screen, font, clutch_rect):
    """Draw clutch checkbox with current state."""
    with state_lock:
        ce = clutch_enabled
    ui.draw_checkbox(screen, clutch_rect, "Clutch", ce, font)


def _draw_autoreset_button(screen, font, ar_rect):
    """Draw autoreset button."""
    ui.draw_button(screen, ar_rect, "Autoreset", font)


def _draw_bot_button(screen, font, bot_rect, bot_running):
    """Draw Discord bot button with status indicator."""
    btn_color = ui.COLOR_BUTTON_ACTIVE if bot_running else ui.COLOR_BUTTON
    ui.draw_button(screen, bot_rect, "Launch Bot", font, btn_color, ui.COLOR_TEXT)


def _manage_bot_process(global_bot_proc, action="check"):
    """Unified bot process management (check/launch/terminate)."""
    proc = global_bot_proc.get("proc")
    
    if action == "check":
        return proc is not None and proc.poll() is None
    
    elif action == "launch":
        if proc is not None and proc.poll() is None:
            print("[MANAGER] Discord bot already running.")
            return
        try:
            bot_path = os.path.join(_project_root(), "discord_bot", "discord_confirm.py")
            if not os.path.exists(bot_path):
                print("[MANAGER] Discord bot not found:", bot_path)
                return
            global_bot_proc["proc"] = subprocess.Popen([sys.executable, bot_path], cwd=_project_root())
            print("[MANAGER] Discord bot launched.")
        except Exception as e:
            print("[MANAGER] Failed to launch Discord bot:", e)
    
    elif action == "terminate":
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except Exception:
                proc.kill()
            print("[MANAGER] Discord bot stopped.")


def _handle_clutch_click():
    """Toggle clutch state."""
    global clutch_enabled
    with state_lock:
        clutch_enabled = not clutch_enabled


def _handle_autoreset_click():
    """Trigger autoreset sequence."""
    script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sequences", "restart.py")
    stop_sequence()
    ok, msg = start_sequence(script_path)
    print(f"Autoreset: {msg}")


def _handle_game_button_click(mx, my, pos):
    """Check if any game button was clicked and press it."""
    for label, (x, y, btn_name) in pos.items():
        if label == "HOME":
            rect = pygame.Rect(x - UI_HOME_WIDTH // 2, y - UI_HOME_HEIGHT // 2, UI_HOME_WIDTH, UI_HOME_HEIGHT)
            if rect.collidepoint(mx, my):
                press_button_once(btn_name)
                return True
        else:
            if (mx - x) ** 2 + (my - y) ** 2 <= UI_BUTTON_RADIUS ** 2:
                press_button_once(btn_name)
                return True
    return False


def run_pygame_gui():
    """Run the pygame controller UI."""
    screen, clock = ui.create_window(UI_WIDTH, UI_HEIGHT, "Controller Pad")
    font = ui.init_font(20)

    # Build button positions and UI control rects
    pos = _build_button_positions(UI_WIDTH // 2, UI_HEIGHT // 2)
    rects = _build_ui_rects()

    # Track launched Discord bot process
    global_bot_proc = {"proc": None}

    running = True
    while running:
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                running = False
            elif evt.type == pygame.MOUSEBUTTONDOWN and evt.button == 1:
                mx, my = evt.pos
                
                # Check UI controls
                if rects["clutch"].collidepoint(mx, my):
                    _handle_clutch_click()
                elif rects["autoreset"].collidepoint(mx, my):
                    _handle_autoreset_click()
                elif rects["bot"].collidepoint(mx, my):
                    _manage_bot_process(global_bot_proc, "launch")
                else:
                    _handle_game_button_click(mx, my, pos)

        # Draw
        screen.fill(ui.COLOR_BG)
        
        # Draw game buttons
        for label, (x, y, btn_name) in pos.items():
            if label == "HOME":
                _draw_home_button(screen, font, x, y)
            else:
                _draw_game_button(screen, font, label, x, y, btn_name)
        
        # Draw UI controls
        _draw_clutch_checkbox(screen, font, rects["clutch"])
        _draw_autoreset_button(screen, font, rects["autoreset"])
        _draw_bot_button(screen, font, rects["bot"], _manage_bot_process(global_bot_proc, "check"))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()
    _manage_bot_process(global_bot_proc, "terminate")


if __name__ == "__main__":
    # start control server in background thread
    srv_thread = threading.Thread(target=run_server, daemon=True)
    srv_thread.start()

    # start pygame GUI (this will block until closed)
    try:
        run_pygame_gui()
    except KeyboardInterrupt:
        pass
