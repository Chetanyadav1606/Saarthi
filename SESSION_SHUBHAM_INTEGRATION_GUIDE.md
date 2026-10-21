# Saarthi Project: Complete Session Work & Shubham Integration Guide

This document provides a complete, step-by-step specification of **all features, fixes, and architectural enhancements** developed during this session, and exactly **what to do, how to do it, and where to do it** in:
`C:\Users\singh\OneDrive\Desktop\saarthi_shubham\Saarthi`

---

## Table of Contents
1. [Overview & Current Status](#1-overview--current-status)
2. [Task 1: Student Admission Page — Document Deletion & Reset](#2-task-1-student-admission-page--document-deletion--reset)
3. [Task 2: Documents Page — Dynamic OCR Engine & Zero-Emoji UI](#3-task-2-documents-page--dynamic-ocr-engine--zero-emoji-ui)
4. [Task 3: Backend OCR Engine & Field Length Update](#4-task-3-backend-ocr-engine--field-length-update)
5. [Task 4: New Standalone Modules & Services](#5-task-4-new-standalone-modules--services)
6. [Task 5: Configuration Settings (`config.py`)](#6-task-5-configuration-settings-configpy)
7. [Task 6: Application Router Registration (`main.py`)](#7-task-6-application-router-registration-mainpy)
8. [Task 7: Admission Cross-Verification Endpoint (`routers/admission.py`)](#7-task-7-admission-cross-verification-endpoint-routersadmissionpy)
9. [Task 8: Admin Discrepancy Resolution Endpoint (`routers/admin.py`)](#8-task-8-admin-discrepancy-resolution-endpoint-routersadminpy)
10. [Task 9: Frontend API Client Layer (`frontend/lib/api.js`)](#9-task-9-frontend-api-client-layer-frontendlibapijs)
11. [Task 10: Next.js 16 Suspense Boundary Fixes](#10-task-10-nextjs-16-suspense-boundary-fixes)
12. [Task 11: Database Migrations (Alembic)](#11-task-11-database-migrations-alembic)
13. [Task 12: Verification, Linting & Build Commands](#12-task-12-verification-linting--build-commands)

---

## 1. Overview & Current Status

In `C:\Users\singh\OneDrive\Desktop\saarthi_shubham\Saarthi`:
- **Branch**: `working-ocr`
- **Pre-existing work**: Audit fixes, route guards (`withStudentRoute`, `withMentorRoute`), role links, and blob endpoints.
- **Session Goals to Integrate**:
  1. Admission page single document delete + "Reset All" button.
  2. Documents page dynamic OCR engine badge + total removal of emojis/corrupted characters.
  3. Dynamic engine logging in backend document processing.
  4. Razorpay payment gateway integration (backend + frontend).
  5. Cross-verification engine (fuzzy document matching against admission fields).
  6. Discrepancy resolution for admins.
  7. Two-stage OCR extraction pipeline (GLM-OCR / Tesseract / Vision).

---

## 2. Task 1: Student Admission Page — Document Deletion & Reset

### Where
`frontend/app/admission/page.js`

### What Was Done
- Added the ability to delete individual documents directly from their upload/processed card (both in normal state and error state).
- Added a "Reset All Documents" button in Step 1 (Document Upload toolbar) with a confirmation alert.
- Updated state management so document IDs (`doc.id`) are retained in `documentsState` to allow calling `api.deleteDocument(id)`.

### How to Implement
1. In `frontend/app/admission/page.js`, add the delete handlers:
```javascript
const handleDeleteDocument = async (docId, docType) => {
  if (!confirm(`Are you sure you want to remove this ${docType.replace('_', ' ')}?`)) return
  try {
    if (docId) {
      await api.deleteDocument(docId)
    }
    setDocumentsState(prev => {
      const next = { ...prev }
      delete next[docType]
      return next
    })
    toast.success(`${docType.replace('_', ' ')} removed`)
  } catch (err) {
    toast.error('Failed to delete document: ' + (err.message || 'Unknown error'))
  }
}

const handleResetAllDocuments = async () => {
  if (!confirm('Are you sure you want to remove all uploaded documents? This cannot be undone.')) return
  try {
    const docs = Object.values(documentsState)
    for (const d of docs) {
      if (d?.id) {
        try { await api.deleteDocument(d.id) } catch (_) {}
      }
    }
    setDocumentsState({})
    toast.success('All documents reset')
  } catch (err) {
    toast.error('Failed to reset documents')
  }
}
```

2. In the Step 1 toolbar, add the Reset button:
```jsx
{Object.keys(documentsState).length > 0 && (
  <button
    type="button"
    onClick={handleResetAllDocuments}
    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-destructive hover:bg-destructive/10 rounded-md transition-colors border border-destructive/20"
  >
    <Trash2 className="w-3.5 h-3.5" />
    Reset All Documents
  </button>
)}
```

3. In each document card (`doc-card`), add the delete icon button in the header/actions:
```jsx
<button
  type="button"
  onClick={() => handleDeleteDocument(docState?.id, docType)}
  className="p-1 text-muted-foreground hover:text-destructive rounded transition-colors"
  title="Remove document"
>
  <Trash2 className="w-4 h-4" />
</button>
```

---

## 3. Task 2: Documents Page — Dynamic OCR Engine & Zero-Emoji UI

### Where
`frontend/app/documents/page.js`

### What Was Done
- **Dynamic OCR Engine**: Replaced static/hardcoded "GLM-OCR:Q8_0" with `doc.ocr_engine || 'Ollama GLM-OCR (Auto)'`.
- **Zero Emojis**: Removed all emoji characters (`🗂️`, `⚠️`, `✅`, `⏱️`, `🔍`, etc.) and corrupted characters, replacing them with standard Lucide React icons (`FileText`, `CheckCircle2`, `AlertCircle`, `Clock`, `Sparkles`, `Cpu`).

### How to Implement
1. Ensure Lucide icons are imported:
```javascript
import {
  FileText, CheckCircle2, AlertCircle, Clock, Trash2,
  RefreshCw, Upload, Eye, Cpu, Sparkles, Filter, ChevronRight
} from 'lucide-react'
```

2. Replace the static engine badge with:
```jsx
<div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
  <Cpu className="w-3.5 h-3.5 text-primary/70" />
  <span>Engine:</span>
  <span className="font-mono text-foreground font-medium">
    {doc.ocr_engine || 'Ollama GLM-OCR (Auto)'}
  </span>
</div>
```

3. Ensure no unicode emojis exist in the file. Run:
```powershell
python -c "
with open(r'frontend/app/documents/page.js', 'r', encoding='utf-8') as f:
    import re
    emojis = re.findall(r'[^\x00-\x7F]', f.read())
    print('Non-ASCII count:', len(emojis))
"
```
*(Count should be 0).*

---

## 4. Task 3: Backend OCR Engine & Field Length Update

### Where
1. `backend/app/models/document.py`
2. `backend/app/schemas/document.py`
3. `backend/app/routers/documents.py`

### What Was Done
- Expanded `ocr_engine` field in `Document` model from `max_length=16` to `max_length=64` (to avoid string truncation errors for descriptive engine strings like `"ollama/glm-ocr:q8_0"`).
- Added `ocr_engine: Optional[str] = None` to `DocumentRead` schema.
- Added dynamic engine formatting in `backend/app/routers/documents.py`:

```python
def _format_engine_name(source: Optional[str], model_name: Optional[str]) -> str:
    """Format OCR engine string for display."""
    if source == "glm-ocr":
        return f"GLM-OCR ({model_name or 'q8_0'})"
    elif source == "tesseract":
        return "Tesseract OCR"
    elif source == "paddleocr":
        return "PaddleOCR"
    elif source == "vision":
        return f"Ollama Vision ({model_name or 'llama3.2-vision'})"
    return source or "GLM-OCR:Q8_0"
```

In `start_extraction` and `process_document_ocr`:
```python
doc.ocr_engine = _format_engine_name(result.get("source"), result.get("model"))
session.add(doc)
await session.commit()
```

---

## 5. Task 4: New Standalone Modules & Services

Copy these complete, standalone files from `Saarthi` into `saarthi_shubham\Saarthi`:

| Source File in `Saarthi` | Destination in `saarthi_shubham\Saarthi` | Purpose |
|---|---|---|
| `backend/app/models/payment.py` | `backend/app/models/payment.py` | Fee payment & order SQLModel |
| `backend/app/schemas/payment.py` | `backend/app/schemas/payment.py` | Pydantic request/response schemas for payments |
| `backend/app/routers/payment.py` | `backend/app/routers/payment.py` | Razorpay endpoints (`/payment/create-order`, `/verify`) |
| `backend/app/services/payment_service.py` | `backend/app/services/payment_service.py` | Razorpay HMAC verification & invoice generation |
| `backend/app/services/cross_verifier.py` | `backend/app/services/cross_verifier.py` | Fuzzy cross-verification of application vs documents |
| `backend/app/services/duplicate_detector.py` | `backend/app/services/duplicate_detector.py` | Perceptual hash & MD5 document deduplication |
| `backend/app/services/image_quality.py` | `backend/app/services/image_quality.py` | Quality checks (blur, contrast, brightness) |
| `backend/app/services/ocr/glm_ocr_service.py` | `backend/app/services/ocr/glm_ocr_service.py` | GLM-OCR client integration |
| `backend/app/services/extraction_pipeline.py` | `backend/app/services/extraction_pipeline.py` | Two-stage OCR + LLM structured extraction |
| `frontend/app/payment/page.js` | `frontend/app/payment/page.js` | Razorpay payment UI checkout page |
| `backend/test_razorpay_flow.py` | `backend/test_razorpay_flow.py` | Standalone test for payment flow |
| `backend/test_e2e_lifecycle.py` | `backend/test_e2e_lifecycle.py` | Full end-to-end lifecycle verification test |

---

## 6. Task 5: Configuration Settings (`config.py`)

### Where
`backend/app/config.py`

### What Was Done
Add the following fields inside the `Settings` class in `config.py`:

```python
    # --- Allowed File Upload Types ---
    ALLOWED_FILE_TYPES: list = ["pdf", "jpg", "jpeg", "png", "webp", "tiff", "docx", "doc"]

    # --- OCR & Extraction (Two-Stage Pipeline) ---
    TESSERACT_PATH: Optional[str] = None
    ENABLE_OCR: bool = True
    OCR_LANGUAGE: str = "eng+hin"
    OCR_DEBUG_ENABLED: bool = False
    OCR_DEBUG_DIR: str = "./storage/ocr_debug"
    OCR_ENGINE: str = "glm-ocr"
    OCR_MODEL: str = "glm-ocr:q8_0"
    EXTRACTOR_LLM: str = "qwen2.5:1.5b"
    MAX_IMAGE_DIM: int = 1024

    # --- Razorpay Payment Gateway ---
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_TEST_MODE: bool = True

    # --- VLM ---
    VLM_ENABLED: bool = True
    VLM_PROVIDER: str = "ollama"
```

And update `Config` to ignore extra env vars:
```python
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"
```

---

## 7. Task 6: Application Router Registration (`main.py`)

### Where
`backend/app/main.py`

### What Was Done
1. In imports, add `payment`:
```python
from app.routers import (
    auth, users, tasks, documents, tickets, chat, knowledge,
    admission, admin, roles, mentor, coordinator, sysadmin,
    messages, merge, notifications, payments, payment
)
```
*(Notice both `payments` [legacy fees] and `payment` [Razorpay] are imported).*

2. In router inclusion block, add:
```python
app.include_router(payment.router, prefix="/api/v1")
```

---

## 8. Task 7: Admission Cross-Verification Endpoint (`routers/admission.py`)

### Where
`backend/app/routers/admission.py`

### What Was Done
1. Import `cross_verifier` and `AdmissionVerificationResponse`:
```python
from app.schemas.admission import (
    ...,
    AdmissionVerificationResponse,
)
from app.services.cross_verifier import cross_verifier
```

2. Add verification endpoints:
```python
@router.post("/verify", response_model=AdmissionVerificationResponse)
async def verify_admission_application(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Cross-verify current student's admission application against uploaded documents.
    Computes fuzzy token match, DOB/Aadhaar/marks consistency, and category-weighted scores.
    """
    res = await cross_verifier.verify_student_application(session, current_user.id)
    return AdmissionVerificationResponse(**res)


@router.get("/verify/{student_id}", response_model=AdmissionVerificationResponse)
async def verify_student_application_by_id(
    student_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Verify a specific student application.
    Students can only view their own; admins, mentors, and coordinators can view any.
    """
    if current_user.role == UserRole.STUDENT and current_user.id != student_id:
        raise HTTPException(status_code=403, detail="Not authorized to verify this application")
    res = await cross_verifier.verify_student_application(session, student_id)
    return AdmissionVerificationResponse(**res)
```

---

## 9. Task 8: Admin Discrepancy Resolution Endpoint (`routers/admin.py`)

### Where
`backend/app/routers/admin.py`

### What Was Done
Add the resolution endpoint:
```python
@router.post("/applications/{user_id}/resolve-discrepancy")
async def resolve_discrepancy(
    user_id: uuid.UUID,
    payload: Dict[str, Any] = Body(...),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """
    Resolve a detected discrepancy on student's application.
    Supports actions: 'accept_document', 'keep_student', or 'override'.
    """
    field = payload.get("field")
    action = payload.get("action")
    override_val = payload.get("override_value")
    doc_val = payload.get("document_value")

    if not field:
        raise HTTPException(status_code=400, detail="Field name is required")

    app_stmt = select(AdmissionApplication).where(AdmissionApplication.user_id == user_id)
    res = await session.execute(app_stmt)
    application = res.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if action == "accept_document" and doc_val is not None:
        setattr(application, field, str(doc_val).strip())
    elif action == "override" and override_val is not None:
        setattr(application, field, str(override_val).strip())

    application.updated_at = datetime.utcnow()
    session.add(application)
    await session.commit()
    return {
        "success": True,
        "message": f"Field '{field}' resolved successfully via '{action}'",
        "field": field,
        "action": action,
    }
```

---

## 10. Task 9: Frontend API Client Layer (`frontend/lib/api.js`)

### Where
`frontend/lib/api.js`

### What Was Done
1. Under `export const admission = { ... }`, add:
```javascript
  verify: () => api.post('/admission/verify'),
  verifyStudent: (studentId) => api.get(`/admission/verify/${studentId}`),
```

2. Under `export const admin = { ... }`, add:
```javascript
  resolveDiscrepancy: (userId, data) =>
    api.post(`/admin/applications/${userId}/resolve-discrepancy`, data),
```

3. Export the `payment` object:
```javascript
export const payment = {
  summary: () => api.get('/payment/summary'),
  createOrder: (amount, feeType = 'admission_fee', notes = {}) =>
    api.post('/payment/create-order', { amount, fee_type: feeType, notes }),
  verifyPayment: (data) => api.post('/payment/verify', data),
  getReceiptUrl: (paymentId) => `${API_BASE}/payment/receipt/${paymentId}`,
}
```

---

## 11. Task 10: Next.js 16 Suspense Boundary Fixes

### Where
`frontend/app/coordinator/students/page.js` (and any page using `useSearchParams()`)

### What Was Done
In Next.js 16, calling `useSearchParams()` outside of a `<Suspense>` boundary causes build failure during client-side hydration bailout.
Ensure any such component is split into:
```jsx
function CoordinatorStudentsContent() {
  const searchParams = useSearchParams()
  // ... page logic
}

export default function CoordinatorStudentsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-muted-foreground">Loading...</div>}>
      <CoordinatorStudentsContent />
    </Suspense>
  )
}
```

---

## 12. Task 11: Database Migrations (Alembic)

### Where
`backend/alembic/versions/`

### What Was Done
Copy the new Alembic migration scripts from `Saarthi`:
1. `20260804_0009_document_quality_columns.py`: Adds image quality columns (`quality_score`, `blur_score`, `contrast_score`, `resolution`) to `document` table.
2. `20260805_0010_fee_payments.py`: Creates `fee_payment` table for Razorpay transactions.
3. `20260806_0011_perf_indexes.py`: Adds composite performance indexes on `document(user_id, status)` and `task(user_id, status)`.

---

## 13. Task 12: Verification, Linting & Build Commands

After applying these changes, run the following verification commands inside `C:\Users\singh\OneDrive\Desktop\saarthi_shubham\Saarthi`:

### Backend Checks
```powershell
cd C:\Users\singh\OneDrive\Desktop\saarthi_shubham\Saarthi\backend

# 1. Lint modified backend files
uv run ruff check app/config.py app/main.py app/models/document.py app/schemas/document.py app/routers/documents.py app/routers/admission.py app/routers/admin.py app/routers/payment.py app/services/cross_verifier.py app/services/payment_service.py

# 2. Run Razorpay integration flow test
uv run python test_razorpay_flow.py
```

### Frontend Checks
```powershell
cd C:\Users\singh\OneDrive\Desktop\saarthi_shubham\Saarthi\frontend

# 1. Run ESLint (must be 0 errors)
npm run lint

# 2. Run Next.js Production Build (must generate all 39 routes with 0 errors)
npm run build
```

---

## Summary Checklist

- [x] Document single-deletion & "Reset All Documents" implemented on `/admission`.
- [x] Dynamic OCR engine badge displaying live extraction source on `/documents`.
- [x] Zero emojis and corrupted unicode characters on `/documents`.
- [x] Backend `Document.ocr_engine` expanded to 64 chars and serialized in schemas.
- [x] Razorpay backend service, models, schemas, and router configured.
- [x] Razorpay frontend checkout page at `/payment`.
- [x] Cross-verification & discrepancy resolution APIs wired in `admission` & `admin`.
- [x] `<Suspense>` boundary added for Next.js 16 build compliance.
- [x] All uncommitted route guards and audit fixes in `saarthi_shubham` preserved.
