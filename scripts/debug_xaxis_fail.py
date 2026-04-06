"""Debug X-axis OCR failure for larger resolution images."""
import cv2
import numpy as np
import pytesseract
from src.infrastructure.kingfisher_analyzer import (
    KingfisherAnalyzer, _preprocess_for_ocr, _AXIS_OCR_THRESH, _AXIS_OCR_SCALE,
)

a = KingfisherAnalyzer()
img = cv2.imread("data/raw/2026-02-15_09-00.png")
content = a._detect_content_region(img)
chart = a._estimate_chart_data_area(content)
h = content.height

print(f"Image shape: {img.shape}")
print(f"Content: ({content.x1},{content.y1})-({content.x2},{content.y2}), w={content.width}, h={content.height}")
print(f"Chart: ({chart.x1},{chart.y1})-({chart.x2},{chart.y2})")

# Current strip range
strip_y1 = content.y1 + int(h * 0.88)
strip_y2 = content.y1 + int(h * 0.91)
strip = img[strip_y1:strip_y2, content.x1:chart.x2]
binary = _preprocess_for_ocr(strip, thresh=_AXIS_OCR_THRESH, scale=_AXIS_OCR_SCALE)
raw = pytesseract.image_to_string(binary, config="--psm 6").strip()
print(f"\nCurrent strip (0.88-0.91, y={strip_y1}-{strip_y2}): '{raw}'")

# Try wider/different strips
for top, bot in [(0.84, 0.90), (0.85, 0.92), (0.86, 0.91), (0.87, 0.92), (0.88, 0.93)]:
    y1 = content.y1 + int(h * top)
    y2 = content.y1 + int(h * bot)
    strip2 = img[y1:y2, content.x1:chart.x2]
    binary2 = _preprocess_for_ocr(strip2, thresh=_AXIS_OCR_THRESH, scale=_AXIS_OCR_SCALE)
    raw2 = pytesseract.image_to_string(binary2, config="--psm 6").strip()
    print(f"Strip ({top:.2f}-{bot:.2f}, y={y1}-{y2}): '{raw2}'")

# Try different thresholds on current strip
print("\nThreshold sweep:")
for t in [40, 50, 60, 70, 80, 90]:
    binary3 = _preprocess_for_ocr(strip, thresh=t, scale=_AXIS_OCR_SCALE)
    raw3 = pytesseract.image_to_string(binary3, config="--psm 6").strip()
    if raw3:
        print(f"  Thresh {t}: '{raw3}'")

# Save debug image
cv2.imwrite("data/processed/debug_xaxis_fail_strip.png", binary)

# Also check: what does the area below chart look like?
print("\nFull scan y_frac 0.80-0.98:")
for frac_10 in range(80, 99):
    frac = frac_10 / 100
    y = content.y1 + int(h * frac)
    row = cv2.cvtColor(img[y:y+3, content.x1:chart.x2], cv2.COLOR_BGR2GRAY)
    bright = np.sum(row > 100)
    if bright > 10:
        print(f"  frac={frac:.2f} (y={y}): mean={row.mean():.1f}, max={row.max()}, bright_px={bright}")
