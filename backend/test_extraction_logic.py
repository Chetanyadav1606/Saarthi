import sys
import os

# Add app to path
sys.path.append(os.path.abspath('.'))

from app.services.extraction.document_extractor import document_extractor

def run_test():
    print("Testing extraction logic on saved OCR text files...")
    
    # Test board cleaning on a dummy text
    board_text = "c> J Maharashtra State Board of Secondary Education"
    extracted_board = document_extractor._extract_board(board_text)
    print(f"\n1. Board Extraction Cleaned: {extracted_board!r} (Expected: 'Maharashtra State Board Of Secondary Education')")
    
    # Test SSC Result calculation
    ssc_result_text = """
    DB PR Ferre wos rafts 2 ore areata fam ass, Oe
    c> J Maharashtra State Board i if: 5 
    Secondary SCHOOL Certificate Examination
    Q3 ENGLISH (1ST LANG) 100 072 SEVENTYTWO
    46 MARATHI (2/3 LANG) 100 080 EIGHTY
    45 HINDI (2/3 LANG) 100 070 SEVENTY
    74 MATHEMATICS 100 093 NINETYTHREE: 72 SCIENCE & TECHNOLOGY 100 083 NINETYTHREE
    73 SOCIAL SCIENCES 100 077 SEVENTYSEVEN
    """
    res = document_extractor._extract_ssc(ssc_result_text)
    print("\n2. SSC Result Extraction (with corrected digits based on spelling):")
    print(f"   Percentage: {res['percentage']['value']!r} (Expected: '83.0')")
    
    # Test grace marks / total marks pattern ($415+3)
    grace_text = "GRAND TOTAL 414 + 3 MARKS OBTAINED"
    res_grace = document_extractor._extract_ssc(grace_text)
    print("\n3. SSC Result Extraction (with grace/additional marks 414+3):")
    print(f"   Percentage: {res_grace['percentage']['value']!r} (Expected: '83.4')")
    print(f"   Total Marks: {res_grace['total_marks']['value']!r} (Expected: '417/500')")

    # Test school leaving certificate year extraction
    ssc_lc_text = """
    10. Date of Leaving School : 31/05/2021
    15. Remarks : PASSED S.S.C. EXAM HELD IN 2021
    """
    res_lc = document_extractor.extract("ssc_leaving_certificate", ssc_lc_text)
    print("\n4. SSC Leaving Certificate extraction:")
    print(f"   Exam Year: {res_lc.get('exam_year', {}).get('value')!r} (Expected: '2021')")

if __name__ == "__main__":
    run_test()
