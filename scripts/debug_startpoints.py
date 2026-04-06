"""Debug starting points: check where curves start/end and compare to X ticks."""
import cv2
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer

a = KingfisherAnalyzer()

test_images = [
    "data/raw/2026-02-14_00-00.png",
    "data/raw/2026-02-17_06-00.png",
    "data/raw/2026-02-22_06-00.png",
]

for path in test_images:
    print(f"\n{'='*70}")
    print(f"Image: {path}")
    img = cv2.imread(path)
    content = a._detect_content_region(img)
    chart = a._estimate_chart_data_area(content)
    green_x = a._detect_green_line_x(img, content)
    current_price = a._ocr_current_price(img, content, green_x)
    x_map = a._build_x_axis_mapping(img, content, chart, green_x, current_price)
    y_map = a._build_y_axis_mapping(img, content, chart)

    short_px = a._trace_short_curve(img, chart, green_x)
    long_px = a._trace_long_curve(img, chart, green_x)

    short_vals = [(x_map.pixel_to_value(px), y_map.pixel_to_value(py)) for px, py in short_px]
    long_vals = [(x_map.pixel_to_value(px), y_map.pixel_to_value(py)) for px, py in long_px]

    print(f"  Chart: ({chart.x1},{chart.y1})-({chart.x2},{chart.y2}), green_x={green_x}")
    print(f"  X ticks: {[(t.pixel, t.value) for t in x_map.ticks[:3]]} ... {[(t.pixel, t.value) for t in x_map.ticks[-3:]]}")
    print(f"  Y ticks: {[(t.pixel, t.value) for t in y_map.ticks[:3]]} ... {[(t.pixel, t.value) for t in y_map.ticks[-3:]]}")
    print(f"  Current price: {current_price}")

    if short_px:
        first_sp = short_px[0]
        last_sp = short_px[-1]
        print(f"  Short curve: {len(short_px)} pts, px range [{first_sp[0]}-{last_sp[0]}]")
        print(f"    First point: px=({first_sp[0]},{first_sp[1]}) -> price={x_map.pixel_to_value(first_sp[0]):.1f}, cum={y_map.pixel_to_value(first_sp[1]):.1f}")
        print(f"    Last  point: px=({last_sp[0]},{last_sp[1]}) -> price={x_map.pixel_to_value(last_sp[0]):.1f}, cum={y_map.pixel_to_value(last_sp[1]):.1f}")
        scm = max(v for _, v in short_vals)
        first_max_i = next(i for i, (p, v) in enumerate(short_vals) if v == scm)
        print(f"    Cum max={scm:.1f} first at index {first_max_i}, price={short_vals[first_max_i][0]:.1f}")
        print(f"    First 5 cums: {[round(v,1) for _,v in short_vals[:5]]}")
        print(f"    Last 5 cums:  {[round(v,1) for _,v in short_vals[-5:]]}")

    if long_px:
        first_lp = long_px[0]
        last_lp = long_px[-1]
        print(f"  Long curve: {len(long_px)} pts, px range [{first_lp[0]}-{last_lp[0]}]")
        print(f"    First point: px=({first_lp[0]},{first_lp[1]}) -> price={x_map.pixel_to_value(first_lp[0]):.1f}, cum={y_map.pixel_to_value(first_lp[1]):.1f}")
        print(f"    Last  point: px=({last_lp[0]},{last_lp[1]}) -> price={x_map.pixel_to_value(last_lp[0]):.1f}, cum={y_map.pixel_to_value(last_lp[1]):.1f}")
        lcm = max(v for _, v in long_vals)
        last_max_i = len(long_vals) - 1 - next(i for i, (p, v) in enumerate(reversed(long_vals)) if v == lcm)
        print(f"    Cum max={lcm:.1f} last at index {last_max_i}/{len(long_vals)}, price={long_vals[last_max_i][0]:.1f}")
        print(f"    First 5 cums: {[round(v,1) for _,v in long_vals[:5]]}")
        print(f"    Last 5 cums:  {[round(v,1) for _,v in long_vals[-5:]]}")
