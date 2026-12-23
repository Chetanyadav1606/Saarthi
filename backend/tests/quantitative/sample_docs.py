"""Made-up document scans for benchmarks. Never add real documents to the repository."""
from pathlib import Path

import fitz

# People, schools and numbers are invented. UIDAI never issues a number starting with 1.
SAMPLES = {
    "aadhaar_sample.pdf": [
        "GOVERNMENT OF INDIA", "Asha Vijay Sample", "DOB : 12/04/2005", "FEMALE",
        "1234 5678 9012", "Aadhaar - Aam Aadmi ka Adhikar",
    ],
    "SSC_Result.pdf": [
        "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION",
        "SECONDARY SCHOOL CERTIFICATE EXAMINATION", "STATEMENT OF MARKS",
        "SEAT No. : A000001", "CANDIDATE NAME : SAMPLE ASHA VIJAY", "MOTHER NAME : SAMPLE MEERA",
        "ENGLISH 100 078", "MATHEMATICS 100 092", "SCIENCE 100 085", "PERCENTAGE : 85.00", "RESULT : PASS",
    ],
    "HSC_Result.pdf": [
        "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION",
        "HIGHER SECONDARY CERTIFICATE EXAMINATION", "STATEMENT OF MARKS",
        "SEAT No. : M000001", "CANDIDATE NAME : SAMPLE ASHA VIJAY", "STREAM : SCIENCE",
        "PHYSICS 100 080", "CHEMISTRY 100 076", "MATHEMATICS 100 090", "PERCENTAGE : 82.00", "RESULT : PASS",
    ],
    "SSC_LC.pdf": [
        "EXAMPLE HIGH SCHOOL", "SCHOOL LEAVING CERTIFICATE",
        "Name of pupil in full : SAMPLE ASHA VIJAY", "Mother's name : MEERA", "Date of birth : 12/04/2005",
    ],
    "HSC_LC.pdf": [
        "EXAMPLE JUNIOR COLLEGE", "COLLEGE LEAVING CERTIFICATE",
        "Name of pupil in full : SAMPLE ASHA VIJAY", "Mother's name : MEERA", "Date of birth : 12/04/2005",
    ],
}


def write_sample_scans(folder) -> Path:
    """Write every sample as an A4 PDF holding only an image, like a phone or flatbed scan."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, lines in SAMPLES.items():
        with fitz.open() as text, fitz.open() as scan:
            page = text.new_page(width=595, height=842)
            for i, line in enumerate(lines):
                page.insert_text((50, 80 + i * 32), line, fontsize=12)
            image = page.get_pixmap(dpi=200).tobytes("png")
            scanned = scan.new_page(width=595, height=842)
            scanned.insert_image(scanned.rect, stream=image)
            scan.save(str(folder / name))
    return folder
