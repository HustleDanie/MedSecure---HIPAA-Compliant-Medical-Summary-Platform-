"""
Medical Named Entity Recognition (NER) Service
==============================================
Combines SpaCy NER with BERT-based medical entity extraction
Supports custom medical entity types: CONDITION, MEDICATION, PROCEDURE, ANATOMY, etc.
"""
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
from app.core.logging import log_call, audit_log
from app.core.config import settings

# Conditional imports for NLP libraries
try:
    import spacy
    from spacy.tokens import Doc
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    spacy = None

try:
    from transformers import (
        AutoTokenizer, 
        AutoModelForTokenClassification,
        pipeline
    )
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class MedicalEntityType(str, Enum):
    """Medical entity types for healthcare NER"""
    CONDITION = "CONDITION"          # Diseases, symptoms, diagnoses
    MEDICATION = "MEDICATION"        # Drugs, prescriptions
    PROCEDURE = "PROCEDURE"          # Medical procedures, surgeries
    ANATOMY = "ANATOMY"              # Body parts, organs
    LAB_VALUE = "LAB_VALUE"          # Lab test results
    DOSAGE = "DOSAGE"                # Drug dosages
    FREQUENCY = "FREQUENCY"          # Medication frequency
    DURATION = "DURATION"            # Treatment duration
    VITAL_SIGN = "VITAL_SIGN"        # Blood pressure, heart rate, etc.
    PERSON = "PERSON"                # Patient, doctor names
    DATE = "DATE"                    # Dates
    ORGANIZATION = "ORGANIZATION"    # Hospitals, clinics


@dataclass
class Entity:
    """Represents a detected named entity"""
    text: str
    label: str
    start: int
    end: int
    confidence: float
    source: str  # "spacy", "bert", or "ensemble"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SpaCyNEREngine:
    """SpaCy-based NER for general and medical entities"""
    
    def __init__(self, model_name: str = "en_core_web_sm"):
        self._nlp = None
        self._model_name = model_name
        self._initialize()
    
    def _initialize(self):
        """Initialize SpaCy model with medical entity patterns"""
        if not SPACY_AVAILABLE:
            return
        
        try:
            # Try to load the model
            self._nlp = spacy.load(self._model_name)
        except OSError:
            # Fallback to blank model if trained model not available
            self._nlp = spacy.blank("en")
            
        # Add custom medical entity patterns using EntityRuler
        if self._nlp and "entity_ruler" not in self._nlp.pipe_names:
            ruler = self._nlp.add_pipe("entity_ruler", before="ner" if "ner" in self._nlp.pipe_names else None)
            
            # Medical condition patterns
            patterns = [
                {"label": "CONDITION", "pattern": [{"LOWER": {"IN": ["diabetes", "hypertension", "asthma", "copd", "cancer", "pneumonia", "bronchitis", "arthritis"]}}]},
                {"label": "CONDITION", "pattern": [{"LOWER": "type"}, {"IS_DIGIT": True}, {"LOWER": "diabetes"}]},
                {"label": "CONDITION", "pattern": [{"LOWER": "heart"}, {"LOWER": {"IN": ["disease", "failure", "attack"]}}]},
                {"label": "CONDITION", "pattern": [{"LOWER": "high"}, {"LOWER": "blood"}, {"LOWER": "pressure"}]},
                
                # Medication patterns
                {"label": "MEDICATION", "pattern": [{"LOWER": {"IN": ["metformin", "lisinopril", "amlodipine", "metoprolol", "omeprazole", "aspirin", "ibuprofen", "acetaminophen", "insulin"]}}]},
                {"label": "MEDICATION", "pattern": [{"TEXT": {"REGEX": r"^\d+\s*mg$"}}]},
                
                # Procedure patterns
                {"label": "PROCEDURE", "pattern": [{"LOWER": {"IN": ["mri", "ct", "x-ray", "ultrasound", "biopsy", "ecg", "ekg", "colonoscopy", "endoscopy"]}}]},
                {"label": "PROCEDURE", "pattern": [{"LOWER": "blood"}, {"LOWER": "test"}]},
                
                # Anatomy patterns
                {"label": "ANATOMY", "pattern": [{"LOWER": {"IN": ["heart", "lung", "liver", "kidney", "brain", "stomach", "chest", "abdomen", "spine"]}}]},
                
                # Vital signs
                {"label": "VITAL_SIGN", "pattern": [{"LOWER": "blood"}, {"LOWER": "pressure"}]},
                {"label": "VITAL_SIGN", "pattern": [{"LOWER": "heart"}, {"LOWER": "rate"}]},
                {"label": "VITAL_SIGN", "pattern": [{"TEXT": {"REGEX": r"^\d{2,3}/\d{2,3}$"}}]},  # BP reading
                
                # Dosage patterns
                {"label": "DOSAGE", "pattern": [{"TEXT": {"REGEX": r"^\d+(\.\d+)?\s*(mg|ml|mcg|g|units?)$"}}]},
                
                # Frequency patterns
                {"label": "FREQUENCY", "pattern": [{"LOWER": {"IN": ["daily", "twice", "weekly", "monthly", "prn", "bid", "tid", "qid"]}}]},
            ]
            ruler.add_patterns(patterns)
    
    @log_call
    def extract(self, text: str) -> List[Entity]:
        """Extract entities using SpaCy"""
        if not self._nlp:
            return []
        
        doc = self._nlp(text)
        entities = []
        
        for ent in doc.ents:
            entities.append(Entity(
                text=ent.text,
                label=ent.label_,
                start=ent.start_char,
                end=ent.end_char,
                confidence=0.85,  # SpaCy doesn't provide confidence
                source="spacy"
            ))
        
        return entities


class BERTMedicalNER:
    """
    BERT-based NER for medical entity extraction
    Uses pre-trained biomedical NER models from HuggingFace
    """
    
    # Recommended medical NER models
    MEDICAL_MODELS = [
        "samrawal/bert-base-uncased_med-ner",
        "d4data/biomedical-ner-all",
        "emilyalsentzer/Bio_ClinicalBERT",
    ]
    
    def __init__(self, model_name: Optional[str] = None):
        self._pipeline = None
        self._model_name = model_name or self.MEDICAL_MODELS[0]
        self._initialize()
    
    def _initialize(self):
        """Initialize BERT NER pipeline"""
        if not TRANSFORMERS_AVAILABLE:
            return
        
        import os
        # Set offline mode if no network access
        os.environ.setdefault("HF_HUB_OFFLINE", "0")
        
        try:
            # Try default NER model first (more reliable)
            self._pipeline = pipeline(
                "ner",
                model="dslim/bert-base-NER",
                aggregation_strategy="simple",
                device=-1  # Use CPU for reliability
            )
        except Exception as e:
            # If network fails, disable BERT NER
            print(f"BERT NER unavailable (offline mode): {e}")
            self._pipeline = None
    
    @log_call
    def extract(self, text: str) -> List[Entity]:
        """Extract entities using BERT"""
        if not self._pipeline:
            return []
        
        try:
            results = self._pipeline(text)
            entities = []
            
            for result in results:
                # Map BERT entity labels to our schema
                label = self._map_label(result.get("entity_group", result.get("entity", "UNKNOWN")))
                
                entities.append(Entity(
                    text=result.get("word", ""),
                    label=label,
                    start=result.get("start", 0),
                    end=result.get("end", 0),
                    confidence=result.get("score", 0.0),
                    source="bert"
                ))
            
            return entities
        except Exception:
            return []
    
    def _map_label(self, bert_label: str) -> str:
        """Map BERT labels to our entity types"""
        label_mapping = {
            "DISEASE": "CONDITION",
            "CHEMICAL": "MEDICATION",
            "DRUG": "MEDICATION",
            "GENE": "ANATOMY",
            "PROTEIN": "ANATOMY",
            "CELL": "ANATOMY",
            "ORGANISM": "CONDITION",
            "PER": "PERSON",
            "LOC": "LOCATION",
            "ORG": "ORGANIZATION",
            "MISC": "OTHER",
        }
        return label_mapping.get(bert_label.upper(), bert_label.upper())


class MedicalNERService:
    """
    Ensemble NER service combining SpaCy and BERT
    
    Features:
    - Multi-model ensemble for better coverage
    - Medical-specific entity types
    - Confidence scoring and deduplication
    - Configurable model selection
    """
    
    def __init__(self, use_bert: bool = True, use_spacy: bool = True):
        self.use_bert = use_bert
        self.use_spacy = use_spacy
        
        self._spacy_engine = SpaCyNEREngine() if use_spacy else None
        self._bert_engine = BERTMedicalNER() if use_bert else None
    
    @log_call
    @audit_log(action="ner_extraction")
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Extract medical entities using ensemble approach
        
        Args:
            text: Input medical document text
            
        Returns:
            List of Entity objects with deduplication
        """
        all_entities: List[Entity] = []
        
        # Extract with SpaCy
        if self._spacy_engine:
            spacy_entities = self._spacy_engine.extract(text)
            all_entities.extend(spacy_entities)
        
        # Extract with BERT
        if self._bert_engine:
            bert_entities = self._bert_engine.extract(text)
            all_entities.extend(bert_entities)
        
        # Deduplicate and merge overlapping entities
        merged_entities = self._merge_entities(all_entities)
        
        return merged_entities
    
    def _merge_entities(self, entities: List[Entity]) -> List[Entity]:
        """Merge overlapping entities, preferring higher confidence"""
        if not entities:
            return []
        
        # Sort by start position
        sorted_entities = sorted(entities, key=lambda e: (e.start, -e.confidence))
        
        merged: List[Entity] = []
        for entity in sorted_entities:
            # Check if this entity overlaps with any existing
            overlapping = False
            for i, existing in enumerate(merged):
                if self._entities_overlap(entity, existing):
                    overlapping = True
                    # Keep the one with higher confidence
                    if entity.confidence > existing.confidence:
                        merged[i] = Entity(
                            text=entity.text,
                            label=entity.label,
                            start=entity.start,
                            end=entity.end,
                            confidence=entity.confidence,
                            source="ensemble"
                        )
                    break
            
            if not overlapping:
                merged.append(entity)
        
        return merged
    
    def _entities_overlap(self, e1: Entity, e2: Entity) -> bool:
        """Check if two entities overlap in position"""
        return not (e1.end <= e2.start or e2.end <= e1.start)
    
    def get_entities_by_type(self, entities: List[Entity], entity_type: str) -> List[Entity]:
        """Filter entities by type"""
        return [e for e in entities if e.label == entity_type]
    
    def get_entity_statistics(self, entities: List[Entity]) -> Dict[str, int]:
        """Get count of entities by type"""
        stats: Dict[str, int] = {}
        for entity in entities:
            stats[entity.label] = stats.get(entity.label, 0) + 1
        return stats


# Module-level service instance
_ner_service = MedicalNERService(use_bert=True, use_spacy=True)


@log_call
def extract_entities(text: str) -> List[Dict[str, Any]]:
    """
    Extract named entities from text
    
    Args:
        text: Input text to process
        
    Returns:
        List of entity dictionaries with text, label, confidence
    """
    entities = _ner_service.extract_entities(text)
    return [entity.to_dict() for entity in entities]


@log_call
def extract_medical_entities(text: str) -> Dict[str, List[Dict]]:
    """
    Extract entities grouped by medical category
    
    Returns:
        Dictionary with entity types as keys
    """
    entities = _ner_service.extract_entities(text)
    
    grouped: Dict[str, List[Dict]] = {}
    for entity in entities:
        if entity.label not in grouped:
            grouped[entity.label] = []
        grouped[entity.label].append(entity.to_dict())
    
    return grouped
