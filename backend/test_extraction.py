from app.services.extraction.document_extractor import document_extractor

aadhaar_text = """
        GOVERNMENT OF INDIA
        Rahul Sharma
        DOB: 15-08-2005
        Male
        Address:
        S/O Manoj Sharma, House No 123, Street 5,
        Sector 15, Chandigarh, 160015
        1234 5678 9012
"""

ssc_text = """
        ST. XAVIER'S HIGH SCHOOL
        SCHOOL LEAVING CERTIFICATE
        This is to certify that Rahul Sharma
        Seat No. S123456 passed the Secondary School Certificate examination
        in March 2021 from Central Board of Secondary Education (CBSE).
        Nationality: Indian
        Caste/Category: General
"""

hsc_text = """
        DAV JUNIOR COLLEGE
        HIGHER SECONDARY LEAVING CERTIFICATE
        Name: Rahul Sharma
        Seat No. H987654
        passed HSC Science stream examination in March 2023.
        Board: Maharashtra State Board
"""

print("AADHAAR EXTRACTION:")
print(document_extractor.extract("aadhaar", aadhaar_text))

print("\nSSC LC EXTRACTION:")
print(document_extractor.extract("ssc_leaving_certificate", ssc_text))

print("\nHSC LC EXTRACTION:")
print(document_extractor.extract("hsc_leaving_certificate", hsc_text))
