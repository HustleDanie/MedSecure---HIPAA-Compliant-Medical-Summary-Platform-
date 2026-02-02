from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.schemas.models import SummaryRequest, SummaryResponse
from app.core.security import require_role
from app.services.pipeline import run_pipeline
from app.services.storage import get_summary_by_id
import io

# PDF and DOCX parsing
try:
    from PyPDF2 import PdfReader
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

router = APIRouter()


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF file"""
    if not PDF_AVAILABLE:
        raise HTTPException(status_code=400, detail="PDF support not available. Install PyPDF2.")
    
    try:
        pdf_file = io.BytesIO(file_bytes)
        reader = PdfReader(pdf_file)
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n".join(text_parts)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse PDF: {str(e)}")


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from DOCX file"""
    if not DOCX_AVAILABLE:
        raise HTTPException(status_code=400, detail="DOCX support not available. Install python-docx.")
    
    try:
        doc_file = io.BytesIO(file_bytes)
        doc = Document(doc_file)
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
        return "\n".join(text_parts)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse DOCX: {str(e)}")


@router.post("/upload", response_model=SummaryResponse)
async def upload_and_summarize(
    file: UploadFile = File(...),
    user=Depends(require_role("editor"))
):
    """
    Upload a document (PDF, DOCX, or TXT) and get a summary.
    
    Supported formats:
    - PDF (.pdf)
    - Word Document (.docx)
    - Text file (.txt)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    filename_lower = file.filename.lower()
    file_bytes = await file.read()
    
    # Extract text based on file type
    if filename_lower.endswith('.pdf'):
        text = extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith('.docx'):
        text = extract_text_from_docx(file_bytes)
    elif filename_lower.endswith('.txt'):
        text = file_bytes.decode('utf-8', errors='ignore')
    else:
        raise HTTPException(
            status_code=400, 
            detail="Unsupported file format. Please upload PDF, DOCX, or TXT files."
        )
    
    if not text or len(text.strip()) < 10:
        raise HTTPException(status_code=400, detail="Could not extract text from file or file is empty")
    
    # Process through the pipeline
    payload = SummaryRequest(text=text)
    result = await run_pipeline(payload)
    return result


@router.post("/summaries", response_model=SummaryResponse)
async def create_summary(payload: SummaryRequest, user=Depends(require_role("editor"))):
    result = await run_pipeline(payload)
    return result

@router.get("/summaries/{summary_id}", response_model=SummaryResponse)
async def fetch_summary(summary_id: str, user=Depends(require_role("viewer"))):
    summary = get_summary_by_id(summary_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return summary
