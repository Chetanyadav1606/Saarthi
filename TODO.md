# Saarthi Implementation Gap Analysis & TODOs

This file tracks features that were planned or documented in older architecture and design documents but are currently missing, incomplete, or functionally broken in the active codebase.

## 1. Document Processing & OCR
- **Duplicate Detection (Perceptual Hash):** Not implemented. Documents can be uploaded multiple times.
- **Cross-User Duplicate Check:** Missing. Users could theoretically upload the same document across different accounts.
- **Admin Auto-verify:** The system does not automatically verify documents even with high confidence scores (100). All documents currently require manual admin intervention.
- **Quality Gate Thresholds:** Hardcoded `TODO_CALIBRATE` markers remain in `image_quality.py`. The thresholds for blur and brightness require real-world tuning.
- **Structured Verification Errors:** Errors return as a single `rejection_reason` string instead of a structured `JSONB` array of verification errors.
- **Multi-page PDFs in Tier 1:** GLM-OCR reads page 0 only. Tier 0 (text layer) reads every page; Tier 2 uses the first rendered page.
- **LC `reasonForLeaving`:** Never extracted, for either leaving-certificate fixture — the only required field still missing after flat→nested schema mapping.
- **Aadhaar address parts:** `parse_aadhaar_address()` assumes the pincode is the last token and the state the last comma-segment. Both fail when `DIST: ...` trails the address, and the district branch is then skipped because it requires `state` to have matched first.
- **SSC subject-table anchor:** `extract_ssc` gates subjects on the literal regex `subject\s+code` (`paddle_regex_extractor.py:856`). A readable table without that exact header yields zero subjects.
- **Tier-0 table mapping:** PyMuPDF `find_tables()` exposes ruled tables, but they are not mapped into `subjects[]` — subjects are still parsed line-by-line by regex. (Returns 0 tables on all 5 bundled fixtures.)
- **Engine tag accuracy:** The `"PaddleOCR + Qwen 2.5"` label names a model that the Tier 2 path never calls — `ocr_service.py` has no LLM client, so a document can be tagged `+ Qwen 2.5` while Ollama is down.

## 2. Admin & System Management
- **Analytics Dashboard:** Listed in Phase 5 docs but completely missing in the codebase.
- **Export & Reporting:** No endpoints or logic for exporting data or generating CSV reports.
- **System Health Monitoring:** The `/api/v1/health` endpoint exists but lacks deep monitoring beyond basic connections.

## 3. Security & Infrastructure
- **Security Audit Logging:** Not implemented.
- **Rate Limiting Middleware:** Not fully functional or overly permissive for some endpoints.
- **CSRF Protection:** Missing.
- **Ollama Model Auto-download:** Missing from Docker compose workflow, requires manual pull.

## 4. Multi-Agent & RAG
- **Advanced Error Recovery:** The LangGraph implementation has minimal error recovery if an agent fails mid-turn.
- **Query Streaming:** No async streaming endpoint implemented for the RAG service.
- **Context Retrieval Precision:** Semantic search falls back to exact match or breaks if the embedding model is missing.
