"""
PII Masking Engine with Encryption Support
==========================================
Multi-layer PII detection: Regex patterns + NER-based entity recognition
Supports encrypted document upload and secure masking operations
"""
import re
import hashlib
import base64
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from app.core.logging import log_call, audit_log
from app.core.config import settings

# Conditional cryptography import
try:
    from cryptography.fernet import Fernet
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


@dataclass
class PIIMatch:
    """Represents a detected PII entity"""
    original: str
    masked: str
    category: str
    start: int
    end: int
    confidence: float


class EncryptionHandler:
    """Handles document encryption/decryption with Fernet symmetric encryption"""
    
    def __init__(self, key: Optional[str] = None):
        if not CRYPTO_AVAILABLE:
            self._fernet = None
            return
            
        if key:
            self._key = key.encode() if isinstance(key, str) else key
        else:
            # Generate key from settings or create deterministic key for demo
            self._key = self._derive_key(settings.encryption_key or "medsecure-demo-key")
        self._fernet = Fernet(self._key)
    
    def _derive_key(self, passphrase: str) -> bytes:
        """Derive a Fernet-compatible key from a passphrase"""
        key_material = hashlib.pbkdf2_hmac(
            'sha256',
            passphrase.encode(),
            b'medsecure-salt',
            100000,
            dklen=32
        )
        return base64.urlsafe_b64encode(key_material)
    
    @log_call
    def encrypt(self, plaintext: str) -> str:
        """Encrypt document text"""
        if not self._fernet:
            return base64.b64encode(plaintext.encode()).decode()
        return self._fernet.encrypt(plaintext.encode()).decode()
    
    @log_call
    def decrypt(self, ciphertext: str) -> str:
        """Decrypt document text"""
        if not self._fernet:
            return base64.b64decode(ciphertext.encode()).decode()
        return self._fernet.decrypt(ciphertext.encode()).decode()


class PIIMaskingEngine:
    """
    Advanced PII Masking Engine
    
    Features:
    - Regex-based pattern matching for common PII
    - Medical-specific identifiers (MRN, NPI, DEA)
    - Integration with NER for context-aware detection
    - Audit logging for compliance
    - Reversible masking with secure token mapping
    """
    
    # Comprehensive PII patterns for healthcare data
    PII_PATTERNS: List[Tuple[re.Pattern, str, str]] = [
        # US Social Security Number
        (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN-REDACTED]", "ssn"),
        (re.compile(r"\b\d{9}\b(?=\s|$)"), "[SSN-REDACTED]", "ssn"),
        
        # Phone numbers (various formats)
        (re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[PHONE-REDACTED]", "phone"),
        (re.compile(r"\(\d{3}\)\s*\d{3}[-.\s]?\d{4}"), "[PHONE-REDACTED]", "phone"),
        
        # Email addresses
        (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL-REDACTED]", "email"),
        
        # Medical Record Numbers (MRN) - common formats
        (re.compile(r"\bMRN[:\s#]*\d{6,10}\b", re.IGNORECASE), "[MRN-REDACTED]", "mrn"),
        (re.compile(r"\bMedical Record[:\s#]*\d{6,10}\b", re.IGNORECASE), "[MRN-REDACTED]", "mrn"),
        
        # National Provider Identifier (NPI)
        (re.compile(r"\bNPI[:\s#]*\d{10}\b", re.IGNORECASE), "[NPI-REDACTED]", "npi"),
        
        # DEA Number (Drug Enforcement Administration)
        (re.compile(r"\bDEA[:\s#]*[A-Z]{2}\d{7}\b", re.IGNORECASE), "[DEA-REDACTED]", "dea"),
        
        # Credit card numbers
        (re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"), "[CC-REDACTED]", "credit_card"),
        
        # Dates of birth (various formats)
        (re.compile(r"\b(?:DOB|Date of Birth|Birth Date)[:\s]*\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b", re.IGNORECASE), "[DOB-REDACTED]", "dob"),
        
        # IP Addresses
        (re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"), "[IP-REDACTED]", "ip_address"),
        
        # Street addresses (simplified pattern)
        (re.compile(r"\b\d{1,5}\s+[\w\s]{1,30}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct)\b", re.IGNORECASE), "[ADDRESS-REDACTED]", "address"),
        
        # ZIP codes
        (re.compile(r"\b\d{5}(?:-\d{4})?\b"), "[ZIP-REDACTED]", "zipcode"),
    ]
    
    # Names pattern - matches common name patterns
    NAME_INDICATORS = re.compile(
        r"\b(?:Patient|Dr\.|Doctor|Mr\.|Mrs\.|Ms\.|Miss|Prof\.|Professor)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b"
    )
    
    def __init__(self, use_ner: bool = True):
        self.use_ner = use_ner
        self._token_map: Dict[str, str] = {}
        self._encryption = EncryptionHandler()
    
    @log_call
    @audit_log(action="pii_masking")
    def mask_pii(self, text: str, preserve_mapping: bool = False) -> Tuple[str, List[PIIMatch]]:
        """
        Mask all PII in the input text
        
        Args:
            text: Input document text
            preserve_mapping: If True, store mapping for potential unmasking
            
        Returns:
            Tuple of (masked_text, list of PIIMatch objects)
        """
        masked_text = text
        matches: List[PIIMatch] = []
        
        # Apply regex-based masking
        for pattern, replacement, category in self.PII_PATTERNS:
            for match in pattern.finditer(text):
                original = match.group()
                start = match.start()
                end = match.end()
                
                if preserve_mapping:
                    token = f"[{category.upper()}-{hashlib.md5(original.encode()).hexdigest()[:8]}]"
                    self._token_map[token] = original
                else:
                    token = replacement
                
                pii_match = PIIMatch(
                    original=original,
                    masked=token,
                    category=category,
                    start=start,
                    end=end,
                    confidence=0.95
                )
                matches.append(pii_match)
        
        # Apply name pattern detection
        for match in self.NAME_INDICATORS.finditer(text):
            if match.group(1):
                name = match.group(1)
                pii_match = PIIMatch(
                    original=name,
                    masked="[NAME-REDACTED]",
                    category="name",
                    start=match.start(1),
                    end=match.end(1),
                    confidence=0.85
                )
                matches.append(pii_match)
        
        # Sort matches by position (reverse) to replace from end to start
        matches.sort(key=lambda m: m.start, reverse=True)
        
        # Apply all replacements
        for pii_match in matches:
            masked_text = (
                masked_text[:pii_match.start] + 
                pii_match.masked + 
                masked_text[pii_match.end:]
            )
        
        return masked_text, matches
    
    @log_call
    def mask_with_ner_entities(self, text: str, ner_entities: List[Dict]) -> Tuple[str, List[PIIMatch]]:
        """Enhanced masking using NER-detected entities"""
        masked_text, regex_matches = self.mask_pii(text)
        
        ner_pii_labels = {"PERSON", "GPE", "LOC", "FAC", "ORG", "DATE", "CARDINAL"}
        ner_matches = []
        
        for entity in ner_entities:
            if entity.get("label") in ner_pii_labels:
                entity_text = entity.get("text", "")
                if entity_text and entity_text not in [m.original for m in regex_matches]:
                    label = entity.get("label")
                    mask_token = f"[{label}-REDACTED]"
                    
                    if entity_text in masked_text:
                        masked_text = masked_text.replace(entity_text, mask_token, 1)
                        ner_matches.append(PIIMatch(
                            original=entity_text,
                            masked=mask_token,
                            category=label.lower(),
                            start=0,
                            end=len(entity_text),
                            confidence=entity.get("confidence", 0.8)
                        ))
        
        return masked_text, regex_matches + ner_matches
    
    @log_call
    def encrypt_document(self, text: str) -> str:
        """Encrypt a document for secure storage"""
        return self._encryption.encrypt(text)
    
    @log_call
    def decrypt_document(self, encrypted_text: str) -> str:
        """Decrypt a document for processing"""
        return self._encryption.decrypt(encrypted_text)
    
    def get_pii_statistics(self, matches: List[PIIMatch]) -> Dict[str, int]:
        """Get statistics on PII detected"""
        stats: Dict[str, int] = {}
        for match in matches:
            stats[match.category] = stats.get(match.category, 0) + 1
        return stats


# Module-level instance
_engine = PIIMaskingEngine()


@log_call
def mask_pii(text: str) -> str:
    """Legacy function - Masks PII in text"""
    masked_text, _ = _engine.mask_pii(text)
    return masked_text


@log_call
def mask_pii_detailed(text: str) -> Tuple[str, List[Dict]]:
    """Detailed masking with match information"""
    masked_text, matches = _engine.mask_pii(text)
    match_dicts = [
        {
            "original": m.original,
            "masked": m.masked,
            "category": m.category,
            "confidence": m.confidence
        }
        for m in matches
    ]
    return masked_text, match_dicts


@log_call
def encrypt_document(text: str) -> str:
    """Encrypt document for upload"""
    return _engine.encrypt_document(text)


@log_call
def decrypt_document(encrypted: str) -> str:
    """Decrypt document for processing"""
    return _engine.decrypt_document(encrypted)
