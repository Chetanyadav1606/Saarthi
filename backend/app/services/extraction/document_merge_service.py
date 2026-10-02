"""
Document Merge Service — combines per-doc extraction JSONs into one profile.

Input: array of per-doc JSONs (output of extraction_pipeline.process_document).
Output: unified profile with nested structure + conflicts.

Merge strategy:
  - Walk nested fields via dot-paths to find all leaf values.
  - Compare leaf values across documents.
  - If values match → single entry with all sources listed.
  - If values differ → conflict entry.
  - Arrays (subjects) concatenated and deduplicated by key field (code).
  - No LLM calls — strictly deterministic.
"""

import re
import logging
from typing import Dict, Any, List, Tuple, Optional

logger = logging.getLogger(__name__)


def _normalize(value: Any) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r'\s+', ' ', s)
    s = s.rstrip('.')
    return s


def _walk_leaf_paths(obj: Any, prefix: str = "") -> List[Tuple[str, Any]]:
    """Walk nested dict, yield (dot-path, value) for every leaf.

    Arrays yield individual items with index: subjects[].code → subjects[].code
    """
    leaves: List[Tuple[str, Any]] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            child_prefix = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                leaves.extend(_walk_leaf_paths(value, child_prefix))
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        arr_prefix = f"{child_prefix}[{i}]"
                        leaves.extend(_walk_leaf_paths(item, arr_prefix))
                    else:
                        leaves.append((f"{child_prefix}[{i}]", item))
            else:
                leaves.append((child_prefix, value))
    return leaves


def _collect_leaf_entries(documents: List[Dict[str, Any]]) -> Dict[str, List[Tuple[Any, str]]]:
    """Collect all leaf values from per-doc results, keyed by dot-path.

    Returns:
        {"studentName.firstName": [("Amit", "ssc_leaving_certificate"), ...], ...}
    """
    entries: Dict[str, List[Tuple[Any, str]]] = {}

    for doc in documents:
        doc_type = doc.get("documentType", "unknown")
        fields = doc.get("fields", {})

        leaf_pairs = _walk_leaf_paths(fields)
        for path, value in leaf_pairs:
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            if path not in entries:
                entries[path] = []
            entries[path].append((value, doc_type))

    return entries


def _collect_arrays(documents: List[Dict[str, Any]]) -> Dict[str, List[Dict]]:
    """Collect array fields (like subjects) from per-doc results.

    Arrays are identified by having numeric index in their key path.
    Returns arrays grouped by their base name.
    """
    array_groups: Dict[str, List[Dict]] = {}

    for doc in documents:
        fields = doc.get("fields", {})
        doc_type = doc.get("documentType", "unknown")

        arr_sources = _walk_arrays(fields)
        for base_name, items in arr_sources.items():
            if base_name not in array_groups:
                array_groups[base_name] = []
            for item in items:
                item["_source_doc"] = doc_type
                array_groups[base_name].append(item)

    return array_groups


def _walk_arrays(obj: Any, prefix: str = "") -> Dict[str, List[Dict]]:
    """Find array fields (list of dicts) at any nesting level.

    Returns {array_path: [{item_fields}]}
    """
    arrays: Dict[str, List[Dict]] = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            child_prefix = f"{prefix}.{key}" if prefix else key
            if isinstance(value, list) and value and isinstance(value[0], dict):
                arrays[child_prefix] = value
            elif isinstance(value, dict):
                arrays.update(_walk_arrays(value, child_prefix))
    return arrays


def _make_profile_value(value: Any, sources: List[str]) -> Dict:
    """Create a profile entry for a leaf value."""
    num_sources = len(set(sources))
    return {
        "value": value,
        "source_docs": sorted(set(sources)),
        "confidence": "green" if num_sources >= 2 else "yellow",
    }


class DocumentMergeService:

    def merge(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge multiple per-doc extractions into one profile.

        Args:
            documents: List of per-doc results from extraction_pipeline:
                {"documentType": "...", "fields": {...}, ...}

        Returns:
            {"profile": {...}, "conflicts": [...]}
        """
        # Collect all leaf entries
        leaf_entries = _collect_leaf_entries(documents)

        profile: Dict[str, Any] = {}
        conflicts: List[Dict] = []

        for path, entries in sorted(leaf_entries.items()):
            # Normalize and group
            unique: Dict[str, Dict] = {}
            for val, src in entries:
                norm = _normalize(val)
                if norm == "":
                    continue
                if norm not in unique:
                    unique[norm] = {"original": val, "sources": []}
                if src not in unique[norm]["sources"]:
                    unique[norm]["sources"].append(src)

            if len(unique) == 1:
                entry = list(unique.values())[0]
                profile[path] = _make_profile_value(entry["original"], entry["sources"])
            else:
                conflict_values = []
                for norm, entry in unique.items():
                    conflict_values.append({
                        "value": entry["original"],
                        "source_docs": entry["sources"],
                    })
                conflicts.append({
                    "field": path,
                    "values": conflict_values,
                })

        # Merge arrays (subjects, language, etc.)
        array_groups = _collect_arrays(documents)
        for base_name, items in array_groups.items():
            deduped = self._dedup_array_items(items, base_name)
            # Add to profile as nested structure
            _set_nested(profile, base_name, deduped)

        logger.info(
            f"Merged {len(documents)} docs into {len(profile)} profile fields "
            f"with {len(conflicts)} conflict(s)"
        )

        return {"profile": profile, "conflicts": conflicts}

    def _dedup_array_items(self, items: List[Dict], base_name: str) -> List[Dict]:
        """Deduplicate array items by a key field.

        For subjects, dedup by 'code'. For language, flatten to unique strings.
        For other arrays, dedup by all field values.
        """
        if not items:
            return []

        # Strip internal _source_doc marker
        cleaned = []
        for item in items:
            cleaned.append({k: v for k, v in item.items() if not k.startswith("_")})

        if base_name.endswith("subjects"):
            # Dedup by code
            seen_codes = set()
            deduped = []
            for item in cleaned:
                code = str(item.get("code", ""))
                if code and code not in seen_codes:
                    seen_codes.add(code)
                    deduped.append(item)
                elif not code:
                    deduped.append(item)
            return deduped
        elif base_name.endswith("language"):
            # Simple string array
            return list(set(str(v) for v in cleaned if v))

        # Generic dedup: use frozenset of items
        seen = set()
        deduped = []
        for item in cleaned:
            key = frozenset((k, str(v)) for k, v in sorted(item.items()))
            if key not in seen:
                seen.add(key)
                deduped.append(item)
        return deduped


def _set_nested(obj: Dict[str, Any], dot_path: str, value: Any) -> None:
    """Set a nested value via dot-path."""
    parts = dot_path.split(".")
    current = obj
    for part in parts[:-1]:
        if part not in current:
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


document_merge_service = DocumentMergeService()
