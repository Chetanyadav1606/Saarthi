import os
import re
import fitz
import pytesseract
from PIL import Image, ImageEnhance
import io
import cv2
import numpy as np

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

def preprocess_raw(image: Image.Image) -> Image.Image:
    gray = image.convert("L")
    enhanced = ImageEnhance.Sharpness(gray).enhance(1.5)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.3)
    return enhanced

def preprocess_adaptive(image: Image.Image) -> Image.Image:
    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=8)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(thresh)

def main():
    pdf_path = "./test pdf/HSC_LC.pdf"
    images = pdf_to_images(pdf_path, dpi=300)
    pil_img = images[0]
    
    strategies = [
        ("raw_psm3", preprocess_raw, "--psm 3 --oem 3"),
        ("raw_psm6", preprocess_raw, "--psm 6 --oem 3"),
        ("adaptive_psm6", preprocess_adaptive, "--psm 6 --oem 3"),
    ]
    
    for name, preprocessor, config_str in strategies:
        proc_img = preprocessor(pil_img)
        text = pytesseract.image_to_string(proc_img, lang="eng+hin", config=config_str)
        data = pytesseract.image_to_data(proc_img, output_type='dict', config=config_str)
        confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
        avg_confidence = (np.mean(confidences) / 100) if confidences else 0.0
        
        score = avg_confidence * min(len(text) / 200.0, 1.0)
        
        print(f"Strategy: {name}")
        print(f"  Confidence: {avg_confidence:.1%}")
        print(f"  Text Length: {len(text)}")
        print(f"  Score: {score:.4f}")
        print(f"  First 150 chars: {repr(text[:150])}")
        print("  Contains 'leaving certificate'?", "leaving certificate" in text.lower())
        print("-" * 60)

if __name__ == "__main__":
    main()
