"""Self-contained demo test for vision matching pipeline.

Generates a synthetic frame and target image in-memory, computes
ORB descriptors for the target, then runs `match.match_targets()`
against a warped region containing the same pattern.

Run directly:
    python -m vision.test_match_demo
"""

import cv2
import numpy as np
from typing import Dict, Any, List

from vision.match import match_targets
from vision.utils import order_points


def make_synthetic_target(w: int = 200, h: int = 120) -> Dict[str, Any]:
    """Create a simple synthetic grayscale target with shapes/text."""
    img = np.zeros((h, w), dtype=np.uint8)
    cv2.rectangle(img, (10, 10), (w - 10, h - 10), 180, 2)
    cv2.circle(img, (w // 2, h // 2), min(w, h) // 6, 220, -1)
    cv2.putText(img, "DEMO", (20, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 240, 2)

    orb = cv2.ORB_create(nfeatures=1000)
    kp, des = orb.detectAndCompute(img, None)

    return {
        "name": "synthetic_demo",
        "gray": img,
        "w": w,
        "h": h,
        "kp": kp,
        "des": des,
        "script": None,
    }


def make_synthetic_frame_with_region(target: Dict[str, Any]) -> np.ndarray:
    """Embed the target pattern into a larger BGR frame with perspective."""
    H, W = 360, 640
    frame = np.full((H, W, 3), 30, dtype=np.uint8)
    # create a BGR version of target
    tgt_bgr = cv2.cvtColor(target["gray"], cv2.COLOR_GRAY2BGR)

    # warp target slightly to simulate perspective
    src = np.float32(
        [[0, 0], [target["w"], 0], [target["w"], target["h"]], [0, target["h"]]]
    )
    dst = np.float32([[200, 80], [430, 60], [420, 220], [210, 240]])
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(tgt_bgr, M, (W, H))

    mask = np.zeros((H, W), dtype=np.uint8)
    pts = np.int32(dst)
    cv2.fillConvexPoly(mask, pts, 255)
    frame[mask > 0] = warped[mask > 0]

    return frame


def main():
    target = make_synthetic_target()
    frame = make_synthetic_frame_with_region(target)

    # screen_box corresponds to the 4 corners used to unwarp; we reuse dst
    screen_box = np.float32([[200, 80], [430, 60], [420, 220], [210, 240]]).reshape(
        -1, 1, 2
    )

    best = match_targets(frame, screen_box, [target])
    print("Best target:", best["target"]["name"] if best["target"] else None)
    print("Matches count:", best["matches_count"])

    vis = best["match_vis"] if best["match_vis"] is not None else best["screen_bgr"]
    if vis is not None:
        cv2.imshow("Synthetic Match Visualization", vis)
        cv2.waitKey(1000)
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
