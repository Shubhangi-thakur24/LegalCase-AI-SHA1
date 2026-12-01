# ⚖️ LegalCase-AI

<p align="center">
  <img src="https://img.shields.io/badge/LegalCase-AI-1F2937?style=for-the-badge&logo=scale&logoColor=D4AF37" alt="LegalCase-AI" />
</p>

<p align="center">
  <b>An explainable, bilingual, multi-agent legal intelligence platform for Indian law.</b>
</p>

<p align="center">
  <a href="https://github.com/Shubhangi-thakur24/LegalCase-AI"><img src="https://img.shields.io/github/stars/Shubhangi-thakur24/LegalCase-AI?style=flat-square&logo=github" alt="GitHub stars" /></a>
  <a href="https://github.com/Shubhangi-thakur24/LegalCase-AI/issues"><img src="https://img.shields.io/github/issues/Shubhangi-thakur24/LegalCase-AI?style=flat-square&logo=github" alt="GitHub issues" /></a>
  <img src="https://img.shields.io/badge/Python-58.1%25-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/TypeScript-36%25-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/License-Not%20Specified-lightgrey?style=flat-square" alt="License" />
</p>

<p align="center">
  Legal research • Case analysis • Document workflows • Courtroom simulations • English/Hindi support
</p>

---

## 🖼️ Platform Preview

> Add application screenshots in the `assets/screenshots/` folder and replace the placeholders below with the actual image paths.

<p align="center">
  <img src="assets/screenshots/dashboard.png" alt="LegalCase-AI dashboard preview" width="850" />
</p>

<p align="center">
  <img src="assets/screenshots/case-chat.png" alt="LegalCase-AI case chat preview" width="410" />
  <img src="assets/screenshots/courtroom.png" alt="LegalCase-AI courtroom simulation preview" width="410" />
</p>

## Overview

**LegalCase-AI** is an AI-powered legal assistance platform designed for advocates, legal professionals, researchers, and law students working with Indian law.

The system combines multiple specialized AI agents with legal document processing, retrieval, and source-grounded reasoning to support legal research, case analysis, document workflows, and interactive courtroom simulations.

The platform is intended to improve legal research efficiency while preserving transparency by showing sources, evidence, and reasoning.

## Key Features

- **Bilingual Legal Intelligence** — Support for English and Hindi legal documents and interactions.
- **Legal Research** — Search and analyze Indian legal information with source-based responses.
- **Case Analysis** — Explore case facts, issues, provisions, precedents, and likely legal considerations.
- **Document Intelligence** — Extract text from PDFs and Office documents, classify documents, detect entities, and identify legal provisions.
- **Document Workflows** — Upload, organize, review, and manage legal documents.
- **Multi-Agent Architecture** — Specialized agents collaborate for research, reasoning, drafting, and courtroom-style analysis.
- **Courtroom Simulations** — Create simulated hearings with live agent reasoning and multi-role interactions.
- **Explainable Responses** — View citations, evidence highlights, source links, and relevant document sections.
- **Interactive AI Chat** — Ask questions in a conversational interface with streaming responses.
- **Secure Authentication** — JWT and Firebase-compatible authentication options.
- **API-Driven Backend** — A FastAPI backend provides health checks and REST endpoints.

## 🧩 Technology Stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,react,typescript,vite,tailwind,postgresql,redis,docker,nginx,git,firebase&perline=6" alt="Technology stack" />
</p>

| Area | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, React Router, Three.js |
| Backend | Python 3.11+, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL, Supabase, Redis |
| Vector Search | Qdrant |
| AI / ML | Hugging Face, Transformers, Gemini, OpenAI-compatible APIs, RAG |
| Documents | PyMuPDF, python-docx, Pillow, Tesseract OCR |
| Authentication | JWT, Firebase |
| Infrastructure | Docker, Docker Compose, Nginx, Caddy |
| Testing | Pytest, Pytest-Asyncio |

### Backend

- Python 3.11+
- FastAPI
- SQLAlchemy and Alembic
- PostgreSQL / Supabase
- Redis
- Qdrant
- PyMuPDF and python-docx
- Tesseract OCR
- Pydantic
- Pytest

### Frontend

- React 19
- TypeScript
- Vite
- Tailwind CSS
- React Router
- React Hook Form
- Zod
- Framer Motion
- GSAP
- Three.js
- Firebase

### AI and Infrastructure

- Retrieval-Augmented Generation
- Multi-agent orchestration
- Hugging Face / Transformers
- Google Gemini
- OpenAI-compatible providers
- Docker and Docker Compose
- Nginx and Caddy

## Application Modules

### 1. Legal Research

Search across legal sources and obtain structured answers grounded in relevant statutes, judgments, and documents.

### 2. Case Analysis

Analyze case materials to identify:

- Legal issues
- Applicable provisions
- Relevant judgments
- Parties and entities
- Arguments and counterarguments
- Important evidence

### 3. Document Intelligence

The document pipeline supports:

- PDF text extraction
- OCR for scanned documents
- Hindi and English language detection
- Bilingual text normalization
- Legal document classification
- Legal entity recognition
- Provision identification
- Layout-aware processing

### 4. AI Chat

An interactive chat interface allows users to ask legal questions, inspect cited sources, and continue conversations with contextual understanding.

### 5. Courtroom Simulation

The simulation workspace provides:

- Judge, advocate, prosecutor, and defense-style roles
- Multi-agent deliberation
- Live reasoning inspection
- Hearing-style interactions
- Evidence and citation references

## 🏗️ System Architecture

```text
┌──────────────────────────────┐
│      React + TypeScript      │
│  Vite Frontend (Port 3000)   │
└──────────────┬───────────────┘
               │ REST API
┌──────────────▼───────────────┐
│       FastAPI Backend        │
│       (Port 8000)            │
├──────────────┬───────────────┤
│ PostgreSQL   │ Redis cache  │
│ Documents    │ Async jobs   │
├──────────────┴───────────────┤
│            Qdrant           │
│      Vector retrieval       │
└──────────────┬───────────────┘
               │
┌──────────────▼───────────────┐
│  LLM / Legal Agent Services  │
│  Gemini, OpenAI, HuggingFace │
└──────────────────────────────┘
```

## Project Structure

```text
LegalCase-AI/
├── backend/                 # FastAPI application and AI modules
│   ├── document_intelligence/
│   ├── api/
│   └── ...
├── frontend/                # React and TypeScript web application
├── ml/                      # Machine learning components
├── extracted_courtroom/     # Courtroom simulation resources
├── docs/                    # Architecture and implementation documentation
├── scripts/                 # Setup and utility scripts
├── assets/screenshots/      # Application screenshots
├── docker-compose.yml       # Local Docker services
├── pyproject.toml           # Python project configuration
└── requirements.txt         # Backend dependencies
```

## Prerequisites

- Python 3.11 or 3.12
- Node.js 20 or newer
- npm
- Docker and Docker Compose
- PostgreSQL or a Supabase PostgreSQL connection
- An API key for at least one supported LLM provider

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/Shubhangi-thakur24/LegalCase-AI.git
cd LegalCase-AI
```

### 2. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Update `.env` with your database and provider credentials:

```env
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/DATABASE
JWT_SECRET_KEY=replace_with_a_secure_random_key
LLM_PROVIDER=kk_kodekey
KODEKEY_API_KEY=your_api_key
GEMINI_API_KEY=your_api_key
HUGGINGFACE_API_KEY=your_api_key
SUPER_ADMIN_EMAIL=admin@example.com
SUPER_ADMIN_PASSWORD=change_this_password
```

### 3. Start with Docker

```bash
docker compose up --build
```

The application will be available at:

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API documentation: http://localhost:8000/docs
- Redis: localhost:6379
- Qdrant: localhost:6333

### 4. Run Services Locally

#### Backend

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
uvicorn backend.main:app --reload --port 8000
```

#### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 for the Vite development server.

## Docker Commands

```bash
# Start all default services
docker compose up --build

# Run with a local PostgreSQL container
docker compose --profile local-db up --build

# Stop services
docker compose down

# Follow logs
docker compose logs -f
```

## Testing

```bash
# Backend tests
pytest

# Frontend build
cd frontend
npm run build

# Frontend type check
npm run typecheck
```

## API Documentation

Once the backend is running, open:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

Additional endpoint information is available in [`docs/api-endpoints.md`](docs/api-endpoints.md).

## Security and Privacy

Legal documents may contain sensitive information. Do not upload confidential material to any public deployment unless appropriate authorization, encryption, access controls, and data retention policies are in place.

Review:

- [`docs/DOCUMENT_ENCRYPTION.md`](docs/DOCUMENT_ENCRYPTION.md)
- [`docs/FIREBASE_SETUP.md`](docs/FIREBASE_SETUP.md)
- [`docs/LEGAL_EVIDENCE_PROTOCOL.md`](docs/LEGAL_EVIDENCE_PROTOCOL.md)

## ⚠️ Disclaimer

LegalCase-AI is a decision-support and research tool, not a replacement for a qualified legal professional. Responses may contain errors or outdated information and must not be treated as formal legal advice. Always verify relevant statutes, case law, and official sources before using generated analysis.

## Contributing

Contributions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run tests and type checks.
5. Submit a pull request.

## License

No license is currently specified for this repository. Contact the repository owner before reuse or redistribution.

## Author

**Shubhangi Thakur**

- GitHub: [@Shubhangi-thakur24](https://github.com/Shubhangi-thakur24)
- Project: [LegalCase-AI](https://github.com/Shubhangi-thakur24/LegalCase-AI)
