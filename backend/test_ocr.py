import asyncio
from app.services.extraction.document_extractor import document_extractor
from app.services.ocr.ocr_service import ocr_service

async def main():
    import json
    docs = [
        ("test pdf/SSC_Result.pdf", "ssc_marksheet"),
        ("test pdf/HSC_Result.pdf", "hsc_marksheet")
    ]
    for file_path, doc_type in docs:
        print(f"--- Processing {file_path} ---")
        try:
            res = ocr_service.process_document(file_path, "Result.pdf")
            text = res.get("text", "")
            print(f"--- OCR TEXT HEAD (first 500 chars) ---")
            print(text[:500])
            print(f"--- EXTRACTION RESULT ---")
            extracted = document_extractor.extract(doc_type, text)
            print(json.dumps(extracted, indent=2))
        except Exception as e:
            print(f"Failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())
