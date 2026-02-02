"""
Verification Agent for Hallucination Prevention
================================================
Cross-references generated summaries against source documents
to detect and prevent LLM hallucinations in medical contexts.

Features:
- Semantic similarity checking
- Factual claim extraction and verification
- Medical entity consistency validation
- Confidence scoring with detailed explanations
"""
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import re
from collections import Counter
from app.core.logging import log_call, audit_log
from app.core.config import settings

# Conditional imports
try:
    from sentence_transformers import SentenceTransformer, util
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False


class VerificationStatus(str, Enum):
    """Verification result status"""
    VERIFIED = "verified"           # Summary is faithful to source
    PARTIAL = "partial"             # Some claims unverifiable
    UNVERIFIED = "unverified"       # Cannot verify summary
    HALLUCINATION = "hallucination" # Contains fabricated content


@dataclass
class VerificationClaim:
    """A factual claim extracted from summary"""
    text: str
    claim_type: str  # "entity", "relation", "quantity", "procedure"
    source_support: float  # 0.0 to 1.0
    source_evidence: Optional[str] = None
    is_hallucinated: bool = False


@dataclass
class VerificationResult:
    """Complete verification result"""
    status: VerificationStatus
    overall_score: float  # 0.0 to 1.0
    semantic_similarity: float
    entity_consistency: float
    claims_verified: int
    claims_total: int
    hallucinated_claims: List[VerificationClaim] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    explanation: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "overall_score": self.overall_score,
            "semantic_similarity": self.semantic_similarity,
            "entity_consistency": self.entity_consistency,
            "claims_verified": self.claims_verified,
            "claims_total": self.claims_total,
            "hallucinated_claims": [
                {"text": c.text, "type": c.claim_type}
                for c in self.hallucinated_claims
            ],
            "warnings": self.warnings,
            "explanation": self.explanation
        }


class SemanticVerifier:
    """
    Semantic similarity-based verification using sentence embeddings
    """
    
    MODEL_NAME = "all-MiniLM-L6-v2"
    
    def __init__(self):
        self._model = None
        self._initialized = False
    
    def _initialize(self):
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            return False
        
        try:
            self._model = SentenceTransformer(self.MODEL_NAME)
            self._initialized = True
            return True
        except Exception:
            return False
    
    @log_call
    def compute_similarity(self, source: str, summary: str) -> float:
        """Compute semantic similarity between source and summary"""
        if not self._initialized and not self._initialize():
            return self._fallback_similarity(source, summary)
        
        try:
            # Encode texts
            source_embedding = self._model.encode(source, convert_to_tensor=True)
            summary_embedding = self._model.encode(summary, convert_to_tensor=True)
            
            # Compute cosine similarity
            similarity = util.cos_sim(source_embedding, summary_embedding).item()
            return max(0.0, min(1.0, similarity))
        except Exception:
            return self._fallback_similarity(source, summary)
    
    @log_call
    def verify_sentences(
        self,
        source: str,
        summary_sentences: List[str]
    ) -> List[Tuple[str, float, Optional[str]]]:
        """
        Verify each summary sentence against source
        
        Returns:
            List of (sentence, similarity_score, best_matching_source_segment)
        """
        if not self._initialized and not self._initialize():
            return [(s, 0.5, None) for s in summary_sentences]
        
        try:
            # Split source into chunks
            source_chunks = self._split_into_chunks(source, chunk_size=200)
            
            results = []
            for sentence in summary_sentences:
                sent_embedding = self._model.encode(sentence, convert_to_tensor=True)
                
                best_similarity = 0.0
                best_chunk = None
                
                for chunk in source_chunks:
                    chunk_embedding = self._model.encode(chunk, convert_to_tensor=True)
                    similarity = util.cos_sim(sent_embedding, chunk_embedding).item()
                    
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_chunk = chunk
                
                results.append((sentence, best_similarity, best_chunk))
            
            return results
        except Exception:
            return [(s, 0.5, None) for s in summary_sentences]
    
    def _split_into_chunks(self, text: str, chunk_size: int) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size // 2):
            chunk = " ".join(words[i:i + chunk_size])
            if chunk:
                chunks.append(chunk)
        
        return chunks
    
    def _fallback_similarity(self, source: str, summary: str) -> float:
        """Word overlap-based similarity fallback"""
        source_words = set(source.lower().split())
        summary_words = set(summary.lower().split())
        
        if not summary_words:
            return 0.0
        
        overlap = len(source_words & summary_words)
        return overlap / len(summary_words)


class MedicalEntityVerifier:
    """
    Verifies that medical entities in summary exist in source
    """
    
    # Medical entity patterns
    MEDICATION_PATTERN = re.compile(
        r"\b(?:mg|ml|mcg|units?|tablets?|capsules?|"
        r"aspirin|ibuprofen|metformin|lisinopril|"
        r"amlodipine|metoprolol|omeprazole|insulin)\b",
        re.IGNORECASE
    )
    
    CONDITION_PATTERN = re.compile(
        r"\b(?:diabetes|hypertension|cancer|pneumonia|"
        r"asthma|copd|arthritis|depression|anxiety|"
        r"disease|syndrome|disorder|infection)\b",
        re.IGNORECASE
    )
    
    PROCEDURE_PATTERN = re.compile(
        r"\b(?:surgery|biopsy|mri|ct scan|x-ray|"
        r"ultrasound|endoscopy|colonoscopy|"
        r"ecg|ekg|blood test|examination)\b",
        re.IGNORECASE
    )
    
    QUANTITY_PATTERN = re.compile(
        r"\b\d+(?:\.\d+)?\s*(?:mg|ml|%|mmHg|bpm|"
        r"kg|lb|cm|mm|days?|weeks?|months?|years?)\b",
        re.IGNORECASE
    )
    
    def __init__(self):
        self.patterns = {
            "medication": self.MEDICATION_PATTERN,
            "condition": self.CONDITION_PATTERN,
            "procedure": self.PROCEDURE_PATTERN,
            "quantity": self.QUANTITY_PATTERN,
        }
    
    @log_call
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract medical entities from text"""
        entities: Dict[str, List[str]] = {}
        
        for entity_type, pattern in self.patterns.items():
            matches = pattern.findall(text)
            entities[entity_type] = [m.lower() for m in matches]
        
        return entities
    
    @log_call
    def verify_entity_consistency(
        self,
        source: str,
        summary: str
    ) -> Tuple[float, List[str]]:
        """
        Check if summary entities exist in source
        
        Returns:
            (consistency_score, list_of_hallucinated_entities)
        """
        source_entities = self.extract_entities(source)
        summary_entities = self.extract_entities(summary)
        
        hallucinated = []
        total_summary_entities = 0
        verified_entities = 0
        
        for entity_type, entities in summary_entities.items():
            source_set = set(source_entities.get(entity_type, []))
            
            for entity in entities:
                total_summary_entities += 1
                if entity in source_set:
                    verified_entities += 1
                else:
                    # Check for partial match (e.g., "10mg" vs "10 mg")
                    entity_normalized = re.sub(r"\s+", "", entity)
                    source_normalized = {re.sub(r"\s+", "", s) for s in source_set}
                    
                    if entity_normalized in source_normalized:
                        verified_entities += 1
                    else:
                        hallucinated.append(f"{entity_type}:{entity}")
        
        if total_summary_entities == 0:
            return 1.0, []
        
        consistency = verified_entities / total_summary_entities
        return consistency, hallucinated


class ClaimExtractor:
    """
    Extracts factual claims from summary for verification
    """
    
    # Patterns for different claim types
    CLAIM_PATTERNS = {
        "diagnosis": re.compile(
            r"(?:diagnosed with|diagnosis[:\s]+|suffering from|has)\s+([^,.]+)",
            re.IGNORECASE
        ),
        "treatment": re.compile(
            r"(?:prescribed|taking|treatment[:\s]+|receiving)\s+([^,.]+)",
            re.IGNORECASE
        ),
        "measurement": re.compile(
            r"(?:blood pressure|heart rate|temperature|weight)[:\s]*"
            r"(\d+(?:[./]\d+)?(?:\s*(?:mmHg|bpm|°[FC]|kg|lb))?)",
            re.IGNORECASE
        ),
        "recommendation": re.compile(
            r"(?:recommend(?:ed)?|advised|should|follow-up)\s+([^,.]+)",
            re.IGNORECASE
        ),
    }
    
    @log_call
    def extract_claims(self, summary: str) -> List[VerificationClaim]:
        """Extract verifiable claims from summary"""
        claims = []
        
        for claim_type, pattern in self.CLAIM_PATTERNS.items():
            for match in pattern.finditer(summary):
                claims.append(VerificationClaim(
                    text=match.group(0),
                    claim_type=claim_type,
                    source_support=0.0,
                    source_evidence=None,
                    is_hallucinated=False
                ))
        
        return claims


class VerificationAgent:
    """
    Main verification agent that orchestrates hallucination detection
    
    Uses multiple verification strategies:
    1. Semantic similarity checking
    2. Medical entity consistency
    3. Factual claim extraction and verification
    4. Numerical consistency checking
    """
    
    # Thresholds for verification
    SEMANTIC_THRESHOLD = 0.6
    ENTITY_THRESHOLD = 0.8
    CLAIM_THRESHOLD = 0.7
    OVERALL_THRESHOLD = 0.7
    
    def __init__(self):
        self._semantic_verifier = SemanticVerifier()
        self._entity_verifier = MedicalEntityVerifier()
        self._claim_extractor = ClaimExtractor()
    
    @log_call
    @audit_log(action="verification")
    def verify(self, original: str, summary: str) -> VerificationResult:
        """
        Comprehensive verification of summary against original
        
        Args:
            original: Original source document
            summary: Generated summary to verify
            
        Returns:
            VerificationResult with detailed analysis
        """
        if not summary or not summary.strip():
            return VerificationResult(
                status=VerificationStatus.UNVERIFIED,
                overall_score=0.0,
                semantic_similarity=0.0,
                entity_consistency=0.0,
                claims_verified=0,
                claims_total=0,
                explanation="Empty summary provided"
            )
        
        warnings = []
        hallucinated_claims = []
        
        # 1. Semantic similarity check
        semantic_sim = self._semantic_verifier.compute_similarity(original, summary)
        
        if semantic_sim < self.SEMANTIC_THRESHOLD:
            warnings.append(
                f"Low semantic similarity ({semantic_sim:.2f}): "
                "Summary may not accurately reflect source content"
            )
        
        # 2. Entity consistency check
        entity_score, hallucinated_entities = self._entity_verifier.verify_entity_consistency(
            original, summary
        )
        
        if entity_score < self.ENTITY_THRESHOLD:
            warnings.append(
                f"Entity inconsistency detected ({entity_score:.2f}): "
                f"Unverified entities: {', '.join(hallucinated_entities[:5])}"
            )
        
        for entity in hallucinated_entities:
            entity_type, entity_text = entity.split(":", 1) if ":" in entity else ("unknown", entity)
            hallucinated_claims.append(VerificationClaim(
                text=entity_text,
                claim_type=entity_type,
                source_support=0.0,
                is_hallucinated=True
            ))
        
        # 3. Claim verification
        claims = self._claim_extractor.extract_claims(summary)
        claims_verified = 0
        
        for claim in claims:
            # Check if claim text appears in original
            claim_words = set(claim.text.lower().split())
            original_words = set(original.lower().split())
            
            overlap = len(claim_words & original_words) / len(claim_words) if claim_words else 0
            claim.source_support = overlap
            
            if overlap >= self.CLAIM_THRESHOLD:
                claims_verified += 1
            else:
                claim.is_hallucinated = True
                hallucinated_claims.append(claim)
        
        # 4. Calculate overall score
        overall_score = (
            semantic_sim * 0.4 +
            entity_score * 0.3 +
            (claims_verified / max(len(claims), 1)) * 0.3
        )
        
        # Determine status
        if overall_score >= self.OVERALL_THRESHOLD and not hallucinated_claims:
            status = VerificationStatus.VERIFIED
        elif overall_score >= 0.5:
            status = VerificationStatus.PARTIAL
        elif hallucinated_claims:
            status = VerificationStatus.HALLUCINATION
        else:
            status = VerificationStatus.UNVERIFIED
        
        # Generate explanation
        explanation = self._generate_explanation(
            status, semantic_sim, entity_score, claims_verified, len(claims)
        )
        
        return VerificationResult(
            status=status,
            overall_score=overall_score,
            semantic_similarity=semantic_sim,
            entity_consistency=entity_score,
            claims_verified=claims_verified,
            claims_total=len(claims),
            hallucinated_claims=hallucinated_claims,
            warnings=warnings,
            explanation=explanation
        )
    
    def _generate_explanation(
        self,
        status: VerificationStatus,
        semantic: float,
        entity: float,
        claims_verified: int,
        claims_total: int
    ) -> str:
        """Generate human-readable verification explanation"""
        if status == VerificationStatus.VERIFIED:
            return (
                f"Summary verified with high confidence. "
                f"Semantic similarity: {semantic:.0%}, "
                f"Entity consistency: {entity:.0%}, "
                f"Claims verified: {claims_verified}/{claims_total}"
            )
        elif status == VerificationStatus.PARTIAL:
            return (
                f"Summary partially verified. Some content could not be validated. "
                f"Semantic similarity: {semantic:.0%}, "
                f"Entity consistency: {entity:.0%}"
            )
        elif status == VerificationStatus.HALLUCINATION:
            return (
                f"Potential hallucinations detected. "
                f"Some claims in the summary do not appear in the source document. "
                f"Review flagged content before use."
            )
        else:
            return "Unable to verify summary against source document."


# Module-level agent instance
_verification_agent = VerificationAgent()


@log_call
def verify_summary(original: str, summary: str) -> bool:
    """
    Legacy function for backward compatibility
    
    Args:
        original: Original document
        summary: Summary to verify
        
    Returns:
        Boolean indicating if summary is verified
    """
    result = _verification_agent.verify(original, summary)
    return result.status in (VerificationStatus.VERIFIED, VerificationStatus.PARTIAL)


@log_call
def verify_summary_detailed(original: str, summary: str) -> Dict[str, Any]:
    """
    Detailed verification with full results
    
    Returns:
        Dictionary with verification details
    """
    result = _verification_agent.verify(original, summary)
    return result.to_dict()


def get_verification_status(original: str, summary: str) -> Tuple[str, float]:
    """
    Quick verification status check
    
    Returns:
        (status_string, confidence_score)
    """
    result = _verification_agent.verify(original, summary)
    return result.status.value, result.overall_score
