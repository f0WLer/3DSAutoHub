"""Scene detection utilities and main loop.

This module captures camera frames, locates the 3DS screen area, and
matches configured target images. When a target is confidently matched
it triggers mapped actions (start/stop sequences or send Discord
notifications). The module contains small helper functions used by the
interactive debug UI.
"""

import cv2
import numpy as np
import time
import sys
from pathlib import Path
from typing import Dict, Any, List

sys.path.append(str(Path(__file__).resolve().parent.parent))

from helpers.paths import BASE_DIR, TARGET_DIR, CONTROLLERS_DIR  # noqa: E402
from helpers.manager_client import send_manager_cmd  # noqa: E402
from helpers.discord_notify import notify as discord_notify  # noqa: E402

# Configuration
# Map target image files to an action:
# - Path to script: start via controller_manager (STOP_AND_START).
# - None/"": stop any running sequence.
# - "DISCORD:": save a screenshot and send it via the Discord bot.
from helpers.config import (
    TARGET_SCRIPT_MAP,
    USE_CLAHE,
    CLAHE_CLIP,
    CLAHE_TILE,
    MIN_SCREEN_AREA,
    MATCH_THRESHOLD,
    DETECTION_COOLDOWN,
    PEEK_FLAG_NAME,
    PEEK_OUTPUT_NAME,
    CAMERA_DEVICE_INDEX,
    get_clahe,
)  # noqa: E402

# Thresholds are defined in helpers.config

# Contrast / preprocessing tweaks are centralized in vision.config

# Matching behavior (matching implementation moved to vision.match)
# Ratio-test configuration is handled in vision.match; keep defaults there.

# CLAHE instance used for preprocessing frames
clahe = get_clahe(USE_CLAHE, CLAHE_CLIP, CLAHE_TILE)

from vision.targets import load_targets  # noqa: E402
from vision.match import match_targets  # noqa: E402
from vision.utils import order_points, stack_images_vertically  # noqa: E402

targets = load_targets(TARGET_SCRIPT_MAP)
# Track Discord notifier process to avoid repeated prompts
discord_proc = None
# On-demand peek trigger file
from datetime import datetime
PEEK_FLAG_PATH = TARGET_DIR / PEEK_FLAG_NAME
PEEK_OUTPUT_PATH = TARGET_DIR / PEEK_OUTPUT_NAME
last_saved_ts = 0.0

# Mouse callback for ROI selection
drawing = False  # True if mouse is pressed
ix, iy = -1, -1  # initial click coordinates
roi = None  # fallback ROI rectangle (x, y, w, h)


def mouse_callback(event, x, y, flags, param):
    """Mouse callback used by the OpenCV window to select a fallback ROI.

    Left-drag sets a rectangular fallback region when automatic
    detection fails.
    """
    global ix, iy, drawing, roi

    if event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        ix, iy = x, y
        roi = None  # reset fallback ROI when starting a new selection

    elif event == cv2.EVENT_MOUSEMOVE:
        if drawing:
            pass  # dynamic rectangle drawing handled in main loop

    elif event == cv2.EVENT_LBUTTONUP:
        drawing = False
        x0, y0 = min(ix, x), min(iy, y)
        w, h = abs(x - ix), abs(y - iy)
        if w > 10 and h > 10:
            roi = (x0, y0, w, h)
            print(f"Fallback ROI set to: {roi}")


# Screen detection
def detect_screen(
    frame: np.ndarray, frame_debug: np.ndarray, targets: List[Dict[str, Any]]
) -> np.ndarray:
    """Detect 3DS screen in frame using edge detection + contour approximation.
    Returns screen_box (4 corners) or None if not found.
    """
    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Preprocess with CLAHE to improve contrast for dark scenes
    proc_full = clahe.apply(gray_frame) if clahe is not None else gray_frame
    blurred = cv2.GaussianBlur(proc_full, (5, 5), 0)

    # Auto Canny thresholds based on median to adapt to brightness
    sigma = 0.33
    v = np.median(blurred)
    lower = int(max(0, (1.0 - sigma) * v))
    upper = int(min(255, (1.0 + sigma) * v))
    edges = cv2.Canny(blurred, lower, upper)

    # Morphological closing to fill gaps in edges
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    screen_box = None
    # compute expected aspect from loaded targets (if any)
    target_aspect = np.mean([t["w"] / t["h"] for t in targets]) if targets else 1.0

    # find largest 4-point contour that looks like a screen
    best_area = 0
    for cnt in contours:
        epsilon = 0.02 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, epsilon, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            area = cv2.contourArea(approx)
            x, y, w, h = cv2.boundingRect(approx)
            aspect = float(w) / (h + 1e-6)

            cv2.putText(
                frame_debug,
                f"Area: {int(area)}",
                (x, y - 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 255),
                2,
            )

            # accept if area large enough and aspect roughly matches targets
            ar_ratio = aspect / (target_aspect + 1e-6)
            if area > MIN_SCREEN_AREA and 0.4 <= ar_ratio <= 2.5:
                if area > best_area:
                    best_area = area
                    screen_box = approx

    if screen_box is not None:
        cv2.polylines(frame_debug, [screen_box], True, (255, 0, 0), 2)
        x, y, w, h = cv2.boundingRect(screen_box)
        cv2.putText(
            frame_debug,
            "Screen candidate",
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 0, 0),
            2,
        )
    return screen_box


# ----------------- Action Helpers -----------------
def _start_mapped_script(script: str) -> None:
    print(f"Requesting manager to STOP_AND_START: {script}")
    ok, resp = send_manager_cmd(f"STOP_AND_START {script}")
    print("Manager response:", resp if ok else f"ERR {resp}")


def _stop_active_sequence(best_target: Dict[str, Any]) -> None:
    print(
        f"Requesting manager to STOP (no script mapped for {best_target.get('name','unknown')})"
    )
    ok, resp = send_manager_cmd("STOP")
    print("Manager response:", resp if ok else f"ERR {resp}")


# ----------------- Handle Detection Action -----------------
def handle_detection_action(
    best_target: Dict[str, Any], current_time: float, last_screen_bgr: np.ndarray
) -> None:
    """Trigger script/Discord notification when target is detected."""
    script = best_target.get("script")
    last_ts = best_target.get("_last_trigger", 0)
    if current_time - last_ts >= DETECTION_COOLDOWN:
        try:
            if script and str(script).startswith("DISCORD:"):
                # Avoid launching multiple bots: if one is running, skip
                global discord_proc
                if discord_proc is not None and discord_proc.poll() is None:
                    # still awaiting confirmation; defer further prompts
                    print("Discord notifier already running; skipping new prompt.")
                else:
                    # First stop any running sequence to prevent overlap
                    try:
                        ok, resp = send_manager_cmd("STOP")
                        print("Manager response:", resp if ok else f"ERR {resp}")
                    except Exception as e:
                        print(f"Failed to stop manager before Discord notify: {e}")

                    # Save screenshot and notify Discord
                    if last_screen_bgr is not None:
                        try:
                            output_path = TARGET_DIR / "output.png"
                            cv2.imwrite(str(output_path), last_screen_bgr)
                            print(
                                f"Saved {output_path.name}, launching Discord notification for {best_target['name']}"
                            )
                            discord_proc = discord_notify(output_path)
                        except Exception as e:
                            print(f"Failed to save/notify Discord: {e}")
                    else:
                        print("No screen image available for Discord notification")
            elif script:
                _start_mapped_script(script)
            else:
                _stop_active_sequence(best_target)
            best_target["_last_trigger"] = current_time
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            name = best_target.get('name', 'unknown')
            script_info = best_target.get('script', 'None')
            print(f"Failed to contact manager for {name} (script={script_info}): {e}\n{tb}")


# ----------------- Main Loop -----------------
def main():
    """Main detection loop: capture frames, detect screen, match targets, trigger actions."""
    cap = cv2.VideoCapture(CAMERA_DEVICE_INDEX)
    cv2.namedWindow("Camera Feed")
    cv2.setMouseCallback("Camera Feed", mouse_callback)

    NO_DETECTION_THRESHOLD = 5  # number of frames before fallback activates
    no_detection_counter = 0

    # For matches stats
    matches_history = []
    HISTORY_DURATION = 1.0  # seconds
    last_update_time = time.time()
    highest_matches_last_sec = 0
    # store latest warped screen (no match dots) for saving with 'p'
    last_screen_bgr = None

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_debug = frame.copy()

        # ---------- Screen Detection ----------
        screen_box = detect_screen(frame, frame_debug, targets)

        if screen_box is None:
            no_detection_counter += 1
        else:
            no_detection_counter = 0  # reset if detected

        # ---------- If no screen detected, fallback to ROI ----------
        use_fallback = False
        if (
            screen_box is None
            and roi is not None
            and no_detection_counter >= NO_DETECTION_THRESHOLD
        ):
            x, y, w, h = roi
            screen_box = np.array(
                [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], dtype=np.float32
            )
            use_fallback = True
            cv2.polylines(
                frame_debug, [screen_box.astype(np.int32)], True, (0, 165, 255), 2
            )
            cv2.putText(
                frame_debug,
                "Fallback ROI",
                (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 165, 255),
                2,
            )

        # ---------- Target Matching (multi-target) ----------
        if screen_box is not None:
            current_time = time.time()
            best = match_targets(frame, screen_box, targets)
            matches_count = best["matches_count"]

            # Update matches history and highest matches for display
            matches_history.append((current_time, matches_count))
            matches_history = [
                (t, m)
                for (t, m) in matches_history
                if current_time - t <= HISTORY_DURATION
            ]
            if current_time - last_update_time >= 1.0:
                highest_matches_last_sec = (
                    max(m for (t, m) in matches_history) if matches_history else 0
                )
                last_update_time = current_time

            # If best target exceeded threshold, visualize and optionally run mapped script
            if best["target"] is not None and matches_count > MATCH_THRESHOLD:
                pts = screen_box.reshape(4, 2).astype(np.float32)
                pts = order_points(pts)
                color = (0, 255, 0) if not use_fallback else (0, 140, 255)
                cv2.polylines(frame_debug, [np.int32(pts)], True, color, 3)

                x_text, y_text = map(int, pts[0])
                text = f"Detected: {best['target']['name']}"
                if use_fallback:
                    text += " (Fallback ROI)"
                cv2.putText(
                    frame_debug,
                    text,
                    (x_text, y_text - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    color,
                    2,
                )

                # Trigger action
                handle_detection_action(
                    best["target"], current_time, best.get("screen_bgr")
                )

            # ---------- Debug Visuals ----------
            # If we have a best match, show its target image on top; otherwise show first target
            display_target = (
                best["target"] if best["target"] is not None else targets[0]
            )
            target_gray = display_target["gray"]
            screen_gray = (
                best["screen_gray"]
                if best["screen_gray"] is not None
                else np.zeros_like(target_gray)
            )
            match_vis = (
                best["match_vis"]
                if best["match_vis"] is not None
                else cv2.cvtColor(screen_gray, cv2.COLOR_GRAY2BGR)
            )

            combined_debug = stack_images_vertically(
                [target_gray, screen_gray, match_vis]
            )

            # keep the original warped BGR (no match dots) for saving
            last_screen_bgr = (
                best.get("screen_bgr") if best.get("screen_bgr") is not None else None
            )

            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            color = (0, 255, 255)
            thickness = 1
            margin = 5

            target_h = target_gray.shape[0]

            text_pos_y = target_h + margin + 15
            text_pos_x = margin

            cv2.putText(
                combined_debug,
                f"Matches: {matches_count}",
                (text_pos_x, text_pos_y),
                font,
                font_scale,
                color,
                thickness,
            )
            cv2.putText(
                combined_debug,
                f"Max last sec: {highest_matches_last_sec}",
                (text_pos_x + 120, text_pos_y),
                font,
                font_scale,
                color,
                thickness,
            )

            cv2.imshow("Debug Combined", combined_debug)

        # Draw fallback ROI dynamically if needed (optional)
        if drawing and roi:
            x, y, w, h = roi
            cv2.rectangle(frame_debug, (x, y), (x + w, y + h), (0, 255, 255), 1)

        # Main camera feed
        cv2.imshow("Camera Feed", frame_debug)

        # ----------------- On-demand Peek Handling -----------------
        # If a peek flag is present, save the most recent warped screen or current frame
        try:
            if PEEK_FLAG_PATH.exists():
                img_to_save = None
                if last_screen_bgr is not None:
                    img_to_save = last_screen_bgr
                else:
                    # fall back to current frame
                    img_to_save = frame
                if img_to_save is not None:
                    cv2.imwrite(str(PEEK_OUTPUT_PATH), img_to_save)
                    last_saved_ts = time.time()
                    print(f"Saved on-demand peek to {PEEK_OUTPUT_PATH.name} at {datetime.now().strftime('%H:%M:%S')}\n")
                # remove the flag regardless to avoid repeated writes
                try:
                    PEEK_FLAG_PATH.unlink()
                except Exception:
                    pass
        except Exception as e:
            print(f"Peek handling error: {e}")

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break
        elif k == ord("p"):
            # save the last warped screen (no match dots) as target.png
            if last_screen_bgr is not None:
                try:
                    cv2.imwrite("target.png", last_screen_bgr)
                    print("Saved target.png")
                except Exception as e:
                    print("Failed to save target.png:", e)
            else:
                print("No screen image available to save")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
