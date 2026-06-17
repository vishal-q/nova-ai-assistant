<div align="center">

<!-- Animated Banner -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0A84FF,100:7C3AED&height=200&section=header&text=NOVA%20AI%20Assistant&fontSize=50&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Offline-First%20Voice%20AI%20%7C%20Built%20with%20Python&descAlignY=55&descAlign=50" width="100%"/>

<!-- Badges Row 1 -->
<p>
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/Ollama-LLaMA3-black?style=for-the-badge&logo=ollama&logoColor=white"/>
  <img src="https://img.shields.io/badge/Whisper-OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white"/>
  <img src="https://img.shields.io/badge/Status-Active-22C55E?style=for-the-badge"/>
</p>

<!-- Badges Row 2 -->
<p>
  <img src="https://img.shields.io/badge/Offline-100%25-0A84FF?style=for-the-badge&logo=wifi&logoColor=white"/>
  <img src="https://img.shields.io/badge/Voice-Enabled-AA00FF?style=for-the-badge&logo=googlepodcasts&logoColor=white"/>
  <img src="https://img.shields.io/badge/ChromaDB-Memory-F97316?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white"/>
</p>

<br/>

<!-- Demo GIF placeholder — replace with actual screen recording -->
<img src="https://raw.githubusercontent.com/andreasbm/readme/master/assets/lines/rainbow.png" width="100%"/>

</div>

<br/>

<div align="center">
  <h2>🤖 What is NOVA?</h2>
  <p><i>A fully offline, production-grade AI Voice Assistant — like Jarvis from Iron Man,<br/>built entirely with free & open-source technologies.</i></p>
</div>

<br/>

---

## ✨ Features at a Glance

<table>
<tr>
<td width="50%">

### 🎙️ Voice Intelligence
- 🔊 **Wake Word** — Say *"Hey Nova"* to activate
- 🧠 **Speech-to-Text** — OpenAI Whisper (offline)
- 💬 **Natural Language** — LLaMA 3 via Ollama
- 🗣️ **Female Voice** — Microsoft Zira TTS
- 🌐 **Languages** — English, Hindi, Hinglish

</td>
<td width="50%">

### ⚡ Smart Actions
- 🖥️ Open / Close any application
- 🔉 Volume control (increase/decrease/mute)
- 🎵 Music playback control
- 📸 Screenshot capture
- 🌍 Web & YouTube search
- 🔒 Lock / Shutdown / Restart PC

</td>
</tr>
<tr>
<td width="50%">

### 🧠 AI Memory
- 💾 **ChromaDB** — Vector-based semantic memory
- 🔍 **Semantic Search** — Finds relevant memories
- 📝 **Conversation History** — Remembers context
- 👤 **User Preferences** — Stores your favorites

</td>
<td width="50%">

### 🎨 JARVIS-Style UI
- 🔵 **Animated Orb** — Reacts to voice states
- 📊 **Live Waveform** — Real-time audio bars
- 💬 **Chat Log** — Text + Voice simultaneously
- 🖱️ **Draggable Window** — Always on top
- 🌙 **Dark Theme** — Pure black JARVIS aesthetic

</td>
</tr>
</table>

---

## 🏗️ Architecture

```
╔══════════════════════════════════════════════════════════════╗
║                    NOVA SYSTEM ARCHITECTURE                  ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║   🎙 MICROPHONE INPUT                                        ║
║        │                                                     ║
║        ▼                                                     ║
║   ┌─────────────────┐                                        ║
║   │  WAKE WORD      │ ◄── OpenWakeWord (ONNX Model)          ║
║   │  DETECTION      │     + Custom "Hey Nova" Training       ║
║   └────────┬────────┘                                        ║
║            │  Triggered!                                     ║
║            ▼                                                 ║
║   ┌─────────────────┐                                        ║
║   │  VOICE RECORDER │ ◄── PyAudio + VAD (silence detection) ║
║   └────────┬────────┘                                        ║
║            │  audio.wav                                      ║
║            ▼                                                 ║
║   ┌─────────────────┐                                        ║
║   │  SPEECH-TO-TEXT │ ◄── faster-whisper (tiny model)        ║
║   └────────┬────────┘                                        ║
║            │  "Open Chrome"                                  ║
║            ▼                                                 ║
║   ┌─────────────────┐    ┌──────────────────┐                ║
║   │ INTENT ROUTER   │    │  MEMORY RETRIEVER│                ║
║   │ (Rule + LLM)    │◄───│  (ChromaDB)      │                ║
║   └────────┬────────┘    └──────────────────┘                ║
║            │  {intent: "open_app", app: "chrome"}            ║
║            ▼                                                 ║
║   ┌─────────────────┐    ┌──────────────────┐                ║
║   │  ACTION ENGINE  │    │   LOCAL LLM      │                ║
║   │  (Tools)        │    │   (Ollama/LLaMA3)│                ║
║   └────────┬────────┘    └──────────────────┘                ║
║            │  "Opening Chrome, boss!"                        ║
║            ▼                                                 ║
║   ┌─────────────────┐    ┌──────────────────┐                ║
║   │   TTS SPEAKER   │    │   UI DISPLAY     │                ║
║   │  (Zira Female)  │    │  (JARVIS Orb)    │                ║
║   └─────────────────┘    └──────────────────┘                ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

---

## 🛠️ Tech Stack

<div align="center">

| Layer | Technology | Purpose |
|:---:|:---:|:---:|
| 🧠 **AI Brain** | Ollama + LLaMA 3 | Local LLM inference |
| 🎙️ **Wake Word** | OpenWakeWord | "Hey Nova" detection |
| 🗣️ **STT** | faster-whisper | Speech → Text |
| 🔊 **TTS** | pyttsx3 (Zira) | Text → Female Voice |
| 💾 **Memory** | ChromaDB | Vector semantic memory |
| 🗄️ **Database** | SQLite | Fallback storage |
| 🖥️ **UI** | tkinter + Canvas | JARVIS animated window |
| 🎵 **Audio** | PyAudio + NumPy | Mic input + processing |
| 🤖 **Automation** | PyAutoGUI | System control |
| 🔉 **Volume** | pycaw | Windows Core Audio |
| 🔍 **Search** | DuckDuckGo API | No-key web search |
| ⚙️ **Backend** | Python 3.11 | Core language |

</div>

---

## 🚀 Quick Start

### Prerequisites
```bash
# 1. Install Python 3.11+
# Download from https://python.org

# 2. Install Ollama
# Download from https://ollama.com

# 3. Pull AI Model
ollama pull llama3
```

### Installation
```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/nova-ai-assistant.git
cd nova-ai-assistant

# Install dependencies
pip install -r requirements.txt

# Run setup (downloads Whisper model, verifies everything)
python setup.py
```

### Run NOVA
```bash
# Terminal 1 — Start Ollama
ollama serve

# Terminal 2 — Start NOVA with UI
python main_ui.py

# Or text mode (no microphone needed)
python main.py --text "What time is it?"
```

---

## 🎯 Supported Commands

<details>
<summary>📋 <b>Click to expand all commands</b></summary>

### ⏰ Time & Date
```
"What time is it?"          → Current time
"What's today's date?"      → Today's date
```

### 🔊 Volume Control
```
"Increase volume"           → Volume up
"Decrease volume"           → Volume down
"Mute"                      → Mute audio
"Set volume to 50"          → Set to 50%
```

### 🎵 Music
```
"Play music"                → Resume playback
"Play Tum Hi Ho"            → Search on YouTube
"Pause music"               → Pause
"Stop music"                → Stop
```

### 💻 Applications
```
"Open Chrome"               → Launch Chrome
"Open Spotify"              → Launch Spotify
"Open VS Code"              → Launch VS Code
"Close Chrome"              → Kill Chrome process
```

### 🌐 Web & Search
```
"Search Python tutorials"   → DuckDuckGo search
"Search YouTube Arijit"     → YouTube search
"Open browser"              → Open default browser
```

### 🖥️ System
```
"Take a screenshot"         → Save to Desktop
"Lock screen"               → Lock Windows
"Shutdown PC"               → Shutdown (5s delay)
"Restart PC"                → Restart (5s delay)
```

### 🧠 Memory
```
"Remember my name is Rahul" → Store in memory
"My favorite singer is Arijit Singh"
"What's my favorite singer?" → Recall from memory
```

### 💬 Conversation
```
"How are you?"              → AI response (boss!)
"Tell me a joke"            → LLaMA 3 responds
"What is machine learning?" → Explained in simple terms
```

</details>

---

## 📁 Project Structure

```
nova_assistant/
│
├── 🚀 main.py                    ← Core orchestrator
├── 🎨 main_ui.py                 ← UI mode launcher
├── ⚙️  setup.py                   ← Auto-setup script
├── 🧪 test_nova.py               ← Module test suite
├── 📋 requirements.txt           ← All dependencies
│
├── 📂 config/
│   └── settings.py               ← Global configuration
│
├── 📂 wakeword/
│   ├── detector.py               ← OpenWakeWord engine
│   ├── listener.py               ← Wake coordinator
│   └── train_hey_nova.py         ← Custom wake word trainer
│
├── 📂 speech/
│   ├── mic.py                    ← PyAudio mic stream
│   ├── recorder.py               ← VAD-based recorder
│   └── transcriber.py            ← Whisper STT
│
├── 📂 brain/
│   ├── llm.py                    ← Ollama LLM client
│   └── intent_router.py          ← Intent classifier
│
├── 📂 tools/
│   ├── apps.py                   ← App launcher
│   ├── browser.py                ← Browser control
│   ├── music.py                  ← Music control
│   ├── system.py                 ← System actions
│   └── web_search.py             ← DuckDuckGo search
│
├── 📂 memory/
│   ├── store.py                  ← ChromaDB writer
│   └── retrieve.py               ← Semantic retrieval
│
├── 📂 tts/
│   └── speaker.py                ← Female TTS engine
│
└── 📂 ui/
    └── nova_ui.py                ← JARVIS animated UI
```

---

## 🔄 Pipeline Flow

```
User: "Hey Nova, open Chrome"
  │
  ├─[1] Wake Word Detected ──────── OpenWakeWord (0ms latency)
  │
  ├─[2] Voice Recorded ─────────── PyAudio + VAD (auto-stop)
  │
  ├─[3] Transcribed ────────────── Whisper tiny (~1-2 sec)
  │        └── "open chrome please"
  │
  ├─[4] Intent Classified ─────── Rule Engine (instant)
  │        └── {intent: "open_app", app: "chrome"}
  │
  ├─[5] Memory Checked ─────────── ChromaDB semantic search
  │
  ├─[6] Action Executed ────────── subprocess.Popen("chrome.exe")
  │
  ├─[7] Response Generated ─────── "Opening Chrome, boss!"
  │
  ├─[8] Text Displayed ─────────── Chat window (instant)
  │
  └─[9] Voice Spoken ───────────── Zira female TTS
```

---

## 🧪 Run Tests

```bash
python test_nova.py              # Run all tests
python test_nova.py --test tts   # Test voice only
python test_nova.py --test llm   # Test AI brain
python test_nova.py --test intent # Test intent routing
python test_nova.py --test memory # Test memory system
```

---

## 🔧 Configuration

Edit `config/settings.py` to customize:

```python
OLLAMA_MODEL = "llama3"          # AI model (try "qwen2:1.5b" for speed)
WHISPER_MODEL_SIZE = "tiny"      # STT model (tiny/base/small)
WAKE_WORD_THRESHOLD = 0.5        # Wake sensitivity (0.0-1.0)
SILENCE_DURATION = 2.0           # Seconds before recording stops
TTS_ENGINE = "pyttsx3"           # Voice engine
```

---

## 🗺️ Roadmap

- [x] Wake word detection
- [x] Speech-to-text (Whisper)
- [x] Local LLM (LLaMA 3)
- [x] Intent classification
- [x] System automation
- [x] ChromaDB memory
- [x] JARVIS-style UI
- [x] Female voice (Zira)
- [x] Hindi/Hinglish support
- [ ] Android app support
- [ ] GPU acceleration
- [ ] Custom wake word (improved)
- [ ] Reminder & alarm system
- [ ] WhatsApp integration

---

## 🤝 Contributing

```bash
# Fork the repo
# Create your branch
git checkout -b feature/amazing-feature

# Commit changes
git commit -m "Add amazing feature"

# Push and open PR
git push origin feature/amazing-feature
```

---

## 📜 License

```
MIT License — Free to use, modify, and distribute.
```

---

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:7C3AED,100:0A84FF&height=100&section=footer" width="100%"/>

**Built with ❤️ using 100% Free & Open-Source Technologies**

⭐ **Star this repo if you found it useful!** ⭐

[![GitHub stars](https://img.shields.io/github/stars/YOUR_USERNAME/nova-ai-assistant?style=social)](https://github.com/YOUR_USERNAME/nova-ai-assistant)

</div>
