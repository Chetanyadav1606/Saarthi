import asyncio
import os
import sys
from app.services.ocr.ocr_service import ocr_service
from app.services.extraction.document_extractor import document_extractor
from app.services.extraction.document_classifier import document_classifier

# Reconfigure output to utf-8
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

async def run_test():
    uploads_dir = "./test pdf"
    pdf_files = []
    for root, dirs, files in os.walk(uploads_dir):
        for f in files:
            if f.lower().endswith('.pdf'):
                # Map to human-readable names for testing
                original_name = f
                # Try to search if we can match by size or path
                path = os.path.join(root, f)
                pdf_files.append(path)

    print(f"Found {len(pdf_files)} PDF files in uploads to test.")
    
    for pdf_path in pdf_files[:3]:
        print("\n" + "="*80)
        print(f"PROCESSING FILE: {pdf_path}")
        
        # Test OCR + Classification + Extraction
        try:
            result = ocr_service.process_document(pdf_path, filename=os.path.basename(pdf_path))
            print(f"STATUS: {result.get('status')}")
            print(f"DOCUMENT TYPE: {result.get('document_type')}")
            print(f"DOCUMENT TYPE DISPLAY: {result.get('document_type_display')}")
            print(f"AVERAGE CONFIDENCE: {result.get('average_confidence')}")
            print(f"EXTRACTED FIELDS: {result.get('extracted_fields')}")
            print(f"TEXT PREVIEW:\n{result.get('full_text', '')[:300]}")
        except Exception as e:
            print("Processing failed:", e)
        print("="*80)

if __name__ == "__main__":
    asyncio.run(run_test())
