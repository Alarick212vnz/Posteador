from __future__ import annotations

from typing import Any, List

from PIL import Image

import re

# Optional dependencies
try:
    import pytesseract
except Exception:  # pragma: no cover - runtime dependency
    pytesseract = None

try:
    import cv2
except Exception:  # pragma: no cover - runtime dependency
    cv2 = None

try:
    import numpy as np
except Exception:
    np = None


def analyze_image(image: Image.Image) -> dict[str, Any]:
    """Analiza una imagen simple y devuelve un reporte tipo semáforo (versión básica)."""
    image = image.convert("RGB")

    # Preferir numpy para cálculo de medias (evita uso de getdata() de Pillow)
    if np is not None:
        arr = np.array(image)
        if arr.size == 0:
            return {
                "status": "Amarillo",
                "summary": "No se pudieron analizar los datos de la imagen.",
                "details": [],
            }
        # arr tiene forma (H, W, 3)
        mean = arr.reshape(-1, arr.shape[-1]).mean(axis=0)
        red, green, blue = float(mean[0]), float(mean[1]), float(mean[2])
    else:
        try:
            pixels = list(image.getdata())
        except Exception:
            pixels = []

        if not pixels:
            return {
                "status": "Amarillo",
                "summary": "No se pudieron analizar los datos de la imagen.",
                "details": [],
            }

        red = sum(pixel[0] for pixel in pixels) / len(pixels)
        green = sum(pixel[1] for pixel in pixels) / len(pixels)
        blue = sum(pixel[2] for pixel in pixels) / len(pixels)

    dominant = max(("rojo", red), ("verde", green), ("azul", blue), key=lambda item: item[1])[0]

    if dominant == "rojo" and red > 180:
        status = "Rojo"
        summary = "La imagen muestra una prevalencia de color rojo, lo que sugiere una alerta alta."
    elif dominant == "verde" and green > 180:
        status = "Verde"
        summary = "La imagen muestra una prevalencia de color verde, lo que sugiere un estado estable."
    else:
        status = "Amarillo"
        summary = "La imagen no muestra una señal claramente roja o verde; se considera una alerta media."

    details = [
        f"Rojo promedio: {red:.1f}",
        f"Verde promedio: {green:.1f}",
        f"Azul promedio: {blue:.1f}",
    ]

    return {"status": status, "summary": summary, "details": details}


def _is_number_token(token: str) -> bool:
    return bool(re.search(r"\d", token))


def analyze_from_ocr_data(data: dict, img_cv) -> dict[str, Any]:
    """Procesa la salida de pytesseract (o estructura similar) y devuelve métricas semáforo.

    Esto permite inyectar datos OCR simulados para demos o pruebas.
    """
    metrics: List[dict] = []

    # agrupar por linea para mejorar contexto
    n_boxes = len(data.get("level", []))
    # build line map: (block_num, par_num, line_num) -> list of indices
    line_map = {}
    for i in range(n_boxes):
        key = (data.get("block_num")[i], data.get("par_num")[i], data.get("line_num")[i])
        line_map.setdefault(key, []).append(i)

    # helper to get nearby text above a box
    def get_label_for_index(idx: int) -> str:
        # try same line: previous words
        b: List[str] = []
        key = (data.get("block_num")[idx], data.get("par_num")[idx], data.get("line_num")[idx])
        indices = line_map.get(key, [])
        for j in indices:
            if j < idx and data.get("text")[j].strip():
                b.append(data.get("text")[j].strip())
        if b:
            return " ".join(b[-3:])

        # else try previous line in same block
        prev_line_key = (data.get("block_num")[idx], data.get("par_num")[idx], data.get("line_num")[idx] - 1)
        prev_indices = line_map.get(prev_line_key, [])
        lbl = [data.get("text")[j].strip() for j in prev_indices if data.get("text")[j].strip()]
        if lbl:
            return " ".join(lbl[-4:])

        # fallback: small neighborhood search for words above
        x = data.get("left")[idx]
        y = data.get("top")[idx]
        candidates: List[tuple] = []
        for j in range(n_boxes):
            if j == idx:
                continue
            textj = data.get("text")[j].strip()
            if not textj:
                continue
            xj = data.get("left")[j]
            yj = data.get("top")[j]
            if yj < y and abs(xj - x) < 200 and (y - yj) < 200:
                candidates.append((yj, textj))
        candidates.sort()
        if candidates:
            return " ".join([c[1] for c in candidates[:4]])

        return "Métrica"

    for i in range(n_boxes):
        text = data.get("text")[i].strip()
        if not text:
            continue

        if _is_number_token(text):
            label = get_label_for_index(i)

            # limpiar valor y unidad
            value_match = re.search(r"([-+]?[0-9]*\.?[0-9]+)", text.replace(',', ''))
            unit_match = re.search(r"[a-zA-Zμµ/%]+", text)
            value = value_match.group(0) if value_match else text
            try:
                val_num = float(value)
            except Exception:
                val_num = None
            unit = unit_match.group(0) if unit_match else ""

            # bounding box
            x, y, w, h = data.get("left")[i], data.get("top")[i], data.get("width")[i], data.get("height")[i]
            pad = 8
            x1 = max(0, x - pad)
            y1 = max(0, y - pad)
            x2 = min(img_cv.shape[1], x + w + pad)
            y2 = min(img_cv.shape[0], y + h + pad)
            crop = img_cv[y1:y2, x1:x2]

            if cv2 is not None:
                avg_color = cv2.mean(crop)[:3] if crop.size else (0, 0, 0)
                b, g, r = avg_color
            elif np is not None and crop.size:
                # crop is an ndarray (H,W,3) in BGR or RGB depending on source; demo uses BGR
                mean = np.mean(crop.reshape(-1, crop.shape[-1]), axis=0)
                b, g, r = float(mean[0]), float(mean[1]), float(mean[2])
            else:
                b, g, r = 0.0, 0.0, 0.0

            color_status = "Amarillo"
            if r > g + 40 and r > b + 40 and r > 100:
                color_status = "Rojo"
            elif g > r + 40 and g > b + 40 and g > 80:
                color_status = "Verde"

            status = color_status
            if val_num is not None and unit:
                u = unit.lower()
                if "ms" in u or "μs" in u or "us" in u or "s" in u:
                    val_ms = val_num
                    if "μ" in u or "us" in u:
                        val_ms = val_num / 1000
                    if u == "s":
                        val_ms = val_num * 1000
                    if val_ms > 100:
                        status = "Rojo"
                    elif val_ms > 20:
                        status = "Amarillo"
                    else:
                        status = "Verde"
                else:
                    if val_num > 10000:
                        status = "Rojo"
                    elif val_num > 1000:
                        status = "Amarillo"
                    else:
                        status = "Verde"

            metrics.append({
                "label": label,
                "value": val_num if val_num is not None else value,
                "unit": unit,
                "status": status,
                "bbox": (x1, y1, x2, y2),
            })

    priority = {"Rojo": 3, "Amarillo": 2, "Verde": 1}
    overall = "Verde"
    for m in metrics:
        if priority.get(m.get("status"), 1) > priority.get(overall, 1):
            overall = m.get("status")

    return {"metrics": metrics, "overall": overall}


def analyze_grafana_image(pil_img: Image.Image) -> dict[str, Any]:
    """Wrapper para procesar una imagen PIL estilo Grafana.

    Convierte la imagen a formato compatible con `analyze_from_ocr_data` y
    ejecuta OCR con `pytesseract`. Devuelve una estructura con `metrics` y `overall`.
    Si faltan dependencias devuelve un dict con clave `error`.
    """
    if pytesseract is None:
        return {
            "metrics": [],
            "overall": "Amarillo",
            "error": "pytesseract no disponible: instala la librería 'pytesseract' y el binario Tesseract en el sistema. Ver README para más detalles.",
        }

    if pil_img is None:
        return {"metrics": [], "overall": "Amarillo", "error": "no image provided"}

    # Necesitamos numpy para convertir PIL->array; si falta, devolver error claro
    if np is None:
        return {
            "metrics": [],
            "overall": "Amarillo",
            "error": "numpy no disponible: instala 'numpy' en el entorno (pip install numpy).",
        }

    try:
        arr = np.array(pil_img)
        # PIL -> RGB array; si cv2 está disponible convertimos a BGR
        if cv2 is not None:
            img_cv = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        else:
            img_cv = arr

        ocr_data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
        return analyze_from_ocr_data(ocr_data, img_cv)
    except Exception as e:
        # Mantener palabra 'pytesseract' en el mensaje para los tests y dar contexto útil
        return {
            "metrics": [],
            "overall": "Amarillo",
            "error": f"pytesseract: {e} — verifica que Tesseract esté instalado y en PATH, o revisa la imagen de entrada.",
        }
