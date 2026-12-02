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
    print("Register:", r.status_code, r.text)
    
    # 2. Login
    r = httpx.post(f"{API_BASE}/auth/login", json={
        "email": email,
        "password": password
    })
    print("Login:", r.status_code)
    token = r.json()["access_token"]
    
    # 3. Upload a file
    # Create a dummy image file
    with open("dummy.jpg", "wb") as f:
        f.write(b"dummy image data")
        
    with open("dummy.jpg", "rb") as f:
        files = {"file": ("dummy.jpg", f, "image/jpeg")}
        headers = {"Authorization": f"Bearer {token}"}
        r = httpx.post(f"{API_BASE}/documents/upload", files=files, headers=headers)
        print("Upload Status:", r.status_code)
        print("Upload Response:", r.text)

if __name__ == "__main__":
    test_upload()
