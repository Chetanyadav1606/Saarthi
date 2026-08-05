from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class FieldValue(BaseModel):
    value: Any
    found: bool = True
    confidence: Optional[float] = None


class ExtractedDocument(BaseModel):
    document_type: str
    fields: Dict[str, FieldValue]


class MergeRequest(BaseModel):
    documents: List[ExtractedDocument]


class MergedField(BaseModel):
    value: Any
    source_docs: List[str]
    confidence: str  # "green", "yellow", "red"


class ConflictValue(BaseModel):
    value: Any
    source_docs: List[str]


class Conflict(BaseModel):
    field: str
    values: List[ConflictValue]


class MergeResponse(BaseModel):
    profile: Dict[str, MergedField]
    conflicts: List[Conflict]
