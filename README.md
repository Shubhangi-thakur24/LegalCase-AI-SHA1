# LegalCase-AI

<p align="center">
  <img src="assets/readme/hero.svg" alt="LegalCase-AI — bilingual legal intelligence for Indian law" width="100%" />
</p>

<p align="center"><b>An explainable, bilingual, multi-agent legal intelligence platform for Indian law.</b></p>

<p align="center">
  <a href="https://github.com/Shubhangi-thakur24/LegalCase-AI"><img src="https://img.shields.io/github/stars/Shubhangi-thakur24/LegalCase-AI?style=flat-square&logo=github" alt="GitHub stars" /></a>
  <a href="https://github.com/Shubhangi-thakur24/LegalCase-AI/issues"><img src="https://img.shields.io/github/issues/Shubhangi-thakur24/LegalCase-AI?style=flat-square&logo=github" alt="GitHub issues" /></a>
  <img src="https://img.shields.io/badge/Python-58.1%25-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/TypeScript-36%25-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
</p>

**LegalCase-AI** is an AI-powered legal assistance platform for advocates, legal professionals, researchers, and law students working with Indian law. It combines specialized AI agents, legal document processing, retrieval, and source-grounded reasoning for research, case analysis, document workflows, and courtroom simulations.

## Technology Stack

<p align="center">
  <img src="assets/readme/technology-stack.svg" alt="LegalCase-AI technology stack: React, TypeScript, Vite, Python, FastAPI, PostgreSQL, Redis, Qdrant, AI providers, and Docker" width="100%" />
</p>

| Area | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, React Router, Three.js |
| Backend | Python 3.11+, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database and search | PostgreSQL / Supabase, Redis, Qdrant |
| AI / ML | Hugging Face, Transformers, Gemini, OpenAI-compatible APIs, retrieval-augmented generation |
| Documents | PyMuPDF, python-docx, Pillow, Tesseract OCR |
| Authentication | JWT, Firebase |
| Infrastructure | Docker, Docker Compose, Nginx, Caddy |
| Testing | Pytest, Pytest-Asyncio |

##  Features

- **Bilingual legal intelligence** for English and Hindi documents and interactions.
- **Legal research** with source-based answers grounded in relevant legal materials.
- **Case analysis** to explore facts, issues, provisions, precedents, evidence, and arguments.
- **Document intelligence** including PDF extraction, OCR, language detection, classification, entity recognition, and provision identification.
- **Document workflows** to upload, organize, and review legal materials.
- **Multi-agent courtroom simulations** with role-based interactions and inspectable reasoning.
- **Explainability** through citations, source links, evidence highlights, and document sections.
- **Interactive AI chat** with streaming responses and source verification.
- **FastAPI backend** with REST endpoints and health checks.

##  Architecture

<p align="center">
  <img src="assets/readme/architecture.svg" alt="High-level LegalCase-AI architecture diagram" width="100%" />
</p>

## 📁 Project Structure

```text
LegalCase-AI/
├── backend/                 # FastAPI application and AI modules
├── frontend/                # React and TypeScript web application
├── ml/                      # Machine learning components
├── extracted_courtroom/     # Courtroom simulation resources
├── docs/                    # Architecture and implementation documentation
├── scripts/                 # Setup and utility scripts
├── assets/readme/            # README illustrations (SVG)
├── docker-compose.yml       # Local Docker services
├── pyproject.toml           # Python project configuration
└── requirements.txt         # Backend dependencies
```

##  Getting Started

### Prerequisites

- Python 3.11 or 3.12
- Node.js 20+ and npm
- Docker and Docker Compose (recommended)
- PostgreSQL or a Supabase PostgreSQL connection
- Credentials for at least one configured LLM provider

### 1. Clone the repository

```bash
git clone https://github.com/Shubhangi-thakur24/LegalCase-AI.git
cd LegalCase-AI
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Update `.env` with your database URL, secure JWT secret, and provider credentials. Keep secrets out of source control.

### 3. Start with Docker Compose

```bash
docker compose up --build
```

The default Compose setup uses the configured database URL and starts the backend, frontend, Redis, and Qdrant. The optional local PostgreSQL service can be enabled with:

```bash
docker compose --profile local-db up --build
```

When running, the usual local endpoints are:

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Qdrant: http://localhost:6333

### Run services individually

**Backend** (from the repository root):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
uvicorn backend.main:app --reload --port 8000
```

**Frontend** (in a separate terminal):

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal (typically http://localhost:5173).

##  Tests and checks

```bash
# Backend tests (repository root)
pytest

# Frontend build and type check (from frontend/)
npm run build
npm run typecheck
```

##  Documentation

- [API endpoints](docs/api-endpoints.md)
- [Multi-agent architecture](docs/MULTI_AGENT_ARCHITECTURE.md)
- [Document encryption](docs/DOCUMENT_ENCRYPTION.md)
- [Firebase setup](docs/FIREBASE_SETUP.md)
- [Legal evidence protocol](docs/LEGAL_EVIDENCE_PROTOCOL.md)

##  Security and Privacy

Legal documents may contain sensitive information. Do not upload confidential material to a public deployment unless you have appropriate authorization, encryption, access controls, and data-retention policies in place. Never commit API keys, passwords, or production secrets.

##  Disclaimer

LegalCase-AI is a decision-support and research tool, not a replacement for a qualified legal professional. Generated content may be incorrect or outdated and is not formal legal advice. Verify statutes, case law, and official sources before relying on any analysis.

##  Contributing

Contributions are welcome. Fork the repository, create a feature branch, make your changes, run the relevant checks, and open a pull request.

##  License

No license is currently specified for this repository. Contact the repository owner before reuse or redistribution.

## 👤 Author

**Shubhangi Thakur** · [GitHub](https://github.com/Shubhangi-thakur24)
**Aditya Thakur** .[Github](https://github.com/Aditya15thakur)
