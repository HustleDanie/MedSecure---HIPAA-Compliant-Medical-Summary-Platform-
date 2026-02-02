# MedSecure Development Notes

## Architecture Overview

```
┌─────────────────┐
│ Document Upload │
└────────┬────────┘
         │
         ▼
┌──────────────────────┐
│  PII Masking Engine  │ (regex + NER)
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ Medical NER Service  │ (spaCy/BERT)
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ LLM Summarizer       │ (Llama-3 LoRA)
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ Verification Agent   │ (Hallucination check)
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ MongoDB Storage      │ (Encrypted)
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ RBAC-Guarded Retrieval│
└──────────────────────┘
```

## Key Design Decisions

### 1. Why Llama-3 (not GPT-4)?
- Open-source & fine-tunable
- PEFT/LoRA support for efficient training
- Can run locally with VRAM optimization
- No API dependency (cost-effective)

### 2. Why PEFT/LoRA?
- 90% parameter reduction vs full fine-tuning
- 10-100x faster training
- Can fit on consumer GPUs
- Easy to experiment with multiple adapters

### 3. Why MongoDB?
- Flexible schema for medical records
- Built-in BSON encryption support
- Horizontal scalability via sharding
- HIPAA-compliant backup tools available

### 4. Why Decorators for Logging?
- Transparent instrumentation
- Centralized observability
- Easy to add/remove without refactoring
- Clean separation of concerns

### 5. Why spaCy + BERT?
- spaCy: Fast, production-ready NER
- BERT: Context-aware medical entity recognition
- Can be stacked for better accuracy
- Both have medical models available

## Development Workflow

1. **Feature Branch:** `git checkout -b feat/enhancement-name`
2. **Write Tests:** `tests/test_*.py`
3. **Implement:** Core service files
4. **Validate:** `pytest -v tests/`
5. **Security Check:** `bandit -r app && pip-audit`
6. **Submit PR:** GitHub workflow auto-runs
7. **Merge:** After review

## Common Tasks

### Add New API Endpoint
1. Define schema in `app/schemas/models.py`
2. Add route in `app/api/routes.py`
3. Implement service in `app/services/`
4. Add RBAC decorator
5. Write test in `tests/test_*.py`

### Integrate New NER Model
1. Update `app/services/ner.py`
2. Add model loading logic
3. Test entity extraction
4. Update evaluation metrics in `app/ml/evaluation.py`

### Fine-tune New LLM
1. Prepare dataset in `app/ml/training_data.py`
2. Configure PEFT in `app/ml/finetune.py`
3. Run locally: `python -m app.ml.finetune`
4. Validate results in `app/ml/evaluation.py`
5. Update `app/services/summarizer.py` to load new model

### Deploy to Azure
1. Build image: `docker build -t medsecure:v1 .`
2. Push to ACR: `az acr build --registry <name> -t medsecure:v1 .`
3. Deploy: `az containerapp create --name medsecure --resource-group <rg> --image medsecure:v1`

## Testing Checklist

- [ ] Unit tests for each service
- [ ] Integration test for full pipeline
- [ ] Security scan passes (Bandit + pip-audit)
- [ ] Docker build succeeds
- [ ] API responds to requests
- [ ] RBAC enforcement works
- [ ] PII masking verified
- [ ] Entities extracted correctly
- [ ] Summary generated
- [ ] Verification passes

## Performance Targets

| Component | Target | Current |
|-----------|--------|---------|
| PII Masking | <10ms | TBD |
| NER Extraction | <100ms | TBD |
| Summarization | <2s | TBD |
| Verification | <500ms | TBD |
| API Response | <3s e2e | TBD |

## Security Checklist

- [ ] All inputs validated (Pydantic)
- [ ] All outputs sanitized
- [ ] RBAC enforced on all endpoints
- [ ] Encryption at rest (MongoDB)
- [ ] Encryption in transit (TLS)
- [ ] No hardcoded secrets (.env)
- [ ] SQL injection immune (MongoDB)
- [ ] XSS protection (JSON response)
- [ ] Rate limiting configured
- [ ] Audit logging enabled

## HIPAA Compliance Checklist

- [ ] PII masking comprehensive
- [ ] Access control documented
- [ ] Audit trails maintained
- [ ] Encryption configured
- [ ] Data retention policy defined
- [ ] Breach response plan ready
- [ ] Business associate agreements reviewed
- [ ] Security training documented

## Future Enhancements

1. **Multi-Model Ensemble:** Combine BERT + Llama-3 for better accuracy
2. **Real-time Streaming:** WebSocket support for live summarization
3. **User Interface:** Web dashboard for document management
4. **Advanced Analytics:** Summary quality metrics + trending
5. **Model Versioning:** Track and compare model performance over time
6. **Federated Learning:** Privacy-preserving model training
7. **Multi-language Support:** Handle non-English medical documents
8. **GraphQL API:** Alternative to REST for flexible queries

## Useful Commands

```bash
# Setup
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt

# Development
uvicorn app.main:app --reload --port 8000
pytest -v tests/ --cov=app

# Security
bandit -r app -f json > security-report.json
pip-audit -r requirements.txt

# Docker
docker build -t medsecure:local .
docker run -p 8000:8000 medsecure:local

# Database
mongosh  # MongoDB CLI
db.summaries.find()  # Query summaries

# Code Quality
pylint app/
black app/  # Auto-format
isort app/  # Sort imports
```

## Resources & References

**Papers:**
- PEFT/LoRA: https://arxiv.org/abs/2106.09685
- Named Entity Recognition in Healthcare: https://aclanthology.org/2020.emnlp-main.579/
- Hallucination Detection: https://arxiv.org/abs/2107.09647

**Models:**
- Llama-3: https://huggingface.co/meta-llama
- BioBERT: https://huggingface.co/dmis-lab/biobert-base-cased-v1.2
- SciBERT: https://huggingface.co/allenai/scibert-scivocab-uncased

**Frameworks:**
- PEFT: https://github.com/huggingface/peft
- spaCy: https://spacy.io/
- FastAPI: https://fastapi.tiangolo.com/

## Contact / Support

For questions or issues:
1. Check `EXECUTION_PIPELINE.md` for phase-specific guidance
2. Review relevant service code comments
3. Run `python quickstart.py` to validate setup
4. Check GitHub Actions logs for CI/CD issues

---

**Last Updated:** February 2026
**Status:** Ready for Phase 1-2 development
