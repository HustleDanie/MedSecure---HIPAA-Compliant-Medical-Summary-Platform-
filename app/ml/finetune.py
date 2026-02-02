"""
PEFT/LoRA Fine-tuning Pipeline for Medical Summarization
=========================================================
Fine-tunes Llama-3 on medical datasets using PEFT/LoRA for efficient training.

Supported datasets:
- MMLU (medical subset)
- MedQA
- PubMedQA
- Clinical Notes (custom)

This module can be executed standalone or integrated with Azure ML.
"""
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from pathlib import Path
import os

# Conditional imports
try:
    import torch
    from torch.utils.data import Dataset, DataLoader
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    from transformers import (
        AutoTokenizer,
        AutoModelForCausalLM,
        TrainingArguments,
        Trainer,
        DataCollatorForLanguageModeling,
        BitsAndBytesConfig,
    )
    from datasets import load_dataset
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

try:
    from peft import (
        LoraConfig,
        get_peft_model,
        prepare_model_for_kbit_training,
        TaskType,
    )
    PEFT_AVAILABLE = True
except ImportError:
    PEFT_AVAILABLE = False


@dataclass
class LoRAConfig:
    """Configuration for LoRA fine-tuning"""
    r: int = 16                    # LoRA rank
    lora_alpha: int = 32           # LoRA alpha scaling
    lora_dropout: float = 0.05     # Dropout probability
    bias: str = "none"             # Bias training: none, all, lora_only
    task_type: str = "CAUSAL_LM"   # Task type for PEFT
    target_modules: List[str] = field(default_factory=lambda: [
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj"
    ])


@dataclass
class TrainingConfig:
    """Configuration for training"""
    output_dir: str = "./models/llama3-medsecure-lora"
    num_train_epochs: int = 3
    per_device_train_batch_size: int = 4
    per_device_eval_batch_size: int = 4
    gradient_accumulation_steps: int = 4
    learning_rate: float = 2e-4
    weight_decay: float = 0.01
    warmup_ratio: float = 0.03
    lr_scheduler_type: str = "cosine"
    logging_steps: int = 10
    save_steps: int = 100
    eval_steps: int = 100
    save_total_limit: int = 3
    fp16: bool = True
    bf16: bool = False
    max_grad_norm: float = 0.3
    optim: str = "paged_adamw_32bit"
    report_to: str = "none"


class MedicalDatasetProcessor:
    """
    Processes medical datasets for fine-tuning
    
    Supports:
    - MMLU medical subsets
    - MedQA
    - PubMedQA
    - Custom clinical notes
    """
    
    MEDICAL_PROMPT_TEMPLATE = """<|begin_of_text|><|start_header_id|>system<|end_header_id|>
You are a medical professional assistant specializing in clinical documentation summarization.<|eot_id|><|start_header_id|>user<|end_header_id|>

Summarize the following medical document accurately and concisely:

{document}<|eot_id|><|start_header_id|>assistant<|end_header_id|>

{summary}<|eot_id|>"""

    def __init__(self, tokenizer, max_length: int = 2048):
        self.tokenizer = tokenizer
        self.max_length = max_length
    
    def load_mmlu_medical(self) -> Any:
        """Load MMLU medical subsets"""
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError("transformers required")
        
        medical_subjects = [
            "anatomy",
            "clinical_knowledge", 
            "college_medicine",
            "medical_genetics",
            "professional_medicine",
        ]
        
        datasets = []
        for subject in medical_subjects:
            try:
                ds = load_dataset("cais/mmlu", subject, split="test")
                datasets.append(ds)
            except Exception:
                continue
        
        return datasets
    
    def load_medqa(self) -> Any:
        """Load MedQA dataset"""
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError("transformers required")
        
        try:
            return load_dataset("bigbio/med_qa", split="train")
        except Exception:
            return None
    
    def load_pubmedqa(self) -> Any:
        """Load PubMedQA dataset"""
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError("transformers required")
        
        try:
            return load_dataset("pubmed_qa", "pqa_labeled", split="train")
        except Exception:
            return None
    
    def format_for_training(self, document: str, summary: str) -> str:
        """Format a document-summary pair for training"""
        return self.MEDICAL_PROMPT_TEMPLATE.format(
            document=document,
            summary=summary
        )
    
    def tokenize_example(self, example: Dict[str, str]) -> Dict[str, Any]:
        """Tokenize a single example"""
        text = self.format_for_training(
            example.get("document", example.get("text", "")),
            example.get("summary", example.get("answer", ""))
        )
        
        tokenized = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_length,
            padding="max_length",
            return_tensors="pt"
        )
        
        return {
            "input_ids": tokenized["input_ids"].squeeze(),
            "attention_mask": tokenized["attention_mask"].squeeze(),
            "labels": tokenized["input_ids"].squeeze()
        }


class Llama3MedicalFineTuner:
    """
    PEFT/LoRA Fine-tuner for Llama-3 on Medical Datasets
    
    Features:
    - 4-bit quantization for memory efficiency
    - LoRA adapters for parameter-efficient training
    - Support for multiple medical datasets
    - Azure ML integration ready
    """
    
    BASE_MODEL = "meta-llama/Meta-Llama-3-8B-Instruct"
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        lora_config: Optional[LoRAConfig] = None,
        training_config: Optional[TrainingConfig] = None,
        hf_token: Optional[str] = None
    ):
        self.model_name = model_name or self.BASE_MODEL
        self.lora_config = lora_config or LoRAConfig()
        self.training_config = training_config or TrainingConfig()
        self.hf_token = hf_token or os.getenv("HF_TOKEN")
        
        self.model = None
        self.tokenizer = None
        self.trainer = None
    
    def _get_quantization_config(self) -> Any:
        """Get 4-bit quantization config"""
        if not TRANSFORMERS_AVAILABLE or not TORCH_AVAILABLE:
            return None
        
        return BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
    
    def _get_lora_config(self) -> Any:
        """Get PEFT LoRA configuration"""
        if not PEFT_AVAILABLE:
            return None
        
        return LoraConfig(
            r=self.lora_config.r,
            lora_alpha=self.lora_config.lora_alpha,
            lora_dropout=self.lora_config.lora_dropout,
            bias=self.lora_config.bias,
            task_type=TaskType.CAUSAL_LM,
            target_modules=self.lora_config.target_modules,
        )
    
    def load_model(self) -> bool:
        """Load and prepare model for fine-tuning"""
        if not all([TRANSFORMERS_AVAILABLE, PEFT_AVAILABLE, TORCH_AVAILABLE]):
            raise ImportError(
                "Required packages not available: transformers, peft, torch"
            )
        
        print(f"Loading model: {self.model_name}")
        
        # Load tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_name,
            token=self.hf_token,
            trust_remote_code=True
        )
        self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "right"
        
        # Load model with quantization
        quant_config = self._get_quantization_config()
        
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            quantization_config=quant_config,
            device_map="auto",
            token=self.hf_token,
            trust_remote_code=True,
        )
        
        # Prepare for k-bit training
        self.model = prepare_model_for_kbit_training(self.model)
        
        # Apply LoRA
        lora_config = self._get_lora_config()
        self.model = get_peft_model(self.model, lora_config)
        
        # Print trainable parameters
        self.model.print_trainable_parameters()
        
        return True
    
    def train(self, train_dataset, eval_dataset=None) -> None:
        """Run fine-tuning"""
        if not self.model or not self.tokenizer:
            self.load_model()
        
        training_args = TrainingArguments(
            output_dir=self.training_config.output_dir,
            num_train_epochs=self.training_config.num_train_epochs,
            per_device_train_batch_size=self.training_config.per_device_train_batch_size,
            per_device_eval_batch_size=self.training_config.per_device_eval_batch_size,
            gradient_accumulation_steps=self.training_config.gradient_accumulation_steps,
            learning_rate=self.training_config.learning_rate,
            weight_decay=self.training_config.weight_decay,
            warmup_ratio=self.training_config.warmup_ratio,
            lr_scheduler_type=self.training_config.lr_scheduler_type,
            logging_steps=self.training_config.logging_steps,
            save_steps=self.training_config.save_steps,
            eval_steps=self.training_config.eval_steps if eval_dataset else None,
            evaluation_strategy="steps" if eval_dataset else "no",
            save_total_limit=self.training_config.save_total_limit,
            fp16=self.training_config.fp16,
            bf16=self.training_config.bf16,
            max_grad_norm=self.training_config.max_grad_norm,
            optim=self.training_config.optim,
            report_to=self.training_config.report_to,
        )
        
        data_collator = DataCollatorForLanguageModeling(
            tokenizer=self.tokenizer,
            mlm=False
        )
        
        self.trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=eval_dataset,
            data_collator=data_collator,
        )
        
        print("Starting fine-tuning...")
        self.trainer.train()
        
        # Save the LoRA adapter
        self.save_adapter()
    
    def save_adapter(self, path: Optional[str] = None) -> None:
        """Save the LoRA adapter"""
        save_path = path or self.training_config.output_dir
        
        if self.model:
            self.model.save_pretrained(save_path)
            print(f"LoRA adapter saved to: {save_path}")
        
        if self.tokenizer:
            self.tokenizer.save_pretrained(save_path)
    
    def push_to_hub(self, repo_name: str) -> None:
        """Push model to HuggingFace Hub"""
        if self.model and self.hf_token:
            self.model.push_to_hub(repo_name, token=self.hf_token)
            self.tokenizer.push_to_hub(repo_name, token=self.hf_token)


def run_finetune(
    model_name: Optional[str] = None,
    output_dir: str = "./models/llama3-medsecure-lora",
    num_epochs: int = 3,
    hf_token: Optional[str] = None
) -> None:
    """
    Run the fine-tuning pipeline
    
    Args:
        model_name: Base model to fine-tune
        output_dir: Directory to save the adapter
        num_epochs: Number of training epochs
        hf_token: HuggingFace API token
    """
    if not all([TRANSFORMERS_AVAILABLE, PEFT_AVAILABLE, TORCH_AVAILABLE]):
        raise ImportError(
            "Fine-tuning requires: transformers, peft, torch, datasets. "
            "Install with: pip install transformers peft torch datasets"
        )
    
    # Configure training
    training_config = TrainingConfig(
        output_dir=output_dir,
        num_train_epochs=num_epochs
    )
    
    # Initialize fine-tuner
    finetuner = Llama3MedicalFineTuner(
        model_name=model_name,
        training_config=training_config,
        hf_token=hf_token
    )
    
    # Load and prepare dataset
    processor = MedicalDatasetProcessor(finetuner.tokenizer)
    
    # Note: In production, load actual medical datasets
    # train_dataset = processor.load_mmlu_medical()
    
    print("Fine-tuning pipeline ready.")
    print("To run training, prepare your medical dataset and call finetuner.train(dataset)")
    
    return finetuner


if __name__ == "__main__":
    # Example usage
    print("MedSecure PEFT/LoRA Fine-tuning Pipeline")
    print("=" * 50)
    
    try:
        finetuner = run_finetune()
        print("\nFine-tuner initialized successfully!")
    except ImportError as e:
        print(f"\nMissing dependencies: {e}")
        print("Install with: pip install transformers peft torch datasets bitsandbytes")
