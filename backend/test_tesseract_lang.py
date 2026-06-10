import pytesseract
import os
from PIL import Image

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

try:
    print("Available langs:", pytesseract.get_languages())
except Exception as e:
    print("Failed to get languages:", e)

try:
    img = Image.new('RGB', (100, 100), color = (73, 109, 137))
    txt = pytesseract.image_to_string(img, lang="eng+hin")
    print("Success running with eng+hin!")
except Exception as e:
    print("Failed running with eng+hin:", e)
