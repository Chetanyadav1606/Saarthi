# Saarthi Implementation Gap Analysis & TODOs

This file tracks features that were planned or documented in older architecture and design documents but are currently missing, incomplete, or functionally broken in the active codebase.

## 1. Document Processing & OCR
- **Duplicate Detection (Perceptual Hash):** Not implemented. Documents can be uploaded multiple times.
- **Cross-User Duplicate Check:** Missing. Users could theoretically upload the same document across different accounts.
- **Admin Auto-verify:** The system does not automatically verify documents even with high confidence scores (100). All documents currently require manual admin intervention.
- **Quality Gate Thresholds:** Hardcoded `TODO_CALIBRATE` markers remain in `image_quality.py`. The thresholds for blur and brightness require real-world tuning.
- **Structured Verification Errors:** Errors return as a single `rejection_reason` string instead of a structured `JSONB` array of verification errors.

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
