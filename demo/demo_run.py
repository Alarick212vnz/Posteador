from PIL import Image, ImageDraw, ImageFont

from report_logic import analyze_from_ocr_data


def create_demo_image():
    img = Image.new("RGB", (1200, 600), (22, 30, 40))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 28)
    except Exception:
        font = ImageFont.load_default()

    # Draw some panel titles and numbers
    panels = [
        (30, 20, "Tiempo de Respuesta Servicio SQL", "380 μs"),
        (400, 20, "Sesiones", "547"),
        (30, 160, "Transacción Tiempo de Respuesta", "5 ms"),
        (400, 160, "Instancia Estatus", "Open"),
        (30, 300, "Tablespaces Porcentaje de Uso Maximo", "65.7%"),
    ]

    for x, y, title, value in panels:
        d.text((x, y), title, fill=(200, 220, 230), font=font)
        d.text((x, y + 40), value, fill=(140, 230, 140), font=font)

    return img


def build_fake_ocr_data(img, panels):
    # Create a pytesseract-like data dict using known positions
    texts = []
    left = []
    top = []
    width = []
    height = []
    block_num = []
    par_num = []
    line_num = []
    level = []

    idx = 1
    for b, (x, y, title, value) in enumerate(panels, start=1):
        # title
        texts.append(title)
        left.append(x)
        top.append(y)
        width.append(len(title) * 10)
        height.append(30)
        block_num.append(b)
        par_num.append(1)
        line_num.append(1)
        level.append(5)
        idx += 1

        # value
        texts.append(value)
        left.append(x)
        top.append(y + 40)
        width.append(len(value) * 10)
        height.append(30)
        block_num.append(b)
        par_num.append(1)
        line_num.append(2)
        level.append(5)
        idx += 1

    return {
        "text": texts,
        "left": left,
        "top": top,
        "width": width,
        "height": height,
        "block_num": block_num,
        "par_num": par_num,
        "line_num": line_num,
        "level": level,
    }


if __name__ == "__main__":
    panels = [
        (30, 20, "Tiempo de Respuesta Servicio SQL", "380 μs"),
        (400, 20, "Sesiones", "547"),
        (30, 160, "Transacción Tiempo de Respuesta", "5 ms"),
        (400, 160, "Instancia Estatus", "Open"),
        (30, 300, "Tablespaces Porcentaje de Uso Maximo", "65.7%"),
    ]
    img = create_demo_image()
    data = build_fake_ocr_data(img, panels)

    # convert PIL to numpy array for analyze_from_ocr_data (RGB)
    import numpy as np

    img_cv = np.array(img)

    report = analyze_from_ocr_data(data, img_cv)
    print("Reporte generado:\n")
    print(report)
    img.save("demo_grafana.png")
    print("Imagen demo guardada como demo_grafana.png")
