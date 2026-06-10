import sys
import os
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

def preprocess_image(image: Image.Image) -> Image.Image:
    gray = image.convert("L")
    enhanced = ImageEnhance.Sharpness(gray).enhance(1.5)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.3)
    return enhanced

def main():
    test_dir = "./test pdf"
    out_dir = "./raw_ocr_dump"
    os.makedirs(out_dir, exist_ok=True)
    
    for f in os.listdir(test_dir):
        if not f.lower().endswith(".pdf"):
            continue
        pdf_path = os.path.join(test_dir, f)
        print(f"Processing: {pdf_path}")
        images = pdf_to_images(pdf_path, dpi=300)
        
        all_text = ""
        for i, img in enumerate(images):
            processed = preprocess_image(img)
            text = pytesseract.image_to_string(processed, lang="eng")
            all_text += f"\n--- PAGE {i+1} ---\n{text}\n"
            
        out_path = os.path.join(out_dir, f.replace(".pdf", "_raw.txt"))
        with open(out_path, "w", encoding="utf-8") as out_f:
            out_f.write(all_text)
        print(f"Saved to: {out_path}")

if __name__ == "__main__":
    main()
