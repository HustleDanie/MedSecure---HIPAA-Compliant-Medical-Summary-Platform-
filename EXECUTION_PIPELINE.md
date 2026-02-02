# MedSecure - Complete Execution Pipeline Guide

This document provides the full execution flow to build, test, and deploy the MedSecure HIPAA-compliant medical summary platform.

---

## Phase 1: Local Development Setup

### 1.1 Environment Configuration
- [ ] Copy `.env.example` to `.env`
- [ ] Configure MongoDB URI (local or remote)
- [ ] Set RBAC user emails in `.env`
- [ ] Replace `ENCRYPTION_KEY` with base64-encoded key

```bash
# Generate encryption key
python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
```

### 1.2 Dependency Installation
```bash
pip install -r requirements.txt
```

### 1.3 MongoDB Setup (Local)
```bash
# Option A: Docker Compose
docker-compose up -d mongo

# Option B: Local MongoDB
mongod --dbpath ./data/db
```

---

## Phase 2: Core Pipeline Development

### 2.1 PII Masking Engine
- **File:** `app/services/pii_masking.py`
- **Features:** Regex-based SSN, phone, email masking
- **Integration:** Called first in pipeline
- **Test:** `tests/test_masking.py`

### 2.2 Named Entity Recognition (NER)
- **File:** `app/services/ner.py`
- **Current:** spaCy blank model (placeholder)
- **Production:** Integrate BERT-based medical NER
- **Models to explore:**
  - `"en_core_med7-0.0.1"` (medical spaCy model)
  - HuggingFace `"gpt2-medium"` with BERT tokenizer

### 2.3 Fine-tuned LLM Summarizer
- **File:** `app/services/summarizer.py`
- **Current:** Naive truncation (placeholder)
- **Production:** Wire in PEFT/LoRA fine-tuned Llama-3
- **Steps:**
  1. Download Llama-3 base model from HuggingFace
  2. Run `app/ml/finetune.py` with medical datasets (MMLU medical subset)
  3. Save adapter weights to `models/llama3-medsecure`
  4. Load in `summarizer.py` using PEFT

```python
from peft import AutoPeftModelForCausalLM
model = AutoPeftModelForCausalLM.from_pretrained(
    settings.llm_model_path,
    device_map="auto"
)
```

### 2.4 Verification Agent
- **File:** `app/services/verification.py`
- **Current:** Token overlap heuristic
- **Production:** Semantic similarity check + hallucination detection
- **Implementation:**
  - Use SentenceTransformer embeddings
  - Cosine similarity threshold: 0.75
  - Flag summaries with < 70% coverage of key entities

### 2.5 Storage Layer
- **File:** `app/services/storage.py`
- **Database:** MongoDB with indexed `_id` and user fields
- **Encryption:** Implement AES-256 for masked_text at rest
- **Audit logging:** Log all read/write operations

---

## Phase 3: API & RBAC

### 3.1 Endpoints
- **File:** `app/api/routes.py`
- **Implemented:** `POST /api/v1/summaries`, `GET /api/v1/summaries/{id}`
- **RBAC:** Decorators in `app/core/security.py`
  - **Admin:** Can manage fine-tuning jobs
  - **Editor:** Can submit documents and initiate summaries
  - **Viewer:** Can only read summaries

### 3.2 Request/Response Schemas
- **File:** `app/schemas/models.py`
- **SummaryRequest:** `document_id` (optional), `text`
- **SummaryResponse:** `summary_id`, `masked_text`, `summary`, `verified`, `entities`

### 3.3 Logging & Observability
- **Decorator:** `@log_call` in `app/core/logging.py`
- **Logger:** Loguru (structured, async-safe)
- **Integration:** All service functions decorated for tracing

---

## Phase 4: ML/Training Pipeline

### 4.1 Fine-tuning Setup
- **File:** `app/ml/finetune.py`
- **Framework:** HuggingFace Transformers + PEFT (LoRA)
- **Dataset:** MMLU medical subset or custom medical corpus
- **Config:**
  - Base model: `meta-llama/Llama-2-7b-hf` or `meta-llama/Llama-3-8b`
  - LoRA rank: 8
  - LoRA alpha: 16
  - Learning rate: 2e-4
  - Batch size: 4 (gradient accumulation: 4)

### 4.2 Evaluation
- **File:** `app/ml/evaluation.py`
- **Metrics:**
  - ROUGE (summary quality)
  - Entity F1 (NER accuracy)
  - Verification success rate
  - Hallucination detection rate

### 4.3 Azure ML Integration (Optional)
- **Infra:** `infra/README.md`
- **Steps:**
  1. Upload training script to Azure ML
  2. Register datasets (MMLU medical)
  3. Submit training job with compute target
  4. Monitor via Azure portal
  5. Register model to model registry
  6. Deploy to managed endpoint

---

## Phase 5: CI/CD & Security

### 5.1 Security Scanning
```bash
# Bandit: static security analysis
bandit -r app

# pip-audit: dependency vulnerabilities
pip-audit -r requirements.txt

# SAST (GitHub Actions)
# Configured in .github/workflows/ci.yml
```

### 5.2 Testing
```bash
# Run all tests
pytest -v tests/

# Coverage report
pytest --cov=app tests/

# Focus on masking
pytest tests/test_masking.py -v
```

### 5.3 GitHub Actions CI Pipeline
- **File:** `.github/workflows/ci.yml`
- **Triggers:** Push, pull_request
- **Steps:**
  1. Checkout code
  2. Setup Python 3.11
  3. Install dependencies
  4. Run Bandit (security)
  5. Run pip-audit (SCA)
  6. Run pytest
  7. Build Docker image (optional)

---

## Phase 6: Local Execution

### 6.1 Start MongoDB
```bash
docker-compose up -d mongo
```

### 6.2 Run API Server
**Option A: VS Code Task**
- Press `Ctrl+Shift+B` → Select "Run MedSecure API"

**Option B: Direct command**
```bash
uvicorn app.main:app --reload --port 8000
```

### 6.3 API is live at `http://localhost:8000`
- Interactive docs: `http://localhost:8000/docs`

---

## Phase 7: Test the Pipeline

### 7.1 Create a Summary (Requires Editor Role)
```bash
curl -X POST http://localhost:8000/api/v1/summaries \
  -H "Content-Type: application/json" \
  -H "X-User: editor@example.com" \
  -d '{
    "text": "Patient John Doe (SSN: 123-45-6789) has diabetes. Contact: john@example.com (555) 123-4567."
  }'
```

### 7.2 Fetch Summary (Viewer Role)
```bash
curl http://localhost:8000/api/v1/summaries/{summary_id} \
  -H "X-User: viewer@example.com"
```

---

## Phase 8: Docker Deployment

### 8.1 Build Docker Image
```bash
docker build -t medsecure:latest .
```

### 8.2 Run Container
```bash
docker run -p 8000:8000 \
  -e MONGO_URI=mongodb://mongo:27017 \
  -e ENCRYPTION_KEY=<BASE64_KEY> \
  medsecure:latest
```

### 8.3 Docker Compose (Full Stack)
```bash
docker-compose up
```

---

## Phase 9: Production Considerations

### 9.1 Security Hardening
- [ ] Enable MongoDB authentication
- [ ] Use TLS for all connections
- [ ] Implement rate limiting on API
- [ ] Add request signing (HMAC)
- [ ] Rotate encryption keys regularly

### 9.2 Scalability
- [ ] Load balancer in front of API instances
- [ ] MongoDB sharding for large datasets
- [ ] Redis caching for frequent summaries
- [ ] Async task queue (Celery) for long-running summarization

### 9.3 Monitoring & Logging
- [ ] ELK stack or Azure Monitor integration
- [ ] Trace all PII masking operations
- [ ] Alert on verification failures
- [ ] Audit log for compliance

### 9.4 Compliance (HIPAA)
- [ ] Encryption at rest (AES-256)
- [ ] Encryption in transit (TLS 1.3)
- [ ] Access logs (RBAC + timestamps)
- [ ] Data retention policies
- [ ] Business associate agreement with vendors

---

## Phase 10: Portfolio Enhancement

### 10.1 Documentation
- [ ] API documentation (Swagger/OpenAPI)
- [ ] Architecture diagram
- [ ] Deployment guide
- [ ] Security whitepaper

### 10.2 Blog Post / Write-up
- Explain problem: HIPAA compliance + summarization
- Show technical decisions (why Llama-3, why LoRA, why MongoDB)
- Demonstrate NER + verification workflow
- Discuss lessons learned

### 10.3 GitHub Repository
- [ ] Add badges (CI, coverage, license)
- [ ] Create CONTRIBUTING.md
- [ ] Add examples/ folder with notebooks
- [ ] Include performance benchmarks

---

## Quick Command Reference

```bash
# Setup
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt

# Development
uvicorn app.main:app --reload
pytest -v tests/
bandit -r app

# Docker
docker-compose up -d
docker-compose logs -f api

# Testing Pipeline
curl -X POST http://localhost:8000/api/v1/summaries \
  -H "X-User: editor@example.com" \
  -d '{"text":"Patient data..."}'
```

---

## Next Steps (After This Setup)

1. **Integrate BERT-based NER** → Replace spaCy blank with medical NER model
2. **Wire Llama-3 Fine-tuning** → Set up Azure ML or local training
3. **Add Verification Heuristics** → Implement semantic similarity checks
4. **Deploy to Azure** → Container Registry + App Service
5. **Add Integration Tests** → End-to-end pipeline validation
6. **Create Deployment Guide** → For portfolio README

---

**Status:** ✅ Project scaffolded and ready for Phase 1-2 development.
