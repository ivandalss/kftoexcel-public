"""Check fill detection at left edge of short curve."""
import cv2
import numpy as np
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer

a = KingfisherAnalyzer()
img = cv2.imread("data/raw/2026-02-14_00-00.png")
content = a._detect_content_region(img)
chart = a._estimate_chart_data_area(content)
green_x = a._detect_green_line_x(img, content)

print(f"Chart: ({chart.x1},{chart.y1})-({chart.x2},{chart.y2})")
print(f"Green x: {green_x}")

roi = img[chart.y1:chart.y2, chart.x1:chart.x2]
hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

# Short fill hue range: 125-155
fill_mask = cv2.inRange(hsv, np.array([125, 25, 30]), np.array([155, 255, 255]))
bottom_thresh = int(roi.shape[0] * 0.70)

print(f"\nROI shape: {roi.shape}, bottom_thresh={bottom_thresh}")
print(f"\nChecking columns 0-80 (chart.x1={chart.x1} to {chart.x1+80}):")

for col in range(0, 80, 5):
    col_data = fill_mask[:, col]
    nz = np.nonzero(col_data)[0]
    # Also check raw hue values at this column
    hue_col = hsv[:, col, 0]
    sat_col = hsv[:, col, 1]
    val_col = hsv[:, col, 2]
    bright_rows = np.where(val_col > 30)[0]
    if len(bright_rows) > 0:
        hues = hue_col[bright_rows]
        unique_hues = np.unique(hues)
        hue_str = f"hues={unique_hues[:10]}"
    else:
        hue_str = "no bright pixels"
    
    status = "PASS" if len(nz) >= 3 and int(nz[-1]) >= bottom_thresh else "FAIL"
    print(f"  col={col:3d} (abs_x={chart.x1+col:4d}): fill_px={len(nz):3d}, "
          f"last_nz={int(nz[-1]) if len(nz) else -1:3d}, {status}, {hue_str}")

# Check the exact column where fill first appears
print(f"\nSearching for first column with fill (col_start=0):")
for col in range(0, min(100, roi.shape[1])):
    col_data = fill_mask[:, col]
    nz = np.nonzero(col_data)[0]
    if len(nz) >= 3 and int(nz[-1]) >= bottom_thresh:
        print(f"  FIRST fill column: col={col} (abs_x={chart.x1+col})")
        break
else:
    print("  No fill found in first 100 columns!")
