#!/usr/bin/env python
"""
Quick-start script to validate MedSecure setup and run the pipeline locally.
Usage: python quickstart.py
"""

import sys
import subprocess
import os

def check_env():
    """Verify environment setup."""
    print("✓ Checking environment...")
    required = ["fastapi", "pymongo", "spacy", "transformers", "peft"]
    for pkg in required:
        try:
            __import__(pkg)
            print(f"  ✓ {pkg}")
        except ImportError:
            print(f"  ✗ {pkg} (run: pip install -r requirements.txt)")
            return False
    return True

def check_mongodb():
    """Check if MongoDB is running."""
    print("\n✓ Checking MongoDB...")
    try:
        from pymongo import MongoClient
        client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=2000)
        client.server_info()
        print("  ✓ MongoDB is running")
        return True
    except Exception as e:
        print(f"  ✗ MongoDB not available: {e}")
        print("    Start: docker-compose up -d mongo")
        return False

def test_pipeline():
    """Run a quick pipeline test."""
    print("\n✓ Testing pipeline...")
    try:
        from app.services.pii_masking import mask_pii
        from app.services.ner import extract_entities
        from app.services.summarizer import summarize
        from app.services.verification import verify_summary

        test_text = "Patient John Doe (SSN: 123-45-6789) has diabetes. Contact: john@example.com"
        masked = mask_pii(test_text)
        print(f"  ✓ Masked: {masked[:50]}...")
        
        entities = extract_entities(masked)
        print(f"  ✓ Entities: {len(entities)} found")
        
        summary = summarize(masked)
        print(f"  ✓ Summary: {summary[:50]}...")
        
        verified = verify_summary(masked, summary)
        print(f"  ✓ Verified: {verified}")
        
        return True
    except Exception as e:
        print(f"  ✗ Pipeline error: {e}")
        return False

def start_api():
    """Start the API server."""
    print("\n✓ Starting API server...")
    print("  Launch: uvicorn app.main:app --reload --port 8000")
    print("  Docs:   http://localhost:8000/docs")
    try:
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "app.main:app", "--reload", "--port", "8000"
        ])
    except KeyboardInterrupt:
        print("\n✗ Server stopped")

if __name__ == "__main__":
    print("=" * 60)
    print("MedSecure Quick-Start")
    print("=" * 60)
    
    if not check_env():
        sys.exit(1)
    
    if not check_mongodb():
        print("\n⚠ Note: MongoDB not available. Continue anyway? (y/n)")
        if input().strip().lower() != 'y':
            sys.exit(1)
    
    if not test_pipeline():
        print("\n⚠ Pipeline test failed. Review errors above.")
        sys.exit(1)
    
    print("\n✓ All checks passed!")
    print("\nNext: Start the API server? (y/n)")
    if input().strip().lower() == 'y':
        start_api()
