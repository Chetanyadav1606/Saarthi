import unittest
import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.models.document import Document
from app.services.extraction.cross_doc_validator import cross_doc_validator, _get_nested

class TestCrossDocValidator(unittest.TestCase):
    def test_exact_match(self):
        """Verify that exact matches are structured with high confidence and no flags."""
        doc1 = Document(
            document_type="ssc_leaving_certificate",
            extracted_fields={
                "fields": {
                    "motherName": "Pranita Nitin Renuke",
                    "studentName": {
                        "firstName": "Shubham",
                        "surname": "Renuke",
                        "middleName": "Nitin"
                    }
                }
            }
        )
        doc2 = Document(
            document_type="ssc_marksheet",
            extracted_fields={
                "fields": {
                    "motherName": "Pranita Nitin Renuke",
                    "candidateName": "Renuke Shubham Nitin"
                }
            }
        )
        
        cross_doc_validator.validate_and_autofill([doc1, doc2])
        
        # Verify exact match on motherName
        m1 = doc1.extracted_fields["fields"]["motherName"]
        m2 = doc2.extracted_fields["fields"]["motherName"]
        self.assertEqual(m1["value"], "Pranita Nitin Renuke")
        self.assertEqual(m1["confidence"], 1.0)
        self.assertFalse(m1.get("conflict_flag", False))
        self.assertFalse(m1.get("minor_variation", False))
        
        self.assertEqual(m2["value"], "Pranita Nitin Renuke")
        self.assertEqual(m2["confidence"], 1.0)
        self.assertFalse(m2.get("conflict_flag", False))
        self.assertFalse(m2.get("minor_variation", False))

        # Verify exact match on full name components
        fn1 = doc1.extracted_fields["fields"]["studentName"]["firstName"]
        self.assertEqual(fn1["value"], "Shubham")
        self.assertEqual(fn1["confidence"], 1.0)

    def test_minor_variation(self):
        """Verify that spelling variants (similarity >= 0.85) pre-fill and flag minor variation."""
        doc1 = Document(
            document_type="ssc_leaving_certificate",
            extracted_fields={
                "fields": {
                    "motherName": "Pranita",  # Priority 1
                    "studentName": {
                        "firstName": "Shubham",
                        "surname": "Renuke",
                        "middleName": "Nitin"
                    }
                }
            }
        )
        doc2 = Document(
            document_type="ssc_marksheet",
            extracted_fields={
                "fields": {
                    "motherName": "Pranit",  # Slightly different, ratio is 13/14 = 0.92
                    "candidateName": "Renuke Shubham Nitin"
                }
            }
        )
        
        cross_doc_validator.validate_and_autofill([doc1, doc2])
        
        # Should pre-fill with "Pranita" because ssc_leaving_certificate has higher priority
        m1 = doc1.extracted_fields["fields"]["motherName"]
        m2 = doc2.extracted_fields["fields"]["motherName"]
        
        self.assertEqual(m1["value"], "Pranita")
        self.assertEqual(m1["confidence"], 0.7)
        self.assertTrue(m1["minor_variation"])
        self.assertIn("variation", m1["warning"].lower())
        
        self.assertEqual(m2["value"], "Pranita")
        self.assertEqual(m2["confidence"], 0.7)
        self.assertTrue(m2["minor_variation"])

    def test_real_conflict(self):
        """Verify that hard conflicts (similarity < 0.85) leave value empty and attach sources."""
        doc1 = Document(
            document_type="ssc_leaving_certificate",
            extracted_fields={
                "fields": {
                    "motherName": "Pranita",
                    "studentName": {
                        "firstName": "Shubham",
                        "surname": "Renuke",
                        "middleName": "Nitin"
                    }
                }
            }
        )
        doc2 = Document(
            document_type="ssc_marksheet",
            extracted_fields={
                "fields": {
                    "motherName": "Komal",  # Completely different!
                    "candidateName": "Renuke Shubham Nitin"
                }
            }
        )
        
        cross_doc_validator.validate_and_autofill([doc1, doc2])
        
        m1 = doc1.extracted_fields["fields"]["motherName"]
        m2 = doc2.extracted_fields["fields"]["motherName"]
        
        # Value must be blanked out
        self.assertEqual(m1["value"], "")
        self.assertEqual(m1["confidence"], 0.0)
        self.assertTrue(m1["conflict_flag"])
        
        # Source options should be attached
        sources = m1["sources"]
        self.assertEqual(len(sources), 2)
        # Should be ordered by doc priority (ssc_leaving_certificate first)
        self.assertEqual(sources[0]["value"], "Pranita")
        self.assertEqual(sources[0]["document_type"], "ssc_leaving_certificate")
        self.assertEqual(sources[1]["value"], "Komal")
        self.assertEqual(sources[1]["document_type"], "ssc_marksheet")

    def test_missing_document_exclusion(self):
        """Verify that missing document fields do not trigger false conflicts."""
        doc1 = Document(
            document_type="ssc_leaving_certificate",
            extracted_fields={
                "fields": {
                    "motherName": "Pranita",
                    "studentName": {
                        "firstName": "Shubham",
                        "surname": "Renuke",
                        "middleName": "Nitin"
                    }
                }
            }
        )
        # ssc_marksheet is missing the motherName field (e.g. not extracted)
        doc2 = Document(
            document_type="ssc_marksheet",
            extracted_fields={
                "fields": {
                    "candidateName": "Renuke Shubham Nitin"
                }
            }
        )
        
        cross_doc_validator.validate_and_autofill([doc1, doc2])
        
        # Should treat it as a single value case and set confidence to 1.0 (no conflict)
        m1 = doc1.extracted_fields["fields"]["motherName"]
        self.assertEqual(m1["value"], "Pranita")
        self.assertEqual(m1["confidence"], 1.0)
        self.assertFalse(m1.get("conflict_flag", False))
        
        # doc2 should still not have motherName
        self.assertNotIn("motherName", doc2.extracted_fields["fields"])

if __name__ == "__main__":
    unittest.main()
