from pathlib import Path

from PIL import Image

from report_logic import analyze_image


def test_analyze_image_marks_red_for_red_image():
    image = Image.new("RGB", (100, 100), (255, 0, 0))
    result = analyze_image(image)
    assert result["status"] == "Rojo"
    assert "rojo" in result["summary"].lower()


def test_analyze_image_marks_green_for_green_image():
    image = Image.new("RGB", (100, 100), (0, 255, 0))
    result = analyze_image(image)
    assert result["status"] == "Verde"
    assert "verde" in result["summary"].lower()
