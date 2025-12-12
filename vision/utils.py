"""Utility functions for geometry and visualization in the vision pipeline."""

import cv2
import numpy as np
from typing import List


def order_points(pts: np.ndarray) -> np.ndarray:
    """Return points ordered as top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def stack_images_vertically(
    img_list: List[np.ndarray], width: int = None
) -> np.ndarray:
    """Resize and vertically stack images for debug visualization.

    Converts grayscale images to BGR, resizes to a common width while
    preserving aspect ratio, then concatenates vertically.
    """
    converted_imgs = []
    if width is None:
        width = max(img.shape[1] for img in img_list)
    for img in img_list:
        if len(img.shape) == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        h, w = img.shape[:2]
        scale = width / w
        new_h = int(h * scale)
        resized = cv2.resize(img, (width, new_h))
        converted_imgs.append(resized)
    return cv2.vconcat(converted_imgs)
