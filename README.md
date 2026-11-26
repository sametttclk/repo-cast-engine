# RepoCast Engine 🎬⚡

> **API-first, modular automated promo video generation engine converting GitHub repositories into structured video production pipelines.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests: Pytest](https://img.shields.io/badge/tests-passing-brightgreen.svg)]()

---

## Overview

RepoCast Engine analyzes open-source or private GitHub repositories and transforms their architecture, features, and documentation into a captivating 60-second developer video.

The engine partitions videos into two halves:
- **Part 1 (0% to 50% Duration): Visual & Kinetic Text Showcase**
  - High-energy kinetic typography overlays and cinematic 3D abstract visual prompts describing the problem, stack, and architecture.
- **Part 2 (50% to 100% Duration): Talking Avatar Presenter**
  - An expressive digital human presenter delivering a conversational pitch and call-to-action with precise lip-sync.

---

## Key Features

- **API-First Architecture**: Interactive OpenAPI/Swagger documentation at `/docs` and ReDoc at `/redoc`.
- **Stateless BYOK (Bring-Your-Own-Key)**: Symmetric Fernet encryption (`MASTER_ENCRYPTION_KEY`) enables clients to pass or store their own Gemini API keys, GitHub tokens, and voice keys securely without risk of logging or leaking raw secrets.
- **Automated GitHub Parser**: Ingests repository metadata, stars, topics, tech stack, and sanitizes markdown documentation via GitHub REST API.
- **Structured AI Storyboarding**: Integrates Google Gemini (`google-genai` SDK) with strict Pydantic JSON schema output for scene durations, visual prompts, and avatar dialogue.
- **Provider Pattern (Extensible ABCs)**: Decoupled provider interfaces for Generative Video, Text-to-Speech (Edge-TTS / XTTS-v2), Talking Avatar Lip-Sync (Wav2Lip / SadTalker), and FFmpeg Video Composition.

---

## Directory Structure

```
repo-cast-engine/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── health.py        # System and provider health audit
│   │       │   ├── keys.py          # BYOK key encryption and validation
│   │       │   └── pipeline.py      # Async repository analysis & job tracker
│   │       └── router.py            # API v1 route aggregator
│   ├── core/
│   │   ├── config.py                # Pydantic BaseSettings loaded from .env
│   │   └── security.py              # Fernet symmetric encryption & key masking
│   ├── models/
│   │   ├── job.py                   # Async job lifecycle tracking models
│   │   ├── keys.py                  # BYOK encryption schemas
│   │   └── storyboard.py            # 2-part video storyboard schemas
│   ├── services/
│   │   ├── github_parser.py         # Async GitHub metadata & README ingestion
│   │   ├── interfaces.py            # Abstract Base Classes (Visual, TTS, LipSync, Composer)
│   │   ├── job_manager.py           # In-memory async pipeline orchestrator
│   │   └── scriptwriter.py          # Gemini AI structured storyboarding service
│   └── main.py                      # FastAPI application entrypoint & middleware
├── tests/                           # Pytest test suite (100% passing)
├── ARCHITECTURE.md                  # Comprehensive architectural and security spec
├── requirements.txt                 # Pinned dependencies
├── .env.example                     # Environment configuration template
└── README.md
```

---

## Quickstart

### 1. Prerequisites
- Python 3.11+
- Git

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/sametttclk/repo-cast-engine.git
cd repo-cast-engine

# Create and activate virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Generate a secure 32-byte Fernet master key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Paste the generated key into `.env`:

```env
MASTER_ENCRYPTION_KEY=your_generated_fernet_key_here
GEMINI_API_KEY=your_google_gemini_api_key_optional
GITHUB_TOKEN=your_github_token_optional
```

### 4. Run Development Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Access the interactive API documentation at:
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## API Usage Examples

### 1. Health & Readiness Check
```bash
curl -X GET "http://localhost:8000/api/v1/health"
```

### 2. Encrypt Client BYOK Key
```bash
curl -X POST "http://localhost:8000/api/v1/keys/encrypt" \
     -H "Content-Type: application/json" \
     -d '{"raw_key": "AIzaSyD-sample-gemini-key", "key_name": "client_gemini"}'
```
*Response:*
```json
{
  "encrypted_token": "gAAAAABn...",
  "masked_key": "AIza***-key",
  "key_name": "client_gemini"
}
```

### 3. Analyze Repository & Generate Storyboard
```bash
curl -X POST "http://localhost:8000/api/v1/jobs/analyze" \
     -H "Content-Type: application/json" \
     -H "X-Gemini-Api-Key: enc:gAAAAABn..." \
     -d '{
       "repo_url": "https://github.com/fastapi/fastapi",
       "target_duration_sec": 60,
       "language": "en"
     }'
```
*Response:*
```json
{
  "job_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "repo_url": "https://github.com/fastapi/fastapi",
  "status": "PENDING",
  "progress_percent": 0
}
```

### 4. Track Job Status
```bash
curl -X GET "http://localhost:8000/api/v1/jobs/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
```

---

## Running Tests

Run the full pytest suite:

```bash
pytest -v
```

---

## Security & BYOK Guarantee

- **No Hardcoded Credentials**: All keys are strictly loaded via `pydantic-settings` or passed via stateless encrypted headers.
- **Zero-Leak Logging**: Secret tokens are masked (`mask_secret()`) prior to any log output.
- **Git Hygiene**: Strict `.gitignore` prevents `.env`, `*.key`, output files, or virtual environments from ever being staged or committed.

---

## License

MIT License. See [LICENSE](LICENSE) for details.
