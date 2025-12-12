"""External console viewer.

Connects to the launcher on a TCP port and renders per-process consoles
in a separate pygame window. Usage:
    python -m helpers.launcher_console <port> <width> <height>
"""

import sys
import socket
import threading
import queue
import pygame


def recv_thread(sock, q):
    buf = b""
    try:
        while True:
            data = sock.recv(4096)
            if not data:
                break
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    decoded = line.decode("utf-8", errors="replace")
                except Exception:
                    decoded = str(line)
                q.put(decoded)
    finally:
        q.put(None)


def main():
    if len(sys.argv) < 4:
        print("Usage: launcher_console.py <port> <width> <height>")
        return
    port = int(sys.argv[1])
    width = int(sys.argv[2])
    height = int(sys.argv[3])

    # Connect to launcher
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect(("127.0.0.1", port))
    except Exception as e:
        print(f"Failed to connect to launcher on port {port}: {e}")
        return

    q = queue.Queue()
    threading.Thread(target=recv_thread, args=(sock, q), daemon=True).start()

    pygame.init()
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Console Viewer")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont(None, 18)

    buffers = {"scenedetect": [], "server": [], "manager": []}

    running = True
    while running:
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                running = False

        # Drain queue
        try:
            while True:
                item = q.get_nowait()
                if item is None:
                    running = False
                    break
                # Expected format: key|line
                if "|" in item:
                    key, line = item.split("|", 1)
                    key = key.strip()
                    buffers.setdefault(key, []).append(line + "\n")
                    # Cap buffer length
                    if len(buffers[key]) > 1000:
                        buffers[key].pop(0)
        except queue.Empty:
            pass

        screen.fill((10, 10, 14))
        panel_h = height // 3
        line_h = font.get_linesize()
        for i, key in enumerate(["scenedetect", "server", "manager"]):
            y = i * panel_h
            pygame.draw.rect(screen, (20, 20, 30), (0, y, width, panel_h))
            lbl = font.render(key, True, (220, 220, 220))
            screen.blit(lbl, (6, y + 4))
            buf = buffers.get(key, [])
            max_lines = max(1, (panel_h - 24) // line_h)
            lines = buf[-max_lines:]
            yoff = y + 24
            for ln in lines:
                txt = ln.rstrip("\n")
                surf = font.render(txt, True, (200, 200, 200))
                screen.blit(surf, (6, yoff))
                yoff += line_h

        pygame.display.flip()
        clock.tick(20)

    try:
        sock.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
