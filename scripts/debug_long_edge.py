"""Check if long fill extends beyond chart.x2 or stops early."""
import cv2
import numpy as np
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer

a = KingfisherAnalyzer()

for path in ["data/raw/2026-02-14_00-00.png", "data/raw/2026-02-17_06-00.png"]:
    img = cv2.imread(path)
    content = a._detect_content_region(img)
    chart = a._estimate_chart_data_area(content)
    green_x = a._detect_green_line_x(img, content)

    print(f"\n{'='*60}")
    print(f"{path}")
    print(f"Content: ({content.x1},{content.y1})-({content.x2},{content.y2}), w={content.width}")
    print(f"Chart:   ({chart.x1},{chart.y1})-({chart.x2},{chart.y2})")

    # Check fill beyond chart.x2 using FULL content width
    full_roi = img[chart.y1:chart.y2, chart.x1:content.x2]
    hsv = cv2.cvtColor(full_roi, cv2.COLOR_BGR2HSV)
    
    # Long fill hue: 80-100
    fill_mask = cv2.inRange(hsv, np.array([80, 25, 30]), np.array([100, 255, 255]))
    bottom_thresh = int(full_roi.shape[0] * 0.70)
    
    chart_width = chart.x2 - chart.x1
    
    # Check columns near and beyond chart.x2
    print(f"\nLong fill near right edge (chart.x2 at col={chart_width}):")
    for col in range(chart_width - 20, min(full_roi.shape[1], chart_width + 40), 2):
        col_data = fill_mask[:, col]
        nz = np.nonzero(col_data)[0]
        has_fill = len(nz) >= 3 and int(nz[-1]) >= bottom_thresh
        in_chart = "IN " if col < chart_width else "OUT"
        mark = "FILL" if has_fill else "    "
        abs_x = chart.x1 + col
        print(f"  col={col:4d} abs={abs_x:4d} {in_chart} {mark} nz={len(nz):3d}")

    # Find actual last column with long fill
    last_fill_col = -1
    for col in range(full_roi.shape[1] - 1, chart_width - 100, -1):
        col_data = fill_mask[:, col]
        nz = np.nonzero(col_data)[0]
        if len(nz) >= 3 and int(nz[-1]) >= bottom_thresh:
            last_fill_col = col
            break
    
    if last_fill_col >= 0:
        print(f"\nLast fill column: col={last_fill_col} abs={chart.x1 + last_fill_col} "
              f"({'BEYOND' if last_fill_col >= chart_width else 'INSIDE'} chart.x2={chart.x2})")
