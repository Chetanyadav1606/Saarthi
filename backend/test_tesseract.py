import pytesseract
from PIL import Image
import os
import cv2

print("Pytesseract version:", pytesseract.__version__ if hasattr(pytesseract, '__version__') else 'unknown')
print("Tesseract cmd path:", pytesseract.pytesseract.tesseract_cmd)

# Check if tesseract is installed
try:
    print("Tesseract Version Info:")
    print(pytesseract.get_tesseract_version())
except Exception as e:
    print("Error getting tesseract version:", e)

# Find an uploaded file
uploads_dir = "./uploads"
found_file = None
for root, dirs, files in os.walk(uploads_dir):
    for f in files:
        if f.endswith(('.jpg', '.jpeg', '.png', '.pdf')):
            found_file = os.path.join(root, f)
            break
    if found_file:
        break

print("Found uploaded file to test OCR on:", found_file)
if found_file:
    if found_file.endswith('.pdf'):
        print("File is a PDF, converting first page to image...")
        try:
            from pdf2image import convert_from_path
            images = convert_from_path(found_file, first_page=1, last_page=1)
            if images:
                img = images[0]
                text = pytesseract.image_to_string(img)
                print("First page text:\n", text[:200])
        except Exception as e:
            print("PDF conversion/OCR failed:", e)
    else:
        try:
            img = Image.open(found_file)
            text = pytesseract.image_to_string(img)
            print("Image text:\n", text[:200])
        except Exception as e:
            print("Image OCR failed:", e)
