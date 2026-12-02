import httpx
import uuid

import pytest

# Talks to a running backend on localhost:8000; excluded from CI with -m "not live".
pytestmark = pytest.mark.live

API_BASE = "http://localhost:8000/api/v1"

def test_upload():
    # 1. Register a test user
    email = f"test_{uuid.uuid4().hex}@example.com"
    password = "Password@123"
    
    r = httpx.post(f"{API_BASE}/auth/register", json={
        "email": email,
        "password": password,
        "name": "Test User",
        "role": "student"
    })
    
    # 2. Login
    r = httpx.post(f"{API_BASE}/auth/login", json={
        "email": email,
        "password": password
    })
    token = r.json()["access_token"]
    
    # 3. Upload a file (dummy PDF)
    with open("dummy.pdf", "wb") as f:
        f.write(b"%PDF-1.4\n1 0 obj\n<<\n/Title (Dummy PDF)\n>>\nendobj\n")
        
    with open("dummy.pdf", "rb") as f:
        files = {"file": ("dummy.pdf", f, "application/pdf")}
        headers = {"Authorization": f"Bearer {token}"}
        r = httpx.post(f"{API_BASE}/documents/upload", files=files, headers=headers)
        print("Upload Status:", r.status_code)
        print("Upload Response:", r.text)

if __name__ == "__main__":
    test_upload()
