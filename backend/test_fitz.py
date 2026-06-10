import fitz
import os
from PIL import Image
import io

uploads_dir = "./uploads"
found_pdf = None
for root, dirs, files in os.walk(uploads_dir):
    for f in files:
        if f.lower().endswith('.pdf'):
            found_pdf = os.path.join(root, f)
            break
    if found_pdf:
        break

print("Found PDF to test fitz conversion:", found_pdf)
if found_pdf:
    try:
        doc = fitz.open(found_pdf)
        print("Pages:", len(doc))
        page = doc[0]
        pix = page.get_pixmap()
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        print("Successfully rendered page to PIL Image of size:", img.size)
    except Exception as e:
        print("Fitz rendering failed:", e)
