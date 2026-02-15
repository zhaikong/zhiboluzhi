# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Language Preference

**IMPORTANT: Always reply in Chinese (中文) for all communication with the user.**

Use Chinese for:
- All explanations and descriptions
- Error messages and warnings
- Documentation and comments
- User-facing text

Code comments and technical documentation can be in English or Chinese as appropriate.

## Project Overview

**VoxCap** is a Windows desktop live stream recording application built with Python and Flet. It supports 40+ streaming platforms for recording, transcription (Whisper AI), and forensic evidence collection.

- **UI Framework:** Flet 0.27.6 (Python wrapper for Flutter)
- **Stream Processing:** StreamGet (vendored library in `vendor/streamget/`)
- **Video Processing:** FFmpeg
- **Python:** 3.10+
- **Target Platform:** Windows 10/11 (has tray, notifications, registry access)

---

## Running the Application

```bash
# Development
python main.py

# Web mode
python main.py --web --host 127.0.0.1 --port 9527

# Via startup script (smart launcher for EXE vs Python)
启动.bat
```

**Note:** The `vendor/streamget/` directory must exist. This is a vendored dependency not available on PyPI.

---

## Build & Packaging

| Script | Purpose |
|--------|---------|
| `build_package.bat` | Standard packaging |
| `build_package_secure.bat` | With code compilation/obfuscation |
| `build_flet_pack.bat` | Flet packaging |
| `build_flet_secure.bat` | Flet with security |

---

## Architecture Overview

### Entry Point & App Manager

- **`main.py`** - Application entry point. Initializes Flet app, handles routing (`/`, `/recordings`, `/transcripts`, `/settings`, etc.), supports both desktop and web modes.
- **`app/app_manager.py`** - Central `App` class singleton. Initializes all subsystems (config, recording, licensing), manages page navigation, handles periodic tasks and cleanup.

### Core Recording System

```
RecordingManager (app/core/recording/record_manager.py)
    ├── Manages global recording task list
    ├── Periodic live status checking
    ├── Platform-level semaphore limiting
    └── Coordinates multiple concurrent recordings

LiveStreamRecorder (app/core/recording/stream_manager.py)
    ├── Individual stream recorder
    ├── Fetches stream via StreamGet
    ├── Manages FFmpeg subprocess for recording
    ├── Supports segmented recording
    └── Auto-transcription trigger
```

### Platform Handlers (app/core/platforms/)

Uses **registry pattern** for URL pattern matching:

```python
# In platform_handlers/base.py
@PlatformHandler.register(r'https://live\.douyin\.com/.*')
class DouyinHandler(PlatformHandler):
    async def get_stream_info(self, live_url: str) -> StreamData:
        # Custom fetch logic
```

- 40+ platforms supported (Douyin, TikTok, Bilibili, Twitch, etc.)
- Factory pattern for handler instances
- Abstract `get_stream_info()` method returns `StreamData`

### FFmpeg Builders (app/core/media/ffmpeg_builders/)

Builder pattern for format-specific FFmpeg commands:

- **Video:** MP4, TS, FLV, MKV, MOV
- **Audio:** MP3, WAV, AAC, M4A, WMA
- Uses explicit stream mapping (`-map 0:v -map 0:a`) for audio+video

### Licensing System (app/licensing/)

- **Ed25519** digital signatures for license verification
- Device fingerprint binding via Windows MachineGuid registry or MAC address
- Trial mode support with `VOXCAP_TRIAL_DAYS` env var
- Clock tamper detection
- License statuses: ACTIVE, TRIAL, EXPIRED, INVALID, CLOCK_TAMPER, NONE

### UI Structure (app/ui/)

```
views/              # Page implementations (RecordingsPage, SettingsPage, TranscriptsPage, etc.)
components/
    ├── business/   # Domain-specific (RecordingCard, VideoPlayer)
    ├── common/     # Shared UI components
    ├── dialogs/    # Dialog windows
    └── state/      # Component state management
navigation/        # Left sidebar navigation
design/            # Design tokens (Win11 colors, spacing)
themes/            # Light/dark mode
```

### Models (app/models/)

- `recording/recording_model.py` - Recording task data model
- `recording/recording_status_model.py` - Status constants (CHECKING, LIVE, RECORDING, etc.)
- `recording/recording_error_model.py` - Error classification (STREAM_OFFLINE, RATE_LIMITED, GEO_BLOCKED)
- `transcript/transcript_model.py` - Transcript data model
- `media/` - Video quality/format enums

---

## Key Architectural Patterns

1. **Singleton Pattern:** `App` class, `GlobalRecordingState`, `BackgroundService`
2. **Factory Pattern:** Platform handler registry, FFmpeg builder selection
3. **Observer Pattern:** `LanguageManager` observers for i18n updates
4. **MVC-like:** Models (`app/models/`), Views (`app/ui/views/`), Controllers (`app/core/`)

---

## Configuration Files

| File | Purpose |
|------|---------|
| `.env` | Environment (platform, port, username/password, audio output dir) |
| `config/default_settings.json` | Application defaults (video format, quality, theme) |
| `config/user_settings.json` | Runtime user settings |
| `locales/zh_CN.json`, `locales/en.json` | i18n translations |

---

## Important Implementation Details

### Audio Recording

- **Default (v1.1.1+):** FFmpeg directly records live stream audio using explicit stream mapping (`-map 0:v -map 0:a`)
- **External Audio Merge (Optional):** OBS/Bandicam recorded audio can be merged. Configured via `.env`:
  - `audio_record_output_dir=C:/path/to/audio`
  - `external_audio_merge_enabled=true`

### Time Proof Intro Videos

- Generated via Playwright browser automation
- Resolution-aware (portrait/landscape)
- Merged with main video using FFmpeg concat protocol

### Whisper Transcription

- Models: tiny (39MB) → large (3.0GB)
- Auto-downloaded to `~/.cache/whisper/`
- Queue-based processing in `app/core/transcription/task_queue.py`

### Web Mode

- Supports optional web authentication via `.env` (username/password)
- Session token storage via `client_storage`
- AuthManager handles session validation

---

## Vendored Dependencies

- **`vendor/streamget/`** - Stream fetching library (NOT on PyPI, must exist)
- **`tools/ffmpeg/`** - FFmpeg binaries
- **`tools/node/`** - Node.js runtime (for Playwright in interaction recording)

---

## Windows-Specific Features

- System tray (`app/lifecycle/tray_manager.py`)
- Toast notifications
- Device fingerprint via registry (`HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Cryptography\MachineGuid`)
- WASAPI Loopback audio recording for interaction取证

---

## Error Handling

The `RecordingErrorModel` classifies errors with troubleshooting hints:
- `STREAM_OFFLINE` - Streamer is not live
- `RATE_LIMITED` - Platform rate limiting detected
- `GEO_BLOCKED` - Content not available in your region

Each error type includes message, technical details, and troubleshooting hints.

---

## File Locations Reference

| Component | Location |
|-----------|----------|
| Entry point | `main.py` |
| App manager | `app/app_manager.py` |
| Recording logic | `app/core/recording/` |
| Platform handlers | `app/core/platforms/platform_handlers/` |
| UI views | `app/ui/views/` |
| Models | `app/models/` |
| Configuration | `app/core/config/config_manager.py` |
| Licensing | `app/licensing/license_manager.py` |
| FFmpeg builders | `app/core/media/ffmpeg_builders/` |
| Transcription | `app/core/transcription/` |
| Design tokens | `app/ui/design/design_tokens.py` |
