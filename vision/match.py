"""Target matching utilities.

This module provides `match_targets()`, which warps a detected screen
region to each target's coordinate space, applies optional CLAHE
preprocessing, computes ORB descriptors, and performs matching against
precomputed target descriptors. It returns the best match along with
debug artifacts (warped images, keypoints, and a visualization).

The CLAHE parameters and matching behavior are configurable via
function arguments or module-level defaults.
"""

import cv2
import numpy as np
from typing import Dict, Any, List

from vision.utils import order_points
from helpers.config import (
    USE_CLAHE as CFG_USE_CLAHE,
    CLAHE_CLIP as CFG_CLAHE_CLIP,
    CLAHE_TILE as CFG_CLAHE_TILE,
)

# Matching / preprocessing settings
# `ORB_FEATURES`: number of ORB keypoints/descriptors to extract per image.
# `TOP_MATCHES_DISPLAY`: number of top match keypoints to draw on debug visuals.
# `USE_RATIO_TEST` / `RATIO_TEST`: Lowe's ratio test parameters to reduce false matches.
ORB_FEATURES = 1000
TOP_MATCHES_DISPLAY = 30
USE_RATIO_TEST = True
RATIO_TEST = 0.75

# CLAHE settings for per-warp preprocessing
# Use CLAHE (Contrast Limited Adaptive Histogram Equalization) on the
# warped screen region before computing descriptors. This helps in low-
# contrast or unevenly lit scenes by improving local contrast without
# amplifying noise as much as global histogram equalization would.
# - `USE_CLAHE`: set False to skip CLAHE preprocessing.
# - `CLAHE_CLIP`: the contrast limit (higher -> stronger contrast boost).
# - `CLAHE_TILE`: grid size for CLAHE tiles; smaller tiles increase local
#    adaptivity but may introduce artifacts if too small.
USE_CLAHE = CFG_USE_CLAHE
CLAHE_CLIP = CFG_CLAHE_CLIP
CLAHE_TILE = CFG_CLAHE_TILE


def match_targets(
    frame: np.ndarray,
    screen_box: np.ndarray,
    targets: List[Dict[str, Any]],
    use_clahe: bool = USE_CLAHE,
    clahe_clip: float = CLAHE_CLIP,
    clahe_tile: tuple = CLAHE_TILE,
) -> Dict[str, Any]:
    """Match configured targets against the warped screen region.

    Returns a dict containing the best match and related debug artifacts.
    """
    pts = screen_box.reshape(4, 2).astype(np.float32)
    pts = order_points(pts)

    best = {
        "target": None,
        "matches_count": 0,
        "screen_gray": None,
        "screen_bgr": None,
        "match_vis": None,
        "kp2": None,
        "des2": None,
    }

    orb = cv2.ORB_create(nfeatures=ORB_FEATURES)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

    for tgt in targets:
        dst_pts = np.array(
            [[0, 0], [tgt["w"], 0], [tgt["w"], tgt["h"]], [0, tgt["h"]]],
            dtype=np.float32,
        )
        M = cv2.getPerspectiveTransform(pts, dst_pts)
        screen_cropped = cv2.warpPerspective(frame, M, (tgt["w"], tgt["h"]))
        screen_gray = cv2.cvtColor(screen_cropped, cv2.COLOR_BGR2GRAY)

        # apply CLAHE to the warped screen region to improve local contrast
        clahe = (
            cv2.createCLAHE(clipLimit=clahe_clip, tileGridSize=clahe_tile)
            if use_clahe
            else None
        )
        proc_screen_gray = (
            clahe.apply(screen_gray) if clahe is not None else screen_gray
        )

        kp2, des2 = orb.detectAndCompute(proc_screen_gray, None)
        matches_count = 0
        match_vis = screen_cropped.copy()
        screen_bgr = screen_cropped.copy()

        if des2 is not None and tgt.get("des") is not None:
            if USE_RATIO_TEST:
                knn = bf.knnMatch(tgt["des"], des2, k=2)
                good = []
                for pair in knn:
                    if len(pair) < 2:
                        continue
                    m, n = pair
                    if m.distance < RATIO_TEST * n.distance:
                        good.append(m)
                matches_count = len(good)
                for m in good[:TOP_MATCHES_DISPLAY]:
                    if m.trainIdx < (len(kp2) if kp2 is not None else 0):
                        pt = tuple(map(int, kp2[m.trainIdx].pt))
                        cv2.circle(match_vis, pt, 3, (0, 0, 255), -1)
            else:
                matches = bf.match(tgt["des"], des2)
                matches = sorted(matches, key=lambda x: x.distance)
                matches_count = len(matches)
                for m in matches[:TOP_MATCHES_DISPLAY]:
                    if m.trainIdx < (len(kp2) if kp2 is not None else 0):
                        pt = tuple(map(int, kp2[m.trainIdx].pt))
                        cv2.circle(match_vis, pt, 3, (0, 0, 255), -1)

        if matches_count > best["matches_count"]:
            best.update(
                {
                    "target": tgt,
                    "matches_count": matches_count,
                    "screen_gray": proc_screen_gray,
                    "screen_bgr": screen_bgr,
                    "match_vis": match_vis,
                    "kp2": kp2,
                    "des2": des2,
                }
            )

    return best
