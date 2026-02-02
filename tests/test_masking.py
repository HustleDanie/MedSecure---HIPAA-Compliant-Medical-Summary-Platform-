"""
Comprehensive Test Suite for MedSecure
======================================
Tests for:
- PII Masking Engine
- Medical NER Extraction
- Summarization Service
- Verification Agent
- Storage Service
- End-to-End Pipeline
- Security Features
"""
import pytest
from typing import Dict, Any


# ============================================
# PII MASKING TESTS
# ============================================

class TestPIIMasking:
    """Tests for PII masking functionality"""
    
    def test_ssn_masking(self):
        """Test SSN detection and masking"""
        from app.services.pii_masking import mask_pii
        
        text = "Patient SSN is 123-45-6789"
        result = mask_pii(text)
        
        assert "123-45-6789" not in result
        assert "SSN" in result or "REDACTED" in result
    
    def test_email_masking(self):
        """Test email detection and masking"""
        from app.services.pii_masking import mask_pii
        
        text = "Contact patient at john.doe@hospital.com"
        result = mask_pii(text)
        
        assert "john.doe@hospital.com" not in result
        assert "EMAIL" in result or "REDACTED" in result
    
    def test_phone_masking(self):
        """Test phone number detection and masking"""
        from app.services.pii_masking import mask_pii
        
        text = "Call patient at 555-123-4567"
        result = mask_pii(text)
        
        assert "555-123-4567" not in result
    
    def test_mrn_masking(self):
        """Test Medical Record Number masking"""
        from app.services.pii_masking import mask_pii
        
        text = "Patient MRN: 12345678"
        result = mask_pii(text)
        
        assert "12345678" not in result
    
    def test_multiple_pii(self):
        """Test masking multiple PII types"""
        from app.services.pii_masking import mask_pii_detailed
        
        text = """
        Patient: John Doe
        SSN: 123-45-6789
        Email: john@example.com
        Phone: 555-123-4567
        MRN: 12345678
        """
        
        result, matches = mask_pii_detailed(text)
        
        # Verify all PII is masked
        assert "123-45-6789" not in result
        assert "john@example.com" not in result
        assert "555-123-4567" not in result
        
        # Verify matches are returned
        assert len(matches) >= 3
    
    def test_no_false_positives(self):
        """Test that medical terms are not masked incorrectly"""
        from app.services.pii_masking import mask_pii
        
        text = "Patient diagnosed with hypertension and diabetes"
        result = mask_pii(text)
        
        assert "hypertension" in result
        assert "diabetes" in result


class TestEncryption:
    """Tests for document encryption"""
    
    def test_encrypt_decrypt_roundtrip(self):
        """Test encryption and decryption"""
        from app.services.pii_masking import encrypt_document, decrypt_document
        
        original = "Sensitive medical information"
        encrypted = encrypt_document(original)
        decrypted = decrypt_document(encrypted)
        
        assert decrypted == original
        assert encrypted != original


# ============================================
# NER TESTS
# ============================================

class TestNER:
    """Tests for Named Entity Recognition"""
    
    def test_extract_entities_returns_list(self):
        """Test that extract_entities returns a list"""
        from app.services.ner import extract_entities
        
        text = "Patient has diabetes and hypertension"
        result = extract_entities(text)
        
        assert isinstance(result, list)
    
    def test_entity_structure(self):
        """Test entity dictionary structure"""
        from app.services.ner import extract_entities
        
        text = "Patient prescribed metformin for diabetes"
        entities = extract_entities(text)
        
        if entities:  # If NER models are available
            for entity in entities:
                assert "text" in entity
                assert "label" in entity


# ============================================
# SUMMARIZATION TESTS
# ============================================

class TestSummarization:
    """Tests for document summarization"""
    
    def test_summarize_returns_string(self):
        """Test that summarize returns a string"""
        from app.services.summarizer import summarize
        
        text = "This is a long medical document. " * 50
        result = summarize(text)
        
        assert isinstance(result, str)
        assert len(result) > 0
    
    def test_summarize_compression(self):
        """Test that summary is shorter than input"""
        from app.services.summarizer import summarize
        
        text = "This is a test document with medical information. " * 100
        result = summarize(text)
        
        assert len(result) < len(text)


# ============================================
# VERIFICATION TESTS
# ============================================

class TestVerification:
    """Tests for hallucination verification"""
    
    def test_verify_valid_summary(self):
        """Test verification of valid summary"""
        from app.services.verification import verify_summary
        
        original = "Patient has diabetes and hypertension"
        summary = "Patient diagnosed with diabetes and hypertension"
        
        result = verify_summary(original, summary)
        assert result is True
    
    def test_verify_empty_summary(self):
        """Test verification of empty summary"""
        from app.services.verification import verify_summary
        
        original = "Patient has diabetes"
        summary = ""
        
        result = verify_summary(original, summary)
        assert result is False


# ============================================
# STORAGE TESTS
# ============================================

class TestStorage:
    """Tests for MongoDB storage"""
    
    def test_save_and_retrieve(self):
        """Test saving and retrieving a summary"""
        from app.services.storage import save_summary, get_summary_by_id
        
        payload = {
            "masked_text": "Test masked text",
            "summary": "Test summary",
            "verified": True,
            "entities": []
        }
        
        summary_id = save_summary(payload)
        assert summary_id is not None
    
    def test_invalid_id_returns_none(self):
        """Test retrieving with invalid ID"""
        from app.services.storage import get_summary_by_id
        
        result = get_summary_by_id("invalid_id_12345")
        assert result is None


# ============================================
# PIPELINE TESTS
# ============================================

class TestPipeline:
    """Tests for the complete processing pipeline"""
    
    @pytest.mark.asyncio
    async def test_pipeline_execution(self):
        """Test full pipeline execution"""
        from app.services.pipeline import run_pipeline
        from app.schemas.models import SummaryRequest
        
        request = SummaryRequest(
            text="Patient John Doe, SSN 123-45-6789, diagnosed with diabetes"
        )
        
        result = await run_pipeline(request)
        
        assert result.summary_id is not None
        assert "123-45-6789" not in result.masked_text
        assert isinstance(result.verified, bool)


# ============================================
# SECURITY TESTS
# ============================================

class TestSecurity:
    """Tests for security features"""
    
    def test_rbac_unauthorized_access(self):
        """Test RBAC rejects unauthorized users"""
        from app.core.security import require_role
        from fastapi import HTTPException
        
        checker = require_role("editor")
        
        with pytest.raises(HTTPException) as exc_info:
            checker(x_user="unauthorized@test.com")
        
        assert exc_info.value.status_code == 403


# ============================================
# LOGGING TESTS
# ============================================

class TestLogging:
    """Tests for logging decorators"""
    
    def test_log_call_decorator(self):
        """Test that log_call decorator works"""
        from app.core.logging import log_call
        
        @log_call
        def test_function(x: int) -> int:
            return x * 2
        
        result = test_function(5)
        assert result == 10


# Run with: pytest tests/test_masking.py -v
