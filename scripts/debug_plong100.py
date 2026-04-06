"""
Per-image debug of Plong100 detection point.

For each image in data/raw, shows:
  - Chart region, green line, axis ticks
  - Long curve last point (Plong100 candidate) pixel + mapped price
  - Last X-axis tick value
  - Whether Plong100 > last_x_tick (PASS/FAIL)
  - Saves annotated image to data/processed/debug_plong100/ with a red
    circle on the detected Plong100 point.

Usage:
    python scripts/debug_plong100.py [--images data/raw] [--out data/processed/debug_plong100]
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer


def main() -> None:
    parser = argparse.ArgumentParser(description="Debug Plong100 detection")
    parser.add_argument("--images", default="data/raw", help="Input image folder")
    parser.add_argument("--out", default="data/processed/debug_plong100", help="Output debug images folder")
    args = parser.parse_args()

    img_dir = Path(args.images)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = sorted(img_dir.glob("*.png"))
    if not paths:
        print(f"No PNG images found in {img_dir}")
        sys.exit(1)

    a = KingfisherAnalyzer()

    total = 0
    ok_count = 0
    fail_count = 0
    fail_list: list[str] = []

    for path in paths:
        total += 1
        img = cv2.imread(str(path))
        if img is None:
            print(f"[SKIP] {path.name}: cannot read")
            continue

        content = a._detect_content_region(img)
        chart = a._estimate_chart_data_area(content)
        green_x = a._detect_green_line_x(img, content)
        current_price = a._ocr_current_price(img, content, green_x)
        x_map = a._build_x_axis_mapping(img, content, chart, green_x, current_price)
        y_map = a._build_y_axis_mapping(img, content, chart)
        long_px = a._trace_long_curve(img, chart, green_x)

        last_x_tick = x_map.values[-1]

        if not long_px:
            print(f"[FAIL] {path.name}: no long curve detected")
            fail_count += 1
            fail_list.append(path.name)
            continue

        # Plong100 = ultimo punto del long fill (rightmost, extremo mas
        # alejado del precio actual).  El cum en ese punto = long_cum_max.
        long_vals = [
            (x_map.pixel_to_value(px), y_map.pixel_to_value(py))
            for px, py in long_px
        ]

        plong100_px = long_px[-1]
        plong100_price = long_vals[-1][0]
        plong100_cum = long_vals[-1][1]
        passed = plong100_price > last_x_tick

        status = "OK  " if passed else "FAIL"
        if passed:
            ok_count += 1
        else:
            fail_count += 1
            fail_list.append(path.name)

        print(
            f"[{status}] {path.name:45s} "
            f"Plong100=({plong100_px[0]:4d},{plong100_px[1]:4d}) "
            f"price={plong100_price:10.1f}  cum={plong100_cum:8.1f}  "
            f"last_tick={last_x_tick:10.1f}"
        )

        # --- Annotated debug image ---
        debug_img = img.copy()

        # Draw chart region (blue rect)
        cv2.rectangle(debug_img, (chart.x1, chart.y1), (chart.x2, chart.y2), (255, 180, 0), 1)

        # Draw green line
        cv2.line(debug_img, (green_x, chart.y1), (green_x, chart.y2), (0, 255, 0), 1)

        # Draw X-axis ticks (small cyan marks)
        for t in x_map.ticks:
            cv2.line(debug_img, (int(t.pixel), chart.y2 - 5), (int(t.pixel), chart.y2 + 5), (255, 255, 0), 1)

        # Draw long curve trace (yellow dots)
        for px, py in long_px[::3]:
            cv2.circle(debug_img, (px, py), 1, (0, 255, 255), -1)

        # Draw Plong100 point (RED circle, prominent)
        cv2.circle(debug_img, (plong100_px[0], plong100_px[1]), 12, (0, 0, 255), 3)
        cv2.putText(
            debug_img,
            f"Plong100={plong100_price:.0f}",
            (plong100_px[0] - 80, plong100_px[1] - 20),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2,
        )

        # Save annotated image
        out_path = out_dir / path.name
        cv2.imwrite(str(out_path), debug_img)

    print(f"\n{'='*70}")
    print(f"Total: {total}, OK: {ok_count}, FAIL: {fail_count}")
    if fail_list:
        print(f"\nFailing images ({len(fail_list)}):")
        for f in fail_list:
            print(f"  {f}")
    print(f"\nAnnotated images saved to: {out_dir}")


if __name__ == "__main__":
    main()
