import os
import re
import fitz
import pytesseract
from PIL import Image, ImageEnhance
import io

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

def pdf_to_images(pdf_path: str, dpi: int = 300) -> list:
    doc = fitz.open(pdf_path)
    images = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        img_data = pix.tobytes("png")
        images.append(Image.open(io.BytesIO(img_data)))
    doc.close()
    return images

def preprocess_strategy_raw(image: Image.Image) -> Image.Image:
    gray = image.convert("L")
    enhanced = ImageEnhance.Sharpness(gray).enhance(1.5)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.3)
    return enhanced

def main():
    pdf_path = "./test pdf/Shubham Aadhaar card.pdf"
    images = pdf_to_images(pdf_path, dpi=300)
    img = preprocess_strategy_raw(images[0])
    text = pytesseract.image_to_string(img, lang="eng", config="--psm 6 --oem 3")
    
    print("--- RAW TEXT WITH PSM 6 ---")
    print(text)
    print("---------------------------")
    
    patterns = [
        r"(?:name of the pupil|name of pupil|name of the student|student'?s?\s*name|pupil'?s?\s*name|candidate'?s?\s*name|name of the candidate)\s*(?:in\s*full\s*)?[':.\-\s]*([A-Za-z][A-Za-z\s'.]{2,50})",
        r"(?:full name|name)\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
        r"(?:shri|smt|mr|mrs|ms|kumari|kumar)\s*\.?\s*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    
    for i, pat in enumerate(patterns):
        print(f"Pattern {i}: {pat}")
        matches = re.finditer(pat, text, re.I)
        for m in matches:
            print(f"  Match: {m.group(0)} | Group 1: {m.group(1)}")

if __name__ == "__main__":
    main()
