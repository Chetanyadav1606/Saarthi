import asyncio
from app.services.ocr.ocr_service import ocr_service
import json

async def test_extraction():
    docs = [
        ("SSC_Result.pdf", "ssc_marksheet"),
        ("HSC_Result.pdf", "hsc_marksheet")
    ]
    
    for filename, expected_type in docs:
        file_path = f"test pdf/{filename}"
        print(f"\n=============================================")
        print(f"Testing {filename} (Expected: {expected_type})")
        print(f"=============================================")
        
        try:
            result = ocr_service.process_document(file_path, filename=filename)
            
            print(f"Detected Type: {result.get('document_type')}")
            
            print("\nExtracted Fields:")
            fields = result.get('extracted_fields', {})
            for key, val in fields.items():
                print(f"  {key}: {val.get('value')} (confidence: {val.get('confidence')})")
                
        except Exception as e:
            print(f"Error testing {filename}: {e}")

if __name__ == "__main__":
    asyncio.run(test_extraction())
