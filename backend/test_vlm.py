"""Test VLM directly with actual document and prompt."""
import base64, io, json, httpx, sys
from PIL import Image
import fitz

sys.path.insert(0, ".")
from app.services.extraction.extraction_schemas import format_vlm_prompt

# Convert PDF to image
doc = fitz.open(r"test pdf\SSC_LC.pdf")
pix = doc[0].get_pixmap(dpi=150)
img_data = pix.tobytes("png")
image = Image.open(io.BytesIO(img_data))

buffered = io.BytesIO()
image.save(buffered, format="PNG")
img_b64 = base64.b64encode(buffered.getvalue()).decode()

print(f"Image base64 size: {len(img_b64)} bytes")

prompt = format_vlm_prompt()
print(f"Prompt length: {len(prompt)} chars")

print("Sending request to VLM...")
response = httpx.post(
    "http://localhost:11434/api/chat",
    json={
        "model": "gemma4:e2b",
        "messages": [{"role": "user", "content": prompt, "images": [img_b64]}],
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": 8192},
    },
    timeout=120.0,
)

data = response.json()
content = data.get("message", {}).get("content", "").strip()
print(f"HTTP status: {response.status_code}")
print(f"Response length: {len(content)} chars")
print(f"Done reason: {data.get('done_reason')}")
print(f"Total duration: {data.get('total_duration', 0) / 1e9:.1f}s")

if content:
    print(f"Raw content (first 1000 chars): {content[:1000]}")
    try:
        parsed = json.loads(content)
        print(f"JSON parsed OK")
        print(f"  documentType: {parsed.get('documentType')}")
        print(f"  fields keys: {list(parsed.get('fields', {}).keys())}")
    except json.JSONDecodeError:
        print("JSON parse FAILED - trying to extract from text")
        import re
        m = re.search(r"\{.*\}", content, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
                print(f"Extracted JSON: documentType={parsed.get('documentType')}")
            except:
                print("Could not extract JSON")
else:
    print("EMPTY response content")
    # Check thinking
    thinking = data.get("message", {}).get("thinking", "")
    print(f"Thinking: {thinking[:500]}" if thinking else "No thinking")
