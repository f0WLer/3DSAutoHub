"""Manual trigger for scene detection actions.

Use this script to simulate a target detection without a camera.

Examples (run from project root):
  - Visual UI (click targets to trigger):
      python vision\test_trigger.py ui
  - Discord notify using an image:
      python vision\test_trigger.py discord --image assets\targets\rowlet.png
  - Start a sequence script:
      python vision\test_trigger.py script controllers\sequences\shinyspam.py
  - Stop any running sequence:
      python vision\test_trigger.py stop
"""

import argparse
import os
import sys
import time

# Ensure project root on sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402
from tkinter import Tk, filedialog  # noqa: E402

from helpers.paths import TARGET_DIR, CONTROLLERS_DIR  # noqa: E402
from helpers.config import TARGET_SCRIPT_MAP  # noqa: E402
from helpers import ui_components as ui  # noqa: E402
from vision.scenedetect import handle_detection_action  # noqa: E402


def load_image_bgr(path: str) -> np.ndarray:
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Image not found or unreadable: {path}")
    return img


def main():
    parser = argparse.ArgumentParser(description="Simulate scenedetect actions.")
    sub = parser.add_subparsers(dest="mode", required=False)

    sub.add_parser("ui", help="Open a clickable UI of targets")

    p_discord = sub.add_parser("discord", help="Trigger Discord notification")
    p_discord.add_argument(
        "--image",
        default=str(TARGET_DIR / "rowlet.png"),
        help="Image path to send (default: assets/targets/rowlet.png)",
    )
    p_discord.add_argument(
        "--name", default="SimulatedTarget", help="Target name for logging"
    )

    p_script = sub.add_parser("script", help="Start a sequence script")
    p_script.add_argument("script_path", help="Path to sequence script to start")
    p_script.add_argument("--name", default="ScriptTarget", help="Target name")

    p_stop = sub.add_parser("stop", help="Stop any running sequence")
    p_stop.add_argument("--name", default="StopTarget", help="Target name")

    args = parser.parse_args()

    # Default to UI mode if no mode specified (e.g., double-click)
    if args.mode is None or args.mode == "ui":
        run_ui()
        return
    elif args.mode == "discord":
        last_screen_bgr = load_image_bgr(args.image)
        best_target = {"name": args.name, "script": "DISCORD:"}
    elif args.mode == "script":
        last_screen_bgr = None
        best_target = {"name": args.name, "script": args.script_path}
    else:  # stop
        last_screen_bgr = None
        best_target = {"name": args.name, "script": None}

    print(f"[TEST] Triggering: mode={args.mode}, target={best_target['name']}, script={best_target['script']}")
    handle_detection_action(best_target, time.time(), last_screen_bgr)
    print("[TEST] Done.")

# ----------------- UI -----------------

# UI Constants
UI_PADDING = 10
UI_ROW_HEIGHT = 40
UI_BUTTON_BAR_HEIGHT = 40
UI_WIDTH = 560
COLOR_BROWSE = (50, 110, 50)
COLOR_BROWSE_ACTIVE = (70, 150, 70)
COLOR_STOP = (110, 50, 50)
COLOR_FILE_BROWSE = (50, 50, 110)


def _derive_name_from_path(p: str) -> str:
    try:
        return os.path.splitext(os.path.basename(p))[0]
    except Exception:
        return str(p)


def _describe_action(script_val) -> str:
    if not script_val:
        return "Stop active sequence"
    s = str(script_val)
    if s.startswith("DISCORD:"):
        return "Discord: send current screen"
    rel = _make_short_path(s)
    return f"Start script: {rel}"


def _short_action(script_val) -> str:
    """Brief action description for row display."""
    if not script_val:
        return "Stop sequence"
    s = str(script_val)
    if s.startswith("DISCORD:"):
        return "Discord notify"
    # Just show the filename
    return os.path.basename(s)


def _make_short_path(path_str: str) -> str:
    """Convert absolute path to project-relative with folder name."""
    try:
        abs_path = os.path.abspath(path_str)
        project_name = os.path.basename(PROJECT_ROOT)
        if abs_path.startswith(PROJECT_ROOT):
            rel = os.path.relpath(abs_path, PROJECT_ROOT)
            return f"{project_name}\\{rel}"
        return path_str
    except Exception:
        return path_str


def _build_target_entries():
    """Build list of target entries from config."""
    entries = []
    for img_path, action in TARGET_SCRIPT_MAP.items():
        img_path_str = str(img_path)
        name = _derive_name_from_path(img_path_str)
        entries.append({
            "label": name,
            "image_path": img_path_str,
            "script": action,
        })
    return entries


def _load_sequence_files():
    """Load all .py files from sequences directory."""
    sequences_dir = CONTROLLERS_DIR / "sequences"
    if sequences_dir.exists():
        return sorted([f for f in sequences_dir.glob("*.py") if f.name != "__init__.py"])
    return []


def _render_tooltip(screen, small_font, hover_desc, hover_pos):
    """Render a multi-line tooltip at the given position."""
    ui.draw_tooltip(screen, hover_desc.split("\n"), hover_pos, small_font, UI_WIDTH)


def _draw_button_bar(screen, font, small_font, mouse_pos, state):
    """Draw the top button bar (Browse & Stop buttons)."""
    browse_btn = pygame.Rect(UI_PADDING, UI_PADDING, 150, 36)
    stop_seq_btn = pygame.Rect(UI_PADDING + 160, UI_PADDING, 120, 36)

    browse_label = "< Back to Targets" if state["browse_mode"] else "Browse & Run >"
    browse_color = COLOR_BROWSE_ACTIVE if state["browse_mode"] else COLOR_BROWSE
    ui.draw_button(screen, browse_btn, browse_label, small_font, browse_color, ui.COLOR_TEXT)
    ui.draw_button(screen, stop_seq_btn, "Stop Sequence", small_font, COLOR_STOP, ui.COLOR_TEXT)

    return browse_btn, stop_seq_btn


def _draw_browse_mode_entries(screen, font, small_font, mouse_pos, all_sequences, entries_start_y):
    """Draw sequence files list in browse mode."""
    hover_desc = None
    hover_pos = None
    
    # First entry: browse for any file
    y = entries_start_y
    rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
    ui.draw_button(screen, rect, "[...] Browse for file", font, COLOR_FILE_BROWSE, ui.COLOR_TEXT)
    
    if rect.collidepoint(mouse_pos):
        hover_desc = "Open file picker to select any script"
        hover_pos = (mouse_pos[0] + 12, mouse_pos[1] + 12)
    
    # Then list all sequence files
    for idx, seq_path in enumerate(all_sequences):
        y = entries_start_y + (idx + 1) * UI_ROW_HEIGHT
        rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
        ui.draw_button(screen, rect, seq_path.name, font, ui.COLOR_BUTTON, ui.COLOR_TEXT)
        
        if rect.collidepoint(mouse_pos):
            hover_desc = _make_short_path(str(seq_path))
            hover_pos = (mouse_pos[0] + 12, mouse_pos[1] + 12)
    
    return hover_desc, hover_pos


def _draw_target_mode_entries(screen, font, small_font, mouse_pos, entries, entries_start_y):
    """Draw target entries list in normal mode."""
    hover_desc = None
    hover_pos = None
    
    for idx, e in enumerate(entries):
        y = entries_start_y + idx * UI_ROW_HEIGHT
        rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
        ui.draw_button(screen, rect, e["label"], font, ui.COLOR_BUTTON, ui.COLOR_TEXT)

        # Secondary text (short action hint)
        hint = _short_action(e["script"])
        ui.draw_text(screen, hint, (rect.right - 100, rect.y + 10), small_font, ui.COLOR_TEXT_DIM)

        if rect.collidepoint(mouse_pos):
            hover_desc = _describe_action(e["script"]) if e["script"] else "Stop active sequence"
            if e["image_path"]:
                hover_desc += f"\nImage: {_make_short_path(e['image_path'])}"
            hover_pos = (mouse_pos[0] + 12, mouse_pos[1] + 12)
    
    return hover_desc, hover_pos


def _trigger_target_action(entry):
    """Execute the action for a target entry."""
    if entry["script"] and str(entry["script"]).startswith("DISCORD:"):
        # Use the mapped image as stand-in for screen
        try:
            img = None
            if entry["image_path"] and os.path.exists(entry["image_path"]):
                img = load_image_bgr(entry["image_path"])
            best_target = {"name": entry["label"], "script": "DISCORD:"}
            handle_detection_action(best_target, time.time(), img)
        except Exception as ex:
            print("Discord trigger failed:", ex)
    elif entry["script"]:
        best_target = {"name": entry["label"], "script": str(entry["script"])}
        handle_detection_action(best_target, time.time(), None)
    else:
        best_target = {"name": entry["label"], "script": None}
        handle_detection_action(best_target, time.time(), None)


def _open_file_picker():
    """Open file picker dialog and return selected path or None."""
    root = Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    sequences_dir = str(CONTROLLERS_DIR / "sequences")
    file_path = filedialog.askopenfilename(
        title="Select sequence script",
        initialdir=sequences_dir,
        filetypes=[("Python files", "*.py"), ("All files", "*.*")]
    )
    root.destroy()
    return file_path if file_path else None


def _trigger_sequence_file(seq_path):
    """Execute a sequence file."""
    print(f"Running sequence: {seq_path}")
    best_target = {"name": seq_path.stem, "script": str(seq_path)}
    handle_detection_action(best_target, time.time(), None)


def _handle_button_bar_click(mx, my, state, screen, width, get_height_func, browse_btn, stop_seq_btn):
    """Handle clicks on the button bar. Returns True if a button was clicked."""
    if browse_btn.collidepoint((mx, my)):
        # Toggle browse mode
        state["browse_mode"] = not state["browse_mode"]
        screen = pygame.display.set_mode((width, get_height_func()))
        return True, screen
    
    if stop_seq_btn.collidepoint((mx, my)):
        # Stop any running sequence
        best_target = {"name": "StopButton", "script": None}
        handle_detection_action(best_target, time.time(), None)
        return True, screen
    
    return False, screen


def _handle_browse_mode_click(mx, my, all_sequences, entries_start_y):
    """Handle clicks in browse mode. Returns True if an item was clicked."""
    # First entry is the browse button
    y = entries_start_y
    browse_rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
    if browse_rect.collidepoint((mx, my)):
        file_path = _open_file_picker()
        if file_path:
            print(f"Running selected script: {file_path}")
            best_target = {"name": os.path.basename(file_path), "script": file_path}
            handle_detection_action(best_target, time.time(), None)
        return True
    
    # Then check sequence file entries
    for idx, seq_path in enumerate(all_sequences):
        y = entries_start_y + (idx + 1) * UI_ROW_HEIGHT
        rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
        if rect.collidepoint((mx, my)):
            _trigger_sequence_file(seq_path)
            return True
    
    return False


def _handle_target_mode_click(mx, my, entries, entries_start_y):
    """Handle clicks in target mode. Returns True if an item was clicked."""
    for idx, e in enumerate(entries):
        y = entries_start_y + idx * UI_ROW_HEIGHT
        rect = pygame.Rect(UI_PADDING, y, UI_WIDTH - UI_PADDING * 2, UI_ROW_HEIGHT - 6)
        if rect.collidepoint((mx, my)):
            _trigger_target_action(e)
            return True
    return False


def run_ui():
    """Main UI loop for the test trigger interface."""
    # Build entries and load sequences
    entries = _build_target_entries()
    all_sequences = _load_sequence_files()

    # UI state
    state = {"browse_mode": False}
    
    def get_height():
        """Calculate window height based on current mode."""
        if state["browse_mode"]:
            return UI_PADDING * 2 + UI_BUTTON_BAR_HEIGHT + UI_ROW_HEIGHT * (len(all_sequences) + 1)
        return UI_PADDING * 2 + UI_BUTTON_BAR_HEIGHT + UI_ROW_HEIGHT * len(entries)
    
    pygame.init()
    pygame.display.set_caption("Scenedetect Test Trigger")
    screen = pygame.display.set_mode((UI_WIDTH, get_height()))
    font = ui.init_font(24)
    small_font = ui.init_font(18)

    def draw():
        """Draw the complete UI frame."""
        screen.fill(ui.COLOR_BG)
        mouse_pos = pygame.mouse.get_pos()

        # Draw button bar
        browse_btn, stop_seq_btn = _draw_button_bar(screen, font, small_font, mouse_pos, state)

        # Draw list entries
        entries_start_y = UI_PADDING + UI_BUTTON_BAR_HEIGHT
        
        if state["browse_mode"]:
            hover_desc, hover_pos = _draw_browse_mode_entries(
                screen, font, small_font, mouse_pos, all_sequences, entries_start_y
            )
        else:
            hover_desc, hover_pos = _draw_target_mode_entries(
                screen, font, small_font, mouse_pos, entries, entries_start_y
            )

        # Draw tooltip if hovering
        if hover_desc and hover_pos:
            _render_tooltip(screen, small_font, hover_desc, hover_pos)

        pygame.display.flip()

    clock = pygame.time.Clock()
    running = True
    
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                
                # Check button bar
                browse_btn = pygame.Rect(UI_PADDING, UI_PADDING, 150, 36)
                stop_seq_btn = pygame.Rect(UI_PADDING + 160, UI_PADDING, 120, 36)
                
                clicked, screen = _handle_button_bar_click(
                    mx, my, state, screen, UI_WIDTH, get_height, browse_btn, stop_seq_btn
                )
                if clicked:
                    continue
                
                # Check list entries
                entries_start_y = UI_PADDING + UI_BUTTON_BAR_HEIGHT
                
                if state["browse_mode"]:
                    if _handle_browse_mode_click(mx, my, all_sequences, entries_start_y):
                        continue
                else:
                    if _handle_target_mode_click(mx, my, entries, entries_start_y):
                        continue

        draw()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
