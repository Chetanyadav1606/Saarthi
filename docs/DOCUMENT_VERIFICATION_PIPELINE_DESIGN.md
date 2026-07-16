# Document Verification Pipeline — Design Document

**Status**: Scoping / Planning — do not implement
**Audience**: Developers implementing the next phase
**Prerequisite reading**: `docs/PROJECT_BRAIN.md`, `docs/AGENT_AUDIT.md`

---

## 1. Pipeline Overview

A 9-stage tiered pipeline that gates document verification. Each stage feeds the next; early stages are cheap and reject early. Expensive stages (vision LM, human review) only run when cheaper methods fail.

```
Upload → Stage 1 (Quality) → Stage 2 (Type) → Stage 3 (OCR)
    → Stage 4 (Field Validation) → Stage 5 (Cross-Field) → Stage 6 (Dup Detect)
    → Stage 7 (Threshold Policy) → Stage 8 (Explain) → Stage 9 (Auto-fill)
```

---

## 2. Where Each Stage Plugs Into the Existing Flow

The existing document pipeline lives in `backend/app/routers/documents.py` and `backend/app/services/ocr_service.py`. The current sequence is:

```
POST /upload (documents.py:45)          → saves file, filename classification, status=UPLOADED
POST /start-extraction (documents.py:127) → status=PROCESSING → ocr_service.process_document()
    → Tesseract OCR → classifier.classify() → extractor.extract() → status=EXTRACTION_COMPLETED
PATCH /{id}/verify (documents.py:476)   → admin manually sets VERIFIED or REJECTED
```

### Stage insertion points

| Stage | Insertion point | Mechanism |
|---|---|---|
| **1. Quality gate** | `ocr_service.preprocess_conditionally()` (line 200) or new `_quality_check()` called before OCR | Add to `process_document()` before any OCR runs. Can also run at upload time in `POST /upload` for early rejection. |
| **2. Type classification** | Already exists in `ocr_service._finalize_processing()` (line 150) and `POST /upload` (line 88). Enhancement: use the confidence score as a gate, not just store it. | Add `classifier.classify()` call with confidence threshold check in `process_document()` before extraction. |
| **3. OCR tier** | Already exists in `ocr_service.extract_text_ocr()` (line 241). Enhancement: replace Tesseract with PaddleOCR as default; keep Ollama vision as second fallback. | Modify `extract_text_ocr()` to call PaddleOCR first, then fall back to Tesseract, then Ollama vision. |
| **4. Field validation** | Already exists in `document_extractor.extract()` (line 91). Enhancement: add regex/pattern validation against field schemas per doc type. | Add validation pass after extraction; flag fields that fail format checks. |
| **5. Cross-field verification** | **New** — no existing code for this. Runs after extraction, comparing extracted fields against `AdmissionApplication` (models/admission_application.py). | New function in a new service, e.g. `services/document_verifier.py`. Called after extraction completes. |
| **6. Duplicate detection** | **New** — no existing code. Runs at upload time and during verification. | Compute pHash at upload time in `POST /upload` (store in new `Document.perceptual_hash` field). Check against existing hashes for the same user + document type. |
| **7. Confidence-threshold policy** | **New** — existing thresholds are advisory only (ocr_service.py:386-393). Need enforced auto-decisions. | New policy function called after stages 1-6 complete. Updates `Document.status` based on composite confidence. |
| **8. User-facing explainability** | Currently only `rejection_reason` field on `Document` (model line 49). Enhancement: structured reason codes, not free text. | Extend `rejection_reason` or add `verification_errors` JSONB field. Populated by each stage. |
| **9. Form auto-fill feedback loop** | Already exists in `POST /generate-profile` (documents.py:292) and `POST /admission/auto-fill`. Enhancement: make it incremental, not batch. | Call `admission_assistant_service` or auto-fill endpoint after each successful verification, not just on explicit request. |

---

## 3. Stage-by-Stage Design

### Stage 1: Quality Gate

**What**: Reject documents that are too blurry, low-resolution, or poorly lit before any OCR.

**Existing code**: `ocr_service.preprocess_conditionally()` (line 200) already computes Laplacian variance for blur and RMS contrast. But it does *corrective* preprocessing (sharpen, CLAHE) instead of *rejecting*. The blur threshold (variance < 100) is used only to decide whether to sharpen, not to reject.

**Proposed change**:
- Compute Laplacian variance, resolution (DPI from image metadata), and brightness/contrast.
- If variance < X → reject with reason `"BLURRY"`.
- If DPI < Y (default 100) → reject with reason `"LOW_RESOLUTION"`.
- If contrast < Z → reject with reason `"LOW_CONTRAST"`.
- Only if all checks pass, proceed to preprocessing and OCR.

**Compute cost**: **Free** — OpenCV operations on a single image, runs in < 50ms.

**Files affected**: `services/ocr_service.py` — add `_quality_check(image) -> (bool, str)` called at top of `process_document()`.

**Threshold question** → see section 5.

---

### Stage 2: Type Classification Gate

**What**: Verify that the classified document type matches the expected type for the user's current task, with a minimum confidence gate.

**Existing code**: `document_classifier.classify()` (line 250) runs in `_finalize_processing()` (line 150). The classification confidence is stored but **not used as a gate** — the pipeline continues regardless. The confidence is only used to decide whether to update the stored type (documents.py:201: only if `> existing`).

**Proposed change**:
- Run `classifier.classify()` before extraction (already done).
- Compare the classified `document_type` against the expected type from the user's task checklist (`document_checklist.compute_checklist()`).
- If confidence < `TYPE_CONFIDENCE_MIN` → do NOT extract. Instead, flag for user to confirm/reclassify.
- If confidence >= `TYPE_CONFIDENCE_AUTO` → proceed without human confirmation.
- Between the two → mark as `"needs_review"` but still attempt extraction.

**Compute cost**: **Free** — regex/pattern matching only.

**Files affected**: `services/ocr_service.py` (modify `_finalize_processing`), `services/document_classifier.py` (return confidence with every result — already done), `routers/documents.py` (add response field for user confirmation).

---

### Stage 3: OCR Tier (PaddleOCR as default)

**What**: Replace Tesseract as the default OCR engine with PaddleOCR for better accuracy on Indian document layouts (mixed English + Devanagari text, varied layouts). Keep Tesseract + Ollama vision as fallbacks.

**Existing code**: `extract_text_ocr()` (line 241) uses Tesseract (`pytesseract`) with two PSM strategies, then falls back to Ollama vision if confidence < 0.40 or text < 50 chars.

**Proposed change**:
- Tier 1: PaddleOCR (new dependency: `paddleocr` and `paddlepaddle`). Supports English + Hindi natively. Return confidence per text block.
- Tier 2: Tesseract (existing, kept as fallback if PaddleOCR is unavailable or fails).
- Tier 3: Ollama vision LM (existing, triggered only if both Tier 1 and Tier 2 produce confidence < LOW_CONF_THRESHOLD or text < MIN_TEXT_LENGTH).
- All three use the same `_finalize_processing()` path.

**Compute cost**:
- PaddleOCR: **Low** (~200-500ms per page on CPU, GPU optional). Heavier than Tesseract (~100ms) but cheaper than Ollama vision (~3-10s).
- Tesseract: **Free** (< 100ms per page).
- Ollama vision: **Medium** (~3-10s per page, uses local GPU if available).

**Goal**: > 90% of documents resolve at Tier 1 or Tier 2, keeping average cost near-free.

**Files affected**: `services/ocr_service.py` — add PaddleOCR initialization and call path. Consider a configuration flag `OCR_ENGINE` with values `"paddle"`, `"tesseract"`, `"auto"` (default: `"auto"` meaning PaddleOCR → Tesseract → Ollama).

**Dependency question** → see section 5.

---

### Stage 4: Field Validation

**What**: After extraction, validate each extracted field against expected patterns for the document type. Flag fields that fail format validation instead of silently storing them.

**Existing code**: `document_extractor.extract()` (line 91) extracts fields with regex patterns. Some have basic format validation (e.g., `_extract_year` validates 2000-2030 range, `_extract_percentage` validates 0-100). But validation is per-field and purely regex-based.

**Proposed change**:
- Define a validation schema per document type: for each field, specify expected pattern, optionality, and confidence floor.
- After extraction, run each field through its validator.
- If a field is missing but required → set its confidence to 0 and add a validation error.
- If a field fails pattern match → lower its confidence proportionally.
- Result: per-field confidence scores, not just a single document-level confidence.

**Schema examples**:
```python
FIELD_VALIDATORS = {
    "name": {"pattern": r"^[A-Za-z\s.]+$", "min_conf": 0.6, "required": True},
    "percentage": {"pattern": r"^\d+(\.\d+)?%?$", "min_conf": 0.5, "required": True},
    "dob": {"pattern": r"^\d{2}[/-]\d{2}[/-]\d{4}$", "min_conf": 0.7, "required": True},
    # ...
}
```

**Compute cost**: **Free** — regex matching only.

**Files affected**: New file `services/document_validator.py` or add to `services/document_extractor.py`. Modify `_finalize_processing()` in `ocr_service.py` to call validation after extraction.

---

### Stage 5: Cross-Field Verification

**What**: Compare extracted fields across documents and against the user's admission application to detect inconsistencies.

**Existing code**: **None** — no cross-field verification exists anywhere.

**Proposed change**:
- After extraction + validation, fetch the user's `AdmissionApplication` record.
- Fuzzy-match extracted fields against application fields:
  - `name` (from any ID doc) vs `AdmissionApplication.full_name` — Levenshtein ratio.
  - `dob` (from Aadhaar) vs `AdmissionApplication.date_of_birth`.
  - `percentage` (from marksheets) vs application's stated percentage.
  - `mother_name` / `father_name` (from LC or Aadhaar) vs application.
- Also cross-check across multiple documents: does Aadhaar name match marksheet name?
- Flag mismatches as `"data_mismatch"` with the discrepant fields. Do NOT automatically reject — flag for human review.

**Compute cost**: **Free** — string comparison + Levenshtein distance on a few fields.

**Files affected**: New service file `services/document_verifier.py`. Called from `ocr_service._finalize_processing()` after extraction/validation.

---

### Stage 6: Duplicate Detection (Perceptual Hash)

**What**: Detect if the same document (or a near-duplicate photo) is uploaded twice, either by the same user or across users (fraud detection).

**Existing code**: **None** — no duplicate detection exists. `POST /upload` does not check for existing documents of the same type or similar content.

**Proposed change**:
- At upload time (`POST /upload`), compute a perceptual hash (pHash) of the image.
  - Use `imagehash.phash()` from the `imagehash` library (wraps PIL/Pillow).
  - For PDFs: convert first page to image first, then hash.
- Store the hash in a new column: `Document.perceptual_hash` (string, 16 hex chars).
- Before saving the new Document record, query for existing documents with the same `user_id` and `document_type` where `perceptual_hash` is within Hamming distance < 10.
- If a near-duplicate exists: flag with reason `"DUPLICATE_UPLOAD"` and link to the original document ID.
- Also check across users if fraud detection is desired (configurable).

**Compute cost**: **Free** — pHash computation is ~5-10ms per image.

**Files affected**: `models/document.py` (add `perceptual_hash` field), `routers/documents.py` (`POST /upload` logic), `services/ocr_service.py` (also compute for PDF page images). New dependency: `imagehash` (or `ImageHash`).

---

### Stage 7: Confidence-Threshold Policy

**What**: Define explicit numerical thresholds that drive automated decisions (auto-accept, auto-reject, human review). Right now, confidence is advisory only — no code enforces it.

**Existing code**: `ocr_service._get_recommendation()` (line 385) produces a text recommendation string (`"APPROVED - High confidence"`, etc.) but it is **never used to change Document.status**. The status stays `EXTRACTION_COMPLETED` until an admin manually calls `PATCH /{id}/verify`.

**Proposed change**:

Define a composite confidence score from all previous stages:
```
composite_conf = weighted_average(
    w1 * quality_conf,       # Stage 1: 1.0 if passed, 0.0 if failed
    w2 * type_conf,          # Stage 2: classification confidence
    w3 * ocr_conf,           # Stage 3: average OCR confidence
    w4 * field_conf,         # Stage 4: per-field validation confidence (min, avg, or worst)
    w5 * cross_field_conf,   # Stage 5: 1.0 if no mismatch, discounted per mismatch
    w6 * dup_conf             # Stage 6: 1.0 if no duplicate, 0.0 if exact duplicate found
)
```

Weights (w1..w6) are **open question** — see section 5.

**Auto-decision thresholds** (open for discussion):

| Composite Confidence | Action |
|---|---|
| >= `AUTO_ACCEPT_THRESHOLD` (proposed ~0.85) | `Document.status = VERIFIED`, set `verified_by = "system"`, no human needed |
| >= `HUMAN_REVIEW_MIN` and < `AUTO_ACCEPT_THRESHOLD` | Status stays `EXTRACTION_COMPLETED` (meaning "needs human review"), appears in admin pending queue |
| < `HUMAN_REVIEW_MIN` (proposed ~0.40) | `Document.status = REJECTED` with structured reasons from each stage |

Note: `AUTO_REJECT` should be conservative — it's better to send borderline docs to human review than to auto-reject a valid document.

**Compute cost**: **Free** — arithmetic only.

**Files affected**: New function `compute_verification_decision()` in `services/document_verifier.py` (or a new policy file). Called at the end of the pipeline. Also modify `routers/documents.py` to expose the decision.

---

### Stage 8: User-Facing Explainability

**What**: Every rejection or review flag must include specific, structured reasons. No generic "Document rejected" messages.

**Existing code**: `Document.rejection_reason` (model line 49) is a free-text string, only set by admin PATCH (documents.py:496). No structured error codes exist.

**Proposed change**:
- Add a new JSONB field `verification_errors` on the Document model:
  ```json
  [
    {
      "stage": "quality",
      "code": "BLURRY",
      "detail": "Laplacian variance 45.2 (threshold: 100)",
      "field": null
    },
    {
      "stage": "cross_field",
      "code": "NAME_MISMATCH",
      "detail": "Aadhaar name 'Rahul S' vs application name 'Rahul Sharma'",
      "field": "name"
    }
  ]
  ```
- Each stage appends to this list when it finds an issue.
- The chat agent (`document_verification_agent.py` and the FAQ agent's fallback responses) reads `verification_errors` to produce human-readable reasons.
- The frontend document status page displays these as a bullet list, not a single status pill.

**Compute cost**: **Free** — data structuring only.

**Files affected**: `models/document.py` (add `verification_errors` JSONB field). Every service function that produces a check populates this list.

---

### Stage 9: Form Auto-Fill Feedback Loop

**What**: When a document is auto-verified (Stage 7 approves it), push the verified extracted fields into the admission form pipeline so the AI assistant can skip questions it already has answers for.

**Existing code**: `POST /auto-fill` (admission.py:426) and `POST /generate-profile` (documents.py:292) exist but are batch operations. `/generate-profile` only runs when explicitly called. `/auto-fill` is a separate endpoint.

**Proposed change**:
- After auto-verification, call the auto-fill logic incrementally: push verified fields from the specific document type into `AdmissionApplication`.
- Only overwrite fields that are currently empty or have lower confidence.
- Update `pipeline_percent` on the admission application to reflect the newly filled fields.
- Notify the frontend (via WebSocket or next poll) that new data is available.

**Compute cost**: **Free** — DB update + admission assistant heuristic.

**Files affected**: `routers/documents.py` (end of `POST /{id}/verify` or after auto-verify in pipeline), `services/document_verifier.py` (trigger auto-fill on auto-accept), `routers/admission.py` (ensure `/auto-fill` is idempotent and incremental).

---

## 4. Compute Cost Estimate Per Stage

| Stage | Cost | Dependencies | Typical latency | Notes |
|---|---|---|---|---|
| 1. Quality | **Free** | OpenCV (existing) | < 50ms | Pure pixel ops |
| 2. Type classification | **Free** | document_classifier (existing) | < 10ms | Regex + pattern match |
| 3a. OCR — PaddleOCR (default) | **Low** | paddleocr + paddlepaddle (new) | 200-500ms | ~90% of docs expected here |
| 3b. OCR — Tesseract (fallback) | **Free** | pytesseract (existing) | < 100ms | ~8% of docs expected here |
| 3c. OCR — Ollama Vision (last resort) | **Medium** | Ollama (existing) | 3-10s | ~2% of docs expected here |
| 4. Field validation | **Free** | None | < 10ms | Regex only |
| 5. Cross-field verification | **Free** | None | < 50ms | Levenshtein on < 10 fields |
| 6. Duplicate detection | **Free** | imagehash (new) | < 20ms | pHash at upload time |
| 7. Threshold policy | **Free** | None | < 5ms | Arithmetic |
| 8. Explainability | **Free** | None | < 5ms | String formatting |
| 9. Auto-fill loop | **Free** | admission_assistant_service (existing) | < 50ms | DB write |

**Expected average cost per document**: **Free to Low** — ~300ms latency, zero API fees, all local dependencies. Only ~2% of documents should ever reach the Ollama vision tier.

---

## 5. Open Questions & Undecided Items

### Confidence threshold values (need user input)

| Threshold | Proposed range | Question |
|---|---|---|
| `QUALITY_BLUR_MIN` (Laplacian variance) | 80-150 | Current code uses 100 to decide sharpen. What should the rejection threshold be? |
| `QUALITY_DPI_MIN` | 100-150 | What's the minimum DPI for an acceptable scan? |
| `QUALITY_CONTRAST_MIN` | 30-50 (RMS) | Below this, even CLAHE can't recover readable text. |
| `AUTO_ACCEPT_THRESHOLD` | 0.80-0.90 | Composite confidence above which a document is auto-verified without human review. |
| `HUMAN_REVIEW_MIN` | 0.30-0.50 | Below this, auto-reject. Between this and AUTO_ACCEPT, queue for human review. |
| `TYPE_CONFIDENCE_AUTO` | 0.85-0.95 | Classification confidence above which the type is accepted without user confirmation. |
| `TYPE_CONFIDENCE_MIN` | 0.40-0.60 | Below this, don't attempt extraction at all — just ask user what type it is. |
| `DUP_HAMMING_DISTANCE` | 5-15 | Maximum Hamming distance between pHash values to consider as duplicate. Lower = stricter. |
| Cross-field mismatch tolerance | 0.70-0.90 (Levenshtein ratio) | Below this ratio, flag as mismatch. E.g., "Rahul S" vs "Rahul Sharma" → ratio ~0.77. |

**Recommendation**: Start with conservative values and tune from real usage data. Auto-reject should be rare initially — default to human review for borderline cases.

### Dependency additions

- **PaddleOCR + PaddlePaddle**: Adds ~500MB to the Docker image. Alternatives: keep Tesseract as default (already works), or use `surya-ocr` (lighter but less tested for Indian docs). Discussion needed on whether the accuracy gain justifies the image size increase.
- **imagehash**: Tiny pure-Python library (~50KB), no binary dependencies. Low risk.

### PaddleOCR vs Tesseract trade-off

PaddleOCR advantages: better at mixed English + Devanagari, handles varied layouts, returns per-character confidence. Disadvantages: larger binary, CUDA-dependent for GPU acceleration, adds startup time for model loading (~2-5s on first call).
Tesseract: already works, lighter, but struggles with Indian document layouts (especially Devanagari mixed with English text).

**Alternative to PaddleOCR**: Skip it. Keep Tesseract as default, but improve preprocessing (better binarization, layout analysis) to make Tesseract perform better on Indian docs. This avoids any new dependency.

### Existing pipeline gaps not covered by this design

1. **`OCR_COMPLETED` status is never set** (documents.py skips from PROCESSING directly to EXTRACTION_COMPLETED). This design doesn't fix it, but the pipeline could benefit from a finer-grained status flow.
2. **`READY` and `WAITING_FOR_UPLOAD` statuses are defined but never used** — if these were intended for a pre-upload checklist, this design doesn't change that.
3. **The category in document_verification_agent.py is hardcoded to "general"** (line 70). This design doesn't fix the chatbot agent — it focuses on backend verification. The chatbot agent issue is covered by the AGENT_AUDIT.md recommendation separately.
4. **No embedding-based document similarity** — this design uses pHash for duplicate detection, but doesn't use the existing ChromaDB + embedding pipeline for semantic document similarity (e.g., detecting a fake marksheet that has the right format but nonsensical content). That would be a future enhancement.
5. **No integration with support ticket system for human review** — the design marks documents for human review but doesn't create a ticket or notification for the admin. This integration should be added in implementation.

### Questions for the team

1. Should duplicate detection only check within the same user's documents, or across all users (fraud detection)? Cross-user checks raise privacy questions and require indexed hash lookups.
2. Should the quality gate also run at upload time (`POST /upload`), or only at extraction time (`POST /start-extraction`)? Running at upload gives earlier feedback but adds latency to the upload endpoint.
3. Should the cross-field verification fuzzy-match name with case sensitivity? Indian documents often have inconsistent name casing — this could produce false positives.
4. The field weights for composite confidence (w1..w6 in Stage 7) — should they be equal, or should certain stages weigh more? E.g., if OCR confidence is high (0.95) but cross-field finds a name mismatch, which takes precedence?
5. Is Ollama vision LM actually available in production? The existing OCR service uses it as a fallback, but if the production deployment doesn't have a vision model, the pipeline should gracefully skip that tier rather than erroring.
