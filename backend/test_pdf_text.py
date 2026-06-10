import os
import PyPDF2

uploads_dir = "./uploads"
pdf_files = []
for root, dirs, files in os.walk(uploads_dir):
    for f in files:
        if f.lower().endswith('.pdf'):
            pdf_files.append(os.path.join(root, f))

print(f"Found {len(pdf_files)} PDF files in uploads:")
for pdf_path in pdf_files:
    print(f"\nTesting direct text extraction on: {pdf_path}")
    try:
        with open(pdf_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            print("Number of pages:", len(reader.pages))
            text = ""
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            print("Extracted text (first 200 chars):")
            print(repr(text[:200]))
            print(f"Total text length: {len(text)}")
    except Exception as e:
        print("Direct extraction failed:", e)
