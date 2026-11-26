# Architecture & Security Specification

`repo-cast-engine` is an API-first, modular automated promo video generation engine. It transforms any GitHub repository into a high-impact, professional video showcase composed of two equal halves:
1. **Part 1 (0% - 50% Duration): Visual & Kinetic Text Showcase** — Generative cinematic scenes, dynamic code motion, and synchronized kinetic typography overlays.
2. **Part 2 (50% - 100% Duration): Talking Avatar Presenter** — Audio-driven lip-synced digital human delivering a conversational pitch and call-to-action.

---

## 1. End-to-End 5-Stage Pipeline Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Client as API Client / Web UI
    participant API as FastAPI Engine (app/main.py)
    participant Sec as Security & BYOK (app/core/security.py)
    participant Parser as GitHub Parser (app/services/github_parser.py)
    participant LLM as Google Gemini (app/services/scriptwriter.py)
    participant Prov as Media Providers (TTS / Visual / LipSync)
    participant Comp as Video Composer (FFmpeg)

    Client->>API: POST /api/v1/jobs/analyze (repo_url, BYOK headers)
    API->>Sec: Resolve & decrypt BYOK credentials (Fernet)
    Sec-->>API: Validated API keys (masked in logs)
    API-->>Client: 202 Accepted (job_id, status: PENDING)

    rect rgb(240, 248, 255)
        note over API,Parser: Stage 1: Ingestion & Analysis
        API->>Parser: fetch_repository(owner/repo)
        Parser->>Parser: Fetch REST metadata & README.md
        Parser->>Parser: Sanitize badges, extract architecture & tech stack
        Parser-->>API: RepoAnalysisResult (Status: ANALYZING)
    end

    rect rgb(255, 250, 240)
        note over API,LLM: Stage 2: AI Storyboarding (Phase 1 Target)
        API->>LLM: generate_storyboard(analysis, duration)
        LLM->>LLM: Structured JSON schema enforcement
        LLM-->>API: VideoStoryboard (Part 1: Visuals, Part 2: Avatar)
        API->>API: Set status: SCRIPTED (100% Phase 1)
    end

    rect rgb(240, 255, 240)
        note over API,Prov: Stage 3 & 4: Asset & Lip-Sync Generation (Phase 2)
        API->>Prov: Synthesize TTS Narration & Avatar Dialogue
        API->>Prov: Generate Generative Visual Clips (Imagen/Veo)
        API->>Prov: Generate Lip-Sync Avatar Video (Wav2Lip)
    end

    rect rgb(255, 240, 245)
        note over API,Comp: Stage 5: Final Video Assembly (Phase 2)
        API->>Comp: Layer kinetic overlays, subtitle tracks, BGM, and concat
        Comp-->>API: Final MP4 file rendered (Status: COMPLETED)
    end

    Client->>API: GET /api/v1/jobs/{job_id}
    API-->>Client: 200 OK (status, progress, storyboard, media URLs)
```

---

## 2. Bring-Your-Own-Key (BYOK) Security Model

External SaaS clients, self-hosters, and automated workflows require secure management of third-party API keys (Google Gemini, GitHub Personal Access Tokens, external voice services). The engine implements a stateless, zero-leak symmetric encryption pattern:

### 2.1 Encryption Standard
- Utilizes **Fernet symmetric encryption** (`cryptography.fernet.Fernet`), built on AES-128 in CBC mode with PKCS7 padding and HMAC-SHA256 authentication.
- A centralized `MASTER_ENCRYPTION_KEY` is loaded strictly from environment variables.

### 2.2 Token Workflow
```
Client Raw Key ----[ POST /api/v1/keys/encrypt ]----> Ciphertext Token ("gAAAAA...")
                                                                |
Client passes via Header: [ X-Gemini-Api-Key: enc:<token> ] <---
                                |
FastAPI Request Engine --------> KeyManager.resolve_credential()
                                |
                        In-Memory Decryption
                                |
                    Ephemeral Service Consumption
                        (Never written to disk)
```

### 2.3 Zero-Leak Logging & Masking
- Raw keys and decrypted secrets are **strictly forbidden** from loggers, stack traces, and database records.
- All loggers utilize `KeyManager.mask_secret(key)`:
  - `AIzaSyD1234567890xyz` $\rightarrow$ `AIza***0xyz`
  - Values $\le 6$ characters $\rightarrow$ `***`

---

## 3. Modular Provider Pattern (SOLID)

Media generation services are fully abstracted via Abstract Base Classes (`app/services/interfaces.py`). This guarantees zero vendor lock-in and allows seamless swapping between cloud APIs and local GPU inference:

| Interface | Method Signature | Phase 2 Implementations |
| :--- | :--- | :--- |
| `BaseVisualProvider` | `generate_scene_asset(prompt, duration_sec, output_path)` | Google Veo 2 / Imagen 3, ComfyUI, Runway Gen-3 |
| `BaseTTSProvider` | `synthesize_speech(text, output_path, voice, lang)` | Edge-TTS (Local free), Coqui XTTS-v2, ElevenLabs |
| `BaseLipSyncProvider` | `generate_lipsync(face_source, audio_path, output_path)` | Wav2Lip, SadTalker, LivePortrait |
| `BaseVideoComposer` | `compose_video(part1, part2, bgm_path, output_path)` | FFmpeg async wrapper with ASS kinetic typography |

---

## 4. Job State Lifecycle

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
[GENERATING_MEDIA] ── (TTS narration & visual clips rendered)
    │
    ▼
[LIPSYNCING] ── (Avatar lip-sync video synthesized)
    │
    ▼
[RENDERING] ── (FFmpeg multi-track audio/visual assembly)
    │
    ▼
[COMPLETED] (or [FAILED] with sanitized error messages)
```
