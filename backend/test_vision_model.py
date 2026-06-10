import httpx
import base64

# Simple test image (1x1 transparent png)
img_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="

try:
    response = httpx.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "qwen3.5:4b",
            "messages": [{
                "role": "user",
                "content": "Is this a transparent pixel?",
                "images": [img_b64]
            }],
            "stream": False,
        },
        timeout=10.0
    )
    print("Status code:", response.status_code)
    print("Response json:", response.json())
except Exception as e:
    print("Failed to run vision model:", e)
