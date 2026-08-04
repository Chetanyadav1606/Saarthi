# Document Verification Pipeline — Current Architecture

**Status**: Implemented (Phase 11)
**Audience**: Developers working on extraction/OCR
**Prerequisite reading**: `docs/PROJECT_BRAIN.md`, `docs/FILE_STRUCTURE.md`

---

## 1. Pipeline Overview

A deterministic, multi-stage pipeline for Indian engineering admission document processing. All stages run locally with zero API costs — PaddleOCR (CPU) + regex extraction only. No LLM/VLM calls.

```
Upload → Quality Gate → Type Classification → PaddleOCR → Extraction
    → Normalization → Validation (3-stage) → Confidence → Merge → Auto-fill
```

---

## 2. Service Architecture

### File Layout

```
backend/app/services/
├── ocr/
│   ├── ocr_service.py            # PaddleOCR init, process_document() entry point
│   ├── paddle_regex_extractor.py # 1566 lines — denoise, classify, extract per doc type
│   ├── image_quality.py          # Quality gate — blur, brightness, contrast, resolution
│   ├── ocr_types.py              # TypedDicts: OcrResult, OcrPage, OcrLine
│   ├── ocr_debug.py              # Debug/visualization utilities
│   └── ocr_eval.py               # Evaluation against ground truth
├── extraction/
│   ├── extraction_pipeline.py    # Orchestrates OCR→normalize→validate→confidence→result
│   ├── extraction_schemas.py     # Per-doc-type field schemas (5 types, 674 lines)
│   ├── document_classifier.py    # 35-type keyword-based classifier
│   ├── document_extractor.py     # Legacy regex extractor (backward compat)
│   └── document_merge_service.py # Deterministic merge of per-doc JSONs → unified profile
└── core/
    └── rule_validator.py         # 3-stage validation: Identity → Schema → Business
```

### Flow per Document

```
ocr_service.process_document(file_path)
  ├── Fast Path (PDF): extract_text_fast() → if success:
  │     ├── validate_uploaded_document_type() → raise ValueError on mismatch/unreadable
  │     └── skip OCR
  ├── Convert PDF pages / images → PIL Images
  ├── PaddleOCR.run() → lines with text + confidence + bbox
  ├── sort_lines_reading_order() → top-to-bottom, left-to-right
  ├── validate_uploaded_document_type() → raise ValueError on mismatch/unreadable
  ├── clean_ocr_lines() → remove chrome/overlay text per doc type
  ├── classify_from_lines() → determine doc type from OCR text
  ├── doc-type-specific denoise + extract() → structured fields
  └── return dict with pages, text, fields, confidence, engine

extraction_pipeline.process_document(file_path)
  ├── ocr_service.process_document() → raw OCR result (propagates validation failures)
  ├── normalize_field() → date formats, aadhaar spacing, case, trim
  ├── validate_field() → 3-stage: Identity → Schema → Business rules
  ├── compute_confidence() → 0-100 deterministic score
  └── return structured result with extraction metadata
```

---

## 3. Stage-by-Stage Detail

### Stage 1: Quality Gate (Implemented)

**File**: `app/services/ocr/image_quality.py`

Runs on uploaded images before any OCR processing. Rejects unreadable documents.

| Check | Threshold | File |
|---|---|---|
| Resolution | min 300×300 px | `image_quality.py:21-22` |
| Blur (Laplacian variance) | >= 100.0 | `image_quality.py:20` |
| Brightness | 30–225 (mean gray) | `image_quality.py:23-24` |
| Contrast (std dev) | >= 15.0 | `image_quality.py:25` |

**Note**: Thresholds marked `TODO_CALIBRATE` — need tuning on real document samples.

### Stage 2: Type Classification (Implemented)

**File**: `app/services/extraction/document_classifier.py`

Classifies documents by OCR text and filename into **35 Indian engineering admission document types** across 5 groups (academic, entrance exam, identity, category, other).

Includes **per-category required-doc lists** for 6 admission categories: `general`, `obc`, `sc_st`, `ews`, `lateral`, `nri`.

### Stage 2.5: Pre-Extraction Document-Type Validation Gate (Implemented)

**File**: `app/services/extraction/document_classifier.py`

To prevent extraction failures and maintain data integrity, a pre-extraction validation gate runs immediately after raw text extraction (both fast-path PDF text and full OCR text) but before any field extraction begins.

- **Objective**: Ensure the uploaded document matches the target upload slot.
- **Scoring**: Computes match points against the four canonical slots (`aadhaar`, `lc`, `ssc_result`, `hsc_result`) based on signature keywords and patterns (such as Aadhaar format patterns and result discriminators).
- **Tie-Breaking**: If there is a score tie, the expected canonical slot takes priority.
- **Rejection**:
  - If a mismatch is detected, it raises a `ValueError` naming both the detected and expected types.
  - If no type clears the minimum confidence threshold, it raises a generic unreadable scan error.
  - Validation failures bubble up to fail the document upload/processing job with a clear rejection reason.

> [!IMPORTANT]
> **Developer Guideline for Future Extensions**:
> Whenever a new document upload option or document type is added to the system:
> 1. Add the document keywords and pattern rules to the classifier in `document_classifier.py:DOCUMENT_TYPES` and `DOCUMENT_TYPES` mappings.
> 2. Update the `EXPECTED_TO_CANONICAL` mapping to include the new option's canonical target if it requires pre-extraction validation.
> 3. Update the `CANONICAL_DISPLAY_NAMES`, `MIN_THRESHOLDS`, and `score_ocr_text` signature sets with distinct keyword/pattern scoring rules for the new type.

### Stage 3: OCR (PaddleOCR only — Implemented)

**File**: `app/services/ocr/ocr_service.py`

PaddleOCR is the **sole OCR engine**. No Tesseract, no VLM fallback.

- **Engine**: PaddleOCR 2.8.1 (CPU, `paddlepaddle==2.6.2`)
- **Language**: English (`lang='en'`)
- **Angle classification**: Enabled (`use_angle_cls=True`)
- **Init**: Lazy — first call loads model (~2-5s), subsequent calls cached
- **Fast path**: PDF text extraction skips OCR entirely if text is extractable

### Stage 4: Field Extraction (Deterministic — Implemented)

**File**: `app/services/ocr/paddle_regex_extractor.py` (1506 lines)

Pure regex extraction per document type. No AI/ML.

Extraction pipeline per doc type:
1. **Denoise**: Remove chrome/overlay text (UIDAI, QR codes, "PHOTO", etc.)
2. **Dedup**: IoU + text similarity deduplication
3. **Classify**: Determine doc type from OCR lines
4. **Extract**: Per-type regex extractors for fields (name, DOB, percentage, marks, etc.)
5. **Reading-order sort**: Y-band then X-sort for correct line ordering

### Stage 5: Normalization (Implemented)

**File**: `app/services/extraction/extraction_pipeline.py:76-120`

| Field | Normalization |
|---|---|
| Dates (DD/MM/YYYY, DD-MM-YYYY, "5 Jan 2024") | ISO format YYYY-MM-DD |
| Aadhaar number | Strip spaces, 12 digits |
| Pincode | Strip spaces, 6 digits |
| Gender (M/F/Male/Female/पुरुष/महिला) | Standardized: Male/Female/Transgender |
| Percentage | Strip %, cast to float |
| Marks | Strip text, cast to float |

### Stage 6: Validation (3-Stage — Implemented)

**File**: `app/services/core/rule_validator.py`

1. **Identity Validation**: Check doc type matches expected type from user's task
2. **Schema Validation**: Per-field patterns, required fields, data types
3. **Business Rules**: Realistic ranges (percentage 0-100, year 2000-2030, etc.)

### Stage 7: Confidence (Deterministic — Implemented)

**File**: `app/services/extraction/extraction_schemas.py:compute_confidence()`

Scored 0-100 based on:
- Keyword match strength (identity keywords found / expected)
- Required field coverage (required fields extracted / total required)
- OCR average confidence from PaddleOCR

### Stage 8: Merge (Implemented)

**File**: `app/services/extraction/document_merge_service.py`

Combines per-doc extraction JSONs into a unified student profile:

- Walks nested fields via dot-paths
- Compares values across documents
- Matching values → single entry with source docs listed
- Conflicting values → conflict entry flagged
- Arrays (subjects) concatenated and deduplicated by key field

**Endpoint**: `POST /api/v1/merge` (`app/routers/merge.py`)

### Stage 9: Auto-fill (Implemented)

**File**: `app/routers/documents.py` (generate-profile), `app/routers/admission.py` (auto-fill, apply-profile)

After merge, the unified profile is pushed into the admission application pipeline, auto-filling form fields previously answered by the student. `POST /api/v1/admission/apply-profile` fills the step-3 profile into `AdmissionApplication` **fill-if-empty only** (never clobbers manual edits); aadhaar is masked `XXXX-XXXX-<last4>`.

---

## 4. Evaluation Tooling

The standalone `python_ocr/` benchmark pipeline (3 extraction methods) was **removed in Phase 12** — the production pipeline is fully in-repo. Evaluation now lives at:

- **`app/services/ocr/ocr_eval.py`** — run extraction against ground truth, computes field-level accuracy
- **Standalone test scripts** in `backend/` root (`test_ocr_run.py`, `test_extractor_regex.py`, `test_strategy_selection.py`, etc.) — run with `pytest test_ocr_run.py -v`

---

## 5. Document Types

### 5 Core Extractable Types (with Schemas)

| Type | Schema File | Key Fields |
|---|---|---|
| `ssc_leaving_certificate` | `extraction_schemas.py:SSC_LEAVING_SCHEMA` | studentName, motherName, DOB, lastSchool, dates |
| `hsc_leaving_certificate` | `extraction_schemas.py:HSC_LEAVING_SCHEMA` | studentName, motherName, DOB, college, percentage |
| `ssc_marksheet` | `extraction_schemas.py:SSC_MARKSHEET_SCHEMA` | studentName, school, percentage, marks, subjects |
| `hsc_marksheet` | `extraction_schemas.py:HSC_MARKSHEET_SCHEMA` | studentName, college, percentage, marks, subjects |
| `aadhaar` | `extraction_schemas.py:AADHAAR_SCHEMA` | name, DOB, gender, aadhaarNumber, address |

### 35 Total Classifiable Types

See `app/services/extraction/document_classifier.py:DOCUMENT_TYPES` for full list.

---

## 6. Key Architectural Decisions

1. **PaddleOCR only** — Tesseract dropped (worse on Indian docs with mixed English/Devanagari). VLM dropped (no GPU infra, 3-10s latency, low ROI for structured certs).

2. **Deterministic extraction** — No LLM/VLM for field extraction. Regex is faster (ms vs seconds), perfectly reproducible, and sufficient for structured Indian education documents.

3. **CPU-only** — `paddlepaddle==2.6.2` CPU build. No GPU dependency. Startup model loading ~2-5s, then ~200-500ms per page.

4. **Protobuf pinning** — `os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"]="python"` set before all imports (`ocr_service.py:14`). Required because protobuf 3.20.2 is pinned for PaddleOCR compat.

5. **Service reorganization** (Phase 11) — Flat `services/` restructured into `ocr/`, `extraction/`, `core/`, `admission/`, `auth/`, `conversation/`, `knowledge/`.

---

## 7. Remaining Gaps

| Gap | Status |
|---|---|
| Duplicate detection (perceptual hash) | Not implemented |
| Quality gate thresholds calibrated | `TODO_CALIBRATE` in `image_quality.py` |
| Admin auto-verify on high confidence | Not implemented — always requires admin |
| Structured `verification_errors` JSONB | Partially — `rejection_reason` string only |
| Cross-user duplicate check | Not implemented |
