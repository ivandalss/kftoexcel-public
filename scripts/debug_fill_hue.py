"""Compare fill color at left edge between working and failing images."""
import cv2
import numpy as np
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer

a = KingfisherAnalyzer()

for path in ["data/raw/2026-02-17_06-00.png", "data/raw/2026-02-14_00-00.png"]:
    img = cv2.imread(path)
    content = a._detect_content_region(img)
    chart = a._estimate_chart_data_area(content)
    green_x = a._detect_green_line_x(img, content)
    
    roi = img[chart.y1:chart.y2, chart.x1:chart.x2]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    
    print(f"\n{'='*60}")
    print(f"{path}")
    print(f"Chart: ({chart.x1},{chart.y1})-({chart.x2},{chart.y2}), shape={roi.shape}")
    
    # Check first 10 columns in detail: average H, S, V for the fill region (top half)
    for col in range(0, 70, 5):
        h = hsv[:, col, 0]
        s = hsv[:, col, 1]
        v = hsv[:, col, 2]
        # Focus on upper half (where fill top edge would be)
        mid = roi.shape[0] // 2
        h_top = h[:mid]
        s_top = s[:mid]
        v_top = v[:mid]
        # Pixels that could be fill (not pure black background)
        bright = v_top > 20
        if bright.any():
            hm = np.mean(h_top[bright])
            sm = np.mean(s_top[bright])
            vm = np.mean(v_top[bright])
            print(f"  col={col:3d} (abs={chart.x1+col:4d}): H={hm:.0f} S={sm:.0f} V={vm:.0f} "
                  f"bright={bright.sum()}, h_unique={np.unique(h_top[bright])[:8]}")
        else:
            print(f"  col={col:3d} (abs={chart.x1+col:4d}): all dark")
