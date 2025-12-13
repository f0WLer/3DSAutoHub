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
try:
    from helpers.config import MANAGER_HOST, MANAGER_PORT, CONTROLLER_HOST, CONTROLLER_PORT
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.config import MANAGER_HOST, MANAGER_PORT, CONTROLLER_HOST, CONTROLLER_PORT

HOST = MANAGER_HOST
PORT = MANAGER_PORT  # control port for start/stop/status

# Only one active sequence at a time
active_proc = None
active_name = None
lock = threading.Lock()
# Clutch: when True, prevent sending to the controller and starting sequences
clutch_enabled = False
state_lock = threading.Lock()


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
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            # Resolve relative script paths against project root
            script_full = (
                script_path
                if os.path.isabs(script_path)
                else os.path.join(project_root, script_path)
            )
            if not os.path.exists(script_full):
                return False, f"Script not found: {script_full}"
            proc = subprocess.Popen([sys.executable, script_full], cwd=project_root)
            active_proc = proc
            active_name = os.path.basename(script_path)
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
            resp = ("OK " if ok else "ERR ") + msg
        elif cmd == "START":
            if not arg:
                resp = "ERR missing script"
            else:
                ok, msg = start_sequence(arg)
                resp = ("OK " if ok else "ERR ") + msg
        elif cmd == "STOP_AND_START":
            if not arg:
                resp = "ERR missing script"
            else:
                stop_sequence()
                ok, msg = start_sequence(arg)
                resp = ("OK " if ok else "ERR ") + msg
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


def run_pygame_gui():
    pygame.init()
    width = 400
    height = 300
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Controller Pad")
    clock = pygame.time.Clock()

    cx = width // 2
    cy = height // 2
    r = 44
    btn_radius = 20
    home_offset = 44

    # Positions: X at 12 o'clock, A at 3, B at 6, Y at 9
    pos = {
        "X": (cx, cy - r, "XUSB_GAMEPAD_Y"),
        "A": (cx + r, cy, "XUSB_GAMEPAD_B"),
        "B": (cx, cy + r, "XUSB_GAMEPAD_A"),
        "Y": (cx - r, cy, "XUSB_GAMEPAD_X"),
        "HOME": (cx, cy + r + home_offset, "XUSB_GAMEPAD_RIGHT_THUMB"),
    }

    font = pygame.font.SysFont(None, 20)

    running = True
    while running:
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                running = False
            elif evt.type == pygame.MOUSEBUTTONDOWN and evt.button == 1:
                mx, my = evt.pos
                # check clutch box area first
                # clutch box anchored top-right
                cb_x = width - 10
                cb_y = 10
                cb_w = 80
                cb_h = 20
                if cb_x - cb_w <= mx <= cb_x and cb_y <= my <= cb_y + cb_h:
                    with state_lock:
                        global clutch_enabled
                        clutch_enabled = not clutch_enabled
                    continue

                # check autoreset button (bottom-right)
                ar_w = 80
                ar_h = 26
                ar_x = width - 10 - ar_w
                ar_y = height - 10 - ar_h
                if ar_x <= mx <= ar_x + ar_w and ar_y <= my <= ar_y + ar_h:
                    # run restart.py via manager (stop current then start)
                    script_path = os.path.join(
                        os.path.dirname(os.path.abspath(__file__)),
                        "sequences",
                        "restart.py",
                    )
                    print("Autoreset requested:", script_path)
                    stop_sequence()
                    ok, msg = start_sequence(script_path)
                    print("Autoreset response:", ok, msg)
                    continue
                for label, (x, y, btn_name) in pos.items():
                    if label == "HOME":
                        # HOME is a rounded rectangle button centered at (x,y)
                        home_w = 88
                        home_h = 34
                        home_rect = pygame.Rect(
                            x - home_w // 2, y - home_h // 2, home_w, home_h
                        )
                        if home_rect.collidepoint(mx, my):
                            press_button_once(btn_name)
                    else:
                        dx = mx - x
                        dy = my - y
                        if dx * dx + dy * dy <= btn_radius * btn_radius:
                            press_button_once(btn_name)

        # draw
        screen.fill((30, 30, 30))
        for label, (x, y, btn_name) in pos.items():
            # draw rounded rectangle for HOME, circles for others
            if label == "HOME":
                home_w = 88
                home_h = 34
                rect = pygame.Rect(x - home_w // 2, y - home_h // 2, home_w, home_h)
                try:
                    pygame.draw.rect(screen, (200, 200, 200), rect, border_radius=8)
                except TypeError:
                    # older pygame: fall back to plain rect
                    pygame.draw.rect(screen, (200, 200, 200), rect)
                txt = font.render(label, True, (10, 10, 10))
                tx = rect.x + rect.width // 2 - txt.get_width() // 2
                ty = rect.y + rect.height // 2 - txt.get_height() // 2
                screen.blit(txt, (tx, ty))
            else:
                pygame.draw.circle(screen, (200, 200, 200), (x, y), btn_radius)
                txt = font.render(label, True, (10, 10, 10))
                tx = x - txt.get_width() // 2
                ty = y - txt.get_height() // 2
                screen.blit(txt, (tx, ty))

        # draw clutch checkbox (top-right)
        cb_x = width - 10
        cb_y = 10
        cb_w = 80
        cb_h = 20
        rect_x = cb_x - cb_w
        pygame.draw.rect(screen, (80, 80, 80), (rect_x, cb_y, cb_w, cb_h))
        with state_lock:
            ce = clutch_enabled
        box_color = (200, 80, 80) if ce else (40, 200, 40)
        # small square inside
        pygame.draw.rect(screen, box_color, (rect_x + 4, cb_y + 4, cb_h - 8, cb_h - 8))
        lbl = font.render("Clutch", True, (220, 220, 220))
        screen.blit(lbl, (rect_x + cb_h, cb_y + 2))

        # draw autoreset button (bottom-right)
        ar_w = 80
        ar_h = 26
        ar_x = width - 10 - ar_w
        ar_y = height - 10 - ar_h
        pygame.draw.rect(screen, (60, 60, 60), (ar_x, ar_y, ar_w, ar_h))
        ar_lbl = font.render("Autoreset", True, (220, 220, 220))
        screen.blit(ar_lbl, (ar_x + 8, ar_y + 4))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    # start control server in background thread
    srv_thread = threading.Thread(target=run_server, daemon=True)
    srv_thread.start()

    # start pygame GUI (this will block until closed)
    try:
        run_pygame_gui()
    except KeyboardInterrupt:
        pass
