import asyncio
import os
import sys

# Configure output encoding to UTF-8
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.extraction.extraction_pipeline import extraction_pipeline

async def run_tests():
    test_dir = "./test pdf"
    
    # Define mapping of files to their actual canonical types
    files_to_actual_type = {
        "Shubham Aadhaar card.pdf": "aadhaar",
        "SSC_LC.pdf": "lc",
        "HSC_LC.pdf": "lc",
        "SSC_Result.pdf": "ssc_result",
        "HSC_Result.pdf": "hsc_result",
    }
    
    # Sections to test (the ones the user selects during upload)
    # We will test various expected types representing these sections
    expected_type_to_canonical = {
        "aadhaar": "aadhaar",
        "ssc_leaving_certificate": "lc",
        "hsc_leaving_certificate": "lc",
        "ssc_marksheet": "ssc_result",
        "hsc_marksheet": "hsc_result",
    }

    test_files = sorted(list(files_to_actual_type.keys()))
    
    print("=" * 80)
    print("🚀 STARTING AUTOMATED UPLOAD PIPELINE VALIDATION TESTS")
    print("=" * 80)
    
    passed_cases = 0
    failed_cases = 0
    
    # 1. Test real documents under all expected types
    for filename in test_files:
        file_path = os.path.join(test_dir, filename)
        actual_canonical = files_to_actual_type[filename]
        
        print(f"\n📄 Testing File: {filename} (Actual Type: {actual_canonical})")
        print("-" * 50)
        
        for expected_type, expected_canonical in expected_type_to_canonical.items():
            print(f"  └─ Expected Slot: {expected_type} (Canonical: {expected_canonical})")
            
            try:
                # Run the pipeline
                result = await asyncio.to_thread(
                    extraction_pipeline.process_document,
                    file_path, filename=filename,
                    expected_type=expected_type,
                )
                
                # If it succeeds, check if actual matches expected
                if actual_canonical == expected_canonical:
                    print(f"     ✅ PASS: Successfully processed matched document.")
                    passed_cases += 1
                else:
                    print(f"     ❌ FAIL: Expected validation rejection, but extraction succeeded.")
                    failed_cases += 1
                    
            except ValueError as e:
                error_msg = str(e)
                # If it raises ValueError, check if it's the expected rejection reason
                if actual_canonical == expected_canonical:
                    print(f"     ❌ FAIL: Correct document was rejected: {error_msg}")
                    failed_cases += 1
                else:
                    # Verify if error correctly names the types
                    # e.g., "Uploaded document detected as Leaving Certificate but expected SSC Result (10th)"
                    print(f"     ✅ PASS: Correctly rejected mismatch with error: {error_msg}")
                    passed_cases += 1
                    
            except Exception as e:
                print(f"     ❌ FAIL: Unexpected exception occurred: {e}")
                failed_cases += 1

    # 2. Test garbage/unreadable document
    garbage_path = "./dummy_garbage.pdf"
    with open(garbage_path, "wb") as f:
        f.write(b"%PDF-1.4\n1 0 obj\n<<\n/Title (Garbage PDF)\n>>\nendobj\n")
        
    print(f"\n📄 Testing Garbage File: dummy_garbage.pdf")
    print("-" * 50)
    for expected_type in expected_type_to_canonical.keys():
        print(f"  └─ Expected Slot: {expected_type}")
        try:
            result = await asyncio.to_thread(
                extraction_pipeline.process_document,
                garbage_path, filename="dummy_garbage.pdf",
                expected_type=expected_type,
            )
            print(f"     ❌ FAIL: Expected garbage document to be rejected, but extraction succeeded.")
            failed_cases += 1
        except ValueError as e:
            error_msg = str(e)
            if "verify" in error_msg.lower() or "clearer" in error_msg.lower():
                print(f"     ✅ PASS: Correctly hit the low-confidence rejection path: {error_msg}")
                passed_cases += 1
            else:
                print(f"     ❌ FAIL: Rejected but with unexpected error message: {error_msg}")
                failed_cases += 1
        except Exception as e:
            print(f"     ❌ FAIL: Unexpected exception: {e}")
            failed_cases += 1
            
    # Cleanup garbage file
    if os.path.exists(garbage_path):
        os.remove(garbage_path)
        
    print("\n" + "=" * 80)
    print("📊 VALIDATION TEST SUMMARY")
    print("=" * 80)
    print(f"  Total Passed Cases : {passed_cases}")
    print(f"  Total Failed Cases : {failed_cases}")
    print("=" * 80)
    
    if failed_cases > 0:
        print("✗ SOME TESTS FAILED!")
        sys.exit(1)
    else:
        print("✓ ALL TESTS PASSED SUCCESSFULLY!")
        sys.exit(0)

if __name__ == "__main__":
    asyncio.run(run_tests())
