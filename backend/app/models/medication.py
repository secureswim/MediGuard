"""Medication models."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class MedicationBase(BaseModel):
    """Base medication model."""
    name: str
    brand_name: Optional[str] = None
    ingredients: List[str] = []
    drugbank_ids: List[str] = []  # DrugBank IDs for interaction checking


class MedicationCreate(MedicationBase):
    """Create medication model."""
    pass


class MedicationInDB(MedicationBase):
    """Medication stored in database."""
    id: str
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MedicationResponse(MedicationBase):
    """Medication response model."""
    id: str
    created_at: datetime


class InteractionResult(BaseModel):
    """Drug interaction result."""
    drug_a: str
    drug_b: str
    drug_a_name: str
    drug_b_name: str
    probability: float
    has_interaction: bool
    confidence_level: str  # "high", "medium", "low"
    description: Optional[str] = None


class InteractionCheckRequest(BaseModel):
    """Request to check interactions."""
    medicine_name: str
    drugbank_ids: List[str] = []


class InteractionCheckResponse(BaseModel):
    """Response with interaction results."""
    medicine_name: str
    ingredients: List[str]
    drugbank_ids: List[str]
    interactions: List[InteractionResult]
    can_add: bool = True


class OCRRequest(BaseModel):
    """OCR request model - used when text is directly provided."""
    text: Optional[str] = None


class OCRResponse(BaseModel):
    """OCR response with extracted medicine name."""
    raw_text: str
    medicine_name: str
    confidence: float
