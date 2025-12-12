"""Target loader and descriptor preparation.

Loads target images from disk, applies optional CLAHE preprocessing on
their grayscale versions, and computes ORB keypoints/descriptors. The
resulting list of targets is consumed by the matcher.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, List


def load_targets(
    target_map: Dict[Path, Any],
    use_clahe: bool = True,
    clahe_clip: float = 3.0,
    clahe_tile=(8, 8),
    orb_features: int = 1000,
) -> List[Dict[str, Any]]:
    """Load target images and compute ORB keypoints/descriptors.

    Args:
        target_map: mapping of Path -> script/action
        use_clahe: whether to apply CLAHE to target grayscale images
        clahe_clip, clahe_tile: CLAHE parameters
        orb_features: ORB nfeatures

    Returns:
        List of target dicts with keys: name, path, image, gray, h, w, kp, des, script
    """
    orb = cv2.ORB_create(nfeatures=orb_features)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    clahe = (
        cv2.createCLAHE(clipLimit=clahe_clip, tileGridSize=clahe_tile)
        if use_clahe
        else None
    )

    targets = []
    for tpath, script in target_map.items():
        img = cv2.imread(str(tpath), cv2.IMREAD_COLOR)
        if img is None:
            print(f"Warning: failed to load target image: {tpath}")
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        proc_gray = clahe.apply(gray) if clahe is not None else gray
        h, w = proc_gray.shape
        kp, des = orb.detectAndCompute(proc_gray, None)
        script_val = script if script else None
        targets.append(
            {
                "name": tpath,
                "path": tpath,
                "image": img,
                "gray": proc_gray,
                "h": h,
                "w": w,
                "kp": kp,
                "des": des,
                "script": script_val,
            }
        )

    if not targets:
        raise SystemExit(
            "No target images loaded. Update TARGET_SCRIPT_MAP or target assets."
        )
    return targets
