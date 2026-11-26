# RepoCast Engine 🎬⚡

> **API-first, modular automated promo video generation engine converting GitHub repositories into structured video production pipelines.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![Tests: 25 Passed](https://img.shields.io/badge/tests-25%20passed-brightgreen.svg)]()
[![Colab GPU](https://img.shields.io/badge/Colab%20GPU-T4%2016GB-orange.svg)](notebooks/colab_gpu_worker.ipynb)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Overview

RepoCast Engine analyzes open-source or private GitHub repositories and transforms their architecture, features, and documentation into a captivating 60-second developer video.

The engine partitions videos into two halves:
- **Part 1 (0% to 50% Duration): Visual & Kinetic Text Showcase**
  - High-energy kinetic typography overlays and cinematic 3D visual cards describing the problem, stack, and architecture.
- **Part 2 (50% to 100% Duration): Talking Avatar Presenter**
  - An expressive digital human presenter delivering a conversational pitch and call-to-action with precise lip-sync.

---

## Hybrid Architecture (Zero-Cost GPU + Lightweight CPU Host)

- **Local Host (CPU Only)**: Runs the FastAPI engine, Pydantic validation, GitHub parser, Pillow 1080p card renderer, local Edge-TTS voice synthesis, and FFmpeg (`libx264`) video compositing. Requires **zero CUDA or NVIDIA drivers** on the local host.
- **Google Colab T4 Worker (`notebooks/colab_gpu_worker.ipynb`)**: Runs on free Google Colab (NVIDIA T4 16GB VRAM) to execute **Coqui XTTS v2** voice cloning and **Wav2Lip GAN** lip-syncing, exposed securely via Cloudflare Tunnel (`trycloudflare.com`).
- **Resilient Fallback Design**: If the Colab worker is not running, the local engine automatically falls back to local high-fidelity **Edge-TTS** and **FFmpeg animated avatar portrait rendering**, ensuring 100% pipeline reliability anywhere.

---

## Directory Structure

```
repo-cast-engine/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── health.py        # System, provider & Colab readiness audit
│   │       │   ├── keys.py          # BYOK key encryption and validation
│   │       │   └── pipeline.py      # Async /analyze, /generate & /download
│   │       └── router.py            # API v1 route aggregator
│   ├── core/
│   │   ├── config.py                # Pydantic BaseSettings loaded from .env
│   │   └── security.py              # Fernet symmetric encryption & BYOK masking
│   ├── models/
│   │   ├── job.py                   # Async job lifecycle tracking models
│   │   ├── keys.py                  # BYOK encryption schemas
│   │   └── storyboard.py            # 2-part video storyboard schemas
│   ├── services/
│   │   ├── github_parser.py         # Async GitHub metadata & README ingestion
│   │   ├── interfaces.py            # Abstract Base Classes (Visual, TTS, LipSync, Composer)
│   │   ├── job_manager.py           # Multi-stage async pipeline orchestrator
│   │   ├── providers/
│   │   │   ├── visual_provider.py   # HybridVisualProvider (Imagen + 1080p Pillow cards)
│   │   │   ├── colab_tts_provider.py# Colab XTTS v2 client with Edge-TTS fallback
│   │   │   ├── colab_lipsync_provider.py # Colab Wav2Lip client with animated fallback
│   │   │   └── ffmpeg_composer.py   # FFmpeg multi-track compositing (CPU libx264)
│   │   └── scriptwriter.py          # Gemini AI structured storyboarding service
│   └── main.py                      # FastAPI application entrypoint & middleware
├── assets/
│   └── default_avatar.png           # Default professional digital human presenter portrait
├── notebooks/
│   └── colab_gpu_worker.ipynb       # Free Colab T4 GPU worker (XTTS v2 + Wav2Lip + Tunnel)
├── tests/                           # Pytest test suite (25/25 passing)
├── ARCHITECTURE.md                  # Comprehensive architectural and security spec
├── requirements.txt                 # Pinned lightweight dependencies (torch excluded)
├── .env.example                     # Environment configuration template
└── README.md
```

---

## Quickstart

### 1. Prerequisites
- Python 3.11+
- Git

### 2. Local Installation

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

# Install dependencies (CPU lightweight, no torch required)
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

Paste into `.env`:

```env
MASTER_ENCRYPTION_KEY=your_generated_fernet_key_here
GEMINI_API_KEY=your_google_gemini_api_key_optional
GITHUB_TOKEN=your_github_token_optional
```

---

## (Optional) Launch Colab T4 GPU Worker

To enable Coqui XTTS v2 voice cloning and Wav2Lip lip-sync for free:

1. Open [Google Colab](https://colab.research.google.com).
2. Upload and open [notebooks/colab_gpu_worker.ipynb](notebooks/colab_gpu_worker.ipynb).
3. Set runtime to GPU: **Runtime > Change runtime type > T4 GPU**.
4. Run all 3 cells in order:
   - **Cell 1**: Installs dependencies and downloads Wav2Lip GAN weights.
   - **Cell 2**: Starts the embedded FastAPI worker daemon on port `8001`.
   - **Cell 3**: Launches the Cloudflare Quick Tunnel (`trycloudflare.com`) and outputs your public worker URL and secret.
5. Copy the printed values into your `.env`:
   ```env
   COLAB_WORKER_URL=https://your-tunnel-subdomain.trycloudflare.com
   WORKER_SECRET=repocast_your_generated_worker_secret
   ```
*(Note: If you skip this step, the engine will automatically use local Edge-TTS and the animated avatar fallback).*

---

## Run Development Server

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

### 3. Generate Full Promotional Video (Phase 2 End-to-End)
```bash
curl -X POST "http://localhost:8000/api/v1/jobs/generate" \
     -F "repo_url=https://github.com/fastapi/fastapi" \
     -F "target_duration_sec=60" \
     -F "language=en"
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

### 4. Track Job Progress
```bash
curl -X GET "http://localhost:8000/api/v1/jobs/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
```

### 5. Download Completed Video MP4
```bash
curl -X GET "http://localhost:8000/api/v1/jobs/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d/download" \
     --output promo_video.mp4
```

---

## Running Tests

Run the full pytest suite (covering Fernet BYOK encryption, GitHub parser, Gemini storyboard schema, Pillow card generation, Colab TTS/LipSync HTTP mocking, FFmpeg compositing, and API endpoints):

```bash
pytest -v
```

```
tests/test_api_endpoints.py ....                                         [ 16%]
tests/test_colab_providers.py ...                                        [ 28%]
tests/test_ffmpeg_composer.py ...                                        [ 40%]
tests/test_github_parser.py ...                                          [ 52%]
tests/test_phase2_api.py ...                                             [ 64%]
tests/test_scriptwriter.py ..                                            [ 72%]
tests/test_security.py ......                                            [ 96%]
tests/test_visual_provider.py .                                          [100%]

============================= 25 passed in 0.49s ==============================
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.
