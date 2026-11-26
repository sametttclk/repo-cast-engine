# Architecture & Security Specification

`repo-cast-engine` is an API-first, modular automated promo video generation engine. It transforms any GitHub repository into a high-impact, professional video showcase composed of two equal halves:
1. **Part 1 (0% - 50% Duration): Visual & Kinetic Text Showcase** — Generative cinematic scenes / high-res architectural cards, dynamic code motion, and synchronized kinetic typography overlays.
2. **Part 2 (50% - 100% Duration): Talking Avatar Presenter** — Audio-driven lip-synced digital human delivering a conversational pitch and call-to-action.

---

## 1. System Topology & Dual-Environment Architecture

To eliminate expensive cloud GPU hosting costs while supporting GPU-heavy deep learning models (Coqui XTTS v2 voice cloning and Wav2Lip GAN), the system adopts a **Hybrid Split-Host Topology**:

```
+-----------------------------------------------------------------------------------------+
|                                 LIGHTWEIGHT CPU LOCAL HOST                               |
|                     (AMD RX 560 / CPU Only / Zero CUDA Requirement)                     |
|                                                                                         |
|   +---------------------+        +--------------------+       +---------------------+   |
|   |  FastAPI Backend    | -----> |   JobManager       | ----> | HybridVisualProvider|   |
|   |  (BYOK & Security)  |        |  (Async Pipeline)  |       |  (Imagen / Pillow)  |   |
|   +---------------------+        +--------------------+       +---------------------+   |
|              |                             |                             |              |
|              v                             v                             v              |
|   +---------------------+        +--------------------+       +---------------------+   |
|   |   Edge-TTS Fallback |        |  FFmpeg Composer   | <---- | Ken Burns Animated  |   |
|   |  (Local Voice Sync) |        |   (CPU libx264)    |       |   Avatar Fallback   |   |
|   +---------------------+        +--------------------+       +---------------------+   |
+--------------------------------------------|--------------------------------------------+
                                             |  Encrypted HTTPS Tunnel
                                             |  (Cloudflare trycloudflare.com)
                                             v
+-----------------------------------------------------------------------------------------+
|                              FREE GOOGLE COLAB T4 GPU WORKER                            |
|                          (NVIDIA T4 16GB VRAM / CUDA Accelerated)                       |
|                                                                                         |
|       +-------------------------------------------------------------------------+       |
|       |             FastAPI Worker Daemon (:8001, X-Worker-Secret Auth)         |       |
|       |                                                                         |       |
|       |    * POST /worker/tts     -> Coqui XTTS v2 Voice Cloning (CUDA)         |       |
|       |    * POST /worker/lipsync -> Wav2Lip GAN Talking Avatar Sync (CUDA)     |       |
|       |    * GET  /worker/health  -> GPU Device & VRAM Status                   |       |
|       +-------------------------------------------------------------------------+       |
+-----------------------------------------------------------------------------------------+
```

---

## 2. End-to-End 5-Stage Pipeline Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Client as API Client / Web UI
    participant API as FastAPI Engine (app/main.py)
    participant Sec as Security & BYOK (app/core/security.py)
    participant Parser as GitHub Parser (app/services/github_parser.py)
    participant LLM as Google Gemini (app/services/scriptwriter.py)
    participant Vis as HybridVisualProvider (Pillow/Imagen)
    participant Colab as Colab T4 GPU Worker (Cloudflare Tunnel)
    participant Edge as Local Fallback (Edge-TTS / KenBurns)
    participant FFmpeg as FFmpeg Composer (CPU libx264)

    Client->>API: POST /api/v1/jobs/generate (repo_url, BYOK headers)
    API->>Sec: Resolve & decrypt BYOK credentials (Fernet)
    Sec-->>API: Validated keys & worker secrets (masked in logs)
    API-->>Client: 202 Accepted (job_id, status: PENDING)

    rect rgb(240, 248, 255)
        note over API,Parser: Stage 1: Ingestion & Analysis
        API->>Parser: fetch_repository(owner/repo)
        Parser->>Parser: Fetch REST metadata & README.md
        Parser->>Parser: Sanitize badges, extract architecture & tech stack
        Parser-->>API: RepoAnalysisResult (Status: ANALYZING)
    end

    rect rgb(255, 250, 240)
        note over API,LLM: Stage 2: AI Storyboarding
        API->>LLM: generate_storyboard(analysis, duration)
        LLM->>LLM: Structured JSON schema enforcement
        LLM-->>API: VideoStoryboard (Part 1: Visuals, Part 2: Avatar)
        API->>API: Set status: SCRIPTED
    end

    rect rgb(240, 255, 240)
        note over API,Vis: Stage 3: Part 1 Media Synthesis (0%–50%)
        loop For each Part 1 scene
            API->>Vis: generate_scene_asset(prompt, overlay_text)
            Vis-->>API: 1920x1080 scene card (.png)
            alt Colab GPU Worker Active
                API->>Colab: POST /worker/tts (text, language, speaker_wav)
                Colab-->>API: Audio .wav (Coqui XTTS v2)
            else Colab Worker Offline / Unconfigured
                API->>Edge: synthesize_speech (Edge-TTS)
                Edge-->>API: Audio .wav
            end
            API->>FFmpeg: create_scene_clip(image, audio, overlay_text)
            FFmpeg-->>API: Scene MP4 clip
        end
        API->>API: Set status: GENERATING_MEDIA
    end

    rect rgb(255, 240, 245)
        note over API,Colab: Stage 4: Part 2 Talking Avatar Lip-Sync (50%–100%)
        loop For each Part 2 scene
            alt Colab GPU Worker Active
                API->>Colab: POST /worker/tts (avatar_script)
                Colab-->>API: Speech audio .wav
                API->>Colab: POST /worker/lipsync (avatar_face, speech_audio)
                Colab-->>API: Lip-synced MP4 video (Wav2Lip GAN)
            else Colab Worker Offline / Unconfigured
                API->>Edge: synthesize_speech (Edge-TTS)
                Edge-->>API: Speech audio .wav
                API->>Edge: generate_fallback_animated_avatar (FFmpeg subtle zoom)
                Edge-->>API: Animated avatar MP4 video
            end
        end
        API->>API: Set status: LIPSYNCING
    end

    rect rgb(245, 245, 255)
        note over API,FFmpeg: Stage 5: Final Multi-Track Assembly
        API->>FFmpeg: compose_video(part1_clips, part2_clips, output_path)
        FFmpeg->>FFmpeg: Concat demuxer + kinetic subtitles + libx264 faststart
        FFmpeg-->>API: Final 1080p MP4 (outputs/{job_id}/final_promo.mp4)
        API->>API: Set status: COMPLETED, download_url
    end

    Client->>API: GET /api/v1/jobs/{job_id}/download
    API-->>Client: 200 OK (FileResponse: video/mp4)
```

---

## 3. Bring-Your-Own-Key (BYOK) Security Model

External SaaS clients, self-hosters, and automated workflows require secure management of third-party API keys (Google Gemini, GitHub Personal Access Tokens, external voice services, Colab worker credentials). The engine implements a stateless, zero-leak symmetric encryption pattern:

### 3.1 Encryption Standard
- Utilizes **Fernet symmetric encryption** (`cryptography.fernet.Fernet`), built on AES-128 in CBC mode with PKCS7 padding and HMAC-SHA256 authentication.
- A centralized `MASTER_ENCRYPTION_KEY` is loaded strictly from environment variables.

### 3.2 Token Workflow
```
Client Raw Key ----[ POST /api/v1/keys/encrypt ]----> Ciphertext Token ("gAAAAA...")
                                                                |
Client passes via Header: [ X-Gemini-Api-Key: enc:<token> ] <---
                          [ X-Colab-Worker-Url: enc:<token> ]
                          [ X-Worker-Secret: enc:<token> ]
                                |
FastAPI Request Engine --------> KeyManager.resolve_credential()
                                |
                        In-Memory Decryption
                                |
                    Ephemeral Service Consumption
                        (Never written to disk)
```

### 3.3 Zero-Leak Logging & Masking
- Raw keys, worker secrets, and decrypted tokens are **strictly forbidden** from loggers, stack traces, and database records.
- All loggers utilize `KeyManager.mask_secret(key)`:
  - `AIzaSyD1234567890xyz` $\rightarrow$ `AIza***0xyz`
  - Values $\le 6$ characters $\rightarrow$ `***`

---

## 4. Provider Pattern (SOLID)

Media generation services are fully abstracted via Abstract Base Classes (`app/services/interfaces.py`). This guarantees zero vendor lock-in and seamless fallback between cloud/GPU and local CPU:

| Interface | Method Signature | Primary Provider | Local Fallback Provider |
| :--- | :--- | :--- | :--- |
| `BaseVisualProvider` | `generate_scene_asset(...)` | Google Imagen 3 API | Deterministic 1080p Pillow Architectural Card |
| `BaseTTSProvider` | `synthesize_speech(...)` | Colab Coqui XTTS v2 (CUDA) | Local Edge-TTS (Multi-language neural) |
| `BaseLipSyncProvider` | `generate_lipsync(...)` | Colab Wav2Lip GAN (CUDA) | FFmpeg animated avatar with subtle zoom |
| `BaseVideoComposer` | `compose_video(...)` | FFmpeg (`libx264` CPU) | Bundled `imageio-ffmpeg` cross-platform binary |

---

## 5. Job State Lifecycle

Video generation tasks are executed asynchronously via `JobManager`:

```
[PENDING]
    │
    ▼
[ANALYZING] ── (GitHub metadata & README parsed)
    │
    ▼
[SCRIPTED] ── (Structured 2-part storyboard generated by Gemini)
    │
    ▼
[GENERATING_MEDIA] ── (Part 1 1080p visual cards + narration synthesized)
    │
    ▼
[LIPSYNCING] ── (Part 2 talking avatar lip-sync synthesized)
    │
    ▼
[RENDERING] ── (FFmpeg multi-track audio/visual assembly)
    │
    ▼
[COMPLETED] ── (final_promo.mp4 ready via /jobs/{job_id}/download)
```
