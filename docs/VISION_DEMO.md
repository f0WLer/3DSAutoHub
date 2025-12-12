# Vision Matching Demo

This demo exercises the `vision` pipeline end-to-end with synthetic data. It
creates a target image (rectangle outline, circle, and text) and embeds it into
a larger frame with perspective distortion, then runs matching via
`vision.match.match_targets()`.

## Run

```powershell
python -m vision.test_match_demo
```

A window will briefly display the warped screen region with red dots marking
matched keypoints. The script also prints the match count.

## What is a "good" match count?

- On the synthetic demo, ~50–100 matches is typical and sufficient to confirm
a strong match. Your environment may vary slightly based on OpenCV version and
machine performance.
- In real camera frames, expect lower counts due to noise, blur, and lighting.
Start with a detection threshold around 150–250 and tune per target.

## Tuning Tips

- Increase robustness:
  - Enable CLAHE (default) to improve local contrast.
  - Increase ORB features (`ORB_FEATURES` in `vision.match.py`) if your scene is
    detailed or high-resolution.
- Reduce false positives:
  - Use Lowe's ratio test (default) and adjust `RATIO_TEST` (e.g., 0.7–0.8).
  - Tighten your detection threshold (`MATCH_THRESHOLD` in `scenedetect.py`).
- Improve geometry reliability:
  - Ensure the screen detection or ROI selection is accurate; perspective
    warping quality directly impacts descriptor matching.

## Notes

- The demo is self-contained (no external assets). It simulates typical geometry
and contrast conditions for quick validation.
- For your actual targets, use clean, high-contrast reference images and ensure
consistent scaling to your camera capture.
