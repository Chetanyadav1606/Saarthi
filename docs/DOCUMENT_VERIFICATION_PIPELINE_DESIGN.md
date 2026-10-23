# Document Verification Pipeline — Current Architecture

**Status**: Implemented (Phase 11)
**Audience**: Developers working on extraction/OCR
**Prerequisite reading**: `docs/PROJECT_BRAIN.md`, `docs/FILE_STRUCTURE.md`

---

## 1. Pipeline Overview

A resilient, multi-tier document extraction and verification architecture designed for Indian engineering admission documents (Aadhaar, Leaving Certificates, HSC/SSC Marksheets):

```
Upload → Quality Gate → Type Classification 
    ├── Tier 0 (Text layer): PyMuPDF — born-digital PDFs, no OCR, no model calls
    ├── Tier 1 (Primary):  GLM-OCR (glm-ocr:q8_0) + Qwen 2.5 (qwen2.5:1.5b)
    └── Tier 2 (Fallback): PaddleOCR (CPU) + Layout-Aware Regex Extractor
         │
         ▼
    Normalization → Validation (3-stage) → Confidence Scoring → Merge → Auto-fill
```

- **Tier 0 (Text layer — PyMuPDF):** `pdf_text_layer.py` + `ocr_service.process_document_digital()`. If a PDF already carries its own text layer, the characters are read directly with their real bounding boxes and no OCR runs at all (≈40ms, no model calls). Gated on `settings.PDF_TEXT_LAYER_ENABLED`. Declines — falling through to Tier 1 — when a page fails the word-count / mean-token-length / alnum-ratio gates (so a scanner footer or a low-quality embedded OCR layer is not mistaken for text), or when fewer than `MIN_TEXT_LAYER_FIELDS` (3) fields come back. **All 5 fixtures in `backend/test pdf/` are scans, so this tier never fires on the bundled corpus.** Images are not eligible; only PDFs.
- **Tier 1 (Primary — GLM-OCR + Qwen 2.5):** Two-stage VLM/LLM architecture. Stage 1 clamped (1024px) image perception with `glm-ocr:q8_0` extracts verbatim text and tabular structures. Stage 2 structured reasoning with `qwen2.5:1.5b` maps extracted text into Saarthi's strict JSON schema with zero-hallucination null enforcement.
- **Tier 2 (Fallback — PaddleOCR + Regex):** Runs locally on CPU via `paddlepaddle==2.6.2` + `paddleocr==2.8.1`. Automatically triggered if Tier 1 is unavailable, produces empty fields, or returns low confidence.

---

## 2. Service Architecture

### File Layout

```
backend/app/services/
├── ocr/
│   ├── pdf_text_layer.py         # Tier 0: PyMuPDF text-layer read + digital/scan verdict
│   ├── glm_ocr_service.py        # Tier 1: GLM-OCR (perception) + Qwen 2.5 (structured JSON)
│   ├── ocr_service.py            # Tier 2: PaddleOCR init, process_document() fallback entry
│   ├── paddle_regex_extractor.py # Regex/layout-aware fallback parser per doc type
│   ├── image_quality.py          # Quality gate — blur, brightness, contrast, resolution
│   ├── ocr_types.py              # TypedDicts: OcrResult, OcrPage, OcrLine
│   ├── ocr_debug.py              # Debug/visualization utilities
│   └── ocr_eval.py               # Evaluation against ground truth
├── extraction/
│   ├── extraction_pipeline.py    # Orchestrates Tier 0 text layer → Tier 1 GLM-OCR → Tier 2 PaddleOCR fallback → normalize → validate
│   ├── extraction_schemas.py     # Per-doc-type field schemas (strict nested models)
│   ├── document_classifier.py    # 35-type keyword-based classifier
│   ├── document_extractor.py     # Regex extractor utilities
│   └── document_merge_service.py # Deterministic merge of per-doc JSONs → unified profile
└── core/
    ├── rule_validator.py         # 3-stage validation: Identity → Schema → Business
    └── audit_service.py          # Audit logging for uploads, extractions, and verification
```

### Flow per Document

```
extraction_pipeline.process_document(file_path, expected_type)
  │  (upload-time image quality gate already ran in documents.py:120 — images only, not PDFs)
  ├── 0. Tier 0 Text Layer (PDF only, pdf_text_layer.py):
  │     ├── Gate: words ≥ 25, mean token ≥ 3, alnum ratio > 0.6
  │     ├── Pass → read lines with real bboxes → classify → regex extract
  │     │         → accept if ≥ MIN_TEXT_LAYER_FIELDS (3) → SUCCESS (Engine: "PyMuPDF text layer")
  │     └── Fail → fall through to Tier 1
  ├── 1. Tier 1 Execution (glm_ocr_service.py):
  │     ├── Clamp image to MAX_IMAGE_DIM (1024px)
  │     ├── Stage 1: Optical perception via Ollama (glm-ocr:q8_0)
  │     ├── Stage 2: Structured reasoning via Qwen 2.5 (qwen2.5:1.5b)
  │     └── If raw text, fields, and doc_type are valid → SUCCESS (Engine: "GLM-OCR + Qwen 2.5")
  ├── 2. Tier 2 Fallback Trigger (if Tier 0/1 fail, error, or return unknown):
  │     ├── ocr_service.process_document(file_path) via PaddleOCR (CPU)
  │     ├── paddle_regex_extractor.py layout-aware parsing
  │     └── Return fallback result (Engine: "PaddleOCR + Qwen 2.5")
  ├── 3. Field Normalization (dates, Aadhaar spacing, uppercase)
  ├── 3b. Flat→nested schema mapping (`_to_schema` → `_flat_to_nested`)
  ├── 4. 3-Stage Rule Validation (Identity → Schema → Business)
  ├── 5. Deterministic Confidence Scoring (0–100)
  └── 6. Two-Step Verification Flow:
        ├── Mentor "Accept" records mentor_review in verification_details (status remains unchanged)
        └── Admin "Verify" endpoint confirms and transitions document status to VERIFIED
```

> [!IMPORTANT]
> **Flat→nested mapping must never be decided by value type.** `_to_schema()` routes fields
> either straight through (already schema-shaped) or via `_flat_to_nested()` (regex output).
> `_looks_structured()` decides this from **key casing**: the regex extractor emits snake_case
> (`candidate_name`, `total_marks_obtained`), Qwen emits the schema's camelCase
> (`candidateName`, `totalMarks`). Testing `isinstance(v, (dict, list))` cannot work — the regex
> output *also* contains lists (`subjects`) and dicts (`admission`, `leaving`, `place_of_birth`,
> `address_components`). Misreading a flat result as nested silently skips the conversion, so no
> key ever reaches its schema name and **every** document fails its own required-field check.

---

## 3. Stage-by-Stage Detail

### Stage 1: Quality Gate (Implemented)

**File**: `app/services/ocr/image_quality.py`

Runs at **upload time** in the documents router (`app/routers/documents.py:120-135`), on image uploads only — before saving and long before any OCR. PDFs skip it entirely (including Tier 0, which never rasterises). Rejects unreadable images with HTTP 400; a gate that errors internally logs a warning and lets the upload continue.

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

### Stage 3: OCR (Three-Tier — Implemented)

**Files**: `pdf_text_layer.py` (Tier 0), `glm_ocr_service.py` (Tier 1), `ocr_service.py` (Tier 2)

Execution order is Tier 0 → Tier 1 → Tier 2. PDFs are eligible for all three tiers; images skip Tier 0.

- **Tier 0**: PyMuPDF 1.28.0 reads the PDF's own text layer (`pdf_text_layer.py`) — ~40ms, no model calls. Gates and fall-through conditions are in §1.
- **Tier 1**: GLM-OCR + Qwen 2.5 over Ollama — see §1.
- **Tier 2**: PaddleOCR 2.8.1 (CPU, `paddlepaddle==2.6.2`), `lang='en'`, `use_angle_cls=True`. Model init is lazy — first call loads (~2-5s), later calls cached. Tesseract is not used.
- **Rendering**: Tiers 1 and 2 consume page images rendered by PyMuPDF, called directly rather than through `pdf_text_layer.py` — `glm_ocr_service.py:62` (110 dpi, then clamped to 1024px), `ocr_service.py:367` (150 dpi, with a `pdf2image`/Poppler fallback at `ocr_service.py:373`), `image_quality.py:152` (150 dpi). Tier 0 never rasterises.
- **Engine tag**: written to `document.ocr_engine` as one of `"GLM-OCR + Qwen 2.5"`, `"PaddleOCR + Qwen 2.5"` or `"PyMuPDF text layer"` via `_format_engine_name()` (`app/routers/documents.py`).

> [!WARNING]
> **The `"PaddleOCR + Qwen 2.5"` tag is a legacy label, not a description of what ran.**
> `ocr_service.py` contains no Ollama/HTTP client at all — Tier 2 is PaddleOCR recognition plus
> the deterministic regex extractor (`paddle_regex_extractor.py`, stdlib only). So a document can
> be tagged `"PaddleOCR + Qwen 2.5"` without any Qwen inference having executed, which is exactly
> what happens whenever Ollama is down (`fallbackReason=model_unavailable`). The audit trail
> therefore credits a model that took no part in the result. Worth correcting the next time that
> label is touched.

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
- OCR average confidence reported by whichever tier ran (PyMuPDF text layer, GLM-OCR, or PaddleOCR)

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

1. **Engine selection** — Tesseract dropped (worse on Indian docs with mixed English/Devanagari). The earlier "PaddleOCR only" decision was later revised into the three-tier chain: Tier 0 text layer for born-digital PDFs, Tier 1 GLM-OCR + Qwen 2.5 as primary, Tier 2 PaddleOCR + regex as the offline fallback.

2. **Deterministic extraction** — No LLM/VLM for field extraction. Regex is faster (ms vs seconds), perfectly reproducible, and sufficient for structured Indian education documents.

3. **CPU-only** — `paddlepaddle==2.6.2` CPU build. No GPU dependency. Startup model loading ~2-5s, then ~200-500ms per page.

4. **Protobuf pinning** — `os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"]="python"` set before all imports (`ocr_service.py:14`). Required because protobuf 3.20.2 is pinned for PaddleOCR compat.

5. **Service reorganization** (Phase 11) — Flat `services/` restructured into `ocr/`, `extraction/`, `core/`, `admission/`, `auth/`, `conversation/`, `knowledge/`.

6. **Text layer before OCR (Tier 0)** — a born-digital PDF is read directly rather than rasterised and re-read by a vision model. PyMuPDF was already a hard requirement (it renders for Tier 1/2); the only change is that `pymupdf==1.28.0` is now pinned in `requirements.txt` instead of being an undeclared transitive install. Scans are unaffected — every bundled fixture bypasses Tier 0.

7. **Flat→nested mapping is decided by key casing, never by value type** — see the callout in §2. The regex extractor emits snake_case, Qwen emits schema camelCase, and that casing difference is the only reliable signal.

---

## 7. Remaining Gaps

| Gap | Status |
|---|---|
| Duplicate detection (perceptual hash) | Not implemented |
| Quality gate thresholds calibrated | `TODO_CALIBRATE` in `image_quality.py` |
| Admin auto-verify on high confidence | Not implemented — always requires admin |
| Structured `verification_errors` JSONB | Partially — `rejection_reason` string only |
| Cross-user duplicate check | Not implemented |
| `find_tables()` → `subjects[]` mapping for Tier 0 | Not implemented — the text layer exposes ruled tables, but subjects are still parsed line-by-line by regex |
| Multi-page PDFs in Tier 1 | Tier 1 reads page 0 only. Tier 0 reads every page; Tier 2 uses the first rendered page |
| LC `reasonForLeaving` | Not extracted for either LC fixture — the only missing required field left after schema mapping |
| Aadhaar `address.district` / `.state` / `.pincode` | `parse_aadhaar_address()` assumes the pincode is the last token and the state the last comma-segment; both fail when `DIST: ...` trails the address, and the district branch is then skipped because it requires `state` to have matched first |
| `extract_ssc` subject table anchor | Gated on the literal regex `subject\s+code` (`paddle_regex_extractor.py:856`) — a perfectly readable table without that exact header yields zero subjects |
| Engine tag accuracy | `"PaddleOCR + Qwen 2.5"` names a model Tier 2 never calls — see the warning in Stage 3 |
