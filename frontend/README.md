# MedSecure Frontend

Modern Next.js frontend for the MedSecure HIPAA-compliant medical summarization platform.

## Features

- 📄 Simple drag-and-drop file upload
- 🔐 Client-side PII masking preview
- 📋 Real-time summary display
- 🏷️ Extracted medical entities visualization
- ✅ Verification status indicator
- 📱 Fully responsive design
- 🎨 Modern UI with Tailwind CSS

## Setup

### 1. Install Dependencies
```bash
cd frontend
npm install
```

### 2. Configure Environment
Copy `.env.local.example` to `.env.local`:
```bash
cp .env.local.example .env.local
```

Edit `.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_USER_EMAIL=editor@example.com
```

### 3. Start Development Server
```bash
npm run dev
```

Visit: http://localhost:3000

## Requirements

- Node.js 16+ and npm
- FastAPI backend running at `http://localhost:8000`
- MongoDB for backend storage

## How It Works

1. **Upload Document** — Select a .txt file with medical patient history
2. **Processing** — Backend applies full pipeline:
   - PII masking
   - Medical entity extraction (NER)
   - Summary generation (LLM)
   - Verification (hallucination detection)
3. **Results** — Display:
   - Masked document (safe to share)
   - Generated summary
   - Extracted entities
   - Verification status

## API Integration

The frontend communicates with FastAPI backend via:
- `POST /api/v1/summaries` — Submit document
- `GET /api/v1/summaries/{id}` — Retrieve results

RBAC is enforced via `X-User` header (configurable in `.env.local`).

## Components

- **Header** — Branding and intro
- **FileUpload** — Document upload interface
- **ResultsDisplay** — Results visualization
- **LoadingSpinner** — Processing indicator

## Development

### Build for Production
```bash
npm run build
npm start
```

### Linting
```bash
npm run lint
```

## Deployment

### Docker
```bash
docker build -t medsecure-frontend .
docker run -p 3000:3000 medsecure-frontend
```

### Vercel (Recommended)
```bash
vercel deploy
```

## Environment Variables

- `NEXT_PUBLIC_API_URL` — Backend API URL (default: `http://localhost:8000`)
- `NEXT_PUBLIC_USER_EMAIL` — User email for RBAC (default: `editor@example.com`)

## Troubleshooting

**"API connection failed"**
- Ensure FastAPI backend is running: `uvicorn app.main:app --reload`
- Check `NEXT_PUBLIC_API_URL` points to correct backend

**"Styling not loading"**
- Clear Next.js cache: `rm -rf .next && npm run dev`
- Ensure Tailwind CSS is configured

**Port 3000 already in use**
```bash
npm run dev -- -p 3001
```

## Features to Add

- User authentication (login/signup)
- Document history tracking
- Batch processing
- Export summaries (PDF/DOCX)
- Dark mode toggle
- Multi-language support
