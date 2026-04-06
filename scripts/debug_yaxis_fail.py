"""Debug Y-axis fallback for specific failing images."""
import cv2
import pytesseract
from src.infrastructure.kingfisher_analyzer import (
    KingfisherAnalyzer, _preprocess_for_ocr, _AXIS_OCR_THRESH, _AXIS_OCR_SCALE,
    _YAXIS_LABEL_LEFT_FRAC, _parse_number,
)

a = KingfisherAnalyzer()

fail_images = [
    "data/raw/2026-02-16_12-00.png",
    "data/raw/2026-02-16_15-00.png",
    "data/raw/2026-02-16_21-00.png",
    "data/raw/2026-02-19_03-00.png",
]

for path in fail_images:
    img = cv2.imread(path)
    if img is None:
        print(f"SKIP: {path}")
        continue
    content = a._detect_content_region(img)
    chart = a._estimate_chart_data_area(content)
    w = content.width
    sx1 = content.x1 + int(w * _YAXIS_LABEL_LEFT_FRAC)
    sx2 = content.x2 + 5
    strip = img[chart.y1:chart.y2, sx1:sx2]
    binary = _preprocess_for_ocr(strip, thresh=_AXIS_OCR_THRESH, scale=_AXIS_OCR_SCALE)
    
    raw_text = pytesseract.image_to_string(binary, config="--psm 6").strip()
    data = pytesseract.image_to_data(binary, config="--psm 6", output_type=pytesseract.Output.DICT)
    
    tokens = []
    for i, txt in enumerate(data["text"]):
        txt = txt.strip()
        if txt:
            val = _parse_number(txt)
            reliable = val is not None and 50 <= val < 1000
            tokens.append((txt, data["top"][i], val, reliable))
    
    reliable_count = sum(1 for _, _, _, r in tokens if r)
    print(f"\n{path}")
    print(f"  Raw: {raw_text!r}")
    print(f"  Reliable ticks (50-999): {reliable_count}")
    for txt, top, val, rel in tokens:
        mark = "OK" if rel else "  "
        print(f"    {mark} text={txt!r:12s} top={top:5d} val={val}")
