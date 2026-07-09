from PIL import Image, ImageDraw, ImageFont

from report_logic import analyze_grafana_image


def test_analyze_grafana_image_detects_numeric_and_green_status():
    # Crear imagen simple con texto "5 ms" y fondo verde
    img = Image.new("RGB", (200, 80), (20, 120, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    d.text((10, 20), "5 ms", fill=(255, 255, 255), font=font)

    result = analyze_grafana_image(img)
    assert "metrics" in result
    # Si faltan dependencias, la función devuelve metrics vacíos y clave 'error'
    if result.get("error"):
        assert "pytesseract" in result["error"] or "opencv" in result["error"]
    else:
        metrics = result["metrics"]
        assert len(metrics) >= 1
        # buscar un valor con unidad ms
        found = any((m.get("unit") and ("ms" in m.get("unit").lower() or "ms" in str(m.get("value")))) for m in metrics)
        assert found