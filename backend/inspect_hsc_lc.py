import sys
import os
import asyncio
from pathlib import Path
import fitz
from PIL import Image

sys.path.append(os.path.abspath('.'))
from app.services.ocr_service import ocr_service
from app.services.document_extractor import document_extractor

def pdf_to_images(pdf_path: str, dpi: int) -> list:
    doc = fitz.open(pdf_path)
    images = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        import io
        img_data = pix.tobytes("png")
        images.append(Image.open(io.BytesIO(img_data)))
    doc.close()
    return images

async def main():
    pdf_path = "./test pdf/HSC_LC.pdf"
    
    for dpi in [150, 300]:
        print(f"\n====================== DPI: {dpi} ======================")
        images = pdf_to_images(pdf_path, dpi=dpi)
        for idx, img in enumerate(images, 1):
            strategies = ocr_service._extract_all_ocr_strategies(None, original_image=img)
            for name, (text, conf) in strategies.items():
                print(f"\n--- Strategy: {name} (conf: {conf:.1%}) ---")
                print(f"Text length: {len(text)}")
                # Print name candidate and father's name candidate
                name_cand = document_extractor._extract_name(text)
                father_cand = document_extractor._extract_father_name(text)
                print(f"Name candidate: {name_cand!r}")
                print(f"Father candidate: {father_cand!r}")
                
                # Print the lines around pupil name
                lines = text.split("\n")
                for line in lines:
                    if "pupil" in line.lower() or "name" in line.lower() or "student" in line.lower():
                        print(f"  Line: {line!r}")

if __name__ == "__main__":
    asyncio.run(main())
