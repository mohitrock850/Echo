<div align="center">

<img src="https://img.shields.io/badge/ECHO-Voice%20AI%20Assistant-blueviolet?style=for-the-badge&logo=googlepodcasts&logoColor=white" alt="ECHO" />

<br/><br/>

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://python.org)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://github.com/langchain-ai/langgraph)
[![OpenAI](https://img.shields.io/badge/LLM-GPT--4o--mini-412991?logo=openai&logoColor=white)](https://openai.com)
[![Whisper](https://img.shields.io/badge/STT-Faster--Whisper-darkgreen)](https://github.com/SYSTRAN/faster-whisper)
[![Piper](https://img.shields.io/badge/TTS-Piper-orange)](https://github.com/rhasspy/piper)
[![Porcupine](https://img.shields.io/badge/Wake%20Word-Porcupine-red)](https://picovoice.ai)
[![ChromaDB](https://img.shields.io/badge/Memory-ChromaDB-white)](https://www.trychroma.com)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

<br/>

> **A fully offline-capable, voice-first AI assistant that wakes on your custom wake word, executes 45+ tools hands-free, remembers you across sessions, and proactively monitors your system — all running locally on Windows.**

<br/>

```
Say "Hey Echo" → Ask anything → Echo acts. No keyboard. No clicks. Just voice.
```

</div>

---

## 📑 Table of Contents

- [What is ECHO?](#-what-is-echo)
- [Demo — What You Can Say](#-demo--what-you-can-say)
- [Architecture](#-architecture)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [All 45+ Tools](#-all-45-tools)
- [Phases Explained](#-phases-explained)
- [Troubleshooting](#-troubleshooting)
- [Roadmap](#-roadmap)

---

## 🤖 What is ECHO?

ECHO is a **production-grade, hands-free voice assistant** built from scratch in Python. Unlike cloud-based assistants (Alexa, Google Assistant), ECHO runs the entire audio pipeline locally — wake word detection, speech-to-text, and text-to-speech never leave your machine. Only the LLM reasoning and web search hit external APIs.

ECHO was built phase-by-phase over a single development session, evolving from a basic voice pipeline into a full system-control agent with persistent memory and proactive monitoring.

### Why ECHO is different

| Feature | Siri / Alexa | ECHO |
|---|---|---|
| Wake word | Cloud-processed | Local (Porcupine, <1% CPU) |
| Speech recognition | Cloud | Local (faster-whisper) |
| Voice synthesis | Cloud | Local (piper TTS) |
| Memory | None / cloud | Local ChromaDB, persists forever |
| GitHub control | ✗ | ✅ Full git operations |
| Code execution | ✗ | ✅ Python runner |
| System control | Partial | ✅ Volume, apps, screenshot, processes |
| Proactive alerts | ✗ | ✅ Battery, CPU, scheduled reminders |
| Cost per day | Subscription | ~$0.05 (GPT-4o-mini + embeddings only) |

---

## 🎙️ Demo — What You Can Say

```bash
# System Control
"Hey Echo, open Spotify"
"Hey Echo, set volume to 40"
"Hey Echo, take a screenshot"
"Hey Echo, what's my CPU and RAM usage?"
"Hey Echo, lock my computer"

# GitHub + Code
"Hey Echo, clone my Yahoo Finance News Scraper repo"
"Hey Echo, what's the git status of my project?"
"Hey Echo, create a branch called feature-auth"
"Hey Echo, run this Python code: print the sum of 1 to 100"

# Files + Clipboard
"Hey Echo, create a file called notes.txt on my desktop"
"Hey Echo, search my desktop for PDF files"
"Hey Echo, copy this to clipboard: Hello World"

# Memory + Reminders
"Hey Echo, remember that my favourite language is Python"
"Hey Echo, remind me in 10 minutes to drink water"
"Hey Echo, schedule a reminder at 10 PM to review my GitHub PRs"

# Knowledge
"Hey Echo, what's the weather in Delhi?"
"Hey Echo, search the web for latest AI news"
"Hey Echo, what's the current time?"
```

---

## 🏗️ Architecture

```mermaid
graph TD
    MIC[🎤 Microphone] -->|raw audio| WAKEWORD[Wake Word\nPorcupine offline]
    WAKEWORD -->|detected| STT[Speech-to-Text\nfaster-whisper local]
    STT -->|transcript| GRAPH[LangGraph Agent\nGPT-4o-mini]

    GRAPH -->|retrieves context| MEMORY[(ChromaDB\nVector Memory)]
    GRAPH -->|calls tools| TOOLS[45+ Tools]

    subgraph TOOLS [Tool Groups]
        T1[System Control\nvolume • apps • screenshot]
        T2[GitHub + VSCode\ngit • clone • branches]
        T3[File System\nread • write • search]
        T4[Code Runner\nPython • shell]
        T5[Clipboard\nread • write]
        T6[Web\nweather • search]
        T7[Scheduler\ntimed alerts]
    end

    GRAPH -->|response text| TTS[Text-to-Speech\nPiper local]
    TTS -->|audio| SPEAKER[🔊 Speaker]

    subgraph BACKGROUND [Background Threads]
        B1[Sleep Cycle\nmemory consolidation]
        B2[Proactive Monitor\nbattery • CPU • RAM]
        B3[Scheduler\ntimed reminders]
    end

    MEMORY <-->|consolidate| B1
    B2 -->|alerts| TTS
    B3 -->|alerts| TTS
```

### Data Flow

```
"Hey Echo, clone my repo"
        │
        ▼
[Porcupine] Wake word detected (local, <1% CPU)
        │
        ▼
[faster-whisper] Transcribed: "clone my Yahoo Finance News Scraper repo"
        │
        ▼
[ChromaDB] Retrieves relevant memories: "Mohit uses GitHub: mohitrock850"
        │
        ▼
[GPT-4o-mini] Decides: call clone_repo("YAHOO-Finance-News-Scraper")
        │
        ▼
[github.py] git clone https://github.com/... → D:/Projects/
        │
        ▼
[Piper TTS] Speaks: "Cloned! Want me to open it in VSCode?"
        │
        ▼
[Conversation loop stays open 30 seconds for follow-up]
```

---

## ✨ Features

### 🎙️ Voice Pipeline
- **Custom wake word** — "Hey Echo" (offline Porcupine, 0% network, ~1% CPU)
- **Local STT** — faster-whisper base.en, ~2 second transcription
- **Local TTS** — Piper neural voice, zero latency after warmup
- **Barge-in** — interrupt Echo mid-sentence by speaking
- **30-second follow-up** — multi-turn conversations without re-waking
- **Single drain path** — eliminates first-word-drop on every listen

### 🧠 Memory System
- **Vector memory** — OpenAI text-embedding-3-small + ChromaDB
- **Auto-save** — remembers facts you mention naturally
- **Deduplication** — cosine similarity check before every save (threshold: 0.92)
- **Context injection** — relevant memories retrieved and injected per turn
- **Sleep consolidation** — dedup + merge + prune runs every time Echo sleeps

### 🔧 Tool Ecosystem (45 tools)
- System control, GitHub, file system, code execution, clipboard, web, reminders, scheduler
- Every tool has PowerShell/registry fallbacks for Windows reliability
- Git operations auto-fix Windows ownership errors (`safe.directory`)

### 🔔 Proactive System (Phase 6)
- **Battery alerts** — warns at <20%, critical at <10%
- **CPU alerts** — warns if sustained >90% for 60 seconds
- **RAM alerts** — warns at >90% usage
- **Timed reminders** — fire automatically even while Echo is sleeping
- **Daily briefing** — weather + reminders + tip every morning at 9AM

---

## 🛠️ Tech Stack

| Layer | Technology | Why |
|---|---|---|
| **LLM** | GPT-4o-mini | Best tool-calling reliability, 40× cheaper than GPT-4o |
| **Embeddings** | text-embedding-3-small | Always available, no separate process needed |
| **Agent Framework** | LangGraph | Stateful graph with tool-call loop |
| **Wake Word** | Porcupine (pvporcupine) | Offline, custom model, ~1% CPU |
| **Speech-to-Text** | faster-whisper base.en | Local, 2s latency, no API cost |
| **Text-to-Speech** | Piper TTS | Local neural voice, zero ongoing cost |
| **Vector DB** | ChromaDB | Persistent local embeddings |
| **Audio I/O** | sounddevice + PyAudio | Low-latency mic/speaker access |
| **System Control** | psutil + winreg | Process management, registry lookups |
| **Volume Control** | pycaw + PowerShell fallback | Works without extra installs |

---

## 📁 Project Structure

```
ECHO/
├── main.py                          # Entry point — full conversation loop
├── pyproject.toml                   # Dependencies and package config
├── .env                             # API keys and config (never commit)
│
├── models/
│   ├── piper/                       # Piper TTS voice model files
│   └── Hey-Echo_en_windows.ppn      # Custom Porcupine wake word model
│
├── src/
│   ├── agent/
│   │   ├── graph.py                 # LangGraph agent definition
│   │   ├── llm.py                   # GPT-4o-mini config
│   │   ├── system_prompt.py         # Master system prompt
│   │   ├── scheduler.py             # Timed reminder engine (background thread)
│   │   ├── proactive.py             # Battery/CPU/RAM monitor (background thread)
│   │   └── tools/
│   │       ├── __init__.py          # Registers all 45 tools into all_tools list
│   │       ├── time_system.py       # Time + system info
│   │       ├── web_search.py        # DuckDuckGo web search
│   │       ├── weather.py           # Weather by city
│   │       ├── reminders.py         # Simple reminder list
│   │       ├── memory_tool.py       # remember_fact tool
│   │       ├── filesystem.py        # Read/write/search files
│   │       ├── github.py            # Git + GitHub API (13 tools)
│   │       ├── system_control.py    # Apps/volume/screenshot/processes (9 tools)
│   │       ├── clipboard.py         # Clipboard read/write/clear
│   │       ├── code_runner.py       # Python + shell execution
│   │       └── scheduler_tools.py   # @tool wrappers for scheduler
│   │
│   ├── memory/
│   │   ├── vector_db.py             # ChromaDB + embeddings interface
│   │   ├── consolidator.py          # Dedup/merge/prune/summarize logic
│   │   └── sleep_cycle.py           # Background consolidation thread
│   │
│   ├── voice/
│   │   ├── stt.py                   # faster-whisper STT
│   │   ├── tts.py                   # Piper TTS with barge-in support
│   │   ├── wake_word.py             # Porcupine + Whisper fallback
│   │   ├── states.py                # SLEEPING/LISTENING/THINKING/SPEAKING state machine
│   │   └── indicator.py             # Animated terminal status bar
│   │
│   └── utils/
│       └── logger.py                # Structured logging
│
├── data/
│   └── chroma/                      # Persistent vector memory (auto-created)
│
├── logs/                            # Session log files
└── scripts/
    ├── setup_voice.py               # Voice model setup guide
    └── setup_wakeword.py            # Porcupine API key guide
```

---

## ⚙️ Installation

### Prerequisites
- Python 3.10+
- Windows 10/11
- Git installed and on PATH
- OpenAI API key

### 1. Clone the repository
```bash
git clone https://github.com/mohitrock850/echo.git
cd echo
```

### 2. Create virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -e .
```

### 4. Install optional Phase 4 dependencies
```bash
pip install psutil pycaw comtypes Pillow pyperclip
```

### 5. Download Piper TTS voice model
```bash
python scripts/setup_voice.py
```

### 6. Set up wake word (optional but recommended)
```bash
python scripts/setup_wakeword.py
# Get free API key at: https://console.picovoice.ai
```

### 7. Configure environment
```bash
cp .env.example .env
# Edit .env with your keys (see Configuration below)
```

### 8. Run ECHO
```bash
python main.py
```

---

## 🔧 Configuration

Create a `.env` file in the project root:

```env
# ── Required ──────────────────────────────────────────
OPENAI_API_KEY=sk-...                    # OpenAI API key
OPENAI_MODEL=gpt-4o-mini                 # LLM model (default: gpt-4o-mini)

# ── Wake Word ─────────────────────────────────────────
PICOVOICE_ACCESS_KEY=your_key_here       # Free at console.picovoice.ai
WAKE_WORD_MODEL=models/Hey-Echo_en_windows_v4_0_0.ppn

# ── GitHub Integration ────────────────────────────────
GITHUB_TOKEN=ghp_...                     # Free at github.com/settings/tokens (repo scope)
DEFAULT_CLONE_DIR=D:/Projects            # Where repos are cloned

# ── Proactive Scheduler ───────────────────────────────
BRIEFING_HOUR=9                          # Daily briefing hour (24h)
BRIEFING_MINUTE=0                        # Daily briefing minute
```

---

## 🔨 All 45+ Tools

### ⏰ Time & System (2)
| Tool | Description |
|---|---|
| `get_current_time` | Current date and time |
| `get_system_info` | OS, CPU model, RAM |

### 🌐 Web (2)
| Tool | Description |
|---|---|
| `web_search` | DuckDuckGo web search |
| `get_weather` | Weather by city name |

### 🔔 Reminders (4)
| Tool | Description |
|---|---|
| `add_reminder` | Add to simple reminder list |
| `list_reminders` | Show all reminders |
| `delete_reminder` | Remove by text match |
| `clear_reminders` | Clear all reminders |

### 📁 File System (8)
| Tool | Description |
|---|---|
| `read_file` | Read file contents |
| `write_file` | Create or overwrite file |
| `delete_file` | Delete a file |
| `list_directory` | List folder contents |
| `file_info` | Size, dates, permissions |
| `create_directory` | Make new folder |
| `delete_directory` | Remove folder |
| `search_files` | Find files by name/extension |

### 🧠 Memory (1)
| Tool | Description |
|---|---|
| `remember_fact` | Store a personal fact in ChromaDB |

### 🐙 GitHub + VSCode (13)
| Tool | Description |
|---|---|
| `clone_repo` | Clone GitHub repo locally |
| `open_in_vscode` | Open folder in VS Code |
| `git_status` | Show changed files + branch |
| `git_commit` | Stage and commit changes |
| `git_push` | Push to GitHub |
| `git_pull` | Pull latest changes |
| `create_branch` | Create and switch branch |
| `list_branches` | Show all local branches |
| `git_log` | Show recent commits |
| `github_search_repos` | Search public GitHub repos |
| `list_my_repos` | List your GitHub repos |
| `list_repo_structure` | Show file tree |
| `github_repo_info` | Remote repo info without cloning |

### 💻 System Control (9)
| Tool | Description |
|---|---|
| `open_application` | Open any app by name |
| `set_volume` | Set volume 0-100 |
| `mute_volume` | Toggle mute |
| `take_screenshot` | Screenshot to Desktop |
| `get_battery_status` | Battery % and time remaining |
| `list_running_processes` | Show what's running |
| `kill_process` | Terminate a process |
| `lock_computer` | Lock Windows screen |
| `get_system_stats` | Live CPU/RAM/disk |

### 📋 Clipboard (3)
| Tool | Description |
|---|---|
| `read_clipboard` | Read clipboard contents |
| `write_clipboard` | Copy text to clipboard |
| `clear_clipboard` | Empty the clipboard |

### 🐍 Code Runner (3)
| Tool | Description |
|---|---|
| `run_python_code` | Execute Python snippet |
| `run_python_file` | Run a .py file |
| `run_shell_command` | Run terminal command |

### 🔔 Proactive Scheduler (3)
| Tool | Description |
|---|---|
| `schedule_reminder` | Set timed voice alert |
| `list_scheduled_reminders` | List pending alerts |
| `cancel_scheduled_reminder` | Cancel by text match |

---

## 📐 Phases Explained

ECHO was built in 6 phases, each adding a new capability layer:

| Phase | Name | What was added |
|---|---|---|
| **1** | Voice Pipeline | STT + TTS + GPT-4o + LangGraph + 12 base tools |
| **2** | Wake Word | Porcupine wake word + hands-free conversation loop + barge-in |
| **3** | GitHub + VSCode | 13 git/GitHub tools + VSCode launcher |
| **4** | System Control | 15 tools: apps, volume, screenshot, processes, clipboard, code runner |
| **5** | Memory Sleep Cycle | Consolidation, dedup, merge, prune while Echo sleeps |
| **6** | Proactive Assistant | Battery/CPU/RAM alerts + timed reminders + daily briefing |

---

## 🐛 Troubleshooting

**"Failed to connect to Ollama"**
> This error means your `vector_db.py` is still configured for Ollama embeddings. Use the OpenAI version — delete `data/chroma/` and restart.

**First word gets cut off every time**
> Increase `TTS_DRAIN_DELAY` in `main.py` from `0.4` to `0.6`.

**Git commands fail with "unsafe repository"**
> Run once: `git config --global --add safe.directory *`

**Volume/mute not working**
> Install pycaw for precise control: `pip install pycaw comtypes`

**Wake word not detecting**
> Check `PICOVOICE_ACCESS_KEY` in `.env`. Falls back to Whisper keyword spotting automatically.

**"Open Word" not working**
> Office apps need the Windows Registry lookup. Ensure you're on the latest `system_control.py`.

---

## 🔮 Roadmap

- [ ] **Phase 7** — Browser control (open tabs, read pages, fill forms)
- [ ] **Phase 7** — Email/Calendar integration (Gmail, Google Calendar)
- [ ] **Phase 7** — Multi-language support (Hindi + English)
- [ ] **Phase 7** — Local document Q&A (ask questions about your PDFs)
- [ ] **Phase 8** — Mobile companion app (wake Echo from phone)
- [ ] **Phase 8** — Docker support for easy deployment

---

## 📄 License

Distributed under the **MIT License**. See `LICENSE` for more information.

---

<div align="center">

**Built with ❤️ by Mohit**

*From zero to a fully autonomous voice assistant — one phase at a time.*

</div>
