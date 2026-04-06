"""Debug script to test axis OCR on the sample Kingfisher image."""
import cv2
import numpy as np
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

img = cv2.imread("data/raw/2026-02-14_00-00.png")
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
h, w = img.shape[:2]
print(f"Image size: {w}x{h}")

# --- Step 1: Examine grayscale at suspected X-axis label region ---
print("\n=== Pixel intensity analysis ===")

# X-axis labels: let's scan different y rows around 745-760
for y in range(740, 770):
    row = gray[y, 354:1500]
    mx = int(np.max(row))
    mean = float(np.mean(row))
    bright = int(np.sum(row > 70))
    if bright > 10:
        print(f"  y={y}: max={mx} mean={mean:.1f} bright_px(>70)={bright}")

# Y-axis: scan x columns around 1500-1567
print()
print("=== Y-axis pixel scan ===")
for x in range(1490, 1570, 5):
    col = gray[300:750, x]
    mx = int(np.max(col))
    mean = float(np.mean(col))
    bright = int(np.sum(col > 70))
    if bright > 5:
        print(f"  x={x}: max={mx} mean={mean:.1f} bright_px(>70)={bright}")

# --- Step 2: Look at the actual labels on X-axis ---
print()
print("=== X-axis region pixel sample ===")
# Let's look at a broader region for x-axis
for y_start, y_end in [(740, 760), (745, 758), (750, 770), (760, 780)]:
    xstrip = gray[y_start:y_end, 354:1500]
    mx = int(np.max(xstrip))
    bright = int(np.sum(xstrip > 70))
    print(f"  y={y_start}-{y_end}: max={mx}, bright(>70)={bright}")

# --- Step 3: Try different thresholds on x-axis ---
print()
print("=== X-axis OCR with different thresholds ===")
# Use the widest plausible range
xstrip = img[740:770, 354:1500]
for thresh in (60, 70, 75, 80, 85, 90, 100):
    xgray = cv2.cvtColor(xstrip, cv2.COLOR_BGR2GRAY)
    scaled = cv2.resize(xgray, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    _, binary = cv2.threshold(scaled, thresh, 255, cv2.THRESH_BINARY)
    text = pytesseract.image_to_string(binary, config="--psm 6").strip()
    if text:
        print(f"  thresh={thresh}: {repr(text)}")

# --- Step 4: Try CLAHE + adaptive thresholding ---
print()
print("=== X-axis with CLAHE + adaptive threshold ===")
xgray = cv2.cvtColor(xstrip, cv2.COLOR_BGR2GRAY)
clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(4, 4))
enhanced = clahe.apply(xgray)
scaled = cv2.resize(enhanced, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
_, binary = cv2.threshold(scaled, 100, 255, cv2.THRESH_BINARY)
text = pytesseract.image_to_string(binary, config="--psm 6").strip()
print(f"  CLAHE+thresh100: {repr(text)}")

adaptive = cv2.adaptiveThreshold(scaled, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 15, -5)
text = pytesseract.image_to_string(adaptive, config="--psm 6").strip()
print(f"  Adaptive: {repr(text)}")

# --- Step 5: Y-axis similar approach ---
print()
print("=== Y-axis with different thresholds ===")
# Try broader x range
for x1, x2 in [(1490, 1567), (1270, 1430), (1400, 1560)]:
    ystrip = img[320:750, x1:x2]
    ygray = cv2.cvtColor(ystrip, cv2.COLOR_BGR2GRAY)
    for thresh in (60, 70, 80):
        scaled = cv2.resize(ygray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        _, binary = cv2.threshold(scaled, thresh, 255, cv2.THRESH_BINARY)
        text = pytesseract.image_to_string(binary, config="--psm 6").strip()
        if text:
            print(f"  x={x1}-{x2} thresh={thresh}: {repr(text)}")

# --- Step 6: Let's also check what the connected components show ---
print()
print("=== Connected components in X-axis strip ===")
xgray = cv2.cvtColor(img[740:770, 354:1500], cv2.COLOR_BGR2GRAY)
_, xbin = cv2.threshold(xgray, 75, 255, cv2.THRESH_BINARY)
num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(xbin, connectivity=8)
for i in range(1, min(num_labels, 30)):
    x, y, cw, ch, area = stats[i]
    if area >= 5 and ch >= 4:
        cx, cy = centroids[i]
        print(f"  comp {i}: x={x+354},y={y+740} w={cw},h={ch} area={area}")

# Save debug images
cv2.imwrite("scripts/xaxis_binary.png", binary)
print("\nSaved scripts/xaxis_binary.png")
