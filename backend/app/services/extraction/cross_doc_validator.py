import re
import difflib
import logging
from typing import Dict, Any, List, Tuple, Optional
from app.models.document import Document

logger = logging.getLogger(__name__)

# Document priority order for choosing the pre-fill canonical value
DOC_PRIORITY = [
    "ssc_leaving_certificate",
    "hsc_leaving_certificate",
    "ssc_marksheet",
    "hsc_marksheet",
    "aadhaar",
]

def _normalize_string(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.rstrip(".")
    return s

def _get_nested(obj: Dict[str, Any], path: str) -> Any:
    parts = path.split(".")
    current = obj
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    if isinstance(current, dict) and "value" in current:
        return current["value"]
    return current

def _set_nested(obj: Dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current = obj
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value

def _split_full_name(full_name: str, doc_type: str) -> dict:
    """Split full name into components based on document conventions."""
    tokens = full_name.strip().split()
    result = {"firstName": "", "surname": "", "middleName": ""}
    if not tokens:
        return result

    if doc_type == "aadhaar":
        if len(tokens) >= 3:
            result["firstName"] = tokens[0]
            result["middleName"] = " ".join(tokens[1:-1])
            result["surname"] = tokens[-1]
        elif len(tokens) == 2:
            result["firstName"] = tokens[0]
            result["surname"] = tokens[1]
        else:
            result["firstName"] = tokens[0]
    else:
        # Surname first convention for ssc/hsc/lc
        if len(tokens) >= 3:
            result["surname"] = tokens[0]
            result["firstName"] = tokens[1]
            result["middleName"] = " ".join(tokens[2:])
        elif len(tokens) == 2:
            result["surname"] = tokens[0]
            result["firstName"] = tokens[1]
        else:
            result["firstName"] = tokens[0]
    return result

def _get_reconstructed_full_name(fields: Dict[str, Any], doc_type: str) -> Optional[str]:
    """Retrieve or reconstruct the full name in surname-first convention."""
    if doc_type in ("ssc_leaving_certificate", "hsc_leaving_certificate", "lc", "ssc_lc", "hsc_lc"):
        fn = _get_nested(fields, "studentName.firstName") or ""
        mn = _get_nested(fields, "studentName.middleName") or ""
        sn = _get_nested(fields, "studentName.surname") or ""
        if fn or sn:
            return f"{sn} {fn} {mn}".strip()
        return None
    elif doc_type in ("ssc_marksheet", "hsc_marksheet"):
        return _get_nested(fields, "candidateName")
    elif doc_type == "aadhaar":
        raw_name = _get_nested(fields, "name")
        if raw_name:
            # Aadhaar is given-name-first, reconstruct as surname-first for comparison
            parts = _split_full_name(raw_name, "aadhaar")
            return f"{parts['surname']} {parts['firstName']} {parts['middleName']}".strip()
        return None
    return None

class CrossDocValidator:
    def validate_and_autofill(self, documents: List[Document]) -> None:
        """Run cross-document validation and auto-fill for the student's documents.
        
        Modifies document.extracted_fields in place.
        """
        # 1. Gather all documents with extracted fields
        valid_docs = [
            d for d in documents 
            if d.extracted_fields and isinstance(d.extracted_fields, dict)
        ]
        if not valid_docs:
            return

        # Initialize/normalize the nested fields structure if missing
        for doc in valid_docs:
            if "fields" not in doc.extracted_fields:
                doc.extracted_fields["fields"] = {}

        # 2. Compare motherName
        self._compare_simple_field(valid_docs, "motherName", [
            ("ssc_leaving_certificate", "motherName"),
            ("hsc_leaving_certificate", "motherName"),
            ("ssc_marksheet", "motherName"),
            ("hsc_marksheet", "motherName"),
            ("lc", "motherName"),
        ])

        # 3. Compare fatherName
        self._compare_simple_field(valid_docs, "fatherName", [
            ("ssc_leaving_certificate", "fatherName"),
            ("hsc_leaving_certificate", "fatherName"),
            ("lc", "fatherName"),
        ])

        # 4. Compare dateOfBirth
        self._compare_simple_field(valid_docs, "dateOfBirth", [
            ("aadhaar", "dateOfBirth"),
            ("ssc_leaving_certificate", "dateOfBirth"),
            ("hsc_leaving_certificate", "dateOfBirth"),
            ("lc", "dateOfBirth"),
        ])

        # 5. Compare studentName component fields (first, surname, middle)
        self._compare_simple_field(valid_docs, "studentName.firstName", [
            ("ssc_leaving_certificate", "studentName.firstName"),
            ("hsc_leaving_certificate", "studentName.firstName"),
            ("lc", "studentName.firstName"),
        ])
        self._compare_simple_field(valid_docs, "studentName.surname", [
            ("ssc_leaving_certificate", "studentName.surname"),
            ("hsc_leaving_certificate", "studentName.surname"),
            ("lc", "studentName.surname"),
        ])
        self._compare_simple_field(valid_docs, "studentName.middleName", [
            ("ssc_leaving_certificate", "studentName.middleName"),
            ("hsc_leaving_certificate", "studentName.middleName"),
            ("lc", "studentName.middleName"),
        ])

        # 6. Compare Full Name across all documents
        self._compare_full_names(valid_docs)

    def _compare_simple_field(self, docs: List[Document], field_key: str, paths: List[Tuple[str, str]]) -> None:
        """Helper to compare and update a single leaf field across documents."""
        # Find which documents contain this field
        raw_entries = []
        for doc in docs:
            doc_type = doc.document_type
            fields = doc.extracted_fields.get("fields", {})
            for target_type, path in paths:
                if doc_type == target_type:
                    val = _get_nested(fields, path)
                    if val and str(val).strip():
                        raw_entries.append((val, doc, path))

        if len(raw_entries) <= 1:
            # 0 or 1 value: no comparison needed, structure with high confidence if value exists
            if len(raw_entries) == 1:
                val, doc, path = raw_entries[0]
                _set_nested(doc.extracted_fields["fields"], path, {
                    "value": val,
                    "confidence": 1.0
                })
            return

        # Check matching
        self._resolve_comparisons(raw_entries)

    def _compare_full_names(self, docs: List[Document]) -> None:
        """Compare the reconstructed full names across all documents."""
        raw_entries = []
        for doc in docs:
            fields = doc.extracted_fields.get("fields", {})
            full_name = _get_reconstructed_full_name(fields, doc.document_type)
            if full_name and full_name.strip():
                # We save the path as "name" for Aadhaar, "candidateName" for marksheets.
                # For LCs, we'll mark all of its components if there's a conflict!
                if doc.document_type == "aadhaar":
                    path = "name"
                elif doc.document_type in ("ssc_marksheet", "hsc_marksheet"):
                    path = "candidateName"
                else:
                    path = "studentName"
                raw_entries.append((full_name, doc, path))

        if len(raw_entries) <= 1:
            # 0 or 1 value: just leave them as-is
            return

        # Run resolution logic for full name
        # If there is a mismatch/conflict, we propagate the flag/options to all name sub-fields!
        self._resolve_comparisons(raw_entries, is_full_name=True)

    def _resolve_comparisons(self, entries: List[Tuple[Any, Document, str]], is_full_name: bool = False) -> None:
        # Group by normalized value
        groups: Dict[str, List[Tuple[Any, Document, str]]] = {}
        for val, doc, path in entries:
            norm = _normalize_string(val)
            if norm not in groups:
                groups[norm] = []
            groups[norm].append((val, doc, path))

        unique_norms = list(groups.keys())

        if len(unique_norms) == 1:
            # Case 1: Exact Match
            canonical_val = groups[unique_norms[0]][0][0]
            for val, doc, path in entries:
                self._update_document_field(doc, path, canonical_val, confidence=1.0)
            return

        # Case 2: Multi-value. Check similarity ratios
        all_pairwise_match = True
        for i in range(len(unique_norms)):
            for j in range(i + 1, len(unique_norms)):
                ratio = difflib.SequenceMatcher(None, unique_norms[i], unique_norms[j]).ratio()
                if ratio < 0.85:
                    all_pairwise_match = False
                    break
            if not all_pairwise_match:
                break

        if all_pairwise_match:
            # Case 3: Fuzzy Match (Minor variation)
            # Find candidate from the highest priority document type
            best_val = self._choose_best_value(entries)
            for val, doc, path in entries:
                self._update_document_field(
                    doc, path, best_val, confidence=0.7, 
                    minor_variation=True, warning="Minor spelling variation found. Value pre-filled."
                )
        else:
            # Case 4: Real Conflict (Mismatch)
            # Create the unique sources list
            sources = []
            for norm in unique_norms:
                orig_val = groups[norm][0][0]
                doc_type = groups[norm][0][1].document_type
                doc_display = groups[norm][0][1].document_type_display or doc_type
                sources.append({
                    "value": orig_val,
                    "document_type": doc_type,
                    "document_type_display": doc_display,
                })

            # Sort sources by document priority
            def get_priority(src):
                try:
                    return DOC_PRIORITY.index(src["document_type"])
                except ValueError:
                    return len(DOC_PRIORITY)
            sources.sort(key=get_priority)

            for val, doc, path in entries:
                self._update_document_field(
                    doc, path, "", confidence=0.0,
                    conflict_flag=True, sources=sources
                )

    def _choose_best_value(self, entries: List[Tuple[Any, Document, str]]) -> Any:
        """Choose the pre-fill value based on document priority."""
        for priority_type in DOC_PRIORITY:
            for val, doc, path in entries:
                if doc.document_type == priority_type:
                    return val
        return entries[0][0]

    def _update_document_field(
        self, doc: Document, path: str, value: Any, confidence: float,
        minor_variation: bool = False, conflict_flag: bool = False,
        warning: Optional[str] = None, sources: Optional[List[Dict]] = None
    ) -> None:
        fields = doc.extracted_fields["fields"]

        structured_val = {
            "value": value,
            "confidence": confidence,
        }
        if minor_variation:
            structured_val["minor_variation"] = True
            if warning:
                structured_val["warning"] = warning
        if conflict_flag:
            structured_val["conflict_flag"] = True
            if sources:
                structured_val["sources"] = sources

        if path == "name" and doc.document_type == "aadhaar" and value:
            # Convert canonical surname-first back to given-name-first for Aadhaar
            split_res = _split_full_name(value, "lc")
            structured_val["value"] = f"{split_res['firstName']} {split_res['middleName']} {split_res['surname']}".strip()

        if path == "studentName":
            # For LC full-name conflict, propagate the conflict structure to first/middle/surname!
            for component in ("firstName", "middleName", "surname"):
                comp_path = f"studentName.{component}"
                comp_val = _get_nested(fields, comp_path) or ""
                # Create a specific structured val for this component
                comp_struct = structured_val.copy()
                if conflict_flag:
                    # Modify the sources values to match just this name component
                    comp_sources = []
                    for src in sources:
                        split_res = _split_full_name(src["value"], src["document_type"])
                        comp_sources.append({
                            "value": split_res[component],
                            "document_type": src["document_type"],
                            "document_type_display": src["document_type_display"],
                        })
                    comp_struct["sources"] = comp_sources
                elif minor_variation:
                    # Use best value split component
                    split_res = _split_full_name(value, doc.document_type)
                    comp_struct["value"] = split_res[component]
                else:
                    comp_struct["value"] = comp_val

                _set_nested(fields, comp_path, comp_struct)
        else:
            _set_nested(fields, path, structured_val)

cross_doc_validator = CrossDocValidator()
