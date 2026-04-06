"""Debug Y-axis OCR and metric extraction."""
import cv2
import pytesseract
from src.infrastructure.kingfisher_analyzer import (
    KingfisherAnalyzer, _preprocess_for_ocr, _AXIS_OCR_THRESH, _AXIS_OCR_SCALE,
    _YAXIS_LABEL_LEFT_FRAC, _parse_number,
)

a = KingfisherAnalyzer()

# Test multiple images
test_images = [
    "data/raw/2026-02-15_09-00.png",  # original format
    "data/raw/2026-02-17_06-00.png",  # 1920x1080 format
    "data/raw/2026-02-22_06-00.png",  # another 1920x1080
    "data/raw/2026-02-14_03-00.png",  # first image
]

for path in test_images:
    print(f"\n{'='*60}")
    print(f"Image: {path}")
    img = cv2.imread(path)
    if img is None:
        print("  SKIP: cannot read")
        continue

    content = a._detect_content_region(img)
    chart = a._estimate_chart_data_area(content)
    green_x = a._detect_green_line_x(img, content)
    
    # Y-axis strip
    w = content.width
    sx1 = content.x1 + int(w * _YAXIS_LABEL_LEFT_FRAC)
    sx2 = content.x2 + 5
    strip = img[chart.y1:chart.y2, sx1:sx2]
    binary = _preprocess_for_ocr(strip, thresh=_AXIS_OCR_THRESH, scale=_AXIS_OCR_SCALE)
    
    # Raw OCR text
    raw_text = pytesseract.image_to_string(binary, config="--psm 6").strip()
    print(f"  Y-axis raw text: {raw_text!r}")
    
    # Token-by-token
    data = pytesseract.image_to_data(binary, config="--psm 6", output_type=pytesseract.Output.DICT)
    tokens = [(i, data["text"][i].strip(), data["top"][i], data["height"][i], data["line_num"][i], data["word_num"][i])
              for i in range(len(data["text"])) if data["text"][i].strip()]
    print(f"  Tokens:")
    for idx, txt, top, h, line, word in tokens:
        val = _parse_number(txt)
        print(f"    line={line} word={word} text={txt!r} -> val={val}  top={top} h={h}")
    
    # Full analyze
    result = a.analyze(path)
    print(f"  short_cum_max={result.short_cum_max}, long_cum_max={result.long_cum_max}")
    print(f"  Pshort100={result.pshort100}, Plong100={result.plong100}")
    print(f"  current_price={result.current_price}")
