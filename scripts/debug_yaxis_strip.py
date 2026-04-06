"""Debug Y-axis strip: check pixel intensities and try different OCR configs."""
import cv2
import numpy as np
import pytesseract
from src.infrastructure.kingfisher_analyzer import (
    KingfisherAnalyzer, _preprocess_for_ocr, _AXIS_OCR_THRESH, _AXIS_OCR_SCALE,
    _YAXIS_LABEL_LEFT_FRAC,
)

a = KingfisherAnalyzer()
img = cv2.imread("data/raw/2026-02-16_12-00.png")
content = a._detect_content_region(img)
chart = a._estimate_chart_data_area(content)
w = content.width

print(f"Image shape: {img.shape}")
print(f"Content: ({content.x1},{content.y1})-({content.x2},{content.y2}), w={content.width}, h={content.height}")
print(f"Chart: ({chart.x1},{chart.y1})-({chart.x2},{chart.y2})")

# Current strip
sx1 = content.x1 + int(w * _YAXIS_LABEL_LEFT_FRAC)
sx2 = content.x2 + 5
strip = img[chart.y1:chart.y2, sx1:sx2]
gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
print(f"\nY-axis strip: x={sx1}-{sx2}, y={chart.y1}-{chart.y2}")
print(f"Strip shape: {strip.shape}, gray mean={gray.mean():.1f}, max={gray.max()}, min={gray.min()}")

# Save raw strip
cv2.imwrite("data/processed/debug_ystrip_raw.png", strip)

# Try different thresholds
for thresh in [40, 50, 60, 70, 80, 90]:
    binary = _preprocess_for_ocr(strip, thresh=thresh, scale=_AXIS_OCR_SCALE)
    text = pytesseract.image_to_string(binary, config="--psm 6").strip()
    bright_px = np.sum(binary > 128)
    total_px = binary.size
    print(f"  thresh={thresh}: bright={bright_px}/{total_px} ({100*bright_px/total_px:.1f}%) text={text!r}")

# Try wider strip (more to the left)
for left_frac in [0.88, 0.90, 0.92, 0.93, 0.95]:
    sx1b = content.x1 + int(w * left_frac)
    strip2 = img[chart.y1:chart.y2, sx1b:sx2]
    binary2 = _preprocess_for_ocr(strip2, thresh=_AXIS_OCR_THRESH, scale=_AXIS_OCR_SCALE)
    text2 = pytesseract.image_to_string(binary2, config="--psm 6").strip()
    print(f"  left_frac={left_frac}: x={sx1b}-{sx2} text={text2!r}")

# Try without preprocessing (raw)
text_raw = pytesseract.image_to_string(strip, config="--psm 6").strip()
print(f"\nRaw (no preprocess): {text_raw!r}")

# Check row-by-row intensities in the strip
print("\nRow brightness scan (every 50px):")
for y in range(0, gray.shape[0], 50):
    row = gray[y:y+3, :]
    print(f"  y={y}: mean={row.mean():.1f}, max={row.max()}, bright(>80)={np.sum(row > 80)}")
