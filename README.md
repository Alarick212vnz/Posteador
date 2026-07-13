Posteador
========

Pequeña herramienta para generar reportes tipo semáforo a partir de imágenes (p. ej. paneles Grafana) y enviarlos por WhatsApp / email.

Requisitos
----------

- Python 3.10+ (se desarrolló y probó con 3.12)
- `tesseract` (binario) para OCR
- Dependencias Python: `pillow`, `pytesseract`, `opencv-python-headless`, `numpy`, `streamlit`

Instalación rápida (entorno virtual)
-----------------------------------

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install pillow pytesseract opencv-python-headless numpy streamlit
```

Instalación de Tesseract (sistemas comunes)
-----------------------------------------

- Debian / Ubuntu:

```bash
sudo apt update
sudo apt install -y tesseract-ocr tesseract-ocr-spa
```

- Alpine Linux (devcontainer usado aquí):

```bash
sudo apk add tesseract-ocr tesseract-ocr-data-eng
```

- macOS (Homebrew):

```bash
brew install tesseract
```

- Windows (sugerido: instalador oficial o `choco`/`winget`):

```powershell
choco install -y tesseract
```

Verificar instalación
---------------------

```bash
tesseract --version
python -c "import cv2; print('cv2', cv2.__version__)"
```

Notas sobre OpenCV
------------------

`opencv-python-headless` normalmente instala una rueda precompilada. En sistemas donde no exista un wheel compatible, `pip` puede compilar OpenCV localmente y eso puede demorar mucho y requerir paquetes de compilación (`build-essential`, `cmake`, etc.). Si la instalación se queda compilando, considera usar una imagen base con ruedas preconstruidas o instalar una versión binaria del paquete.

Uso
---

- Interfaz web: ejecutar `streamlit run streamlit_app.py`
- Demo local: `PYTHONPATH=. .venv/bin/python demo/demo_run.py`

Soporte
-------
Si necesitas que añada instrucciones más detalladas (p. ej. paquetes de sistema extra para compilar OpenCV en Debian/Alpine, pasos para Windows), dime qué plataforma priorizas y lo amplio.

