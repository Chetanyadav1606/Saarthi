import sys
import os
import asyncio
from pathlib import Path

# Add backend to path so we can import services
sys.path.append(os.path.abspath('.'))

from app.services.ocr_service import ocr_service
from app.services.document_extractor import document_extractor

async def main():
    pdf_path = "./test pdf/Shubham Aadhaar card.pdf"
    print(f"File exists: {os.path.exists(pdf_path)}")
    
    # Process document
    res = ocr_service.process_document(pdf_path, filename="Shubham Aadhaar card.pdf")
    
    print("\n--- EXTRACTED FIELDS ---")
    print(res["extracted_fields"])
    
    print("\n--- SELECTED STRATEGY ---")
    # Let's inspect the strategies and their text
    images = ocr_service._convert_pdf_to_images(pdf_path)
    for idx, image in enumerate(images, 1):
        strategies = ocr_service._extract_all_ocr_strategies(None, original_image=image)
        for name, (text, conf) in strategies.items():
            print(f"\n=================== STRATEGY: {name} (conf: {conf:.1%}) ===================")
            print(f"TEXT PREVIEW (first 800 chars):")
            print(text[:800])
            
            # Run name extraction on this specific strategy text
            extracted_name = document_extractor._extract_name(text)
            print(f"-> Extracted Name: {extracted_name}")

if __name__ == "__main__":
    asyncio.run(main())
