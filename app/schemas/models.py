"""
Pydantic Models for MedSecure API
=================================
Type-safe request/response models with validation
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


def convert_numpy_types(v):
    """Convert numpy types to Python native types"""
    if v is None:
        return v
    # Handle numpy types
    if hasattr(v, 'item'):  # numpy scalar
        return v.item()
    if hasattr(v, 'tolist'):  # numpy array
        return v.tolist()
    return v


class ProcessingMetadata(BaseModel):
    """Metadata about document processing"""
    steps: List[str] = Field(default_factory=list, description="Processing steps executed")
    processing_time_ms: int = Field(default=0, description="Total processing time in milliseconds")
    llm_model: str = Field(default="unknown", description="LLM model used for summarization")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Model confidence score")
    
    model_config = {"protected_namespaces": ()}
    
    @field_validator('confidence', mode='before')
    @classmethod
    def convert_confidence(cls, v):
        return float(convert_numpy_types(v)) if v is not None else 0.0


class VerificationDetails(BaseModel):
    """Details from hallucination verification"""
    status: str = Field(description="Verification status: verified, partial, unverified, hallucination")
    confidence: float = Field(ge=0.0, le=1.0, description="Overall verification confidence")
    semantic_similarity: float = Field(ge=0.0, le=1.0, description="Semantic similarity score")
    entity_consistency: float = Field(ge=0.0, le=1.0, description="Entity consistency score")
    warnings: List[str] = Field(default_factory=list, description="Verification warnings")
    explanation: str = Field(default="", description="Human-readable explanation")
    
    @field_validator('confidence', 'semantic_similarity', 'entity_consistency', mode='before')
    @classmethod
    def convert_floats(cls, v):
        return float(convert_numpy_types(v)) if v is not None else 0.0


class EntityExtractionResult(BaseModel):
    """Result from NER extraction"""
    text: str = Field(description="Entity text")
    label: str = Field(description="Entity type/label")
    start: int = Field(default=0, description="Start character position")
    end: int = Field(default=0, description="End character position")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="Extraction confidence")
    source: str = Field(default="spacy", description="NER model source")
    
    @field_validator('confidence', mode='before')
    @classmethod
    def convert_confidence(cls, v):
        return float(convert_numpy_types(v)) if v is not None else 0.8


class SummaryRequest(BaseModel):
    """Request model for document summarization"""
    document_id: Optional[str] = Field(
        default=None, 
        description="Optional external document identifier"
    )
    text: str = Field(
        min_length=10,
        max_length=100000,
        description="Medical document text to process"
    )
    encrypted: bool = Field(
        default=False,
        description="Whether the input text is encrypted"
    )
    options: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional processing options"
    )
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "text": "Patient John Doe, DOB 01/15/1980, presented with chest pain...",
                    "encrypted": False
                }
            ]
        }
    }


class SummaryResponse(BaseModel):
    """Response model for document summarization"""
    summary_id: str = Field(description="Unique identifier for the summary")
    masked_text: str = Field(description="PII-masked document text")
    summary: str = Field(description="Generated medical summary")
    verified: bool = Field(description="Whether summary passed hallucination check")
    entities: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Extracted medical entities"
    )
    pii_statistics: Optional[Dict[str, int]] = Field(
        default=None,
        description="Count of PII detected by category"
    )
    entity_statistics: Optional[Dict[str, int]] = Field(
        default=None,
        description="Count of entities by type"
    )
    processing_metadata: Optional[ProcessingMetadata] = Field(
        default=None,
        description="Processing metadata and timing"
    )
    verification: Optional[VerificationDetails] = Field(
        default=None,
        description="Detailed verification results"
    )
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary_id": "abc123",
                    "masked_text": "Patient [NAME-REDACTED], DOB [DOB-REDACTED]...",
                    "summary": "Patient presented with acute chest pain...",
                    "verified": True,
                    "entities": [{"text": "chest pain", "label": "CONDITION"}],
                    "pii_statistics": {"name": 1, "dob": 1},
                    "entity_statistics": {"CONDITION": 1}
                }
            ]
        }
    }


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(description="Service status")
    version: str = Field(description="API version")
    timestamp: str = Field(description="Current timestamp")
    components: Dict[str, str] = Field(
        default_factory=dict,
        description="Component health status"
    )


class ErrorResponse(BaseModel):
    """Error response model"""
    detail: str = Field(description="Error message")
    error_code: Optional[str] = Field(default=None, description="Error code")
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
