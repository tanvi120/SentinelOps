
from pydantic import BaseModel, Field
from typing import List


class RCAResponse(BaseModel):
    incident_id: str

    summary: str

    failure_category: str

    severity: str

    confirmed_evidence: List[str] = Field(
        default_factory=list
    )

    probable_root_cause: str

    possible_causes: List[str] = Field(
        default_factory=list
    )

    confidence: float = Field(
        ge=0,
        le=1
    )

    evidence_references: List[str] = Field(
        default_factory=list
    )

    recommendations: List[str] = Field(
        default_factory=list
    )

    missing_information: List[str] = Field(
        default_factory=list
    )

    status: str
