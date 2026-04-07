"""Analisis de screenshots de Kingfisher (liquidation heatmap) via OpenCV + OCR.

Funcionamiento:
  1. Detecta la region de contenido (non-black bounding box).
  2. Dentro de ella ubica header, linea verde, etiquetas de ejes, y fills de curvas.
  3. OCR para header datetime, precio actual, ticks de ejes.
  4. Traza curvas short/long por color de fill y extrae metricas.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from numpy.typing import NDArray

from src.domain.models import KingfisherResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# OCR preprocessing defaults  (ajustados a Kingfisher dark-theme screenshots)
#   - Fondo oscuro ~55-68 grayscale, texto ~100-155
#   - thresh=85, scale=3x probado con imagen real
# ---------------------------------------------------------------------------
_OCR_THRESH = 85
_OCR_SCALE = 3.0

# Axis labels are dimmer and smaller; need lower threshold and higher scale
_AXIS_OCR_THRESH = 70
_AXIS_OCR_SCALE = 4.0

# Proportional layout constants for Kingfisher screenshots
# (derived from sample image analysis relative to content bounding box)
_CHART_TOP_FRAC = 0.10       # chart data starts ~10% below content top
_CHART_BOTTOM_FRAC = 0.87    # chart data ends ~87% down (grid bottom line)
_CHART_RIGHT_FRAC = 0.96     # chart data ends ~96% across (left of Y labels)
_XAXIS_LABEL_TOP_FRAC = 0.88 # X-axis labels start here (below grid line)
_XAXIS_LABEL_BOT_FRAC = 0.93 # X-axis labels end here (above next grid line)
_YAXIS_LABEL_LEFT_FRAC = 0.93  # Y-axis labels start here


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@dataclass
class AxisTick:
    pixel: int
    value: float


@dataclass
class AxisMapping:
    ticks: list[AxisTick]

    @property
    def pixels(self) -> list[float]:
        return [float(t.pixel) for t in self.ticks]

    @property
    def values(self) -> list[float]:
        return [t.value for t in self.ticks]

    def pixel_to_value(self, pixel: float) -> float:
        """Convierte pixel a valor, extrapolando linealmente fuera del rango de ticks."""
        pxs = self.pixels
        vals = self.values
        if len(pxs) < 2:
            return vals[0] if vals else 0.0
        # Extrapolacion lineal fuera del rango (np.interp clampea)
        if pixel <= pxs[0]:
            slope = (vals[1] - vals[0]) / (pxs[1] - pxs[0])
            return vals[0] + slope * (pixel - pxs[0])
        if pixel >= pxs[-1]:
            slope = (vals[-1] - vals[-2]) / (pxs[-1] - pxs[-2])
            return vals[-1] + slope * (pixel - pxs[-1])
        return float(np.interp(pixel, pxs, vals))

    def value_to_pixel(self, value: float) -> float:
        return float(np.interp(value, self.values, [float(p) for p in self.pixels]))


@dataclass
class ChartRegion:
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1


def _parse_number(text: str) -> Optional[float]:
    """Parse a number string that may contain k/M suffix."""
    text = text.strip().lower().replace(",", "").replace(" ", "")
    if not text:
        return None
    multiplier = 1.0
    if text.endswith("k"):
        multiplier = 1_000.0
        text = text[:-1]
    elif text.endswith("m"):
        multiplier = 1_000_000.0
        text = text[:-1]
    text = text.rstrip(".")
    try:
        return float(text) * multiplier
    except ValueError:
        return None


def _preprocess_for_ocr(
    region: NDArray[np.uint8],
    thresh: int = _OCR_THRESH,
    scale: float = _OCR_SCALE,
) -> NDArray[np.uint8]:
    """Convert a BGR/gray region to a clean binary image for OCR."""
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY) if len(region.shape) == 3 else region
    if scale != 1.0:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, binary = cv2.threshold(gray, thresh, 255, cv2.THRESH_BINARY)
    return binary


# ---------------------------------------------------------------------------
# Main analyzer
# ---------------------------------------------------------------------------

class KingfisherAnalyzer:
    """Analiza screenshots de Kingfisher y extrae metricas de liquidacion."""

    _DEFAULT_WIN_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    def __init__(self, tesseract_cmd: Optional[str] = None) -> None:
        import pytesseract as _pt
        self._ocr = _pt
        if tesseract_cmd:
            self._ocr.pytesseract.tesseract_cmd = tesseract_cmd
        elif Path(self._DEFAULT_WIN_TESSERACT).is_file():
            self._ocr.pytesseract.tesseract_cmd = self._DEFAULT_WIN_TESSERACT
            logger.debug("Tesseract auto-detectado: %s", self._DEFAULT_WIN_TESSERACT)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(self, image_path: str, debug_dir: str | None = None) -> KingfisherResult:
        """Analiza un screenshot de Kingfisher y devuelve las metricas."""
        logger.info("Analizando: %s", image_path)
        img = cv2.imread(image_path)
        if img is None:
            raise FileNotFoundError(f"No se puede leer la imagen: {image_path}")

        filename = Path(image_path).name

        # 1. Detectar region de contenido (excluir bordes negros)
        content = self._detect_content_region(img)
        logger.info("  content region: (%d,%d)-(%d,%d)", content.x1, content.y1, content.x2, content.y2)

        # 2. Detectar linea verde (precio actual) — antes de recortar el chart
        green_x = self._detect_green_line_x(img, content)
        logger.info("  green line pixel x: %d", green_x)

        # 3. OCR header (parte superior del contenido)
        datetime_str = self._ocr_header_datetime(img, content)
        logger.info("  datetime: %s", datetime_str)

        # 4. OCR precio actual (label sobre la linea verde)
        current_price = self._ocr_current_price(img, content, green_x)
        logger.info("  current price: %s", current_price)

        # 5. Estimar area de datos del chart (proporcional al content)
        chart = self._estimate_chart_data_area(content)
        logger.info("  chart data: (%d,%d)-(%d,%d)", chart.x1, chart.y1, chart.x2, chart.y2)

        # 6. Mapeos de ejes
        x_mapping = self._build_x_axis_mapping(img, content, chart, green_x, current_price)
        y_mapping = self._build_y_axis_mapping(img, content, chart)
        logger.info(
            "  x-axis: %d ticks [%.1f - %.1f], y-axis: %d ticks [%.1f - %.1f]",
            len(x_mapping.ticks), x_mapping.values[0], x_mapping.values[-1],
            len(y_mapping.ticks), y_mapping.values[0], y_mapping.values[-1],
        )

        # 7. Trazar curvas (pixels) — short a la izquierda, long a la derecha del green
        short_px = self._trace_short_curve(img, chart, green_x)
        long_px = self._trace_long_curve(img, chart, green_x)
        logger.info("  short: %d pts, long: %d pts", len(short_px), len(long_px))

        # 8. Convertir pixels -> valores
        #    Agregar punto sintetico (current_price, 0) en cada curva:
        #    en el precio actual las liquidaciones acumuladas son 0.
        short_vals = [
            (x_mapping.pixel_to_value(px), y_mapping.pixel_to_value(py))
            for px, py in short_px
        ]
        if short_vals:
            short_vals.append((current_price, 0.0))

        long_vals = [
            (x_mapping.pixel_to_value(px), y_mapping.pixel_to_value(py))
            for px, py in long_px
        ]
        if long_vals:
            long_vals.insert(0, (current_price, 0.0))

        # 9. Debug: verificar puntos extremos de las curvas
        #    Plong100 = ultimo punto del long fill (rightmost)
        #    Pshort100 = primer punto del short fill (leftmost)
        if long_px:
            lp = long_px[-1]
            last_xt = x_mapping.values[-1]
            lp_price = x_mapping.pixel_to_value(lp[0])
            lp_cum = y_mapping.pixel_to_value(lp[1])
            logger.info(
                "  Plong100: px=(%d,%d) price=%.1f cum=%.1f | last_xtick=%.1f | OK=%s",
                lp[0], lp[1], lp_price, lp_cum, last_xt, lp_price > last_xt,
            )
        if short_px:
            sp = short_px[0]
            first_xt = x_mapping.values[0]
            sp_price = x_mapping.pixel_to_value(sp[0])
            sp_cum = y_mapping.pixel_to_value(sp[1])
            logger.info(
                "  Pshort100: px=(%d,%d) price=%.1f cum=%.1f | first_xtick=%.1f | OK=%s",
                sp[0], sp[1], sp_price, sp_cum, first_xt, sp_price < first_xt,
            )

        # 10. Extraer metricas
        result = self._build_result(filename, datetime_str, current_price, short_vals, long_vals)

        # 11. Sanity: current_price debe estar entre Pshort12_5 y Plong12_5.
        #     Si no, la lectura del precio fue incorrecta; derivar del eje X.
        if (
            not math.isnan(result.pshort12_5)
            and not math.isnan(result.plong12_5)
            and (result.current_price > result.plong12_5
                 or result.current_price < result.pshort12_5)
        ):
            derived = x_mapping.pixel_to_value(green_x)
            logger.warning(
                "Price sanity fail: %.1f not in [%.1f, %.1f]; "
                "derived from X-axis: %.1f",
                current_price, result.pshort12_5, result.plong12_5, derived,
            )
            # Verificar con el mapping actual
            if result.pshort12_5 <= derived <= result.plong12_5:
                result = self._build_result(
                    filename, datetime_str, derived, short_vals, long_vals,
                )
                logger.info("  Price retry OK (X-axis derived): %.1f", derived)
            else:
                # Reconstruir eje X sin anchor y reintentar
                x_mapping2 = self._build_x_axis_mapping(
                    img, content, chart, green_x, 0.0,
                )
                derived2 = x_mapping2.pixel_to_value(green_x)
                short_vals2 = [
                    (x_mapping2.pixel_to_value(px), y_mapping.pixel_to_value(py))
                    for px, py in short_px
                ]
                long_vals2 = [
                    (x_mapping2.pixel_to_value(px), y_mapping.pixel_to_value(py))
                    for px, py in long_px
                ]
                result2 = self._build_result(
                    filename, datetime_str, derived2, short_vals2, long_vals2,
                )
                if (result2.pshort12_5 <= result2.current_price <= result2.plong12_5):
                    result = result2
                    logger.info(
                        "  Price retry OK (no-anchor rebuild): %.1f", derived2,
                    )
                else:
                    logger.warning(
                        "  Price retry failed; keeping original %.1f", current_price,
                    )

        # 12. Debug: guardar imagen anotada con todos los puntos de curva
        if debug_dir is not None:
            self._save_debug_image(
                img, filename, debug_dir,
                chart, green_x,
                short_px, long_px,
                x_mapping, y_mapping,
                result,
            )

        return result

    # ------------------------------------------------------------------
    # Debug image
    # ------------------------------------------------------------------

    @staticmethod
    def _save_debug_image(
        img: NDArray[np.uint8],
        filename: str,
        debug_dir: str,
        chart: ChartRegion,
        green_x: int,
        short_px: list[tuple[int, int]],
        long_px: list[tuple[int, int]],
        x_mapping: AxisMapping,
        y_mapping: AxisMapping,
        result: KingfisherResult,
    ) -> None:
        """Genera imagen debug con los puntos de curva anotados."""
        out_dir = Path(debug_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        canvas = img.copy()

        # Linea verde (precio actual)
        cv2.line(canvas, (green_x, chart.y1), (green_x, chart.y2), (0, 255, 0), 1)

        # Puntos short (magenta)
        for px, py in short_px:
            cv2.circle(canvas, (px, py), 2, (255, 0, 255), -1)

        # Puntos long (cyan)
        for px, py in long_px:
            cv2.circle(canvas, (px, py), 2, (255, 255, 0), -1)

        # Puntos metrica: buscar pixel X correspondiente a cada precio
        # usando mapping inverso (valor -> pixel)
        metric_items = [
            ("Ps100", result.pshort100, (0, 0, 255)),
            ("Ps50", result.pshort50, (0, 80, 255)),
            ("Ps25", result.pshort25, (0, 140, 255)),
            ("Ps12", result.pshort12_5, (0, 200, 255)),
            ("Price", result.current_price, (0, 255, 0)),
            ("Pl12", result.plong12_5, (255, 200, 0)),
            ("Pl25", result.plong25, (255, 140, 0)),
            ("Pl50", result.plong50, (255, 80, 0)),
            ("Pl100", result.plong100, (255, 0, 0)),
        ]

        x_pixels = np.array(x_mapping.pixels, dtype=float)
        x_values = np.array(x_mapping.values, dtype=float)

        for label, val, color in metric_items:
            if math.isnan(val):
                continue
            # Interpolar valor -> pixel
            px_x = int(np.interp(val, x_values, x_pixels))
            # Linea vertical punteada
            for yy in range(chart.y1, chart.y2, 6):
                cv2.line(canvas, (px_x, yy), (px_x, min(yy + 3, chart.y2)), color, 1)
            # Label
            cv2.putText(
                canvas, f"{label} {val:.0f}",
                (px_x - 30, chart.y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA,
            )

        out_path = out_dir / f"debug_{Path(filename).stem}.png"
        cv2.imwrite(str(out_path), canvas)
        logger.debug("Debug image: %s", out_path)

    # ------------------------------------------------------------------
    # Region detection
    # ------------------------------------------------------------------

    def _detect_content_region(self, img: NDArray[np.uint8]) -> ChartRegion:
        """Detecta el bounding box del area con contenido (excluyendo bordes negros)."""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(gray, 15, 255, cv2.THRESH_BINARY)
        coords = cv2.findNonZero(mask)
        if coords is None:
            h, w = img.shape[:2]
            return ChartRegion(0, 0, w, h)
        rx, ry, rw, rh = cv2.boundingRect(coords)
        return ChartRegion(rx, ry, rx + rw, ry + rh)

    @staticmethod
    def _estimate_chart_data_area(content: ChartRegion) -> ChartRegion:
        """Estima el area de datos del chart usando proporciones fijas del content."""
        h, w = content.height, content.width
        return ChartRegion(
            x1=content.x1,
            y1=content.y1 + int(h * _CHART_TOP_FRAC),
            x2=content.x1 + int(w * _CHART_RIGHT_FRAC),
            y2=content.y1 + int(h * _CHART_BOTTOM_FRAC),
        )

    def _detect_green_line_x(self, img: NDArray[np.uint8], content: ChartRegion) -> int:
        """Encuentra la columna pixel de la linea vertical verde punteada."""
        roi = img[content.y1:content.y2, content.x1:content.x2]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        green_mask = cv2.inRange(hsv, np.array([35, 50, 50]), np.array([85, 255, 255]))
        col_sums = np.sum(green_mask > 0, axis=0)
        if np.max(col_sums) < 5:
            logger.warning("No se detecto linea verde; usando centro del content")
            return content.x1 + content.width // 2
        green_col = int(np.argmax(col_sums))
        return content.x1 + green_col

    # ------------------------------------------------------------------
    # OCR
    # ------------------------------------------------------------------

    def _ocr_text(self, region: NDArray[np.uint8], config: str = "--psm 7") -> str:
        """OCR helper: devuelve texto limpio de una region."""
        binary = _preprocess_for_ocr(region)
        try:
            text = self._ocr.image_to_string(binary, config=config)
        except Exception as exc:
            logger.warning("OCR fallo: %s", exc)
            return ""
        return text.strip()

    def _ocr_header_datetime(self, img: NDArray[np.uint8], content: ChartRegion) -> str:
        """Extrae fecha/hora del header.

        El header esta en las primeras ~30px del content area.
        Formato tipico: 'BTC: MULTI - 02/14/2026 03:00 all leverage'
        """
        y1 = max(0, content.y1 - 5)
        y2 = content.y1 + 35
        x2 = content.x1 + int(content.width * 0.6)
        header = img[y1:y2, content.x1:x2]

        text = self._ocr_text(header, config="--psm 7")
        logger.debug("Header OCR raw: %r", text)

        # Normalizar artefactos OCR comunes en el separador hora:minuto
        text_clean = text.replace("\u00b0", ":").replace("░", ":").replace("—", "-")

        m = re.search(r"(\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2})", text_clean)
        if m:
            return m.group(1)
        m = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2})", text_clean)
        if m:
            return m.group(1)
        # Ultimo intento: OCR lee "-" o "." en vez de ":"
        m = re.search(r"(\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2})[-.](\d{2})", text_clean)
        if m:
            return f"{m.group(1)}:{m.group(2)}"
        logger.warning("No se pudo parsear datetime del header: %r", text)
        return text

    def _ocr_current_price(
        self, img: NDArray[np.uint8], content: ChartRegion, green_x: int,
    ) -> float:
        """Lee el precio actual (label justo encima de la linea verde).

        Prueba multiples umbrales de binarizacion para manejar labels
        con distinto brillo/contraste.
        """
        h = content.height
        y1 = content.y1 + max(20, int(h * 0.04))
        y2 = content.y1 + max(60, int(h * 0.09))
        half_w = max(55, int(content.width * 0.05))
        x1 = max(0, green_x - half_w)
        x2 = min(img.shape[1], green_x + half_w)

        region = img[y1:y2, x1:x2]
        ocr_cfg = "--psm 7 -c tessedit_char_whitelist=0123456789."

        candidates: list[float] = []

        # Multi-threshold: probar varios umbrales y escalas
        for thresh in (70, 80, 85, 90, 100):
            for scale in (_OCR_SCALE, 2.0):
                binary = _preprocess_for_ocr(region, thresh=thresh, scale=scale)
                try:
                    text = self._ocr.image_to_string(binary, config=ocr_cfg).strip()
                except Exception:
                    continue
                val = _parse_number(text)
                if val is not None and val > 100:
                    fixed = self._fix_missing_decimal(val)
                    if 10_000 < fixed < 200_000:
                        logger.debug("Price OCR (thresh=%d,scale=%.0f): %r -> %.1f", thresh, scale, text, fixed)
                        return fixed
                    candidates.append(fixed)

        # Fallback: sin preprocesado
        try:
            text_raw = self._ocr.image_to_string(region, config=ocr_cfg).strip()
            val_raw = _parse_number(text_raw)
            if val_raw is not None and val_raw > 100:
                fixed = self._fix_missing_decimal(val_raw)
                if 10_000 < fixed < 200_000:
                    return fixed
                candidates.append(fixed)
        except Exception:
            pass

        # Usar el mejor candidato si existe
        good = [c for c in candidates if 10_000 < c < 200_000]
        if good:
            return good[0]

        logger.warning("No se pudo leer el precio actual por OCR")
        return float("nan")

    @staticmethod
    def _fix_missing_decimal(val: float) -> float:
        """Corrige OCR que pierde o desplaza el punto decimal en precios BTC.

        Casos:
          - 689018 -> 68901.8  (decimal perdido, valor 10x demasiado grande)
          - 7044.1 -> 70441    (digito perdido, valor 10x demasiado chico)
          - 486    -> 48600?   (3 digitos: demasiado ambiguo, no corregir)
        Rango esperado BTC: ~20_000 - 200_000.
        """
        if val > 200_000:
            corrected = val / 10
            if 10_000 < corrected < 200_000:
                return corrected
        if val < 10_000:
            corrected = val * 10
            if 20_000 < corrected < 200_000:
                return corrected
        return val

    # ------------------------------------------------------------------
    # Axis mapping
    # ------------------------------------------------------------------

    def _build_x_axis_mapping(
        self, img: NDArray[np.uint8], content: ChartRegion, chart: ChartRegion,
        anchor_px: int = 0, anchor_val: float = 0.0,
    ) -> AxisMapping:
        """OCR de etiquetas del eje X (precios) ubicadas debajo del chart data.

        Estrategia:
          1. Full-strip OCR para obtener todos los valores como texto.
          2. Connected components para encontrar posiciones X de cada tick label.
          3. Emparejar valores con posiciones (ambos left-to-right).
        """
        h = content.height
        strip_y1 = content.y1 + int(h * _XAXIS_LABEL_TOP_FRAC)
        strip_y2 = content.y1 + int(h * _XAXIS_LABEL_BOT_FRAC)
        strip = img[strip_y1:strip_y2, content.x1:chart.x2]
        gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY) if len(strip.shape) == 3 else strip

        # --- Paso 1: OCR full-strip para obtener valores ---
        scaled = cv2.resize(gray, None, fx=_AXIS_OCR_SCALE, fy=_AXIS_OCR_SCALE,
                            interpolation=cv2.INTER_CUBIC)
        _, binary = cv2.threshold(scaled, 75, 255, cv2.THRESH_BINARY)
        try:
            raw_text = self._ocr.image_to_string(binary, config="--psm 6").strip()
        except Exception as exc:
            logger.warning("OCR eje X fallo: %s", exc)
            return self._fallback_x_mapping(chart)

        logger.debug("X-axis raw OCR: %r", raw_text)

        # Extraer todos los tokens numericos del texto.
        # OCR a veces pierde el punto decimal ("45658.0" -> "456580").
        # Usar anchor_val para detectar y corregir este caso.
        # Si anchor_val es malo (<1000, OCR parcial), usar bounds por defecto BTC.
        num_tokens = re.findall(r"[\d]+[.]?[\d]*", raw_text)
        if anchor_val > 1_000:
            lo_bound = anchor_val * 0.3
            hi_bound = anchor_val * 2.5
        else:
            lo_bound = 20_000.0
            hi_bound = 200_000.0
        values: list[float] = []
        for tok in num_tokens:
            v = _parse_number(tok)
            if v is None:
                continue
            # Intentar corregir decimal perdido
            if v > hi_bound and v / 10 > lo_bound and v / 10 < hi_bound:
                v = v / 10
            if lo_bound < v < hi_bound:
                values.append(v)

        # --- Paso 2: CC para posiciones de clusters ---
        _, bincc = cv2.threshold(gray, _AXIS_OCR_THRESH, 255, cv2.THRESH_BINARY)
        num_labels, _labels, stats, _centroids = cv2.connectedComponentsWithStats(
            bincc, connectivity=8,
        )

        components: list[tuple[int, int, int, int]] = []
        for i in range(1, num_labels):
            x, y, cw, ch, area = stats[i]
            # Filtrar ruido y grid lines (lineas horizontales anchas)
            if area >= 3 and ch >= 3 and cw < 80:
                components.append((x, y, cw, ch))
        components.sort(key=lambda c: c[0])

        # Agrupar componentes cercanos en clusters
        clusters: list[list[tuple[int, int, int, int]]] = []
        for comp in components:
            if clusters and comp[0] - (clusters[-1][-1][0] + clusters[-1][-1][2]) < 8:
                clusters[-1].append(comp)
            else:
                clusters.append([comp])

        # Centro X de cada cluster
        positions: list[int] = []
        for cluster in clusters:
            cx1 = min(c[0] for c in cluster)
            cx2 = max(c[0] + c[2] for c in cluster)
            cw = cx2 - cx1
            if cw >= 10:  # un tick label tiene al menos 10px de ancho
                positions.append(content.x1 + (cx1 + cx2) // 2)

        logger.debug("X-axis: %d values parsed, %d cluster positions", len(values), len(positions))

        # --- Paso 3: Emparejar valores con posiciones (gap-aware) ---
        ticks: list[AxisTick] = []

        if len(values) >= 2 and len(positions) >= 2:
            if len(values) == len(positions):
                ticks = [AxisTick(pixel=p, value=v) for p, v in zip(positions, values)]
            else:
                # Detectar gaps en la secuencia de valores para alinear correctamente.
                # Los ticks deben estar uniformemente espaciados; un gap ~2x indica
                # que OCR fallo en un label intermedio.
                diffs = [values[i + 1] - values[i] for i in range(len(values) - 1)]
                median_step = float(sorted(diffs)[len(diffs) // 2]) if diffs else 0.0

                # Construir lista expandida: indices de posicion para cada valor
                # (saltando posiciones donde hay gaps)
                pos_indices: list[int] = [0]  # primer valor -> primera posicion
                pos_idx = 0
                for d in diffs:
                    # Cuantas posiciones saltar: round(d / step)
                    skip = max(1, round(d / median_step)) if median_step > 0 else 1
                    pos_idx += skip
                    pos_indices.append(pos_idx)

                # Determinar offset optimo usando el anchor (green line)
                max_idx = pos_indices[-1]
                max_offset = len(positions) - 1 - max_idx
                max_offset = max(0, min(max_offset, len(positions) - len(values)))

                best_offset = 0
                best_err = float("inf")
                for off in range(max_offset + 1):
                    shifted = [pi + off for pi in pos_indices]
                    if shifted[-1] >= len(positions):
                        break
                    # Construir mapping temporal y evaluar vs anchor
                    tmp = [(positions[pi], v) for pi, v in zip(shifted, values)]
                    if anchor_px > 0 and anchor_val > 0 and len(tmp) >= 2:
                        pixels = [t[0] for t in tmp]
                        vals = [t[1] for t in tmp]
                        interp_val = float(np.interp(anchor_px, pixels, vals))
                        err = abs(interp_val - anchor_val)
                        if err < best_err:
                            best_err = err
                            best_offset = off

                shifted = [pi + best_offset for pi in pos_indices]
                for val, pi in zip(values, shifted):
                    if pi < len(positions):
                        ticks.append(AxisTick(pixel=positions[pi], value=val))

        ticks.sort(key=lambda t: t.pixel)
        ticks = self._dedupe_ticks(ticks, min_pixel_gap=20)

        # Validar: los valores deben ser crecientes (eje X = precios crecientes)
        if len(ticks) >= 2:
            mono: list[AxisTick] = [ticks[0]]
            for t in ticks[1:]:
                if t.value > mono[-1].value:
                    mono.append(t)
            ticks = mono

        # Extrapolar ticks para cubrir el ancho completo del chart.
        # Los ticks del eje X estan uniformemente espaciados.
        # Clip: no crear ticks fuera de los limites del chart.
        if len(ticks) >= 2:
            px_step = abs(ticks[1].pixel - ticks[0].pixel)
            val_step = abs(ticks[1].value - ticks[0].value)
            if px_step > 0 and val_step > 0:
                # Extender hacia la izquierda (sin salir del chart)
                while ticks[0].pixel > chart.x1 + px_step // 2:
                    new_px = ticks[0].pixel - px_step
                    if new_px < chart.x1:
                        break
                    new_val = ticks[0].value - val_step
                    ticks.insert(0, AxisTick(pixel=int(new_px), value=round(new_val, 1)))
                # Extender hacia la derecha (sin salir del chart;
                # pixel_to_value extrapola linealmente mas alla del ultimo tick)
                while ticks[-1].pixel < chart.x2 - px_step // 2:
                    new_px = ticks[-1].pixel + px_step
                    if new_px > chart.x2:
                        break
                    new_val = ticks[-1].value + val_step
                    ticks.append(AxisTick(pixel=int(new_px), value=round(new_val, 1)))

        if len(ticks) >= 2:
            logger.debug("X-axis ticks: %s", [(t.pixel, t.value) for t in ticks])
            return AxisMapping(ticks=ticks)

        logger.warning("Solo %d ticks en eje X; usando fallback", len(ticks))
        return self._fallback_x_mapping(chart)

    def _build_y_axis_mapping(
        self, img: NDArray[np.uint8], content: ChartRegion, chart: ChartRegion,
    ) -> AxisMapping:
        """OCR de etiquetas del eje Y (Cum. Liquidations en el borde derecho).

        Estrategia: el OCR lee bien los valores < 1000 (ej 200, 400, 600, 800)
        pero garbles los que llevan sufijo "k" (ej "1.0k" -> "10k", "18", "15k").
        Usamos los ticks confiables (100-999) para calcular el espaciado uniforme
        y reconstruir el eje completo por extrapolacion.

        Probamos multiples umbrales porque 1920x1080 necesita ~80-90 y 1280x720
        funciona mejor con ~70.
        """
        w = content.width
        strip_x1 = content.x1 + int(w * _YAXIS_LABEL_LEFT_FRAC)
        strip_x2 = content.x2 + 5
        strip = img[chart.y1:chart.y2, strip_x1:strip_x2]

        best_reliable: list[tuple[int, float]] = []
        best_all: list[tuple[int, float]] = []

        for thresh in (70, 80, 90):
            binary = _preprocess_for_ocr(strip, thresh=thresh, scale=_AXIS_OCR_SCALE)
            try:
                data = self._ocr.image_to_data(
                    binary, config="--psm 6", output_type=self._ocr.Output.DICT,
                )
            except Exception:
                continue

            reliable: list[tuple[int, float]] = []
            all_ticks: list[tuple[int, float]] = []
            for i, txt in enumerate(data["text"]):
                txt = txt.strip()
                if not txt:
                    continue
                val = _parse_number(txt)
                if val is None or val <= 0:
                    continue
                cy = (data["top"][i] + data["height"][i] / 2) / _AXIS_OCR_SCALE
                pixel_y = chart.y1 + int(cy)
                if 50 <= val < 1000:
                    reliable.append((pixel_y, val))
                # Rango amplio: aceptar tambien valores con sufijo k (1000-10000)
                # y valores limpios como 500, 1000, 1500, etc.
                if 50 <= val <= 10_000:
                    all_ticks.append((pixel_y, val))

            if len(reliable) > len(best_reliable):
                best_reliable = reliable
            if len(all_ticks) > len(best_all):
                best_all = all_ticks

        best_reliable.sort(key=lambda t: t[0])
        best_all.sort(key=lambda t: t[0])

        ticks = self._reconstruct_y_axis(best_reliable, chart)

        if ticks and len(ticks) >= 2:
            logger.debug("Y-axis ticks (reliable): %s", [(t.pixel, t.value) for t in ticks])
            return AxisMapping(ticks=ticks)

        # Fallback: usar rango amplio (incluye valores con sufijo k)
        if len(best_all) >= 2:
            ticks = self._reconstruct_y_axis(best_all, chart)
            if ticks and len(ticks) >= 2:
                logger.debug("Y-axis ticks (wide range): %s", [(t.pixel, t.value) for t in ticks])
                return AxisMapping(ticks=ticks)

        logger.warning("Solo %d ticks confiables en eje Y; usando fallback", len(best_reliable))
        return self._fallback_y_mapping(chart)

    @staticmethod
    def _reconstruct_y_axis(
        reliable: list[tuple[int, float]], chart: ChartRegion,
    ) -> list[AxisTick] | None:
        """Reconstruye el eje Y completo a partir de ticks confiables (100-999).

        Kingfisher usa ejes Y uniformemente espaciados. Los ticks de bajo rango
        (200, 300, 400, 600, 800, 900) se leen bien por OCR; los que llevan "k"
        suelen corromperse. Calculamos el espaciado desde los confiables y
        extrapolamos hacia arriba y abajo.
        """
        if len(reliable) < 2:
            return None

        # Calcular espaciado promedio en pixels y en valores.
        # En Kingfisher, pixel crece hacia abajo y valor decrece.
        n = len(reliable)
        px_gaps = [reliable[i + 1][0] - reliable[i][0] for i in range(n - 1)]
        val_gaps = [reliable[i][1] - reliable[i + 1][1] for i in range(n - 1)]

        # Filtrar gaps negativos (orden inconsistente -> dato malo)
        valid_pairs = [(pg, vg) for pg, vg in zip(px_gaps, val_gaps) if pg > 5 and vg > 0]
        if not valid_pairs:
            return None

        avg_px_step = int(round(sum(g[0] for g in valid_pairs) / len(valid_pairs)))
        avg_val_step = round(sum(g[1] for g in valid_pairs) / len(valid_pairs), 1)

        if avg_px_step <= 0 or avg_val_step <= 0:
            return None

        # Redondear val_step a un multiplo limpio (100, 200, 300, etc.)
        avg_val_step = round(avg_val_step / 100) * 100
        if avg_val_step <= 0:
            avg_val_step = 100.0

        # Usar el tick confiable mas bajo (mayor pixel, menor valor) como ancla
        anchor_px = reliable[-1][0]
        anchor_val = reliable[-1][1]
        # Redondear anchor_val al multiplo mas cercano del step
        anchor_val = round(anchor_val / avg_val_step) * avg_val_step

        ticks: list[AxisTick] = [AxisTick(pixel=anchor_px, value=anchor_val)]

        # Extender hacia arriba (pixel decrece, valor crece)
        px, val = anchor_px, anchor_val
        while px > chart.y1 + avg_px_step // 2:
            px -= avg_px_step
            val += avg_val_step
            ticks.insert(0, AxisTick(pixel=px, value=val))

        # Extender hacia abajo (pixel crece, valor decrece) hasta valor ~0
        px, val = anchor_px, anchor_val
        while val > avg_val_step / 2:
            px += avg_px_step
            val -= avg_val_step
            if val < 0:
                val = 0.0
            ticks.append(AxisTick(pixel=px, value=val))

        return ticks

    @staticmethod
    def _dedupe_ticks(ticks: list[AxisTick], min_pixel_gap: int = 15) -> list[AxisTick]:
        if not ticks:
            return ticks
        deduped = [ticks[0]]
        for t in ticks[1:]:
            if abs(t.pixel - deduped[-1].pixel) >= min_pixel_gap:
                deduped.append(t)
        return deduped

    def _fallback_x_mapping(self, chart: ChartRegion) -> AxisMapping:
        return AxisMapping(ticks=[
            AxisTick(pixel=chart.x1, value=0.0),
            AxisTick(pixel=chart.x2, value=1.0),
        ])

    def _fallback_y_mapping(self, chart: ChartRegion) -> AxisMapping:
        return AxisMapping(ticks=[
            AxisTick(pixel=chart.y2, value=0.0),
            AxisTick(pixel=chart.y1, value=1.0),
        ])

    # ------------------------------------------------------------------
    # Curve tracing
    # ------------------------------------------------------------------

    def _trace_short_curve(
        self, img: NDArray[np.uint8], chart: ChartRegion, green_x: int,
    ) -> list[tuple[int, int]]:
        """Traza la curva short (izquierda del green line).

        El fill short tiene H~125-155 (azul/morado).
        """
        return self._trace_fill_edge(
            img, chart,
            x_start=chart.x1, x_end=green_x,
            hue_range=(125, 155),
            green_x=green_x,
        )

    def _trace_long_curve(
        self, img: NDArray[np.uint8], chart: ChartRegion, green_x: int,
    ) -> list[tuple[int, int]]:
        """Traza la curva long (derecha del green line).

        El fill long tiene H~80-100 (oliva/verde-amarillo).
        Green line columns (H 35-85) are already excluded by _trace_fill_edge.
        """
        return self._trace_fill_edge(
            img, chart,
            x_start=green_x, x_end=chart.x2,
            hue_range=(80, 100),
            green_x=green_x,
        )

    def _trace_fill_edge(
        self,
        img: NDArray[np.uint8],
        chart: ChartRegion,
        x_start: int,
        x_end: int,
        hue_range: tuple[int, int],
        green_x: int = 0,
    ) -> list[tuple[int, int]]:
        """Traza el borde superior del fill de un color dado.

        Devuelve (pixel_x, pixel_y) para cada columna con fill detectado.
        pixel_y es el top-most fill pixel (= curva del cum liq).
        """
        roi = img[chart.y1:chart.y2, chart.x1:chart.x2]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        hue_lo, hue_hi = hue_range
        fill_mask = cv2.inRange(
            hsv,
            np.array([hue_lo, 25, 30]),
            np.array([hue_hi, 255, 255]),
        )

        # Excluir franja inferior (labels del eje X)
        bottom_strip = max(0, roi.shape[0] - 20)
        fill_mask[bottom_strip:, :] = 0

        # Excluir columnas cercanas a la linea verde (evita artefactos de hue)
        if green_x > 0:
            gx_local = green_x - chart.x1
            g_lo = max(0, gx_local - 5)
            g_hi = min(roi.shape[1], gx_local + 6)
            fill_mask[:, g_lo:g_hi] = 0

        # Umbral: el fill real debe extenderse al menos al 70% inferior del
        # chart (la curva siempre baja hasta el eje X).  Los artefactos de
        # la leyenda flotan en la zona superior y no llegan abajo.
        bottom_thresh = int(roi.shape[0] * 0.70)

        points: list[tuple[int, int]] = []
        col_start = max(0, x_start - chart.x1)
        col_end = min(roi.shape[1], x_end - chart.x1)

        for col in range(col_start, col_end):
            col_data = fill_mask[:, col]
            nz = np.nonzero(col_data)[0]
            if len(nz) >= 3 and int(nz[-1]) >= bottom_thresh:
                # Top-most fill pixel = curva
                top_y = int(nz[0])
                points.append((chart.x1 + col, chart.y1 + top_y))

        if len(points) > 10:
            points = self._smooth_curve(points, window=7)

        return points

    @staticmethod
    def _smooth_curve(
        points: list[tuple[int, int]], window: int = 7,
    ) -> list[tuple[int, int]]:
        """Suaviza los valores Y con mediana movil."""
        xs = [p[0] for p in points]
        ys = np.array([p[1] for p in points], dtype=float)
        half = window // 2
        smoothed = []
        for i in range(len(ys)):
            lo = max(0, i - half)
            hi = min(len(ys), i + half + 1)
            smoothed.append((xs[i], int(np.median(ys[lo:hi]))))
        return smoothed

    # ------------------------------------------------------------------
    # Metric extraction
    # ------------------------------------------------------------------

    def _build_result(
        self,
        filename: str,
        datetime_str: str,
        current_price: float,
        short_vals: list[tuple[float, float]],
        long_vals: list[tuple[float, float]],
    ) -> KingfisherResult:
        """Calcula las metricas finales a partir de las curvas en espacio de valores.

        Pshort100 = precio en el extremo izquierdo del fill short (mas alejado del precio actual).
        Plong100  = precio en el extremo derecho del fill long  (mas alejado del precio actual).
        Los cum_max se toman en esos puntos extremos (no max() global, que puede
        incluir artefactos del legend overlay).
        """

        # short: primer punto = extremo izquierdo (max cum por definicion)
        short_cum_max = short_vals[0][1] if short_vals else 0.0
        pshort100 = short_vals[0][0] if short_vals else float("nan")

        # long: ultimo punto = extremo derecho (max cum por definicion)
        long_cum_max = long_vals[-1][1] if long_vals else 0.0
        plong100 = long_vals[-1][0] if long_vals else float("nan")

        pshort50 = self._price_at_cum_fraction(short_vals, short_cum_max, 0.5, side="short")
        pshort25 = self._price_at_cum_fraction(short_vals, short_cum_max, 0.25, side="short")
        pshort12_5 = self._price_at_cum_fraction(short_vals, short_cum_max, 0.125, side="short")

        plong50 = self._price_at_cum_fraction(long_vals, long_cum_max, 0.5, side="long")
        plong25 = self._price_at_cum_fraction(long_vals, long_cum_max, 0.25, side="long")
        plong12_5 = self._price_at_cum_fraction(long_vals, long_cum_max, 0.125, side="long")

        return KingfisherResult(
            filename=filename,
            datetime=datetime_str,
            short_cum_max=round(short_cum_max, 2),
            long_cum_max=round(long_cum_max, 2),
            pshort100=round(pshort100, 1),
            pshort50=round(pshort50, 1),
            pshort25=round(pshort25, 1),
            pshort12_5=round(pshort12_5, 1),
            current_price=round(current_price, 1),
            plong12_5=round(plong12_5, 1),
            plong25=round(plong25, 1),
            plong50=round(plong50, 1),
            plong100=round(plong100, 1),
        )

    @staticmethod
    def _price_at_max(curve: list[tuple[float, float]], side: str = "short") -> float:
        """Precio donde la curva alcanza su maximo acumulado.

        Para short: primer max (precio mas bajo, alejado del current price).
        Para long:  ultimo max (precio mas alto, alejado del current price).
        """
        if not curve:
            return float("nan")
        max_val = max(c for _, c in curve)
        if side == "long":
            # Ultimo punto con valor maximo (rightmost)
            for i in range(len(curve) - 1, -1, -1):
                if curve[i][1] == max_val:
                    return curve[i][0]
        # Primer punto con valor maximo (leftmost)
        for i, (p, c) in enumerate(curve):
            if c == max_val:
                return p
        return float("nan")

    @staticmethod
    def _price_at_cum_fraction(
        curve: list[tuple[float, float]],
        cum_max: float,
        fraction: float,
        side: str,
    ) -> float:
        """Encuentra el precio donde la curva cruza cum_max * fraction."""
        if not curve or cum_max <= 0:
            return float("nan")

        target = cum_max * fraction
        prices = np.array([p for p, _ in curve])
        cums = np.array([c for _, c in curve])

        if side == "short":
            if len(prices) < 2:
                return float("nan")
            prices_rev = prices[::-1]
            cums_rev = cums[::-1]
            cums_mono, prices_mono = _make_monotonic_increasing(cums_rev, prices_rev)
            if len(cums_mono) < 2:
                return float("nan")
            return float(np.interp(target, cums_mono, prices_mono))
        else:
            if len(prices) < 2:
                return float("nan")
            cums_mono, prices_mono = _make_monotonic_increasing(cums, prices)
            if len(cums_mono) < 2:
                return float("nan")
            return float(np.interp(target, cums_mono, prices_mono))


def _make_monotonic_increasing(
    xs: NDArray[np.floating], ys: NDArray[np.floating],
) -> tuple[list[float], list[float]]:
    """Filtra pares (x, y) para que x sea estrictamente creciente."""
    out_x: list[float] = []
    out_y: list[float] = []
    for x, y in zip(xs, ys):
        if not out_x or float(x) > out_x[-1]:
            out_x.append(float(x))
            out_y.append(float(y))
    return out_x, out_y
