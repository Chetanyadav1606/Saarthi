import asyncio
from app.services.ocr_service import ocr_service

async def dump_raw_text():
    docs = [
        "SSC_Result.pdf",
        "HSC_Result.pdf"
    ]
    
    for filename in docs:
        file_path = f"test pdf/{filename}"
        print(f"\n=============================================")
        print(f"Dumping Raw Text: {filename}")
        print(f"=============================================")
        
        try:
            result = ocr_service.process_document(file_path, filename=filename)
            text = result.get("full_text", "")
            
            with open(f"{filename}.txt", "w", encoding="utf-8") as f:
                f.write(text)
            print(f"Saved text to {filename}.txt")
                
        except Exception as e:
            print(f"Error extracting {filename}: {e}")

if __name__ == "__main__":
    asyncio.run(dump_raw_text())
