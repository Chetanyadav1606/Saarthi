"""
Phase 4: Document OCR & Information Extraction Quantitative Benchmarks.
Tests:
- Pre-flight Image Quality Gate & Perceptual Hashing (<50ms)
- Two-Tier OCR & LLM Structured Extraction on Real Sample PDFs
- Aadhaar Privacy Masking Invariant (XXXX-XXXX-<last4>)
- Confidence Scoring & Engine Tagging
"""

import os
import io
import re
import tempfile
import asyncio
from pathlib import Path
from typing import Dict, Any, List

import numpy as np
from PIL import Image

from app.services.ocr.image_quality import check_document_bytes_quality
from app.services.duplicate_detector import compute_perceptual_hash
from app.services.extraction.extraction_pipeline import extraction_pipeline
from tests.quantitative.helpers import calculate_latencies, BenchmarkTimer
from tests.quantitative.sample_docs import write_sample_scans

SAMPLE_FILES = [
    {
        "filename": "aadhaar_sample.pdf",
        "expected_type": "aadhaar",
        "key_fields": ["aadhaar_number", "full_name"],
    },
    {
        "filename": "SSC_Result.pdf",
        "expected_type": "class_10_marksheet",
        "key_fields": ["roll_number", "candidate_name"],
    },
]


def run_preflight_and_hashing_benchmark(iterations: int = 20) -> Dict[str, Any]:
    """
    Benchmark pre-flight image quality check and perceptual hashing throughput.
    Target: < 50ms per document.
    """
    # Create sample synthetic 600x600 document image bytes
    arr = np.zeros((600, 600, 3), dtype=np.uint8)
    arr[::8, :] = 255
    arr[1::8, :] = 180
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    raw_bytes = buf.getvalue()

    quality_latencies = []
    hash_latencies = []

    for _ in range(iterations):
        with BenchmarkTimer() as timer:
            q_res = check_document_bytes_quality(raw_bytes, "image/jpeg")
        quality_latencies.append(timer.duration_ms)

        with BenchmarkTimer() as timer:
            h_res = compute_perceptual_hash(raw_bytes)
        hash_latencies.append(timer.duration_ms)

    q_stats = calculate_latencies(quality_latencies)
    h_stats = calculate_latencies(hash_latencies)

    passed = (q_stats["p95"] < 50.0) and (h_stats["p95"] < 50.0)

    return {
        "iterations": iterations,
        "quality_gate_latencies_ms": q_stats,
        "perceptual_hash_latencies_ms": h_stats,
        "quality_gate_passed": q_res["pass"],
        "sample_phash": h_res,
        "status": "PASS" if passed else "WARN",
    }


def run_sample_doc_extraction_benchmark() -> Dict[str, Any]:
    """Run the extraction benchmark on generated, made-up scans."""
    with tempfile.TemporaryDirectory(prefix="saarthi_samples_") as folder:
        return _benchmark_documents(write_sample_scans(folder))


def _benchmark_documents(folder: Path) -> Dict[str, Any]:
    """
    Process sample documents through the extraction pipeline to benchmark
    extraction accuracy, Aadhaar masking, and engine tagging.
    """
    results = []
    aadhaar_masked_correctly = True
    total_processing_ms = []

    for doc_info in SAMPLE_FILES:
        file_path = folder / doc_info["filename"]
        if not file_path.exists():
            print(f"  [WARN] Sample file {file_path} not found, skipping...")
            continue

        with BenchmarkTimer() as timer:
            pipe_result = extraction_pipeline.process_document(
                str(file_path),
                filename=doc_info["filename"],
                expected_type=doc_info["expected_type"],
            )
        total_processing_ms.append(timer.duration_ms)

        fields = pipe_result.get("fields", {})
        doc_type = pipe_result.get("documentType", "unknown")
        confidence = pipe_result.get("confidence", 0)
        metadata = pipe_result.get("metadata", {})
        engine = metadata.get("source", "unknown")

        # Aadhaar privacy verification: raw 12-digit unmasked Aadhaar must NOT leak in fields
        if "aadhaar" in doc_info["expected_type"]:
            for f_key, f_val in fields.items():
                if isinstance(f_val, str) and re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", f_val):
                    aadhaar_masked_correctly = False
                    print(f"  [SECURITY] Unmasked Aadhaar found in field {f_key}: {f_val}")

        results.append({
            "filename": doc_info["filename"],
            "expected_type": doc_info["expected_type"],
            "extracted_type": doc_type,
            "confidence": confidence,
            "engine": engine,
            "latency_ms": round(timer.duration_ms, 2),
            "fields_extracted_count": len([k for k, v in fields.items() if v is not None]),
        })

    return {
        "documents_processed": len(results),
        "results": results,
        "aadhaar_masked_safely": aadhaar_masked_correctly,
        "latencies_ms": calculate_latencies(total_processing_ms) if total_processing_ms else {},
        "status": "PASS" if aadhaar_masked_correctly and len(results) > 0 else "WARN",
    }


def run_all_ocr_benchmarks() -> Dict[str, Any]:
    print("\n" + "=" * 60)
    print("  PHASE 4: DOCUMENT OCR & EXTRACTION BENCHMARKS")
    print("=" * 60)

    print("\n[1/2] Benchmarking Pre-flight Image Quality & Perceptual Hashing...")
    preflight_res = run_preflight_and_hashing_benchmark(iterations=15)
    print(f"  -> Quality Gate Latency (p95): {preflight_res['quality_gate_latencies_ms']['p95']} ms")
    print(f"  -> Perceptual Hash Latency (p95): {preflight_res['perceptual_hash_latencies_ms']['p95']} ms")
    print(f"  -> Hash Computed: {preflight_res['sample_phash']}")

    print("\n[2/2] Benchmarking Two-Tier Document Extraction Pipeline...")
    extraction_res = run_sample_doc_extraction_benchmark()
    for item in extraction_res.get("results", []):
        print(f"  -> Doc: {item['filename']} | Type: {item['extracted_type']} | Conf: {item['confidence']}% | Engine: {item['engine']} | Time: {item['latency_ms']} ms")
    print(f"  -> Aadhaar Masking Invariant Preserved: {extraction_res.get('aadhaar_masked_safely')}")

    return {
        "preflight": preflight_res,
        "extraction": extraction_res,
    }


if __name__ == "__main__":
    run_all_ocr_benchmarks()
