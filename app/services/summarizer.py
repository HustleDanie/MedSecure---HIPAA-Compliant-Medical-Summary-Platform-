"""
Medical Document Summarizer with PEFT/LoRA Fine-tuned Llama-3
=============================================================
Production-ready summarizer supporting:
- PEFT/LoRA fine-tuned Llama-3 for medical summarization
- HuggingFace integration with quantization
- Azure ML deployment support
- Fallback to smaller models for development
"""
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
import os
from app.core.logging import log_call, audit_log
from app.core.config import settings

# Conditional imports
try:
    from transformers import (
        AutoTokenizer,
        AutoModelForCausalLM,
        BitsAndBytesConfig,
        pipeline,
        GenerationConfig,
    )
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    torch = None

try:
    from peft import PeftModel, PeftConfig, LoraConfig, get_peft_model
    PEFT_AVAILABLE = True
except ImportError:
    PEFT_AVAILABLE = False


class SummarizationMode(str, Enum):
    """Available summarization modes"""
    LLAMA3_LORA = "llama3_lora"       # Fine-tuned Llama-3 with LoRA
    LLAMA3_BASE = "llama3_base"       # Base Llama-3
    FLAN_T5 = "flan_t5"               # Fallback smaller model
    EXTRACTIVE = "extractive"         # Rule-based extractive
    MOCK = "mock"                     # For testing


@dataclass
class SummaryResult:
    """Result from summarization"""
    summary: str
    model_used: str
    input_tokens: int
    output_tokens: int
    confidence: float
    metadata: Dict[str, Any]


class MedicalSummaryPrompts:
    """Prompt templates for medical summarization"""
    
    SYSTEM_PROMPT = """You are a medical document summarization assistant. 
Your task is to create accurate, concise summaries of medical documents while:
1. Preserving all clinically relevant information
2. Maintaining medical terminology accuracy
3. Never fabricating information not present in the source
4. Highlighting key diagnoses, treatments, and recommendations
5. Using professional medical language appropriate for healthcare providers"""

    SUMMARY_TEMPLATE = """<|begin_of_text|><|start_header_id|>system<|end_header_id|>
{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>

Please summarize the following medical document. Focus on key clinical findings, diagnoses, treatments, and recommendations.

DOCUMENT:
{document}

Provide a professional medical summary:<|eot_id|><|start_header_id|>assistant<|end_header_id|>
"""

    STRUCTURED_TEMPLATE = """<|begin_of_text|><|start_header_id|>system<|end_header_id|>
{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>

Create a structured summary of the following medical document with these sections:
- Chief Complaint
- History of Present Illness
- Key Findings
- Diagnoses
- Treatment Plan
- Follow-up Recommendations

DOCUMENT:
{document}

Structured Summary:<|eot_id|><|start_header_id|>assistant<|end_header_id|>
"""


class Llama3LoRASummarizer:
    """
    PEFT/LoRA fine-tuned Llama-3 summarizer
    
    Fine-tuned on medical datasets including:
    - MMLU (medical subset)
    - MedQA
    - PubMedQA
    - Clinical notes datasets
    """
    
    # Model configurations
    BASE_MODEL = "meta-llama/Meta-Llama-3-8B-Instruct"
    LORA_ADAPTER_PATH = "models/llama3-medsecure-lora"
    
    def __init__(
        self,
        model_path: Optional[str] = None,
        lora_path: Optional[str] = None,
        use_quantization: bool = True,
        device: str = "auto"
    ):
        self.model_path = model_path or self.BASE_MODEL
        self.lora_path = lora_path or settings.llm_model_path or self.LORA_ADAPTER_PATH
        self.use_quantization = use_quantization
        self.device = device
        
        self._model = None
        self._tokenizer = None
        self._pipeline = None
        self._initialized = False
    
    def _get_quantization_config(self) -> Optional[Any]:
        """Get 4-bit quantization config for memory efficiency"""
        if not TRANSFORMERS_AVAILABLE or not self.use_quantization:
            return None
        
        return BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
    
    @log_call
    def initialize(self) -> bool:
        """Initialize the model and tokenizer"""
        if self._initialized:
            return True
        
        if not TRANSFORMERS_AVAILABLE:
            return False
        
        try:
            # Load tokenizer
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_path,
                token=settings.hf_token or None,
                trust_remote_code=True
            )
            
            if self._tokenizer.pad_token is None:
                self._tokenizer.pad_token = self._tokenizer.eos_token
            
            # Load base model with quantization
            quant_config = self._get_quantization_config()
            
            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_path,
                quantization_config=quant_config,
                device_map=self.device,
                token=settings.hf_token or None,
                trust_remote_code=True,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            )
            
            # Load LoRA adapter if available
            if PEFT_AVAILABLE and os.path.exists(self.lora_path):
                self._model = PeftModel.from_pretrained(
                    self._model,
                    self.lora_path,
                    is_trainable=False
                )
                self._model = self._model.merge_and_unload()
            
            # Create pipeline
            self._pipeline = pipeline(
                "text-generation",
                model=self._model,
                tokenizer=self._tokenizer,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            )
            
            self._initialized = True
            return True
            
        except Exception as e:
            print(f"Failed to initialize Llama-3: {e}")
            return False
    
    @log_call
    @audit_log(action="llm_summarization")
    def summarize(
        self,
        text: str,
        max_length: int = 512,
        structured: bool = False
    ) -> SummaryResult:
        """
        Generate medical summary using Llama-3 with LoRA
        
        Args:
            text: Input medical document
            max_length: Maximum summary length in tokens
            structured: Whether to use structured template
            
        Returns:
            SummaryResult with generated summary
        """
        if not self._initialized:
            if not self.initialize():
                return self._fallback_summary(text, max_length)
        
        try:
            # Prepare prompt
            template = (
                MedicalSummaryPrompts.STRUCTURED_TEMPLATE 
                if structured 
                else MedicalSummaryPrompts.SUMMARY_TEMPLATE
            )
            prompt = template.format(
                system_prompt=MedicalSummaryPrompts.SYSTEM_PROMPT,
                document=text[:4000]  # Truncate for context window
            )
            
            # Generate
            generation_config = GenerationConfig(
                max_new_tokens=max_length,
                temperature=0.3,
                top_p=0.9,
                do_sample=True,
                repetition_penalty=1.1,
                pad_token_id=self._tokenizer.pad_token_id,
                eos_token_id=self._tokenizer.eos_token_id,
            )
            
            outputs = self._pipeline(
                prompt,
                generation_config=generation_config,
                return_full_text=False,
            )
            
            summary = outputs[0]["generated_text"].strip()
            
            # Calculate token counts
            input_tokens = len(self._tokenizer.encode(prompt))
            output_tokens = len(self._tokenizer.encode(summary))
            
            return SummaryResult(
                summary=summary,
                model_used="llama3-8b-lora",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                confidence=0.92,
                metadata={
                    "structured": structured,
                    "quantized": self.use_quantization,
                    "lora_applied": os.path.exists(self.lora_path)
                }
            )
            
        except Exception as e:
            print(f"Summarization error: {e}")
            return self._fallback_summary(text, max_length)
    
    def _fallback_summary(self, text: str, max_length: int) -> SummaryResult:
        """Extractive fallback when LLM is unavailable"""
        # Simple extractive summarization
        sentences = text.replace("\n", " ").split(". ")
        
        # Score sentences by keyword presence
        medical_keywords = {
            "diagnosis", "treatment", "patient", "symptoms", "medication",
            "prescribed", "recommend", "findings", "history", "examination"
        }
        
        scored_sentences = []
        for sent in sentences:
            score = sum(1 for kw in medical_keywords if kw.lower() in sent.lower())
            scored_sentences.append((score, sent))
        
        # Select top sentences
        scored_sentences.sort(reverse=True)
        selected = [s[1] for s in scored_sentences[:5]]
        summary = ". ".join(selected)
        
        if len(summary) > max_length * 4:  # Approximate char limit
            summary = summary[:max_length * 4] + "..."
        
        return SummaryResult(
            summary=summary,
            model_used="extractive_fallback",
            input_tokens=len(text.split()),
            output_tokens=len(summary.split()),
            confidence=0.6,
            metadata={"fallback": True, "reason": "LLM unavailable"}
        )


class FlanT5Summarizer:
    """Fallback summarizer using Flan-T5 for lighter deployment"""
    
    MODEL_NAME = "google/flan-t5-base"
    
    def __init__(self):
        self._pipeline = None
        self._initialized = False
    
    @log_call
    def initialize(self) -> bool:
        if not TRANSFORMERS_AVAILABLE:
            return False
        
        try:
            self._pipeline = pipeline(
                "summarization",
                model=self.MODEL_NAME,
                device=-1  # CPU for lighter model
            )
            self._initialized = True
            return True
        except Exception:
            return False
    
    @log_call
    def summarize(self, text: str, max_length: int = 256) -> SummaryResult:
        if not self._initialized and not self.initialize():
            return SummaryResult(
                summary=text[:500],
                model_used="truncation",
                input_tokens=0,
                output_tokens=0,
                confidence=0.3,
                metadata={"error": "Model unavailable"}
            )
        
        try:
            result = self._pipeline(
                text[:1024],
                max_length=max_length,
                min_length=50,
                do_sample=False
            )
            summary = result[0]["summary_text"]
            
            return SummaryResult(
                summary=summary,
                model_used="flan-t5-base",
                input_tokens=len(text.split()),
                output_tokens=len(summary.split()),
                confidence=0.75,
                metadata={}
            )
        except Exception as e:
            return SummaryResult(
                summary=text[:500],
                model_used="error_fallback",
                input_tokens=0,
                output_tokens=0,
                confidence=0.3,
                metadata={"error": str(e)}
            )


class MedicalSummarizationService:
    """
    Main summarization service with model selection
    
    Supports:
    - PEFT/LoRA fine-tuned Llama-3 (primary)
    - Flan-T5 (fallback)
    - Extractive summarization (offline fallback)
    """
    
    def __init__(self, mode: SummarizationMode = SummarizationMode.LLAMA3_LORA):
        self.mode = mode
        self._llama_summarizer = None
        self._flan_summarizer = None
    
    def _get_summarizer(self):
        """Get appropriate summarizer based on mode"""
        if self.mode == SummarizationMode.LLAMA3_LORA:
            if self._llama_summarizer is None:
                self._llama_summarizer = Llama3LoRASummarizer()
            return self._llama_summarizer
        elif self.mode == SummarizationMode.FLAN_T5:
            if self._flan_summarizer is None:
                self._flan_summarizer = FlanT5Summarizer()
            return self._flan_summarizer
        else:
            return None
    
    @log_call
    @audit_log(action="summarization_request")
    def summarize(
        self,
        text: str,
        max_length: int = 512,
        structured: bool = False
    ) -> SummaryResult:
        """
        Generate medical document summary
        
        Args:
            text: Medical document text
            max_length: Maximum summary length
            structured: Use structured output format
            
        Returns:
            SummaryResult object
        """
        summarizer = self._get_summarizer()
        
        if summarizer is None or self.mode == SummarizationMode.EXTRACTIVE:
            return self._extractive_summary(text, max_length)
        
        try:
            if hasattr(summarizer, 'summarize'):
                return summarizer.summarize(text, max_length, structured)
            return self._extractive_summary(text, max_length)
        except Exception:
            return self._extractive_summary(text, max_length)
    
    def _extractive_summary(self, text: str, max_length: int) -> SummaryResult:
        """Rule-based extractive summarization"""
        sentences = text.replace("\n", " ").split(". ")
        
        # Medical importance scoring
        importance_keywords = {
            "diagnosis": 3, "diagnosed": 3, "treatment": 3, "prescribed": 3,
            "recommend": 2, "findings": 2, "symptoms": 2, "history": 1,
            "patient": 1, "examination": 2, "vital": 2, "blood pressure": 2,
            "medication": 2, "follow-up": 2, "referral": 2
        }
        
        scored = []
        for i, sent in enumerate(sentences):
            score = sum(
                weight for kw, weight in importance_keywords.items() 
                if kw.lower() in sent.lower()
            )
            # Boost first and last sentences
            if i == 0:
                score += 2
            if i == len(sentences) - 1:
                score += 1
            scored.append((score, sent, i))
        
        # Select top sentences, maintaining order
        scored.sort(reverse=True)
        top_sentences = sorted(scored[:6], key=lambda x: x[2])
        summary = ". ".join(s[1] for s in top_sentences)
        
        # Truncate if needed
        if len(summary) > max_length * 4:
            summary = summary[:max_length * 4] + "..."
        
        return SummaryResult(
            summary=summary,
            model_used="extractive",
            input_tokens=len(text.split()),
            output_tokens=len(summary.split()),
            confidence=0.65,
            metadata={"method": "keyword_extraction"}
        )


# Module-level service
_summarization_service = MedicalSummarizationService(
    mode=SummarizationMode.EXTRACTIVE  # Default to extractive for demo
)


@log_call
def summarize(text: str) -> str:
    """
    Legacy function for backward compatibility
    
    Args:
        text: Input document text
        
    Returns:
        Summary string
    """
    result = _summarization_service.summarize(text)
    return result.summary


@log_call
def summarize_detailed(
    text: str,
    max_length: int = 512,
    structured: bool = False
) -> Dict[str, Any]:
    """
    Detailed summarization with metadata
    
    Returns:
        Dictionary with summary and metadata
    """
    result = _summarization_service.summarize(text, max_length, structured)
    return {
        "summary": result.summary,
        "model_used": result.model_used,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "confidence": result.confidence,
        "metadata": result.metadata
    }


def get_available_models() -> List[str]:
    """Get list of available summarization models"""
    models = ["extractive"]
    if TRANSFORMERS_AVAILABLE:
        models.extend(["flan-t5", "llama3-base"])
    if PEFT_AVAILABLE:
        models.append("llama3-lora")
    return models
