import re
import fitz
import pytesseract
import io
from PIL import Image

pdf_path = r"c:\Users\Shubham Renuke\OneDrive\Desktop\Saarthi 2.0\Saarthi\backend\test pdf\Shubham Aadhaar card.pdf"
doc = fitz.open(pdf_path)
page = doc[0]
pix = page.get_pixmap(dpi=300)
img_data = pix.tobytes("png")
img = Image.open(io.BytesIO(img_data))

text = pytesseract.image_to_string(img, lang="eng", config="--psm 6 --oem 3")

# Let's inspect address matches
print("=== PSM 6 TEXT ===")
print(text)
print("==================")

m_addr = re.search(r"\b(?:address|addres|adr)\b\s*[:\-\n]\s*(.*?\b\d{6}\b)", text, re.S | re.I)
if not m_addr:
    m_addr = re.search(r"\b(?:c/o|s/o|d/o|w/o|care of)\b\s*[:\-\n]?\s*(.*?\b\d{6}\b)", text, re.S | re.I)
if not m_addr:
    # Match by Flat/House/Room/Plot/No followed by digit
    m_addr = re.search(r"\b(?:flat|house|room|plot|building|no)\.?\s*\d+.*?\b\d{6}\b", text, re.S | re.I)

if m_addr:
    print("MATCHED Address:")
    addr_text = m_addr.group(0) if m_addr.lastindex is None else m_addr.group(1)
    print(addr_text)
else:
    print("NO MATCH for standard address pattern")
    # Let's see all matches of word "address"
    matches = list(re.finditer(r"\baddress\b", text, re.I))
    for i, m in enumerate(matches):
        start = max(0, m.start() - 20)
        end = min(len(text), m.end() + 100)
        print(f"Match {i}: {text[start:end]!r}")
