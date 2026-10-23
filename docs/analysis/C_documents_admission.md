# C — Analysis: admission and the document pipeline

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** admission application lifecycle, upload → OCR/extraction → validation → merge → auto-fill, document statuses, two-step verification, document types and categories.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `PIPE §x` | `docs/DOCUMENT_VERIFICATION_PIPELINE_DESIGN.md` |
| `AGENTS` | `AGENTS.md` — current pipeline rules |
| `FEAT §3.2`, `FEAT §3.5` | student admission/documents screens |
| `CODE path:line` | implementation truth |
| `TODO §1` | known document-pipeline gaps (partly stale) |
| `SCHEMA` | 22-table SQLModel metadata, 2026-10-22 |
| `ROUTES` | OpenAPI, 2026-10-22 |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `PIPE` | Read in full (286 lines), including stage detail and remaining gaps |
| `backend/app/services/extraction/extraction_pipeline.py` | Read structure + Tier 0/1/2 orchestration, normalization, schema mapping, merge |
| `backend/app/services/ocr/pdf_text_layer.py`, `glm_ocr_service.py`, `ocr_service.py` | Read through `PIPE` and `AGENTS`; spot-checked tier gates |
| `backend/app/routers/documents.py` | Read upload, start-extraction, process-ocr, verify paths and status codes |
| `backend/app/routers/admission.py` | Read all 7 endpoints |
| `backend/app/models/document.py` | Read in full |
| `backend/app/services/extraction/document_classifier.py` | Read `REQUIRED_DOCUMENTS` and classifier surface |
| `backend/test pdf/` | 5 bundled fixtures, all scans (`AGENTS`; `PIPE §1`) |
| What does NOT exist | No ground-truth dataset for all 35 types, no per-field accuracy report committed, no multi-page OCR benchmark, no structured rejection-error contract |

---

## 1. The admission flow

**C-F1 — Admission is a six-state lifecycle.** `AdmissionStatus` = `NOT_APPLIED → APPLIED → DOCUMENTS_UPLOADED → DOCUMENTS_VERIFIED → APPROVED → ENROLLED`; `REJECTED` is terminal (`CODE backend/app/models/user.py:38-46`; `FEAT §1`). `OnboardingStage` is a separate five-state track: `pre_admission → documents → fee_payment → orientation → completed` (`CODE backend/app/models/user.py:29-35`). The two statuses can drift; no single transition service enforces their relationship (C-G1).

**C-F2 — The application is one row per user.** `AdmissionApplication` is 1:1 with `User` (`user_id` unique) and stores personal, address, academic and guardian fields plus `pipeline_percent` (`SCHEMA`; `CODE backend/app/models/admission_application.py`). `GET/PATCH /admission/application` is the student's editor (`CODE backend/app/routers/admission.py:37-58`).

**C-F3 — `apply-profile` is fill-if-empty and masks Aadhaar.** It copies the merged profile into the application only where the field is empty, and writes `aadhaar_masked = XXXX-XXXX-<last4>` (`AGENTS:Profile → application`; `CODE backend/app/routers/admission.py:98-114`). This is a hard rule: manual edits must never be clobbered.

**C-F4 — Auto-fill is a separate, deterministic path.** `POST /admission/auto-fill` maps uploaded document extraction into the form (`CODE backend/app/routers/admission.py:80-96`; `FEAT §3.2`). `POST /admission/verify` and `GET /admission/verify/{student_id}` run cross-verification (fuzzy name match, DOB/Aadhaar/marks consistency) (`CODE backend/app/routers/admission.py:117-143`). A student can only verify their own application; staff can verify any (`CODE backend/app/routers/admission.py:140-141`).

**C-F5 — There is no dedicated "submit application" endpoint.** The UI's "Submit Draft"/"Validate & Submit" actions PATCH the application and move the client to step 3 (`FEAT §3.2`). The backend has no state-machine transition or immutable submitted snapshot. This is a product gap: a student can keep editing after "submission" (C-G2).

---

## 2. The three-tier document pipeline

**C-F6 — Tier 0 reads a born-digital PDF's text layer.** `pdf_text_layer.py` is gated on `PDF_TEXT_LAYER_ENABLED`; it reads real bounding boxes directly, with no OCR and no model calls (~40 ms). It refuses pages that fail word-count / mean-token-length / alnum-ratio gates, or when fewer than `MIN_TEXT_LAYER_FIELDS = 3` fields come back (`PIPE §1`, `§3`; `CODE backend/app/services/extraction/extraction_pipeline.py:40`, `440-487`). Images are never eligible. **All 5 bundled fixtures are scans, so Tier 0 never fires on the test corpus** (`AGENTS`; `PIPE §1`).

**C-F7 — Tier 1 is the primary path: GLM-OCR perception + Qwen 2.5 structured mapping.** Stage 1 clamps the page to 1024 px and asks `glm-ocr:q8_0` for verbatim text/tables; Stage 2 asks `qwen2.5:1.5b` to map that text into the strict per-document schema with nulls for missing values (`PIPE §1`, `§3`; `AGENTS:Document Processing`).

**C-F8 — Tier 2 is the offline fallback: PaddleOCR + layout-aware regex.** It runs on CPU (`paddlepaddle==2.6.2`, `paddleocr==2.8.1`) and is triggered when Tier 0/1 fail, return empty fields, or return low confidence (`PIPE §1`; `AGENTS:Framework Quirks`). The engine tag is `"PaddleOCR + Qwen 2.5"`, but **the Paddle path makes no LLM call** — the label is legacy and can be written while Ollama is down (`AGENTS:Engine Tagging`; `PIPE §7`).

**C-F9 — Engine labels are exact strings.** `"PyMuPDF text layer"`, `"GLM-OCR + Qwen 2.5"`, `"PaddleOCR + Qwen 2.5"` (`AGENTS:Engine Tagging`; `CODE backend/app/routers/documents.py:66`). Any new tier or rename must update the formatter and this analysis.

**C-F10 — Flat→nested mapping is decided by key casing, never by value type.** Regex output is snake_case; Qwen output is schema camelCase. `_looks_structured()` uses casing to choose `_flat_to_nested()`; testing `isinstance(v, (dict, list))` is always true because regex output also contains lists/dicts, and silently skips conversion so every document fails its required-field check (`AGENTS:Document Processing`; `PIPE §2`; `CODE backend/app/services/extraction/extraction_pipeline.py:283-315`, `620-760`). **This is a hard rule; do not regress it.**

**C-F11 — Validation is three-stage and deterministic.** Identity → schema → business rules; confidence is computed 0–100 and the pipeline returns `documentMatch`, `confidence`, `fallbackReason`, `schemaVersion` and per-field data (`PIPE §3`; `CODE backend/app/services/extraction/extraction_pipeline.py:562-600`). Validation does not call an LLM.

**C-F12 — The pipeline is synchronous inside the request.** `POST /documents/{id}/process-ocr` runs the whole pipeline and returns only when it finishes; `POST /documents/start-extraction` loops over pending documents (`CODE backend/app/routers/documents.py:227-430`). There is no job queue, progress field or crash recovery. This is the target of `PERF` Phase 3 (C-G3).

**C-F13 — Upload is exact-hash deduplicated, but perceptual dedup is not wired.** Upload computes SHA-256 and rejects an exact duplicate with **409** (`CODE backend/app/routers/documents.py:137-148`). `duplicate_detector.py` implements a perceptual hash + Hamming distance, but no call site uses it (`CODE backend/app/services/duplicate_detector.py`; grep finds no import outside the module). `TODO §1` says "duplicate detection not implemented"; that is **half stale**: exact-file dedup is live, perceptual/cross-user dedup is not.

**C-F14 — Upload deletes the previous document of the same type.** If a user uploads a second Aadhaar, the old row and file are deleted before the new one is inserted (`CODE backend/app/routers/documents.py:180-198`). This makes re-upload a replace operation, not a history; audit exhibits are lost. It is intentional today but not documented as a rule (C-G4).

---

## 3. Document and verification model

**C-F15 — Status lifecycle is six states, not eight.** `UPLOADED → PROCESSING → EXTRACTION_COMPLETED / FAILED → VERIFIED / REJECTED` (`CODE backend/app/models/document.py:17-23`; `AGENTS`). `BRAIN §5` lists `waiting_for_upload` and `ocr_completed`; those are not in the current enum. The code is authoritative.

**C-F16 — Two-step verification is a hard rule.** Mentor "accept" records `verification_details.mentor_review` and leaves `status` untouched; mentor "reject" sets `REJECTED`; **only the admin verify endpoint sets `VERIFIED`** (`AGENTS:Two-step verification`; `CODE backend/app/routers/mentor.py:150-205`; `CODE backend/app/routers/documents.py:819-854`). Any change here is a regression.

**C-F17 — Verification errors are still a string.** The model has `verification_errors: JSONB` but no code writes it; rejection reasons are stored in `rejection_reason` (string) and mentor review is a free-text block (`CODE backend/app/models/document.py:46-48`; grep finds no assignment to `verification_errors`). `PIPE §7` calls this "partially" implemented; in practice it is unused.

**C-F18 — Five core extractable types, 35 classifiable types.** The schemas cover Aadhaar, SSC/HSC leaving certificates and SSC/HSC marksheets (`PIPE §5`; `CODE backend/app/services/extraction/document_classifier.py`). The classifier recognises 35 types across academic, entrance, identity, category and other groups (`PIPE §3`; `FEAT §3.5`).

**C-F19 — Six admission categories, each with a different required-document list.** `REQUIRED_DOCUMENTS` defines counts: `general` 12, `obc` 15, `sc_st` 14, `ews` 14, `lateral` 10, `nri` 9 (`CODE backend/app/services/extraction/document_classifier.py:114-165`). `FEAT` says "10–15 per category"; NRI is 9, so the document is slightly off (C-F20).

**C-F20 — The student UI uses a 5-document subset, not the full category checklist.** `/admission` step 1 shows Aadhaar + SSC LC + HSC LC + SSC result + HSC result (`FEAT §3.2`), while the backend checklist can require 9–15 documents depending on category (`CODE backend/app/services/extraction/document_classifier.py:114-165`). The UI is a guided subset; the checklist endpoint is the full requirement. This is a product inconsistency, not necessarily a bug (C-Q2).

**C-F21 — Multi-page support is uneven.** Tier 0 reads every page; Tier 1 reads page 0 only; Tier 2 uses the first rendered page (`TODO §1`; `PIPE §7`). A 2-page Aadhaar or marksheet can lose page 2 without warning.

**C-F22 — Quality thresholds are uncalibrated.** `image_quality.py` has `TODO_CALIBRATE` markers for blur/brightness/contrast/resolution (`PIPE §3`; `TODO §1`). The gate runs at upload time on images only; PDFs skip it (`PIPE §3`; `CODE backend/app/routers/documents.py:120-135`).

**C-F23 — Auto-verify is not implemented.** High confidence never bypasses admin verification (`TODO §1`; no auto-verify branch in `documents.py`). This is intentional for this phase; the two-step rule requires a human.

---

## 4. Known extraction defects (from the source pack)

**C-F24 — Leaving-certificate `reasonForLeaving` is never extracted.** Both LC fixtures miss the only required field left after schema mapping (`TODO §1`; `PIPE §7`).

**C-F25 — Aadhaar address parsing is brittle.** `parse_aadhaar_address()` assumes the pincode is the last token and the state the last comma-segment; `DIST: ...` trailing the address breaks both, and the district branch is skipped because it requires `state` first (`TODO §1`; `PIPE §7`).

**C-F26 — SSC subject tables require a literal `subject code` header.** `extract_ssc` gates subjects on that regex; a readable table without the exact header yields zero subjects (`TODO §1`; `PIPE §7`).

**C-F27 — Tier 0 exposes ruled tables but does not map them to `subjects[]`.** PyMuPDF `find_tables()` is not wired into the schema; subjects are parsed line-by-line by regex (`TODO §1`; `PIPE §7`).

**C-F28 — The perf plan references a non-existent endpoint.** `PERF` P3.3 says change `POST /documents/extract` to return 202; there is no `/documents/extract` route. The live endpoints are `POST /documents/start-extraction` and `POST /documents/{id}/process-ocr` (`ROUTES`). The plan must be corrected before Wave 3 (C-Q3).

---

## 5. Findings summary

| # | Finding | Why it matters |
|---|---|---|
| C-F1 | Admission and onboarding are separate status tracks | Transitions can drift; define the mapping |
| C-F2/C-F3 | 1:1 application; fill-if-empty + masked Aadhaar | Hard rule: never clobber manual edits |
| C-F5 | No submit/immutable snapshot | Product decision needed before approval flows scale |
| C-F6–C-F9 | Three tiers + exact engine labels | Tier order and labels are load-bearing |
| C-F10 | Casing decides flat→nested | Do not test value type |
| C-F12 | OCR is synchronous in the request | Wave 3 target; long uploads block |
| C-F13 | Exact dedup live; perceptual not wired | TODO is half stale; wire or delete the module |
| C-F14 | Re-upload deletes history | Audit/exhibit risk |
| C-F15 | Six document states | Docs elsewhere list stale states |
| C-F16 | Two-step verification | Only admin sets `VERIFIED` |
| C-F17 | `verification_errors` unused | Structured rejection contract missing |
| C-F20 | UI 5 docs vs backend 9–15 | Explain the guided subset in-product |
| C-F21 | Tier 1 single-page | Data-loss risk for multi-page PDFs |
| C-F24–C-F27 | Four known extraction defects | Correctness debt; decide fix/defer |
| C-F28 | Perf plan names a missing endpoint | Correct the wave before execution |

---

## 6. Gaps — what the sources do NOT provide

- **C-G1 — No state-machine transition contract.** `AdmissionStatus` and `OnboardingStage` are independent columns; no service enforces valid transitions or keeps them consistent.
- **C-G2 — No immutable submitted application.** A student can PATCH after step 3; there is no snapshot/version table.
- **C-G3 — No job/progress model.** `PERF` Phase 3 proposes a `DocumentJob` but no schema exists yet (`SCHEMA` has no job table).
- **C-G4 — No document version history.** Re-upload deletes the old row/file.
- **C-G5 — No per-field provenance table.** `extracted_fields` is a JSON blob; source document, confidence and manual-override provenance are not a queryable model.
- **C-G6 — No structured rejection contract.** `verification_errors` exists but is never written.
- **C-G7 — No multi-page benchmark or policy.** Page-0-only Tier 1 is undocumented in the UI.
- **C-G8 — No retention/deletion policy for document files and OCR text.**

## 7. Open questions

| ID | Question | Resolution |
|---|---|---|
| C-Q1 | Should `AdmissionStatus` drive `OnboardingStage` or vice versa? | Derive stage from status in one service; keep both for compatibility (PLAN A-08) |
| C-Q2 | Is the 5-document UI the intended MVP while the full checklist is advisory? | Yes; show "required by category" separately (PLAN A-09) |
| C-Q3 | Which endpoint does Wave 3 make asynchronous: `start-extraction`, `process-ocr`, or both? | `start-extraction` returns 202 + job id; `process-ocr` stays synchronous for debug (PLAN A-10) |
| C-Q4 | Are the four extraction defects in scope for this programme? | Defer to a correctness wave after performance gates (PLAN A-11) |
| C-Q5 | Should re-upload preserve the previous document? | No in this phase; document the deletion rule (PLAN A-12) |
| C-Q6 | Should perceptual dedup be wired? | Defer; exact-hash dedup is sufficient for now (PLAN A-13) |

These become assumptions A-08…A-13 in `PLAN.md` §3.
