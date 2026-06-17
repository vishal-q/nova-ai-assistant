# NOVA AI Voice Assistant — Complete Technical Document
### Interview Preparation Guide

---

## 1. PROJECT OVERVIEW

**Project Name:** NOVA — Offline-First AI Voice Assistant  
**Type:** Desktop AI Assistant (like Google Assistant / Siri but fully offline)  
**Language:** Python  
**Platform:** Windows  
**Status:** Production-Ready MVP  

### Ek Line mein explain karo:
> "Maine ek complete AI voice assistant banaya jo 100% offline kaam karta hai, jisme wake word detection, speech recognition, local LLM, text-to-speech, memory system, aur desktop automation sab kuch hai."

---

## 2. TECHNOLOGIES USED (with reasons)

### A. Programming Language
| Technology | Version | Kyun Use Kiya |
|---|---|---|
| **Python** | 3.11 | AI/ML libraries ka best ecosystem, rapid development |

---

### B. AI / Machine Learning

| Technology | Kaam | Kyun |
|---|---|---|
| **Ollama** | Local LLM server run karta hai | Free, offline, easy model management |
| **LLaMA 3** (Meta) | AI brain — natural language understanding | Best open-source LLM, offline kaam karta hai |
| **faster-whisper** | Speech-to-Text (STT) | OpenAI Whisper ka fast version, CTranslate2 backend |
| **OpenWakeWord** | Wake word detection | Offline wake word engine, ONNX models |
| **pyttsx3** | Text-to-Speech (TTS) | Windows SAPI se female voice, 100% offline |

---

### C. Memory / Database

| Technology | Kaam | Kyun |
|---|---|---|
| **ChromaDB** | Vector database for semantic memory | Similarity search karta hai — "Play my favorite singer" jaisi queries ke liye |
| **SQLite** | Relational database fallback | Python built-in, lightweight, no setup |

---

### D. Audio Processing

| Technology | Kaam | Kyun |
|---|---|---|
| **PyAudio** | Microphone input capture | PortAudio wrapper, real-time audio stream |
| **NumPy** | Audio signal processing (RMS calculation) | Fast array operations |
| **sounddevice** | Audio playback | TTS output play karna |
| **soundfile** | WAV file read/write | Audio format handling |

---

### E. Automation / System Control

| Technology | Kaam | Kyun |
|---|---|---|
| **PyAutoGUI** | Screen automation, media keys | Cross-platform GUI automation |
| **keyboard** | Global hotkeys, media control | Low-level keyboard events |
| **pycaw** | Windows volume control | Core Audio API access |
| **subprocess** | App launch/close | OS-level process management |
| **ctypes** | Windows API calls (lock screen) | Direct Windows system calls |

---

### F. Web / Search

| Technology | Kaam | Kyun |
|---|---|---|
| **duckduckgo-search** | Web search without API key | Free, no registration, privacy-focused |
| **requests** | Ollama REST API calls | HTTP client for LLM communication |
| **webbrowser** | Browser control | YouTube/Google search open karna |

---

### G. UI

| Technology | Kaam | Kyun |
|---|---|---|
| **tkinter** | Desktop GUI window | Python built-in, no extra install |
| **Canvas Widget** | Animated JARVIS-style orb | Custom animation with math (sin/cos) |

---

## 3. PROJECT ARCHITECTURE

```
nova_assistant/
│
├── main.py              ← Central orchestrator (main brain)
├── main_ui.py           ← UI mode entry point
│
├── config/
│   └── settings.py      ← All configuration (model names, paths, thresholds)
│
├── wakeword/
│   ├── detector.py      ← OpenWakeWord engine + custom Hey Nova model
│   ├── listener.py      ← Wake word coordinator
│   └── train_hey_nova.py← Custom wake word trainer
│
├── speech/
│   ├── mic.py           ← PyAudio microphone stream
│   ├── recorder.py      ← Voice Activity Detection (VAD) based recorder
│   └── transcriber.py   ← Whisper STT engine
│
├── brain/
│   ├── llm.py           ← Ollama LLM client (REST API)
│   └── intent_router.py ← Intent classification (rule-based + LLM)
│
├── tools/
│   ├── apps.py          ← Application launcher
│   ├── browser.py       ← Browser automation
│   ├── music.py         ← Music/media control
│   ├── system.py        ← Volume, time, screenshot, shutdown
│   └── web_search.py    ← DuckDuckGo search
│
├── memory/
│   ├── store.py         ← ChromaDB/SQLite writer
│   └── retrieve.py      ← Semantic search + context builder
│
├── tts/
│   └── speaker.py       ← Pyttsx3/Piper TTS engine
│
└── ui/
    └── nova_ui.py       ← JARVIS-style animated UI
```

---

## 4. HOW IT WORKS — COMPLETE PIPELINE

```
User bolata hai "Hey Nova"
        ↓
[WAKE WORD DETECTION]
OpenWakeWord sunata hai continuously
        ↓
[VOICE RECORDING]
PyAudio se mic input capture karta hai
Silence detect hone par recording stop
        ↓
[SPEECH TO TEXT]
faster-whisper audio → text convert karta hai
"Open Chrome please"
        ↓
[INTENT CLASSIFICATION]
Rule-based engine check karta hai patterns
→ Intent: "open_app", App: "chrome"
        ↓
[ACTION EXECUTION]
subprocess.Popen("chrome.exe")
        ↓
[MEMORY STORAGE]
ChromaDB mein conversation save hota hai
        ↓
[TEXT TO SPEECH]
pyttsx3 Zira female voice se bolti hai
"Opening Chrome for you boss"
        ↓
[UI UPDATE]
Chat window mein text display hota hai
Orb animation state change hoti hai
```

---

## 5. KEY CONCEPTS — INTERVIEW QUESTIONS

### Q1: Wake Word Detection kya hai aur kaise kaam karta hai?
**A:** Wake word detection ek always-on background service hai jo continuously microphone sun ta hai. Jab user "Hey Nova" bolta hai, OpenWakeWord library ONNX neural network model se audio features extract karta hai aur similarity score calculate karta hai. Agar score threshold (0.5) se zyada ho, toh pipeline trigger hoti hai.

### Q2: Speech-to-Text mein kis model ka use kiya?
**A:** OpenAI ka Whisper model use kiya, specifically `faster-whisper` library jo CTranslate2 backend use karti hai. Yeh original Whisper se 4x faster hai. `tiny` model (~39MB) use kiya kyunki speed priority thi. Audio 16kHz mono WAV format mein save hota hai phir Whisper transcribe karta hai.

### Q3: LLM (Large Language Model) kaise integrate kiya?
**A:** Ollama local server use kiya jo port 11434 pe REST API expose karta hai. Python `requests` library se HTTP POST request bhejte hain `/api/chat` endpoint pe. Response JSON mein aata hai. No cloud, no API key — completely offline.

```python
requests.post("http://localhost:11434/api/chat", json={
    "model": "llama3",
    "messages": [{"role": "user", "content": "how are you"}]
})
```

### Q4: Intent Classification kaise kaam karta hai?
**A:** 2-layer system hai:
- **Layer 1 — Rule-based:** Regex patterns check karta hai. Fast, instant. "Open Chrome" → `open_app`
- **Layer 2 — LLM-based:** Agar rule match nahi hua toh LLM ko structured JSON prompt bhejte hain

### Q5: Memory System kaise kaam karta hai?
**A:** ChromaDB (vector database) use kiya. Har conversation text ko embedding (numerical vector) mein convert karta hai. Jab user pucha "Play my favorite singer", ChromaDB cosine similarity se "favorite_singer = Arijit Singh" dhundh leta hai. Yeh semantic search hai — exact keyword match nahi chahiye.

### Q6: Voice Activity Detection (VAD) kya hai?
**A:** Recording automatically tab stop hoti hai jab user bolna band kare. RMS (Root Mean Square) energy calculate karte hain har audio chunk ka. Jab 2 seconds tak RMS threshold se neeche rahe, recording stop ho jaati hai.

```python
rms = np.sqrt(np.mean(audio ** 2))
if rms < SILENCE_THRESHOLD:
    silence_chunks += 1
```

### Q7: UI kaise banaya?
**A:** Python built-in `tkinter` library use ki. JARVIS-style circular ring `Canvas` widget se banaya. Animation `after()` method se 30fps pe chalti hai. `math.sin()` aur `math.cos()` se waveform bars, pulse effects, rotating arcs calculate kiye. Window title bar hide kiya `overrideredirect(True)` se — draggable window banaya.

### Q8: Multi-threading kaise handle kiya?
**A:** Multiple threads parallel mein kaam karte hain:
- Main thread → UI (tkinter mainloop)
- Thread 2 → Wake word detection (background daemon)
- Thread 3 → Pipeline execution (record/transcribe/LLM)
- Thread 4 → TTS playback

`threading.Event` use kiya wake word signal ke liye. `queue.Queue` use kiya UI updates ke liye (thread-safe).

### Q9: Fallback mechanism kya hai?
**A:** Har module mein fallback chain hai:
- Wake word: OpenWakeWord → Vosk → Energy threshold
- STT: faster-whisper → openai-whisper → Vosk
- TTS: Piper → Coqui → pyttsx3 → print to console
- Memory: ChromaDB → SQLite

### Q10: Project completely offline kyun hai?
**A:** Koi paid API use nahi kiya. LLM Ollama se locally run hota hai. STT Whisper locally run hota hai. TTS pyttsx3 Windows SAPI use karta hai. Memory ChromaDB local folder mein store hoti hai. Sirf web search ke liye internet chahiye.

---

## 6. DESIGN PATTERNS USED

| Pattern | Kahan Use Kiya |
|---|---|
| **Singleton** | LLMEngine — ek hi instance |
| **Observer** | Wake word → pipeline trigger |
| **Strategy** | STT engine selection (Whisper/Vosk) |
| **Factory** | Memory engine (ChromaDB/SQLite) |
| **Facade** | NOVAOrchestrator sab modules wrap karta hai |
| **Fallback Chain** | Har module mein primary → secondary → tertiary |

---

## 7. CHALLENGES FACED & SOLUTIONS

| Challenge | Problem | Solution |
|---|---|---|
| **LLM Slow** | llama3 response 30-35 sec | `qwen2:1.5b` model use karo — 5-7 sec |
| **PyAudio install** | Windows pe build fail | `pipwin` se install kiya |
| **pyttsx3 multi-thread** | Thread mein crash karta tha | Har call mein naya engine instance banaya |
| **tkinter StringVar** | Tk root se pehle create nahi ho sakta | `run()` method ke andar move kiya |
| **Wake word** | Custom "Hey Nova" model nahi tha | Training script banaya + hey_jarvis proxy |
| **Python PATH** | Windows pe `python` command nahi chala | Full path use kiya + PATH mein add kiya |

---

## 8. FEATURES LIST

- ✅ Custom wake word detection ("Hey Nova")
- ✅ Real-time speech-to-text (Whisper)
- ✅ Local AI brain (LLaMA 3 via Ollama)
- ✅ Intent classification (30+ intents)
- ✅ App launcher/closer
- ✅ Browser automation
- ✅ YouTube/web search
- ✅ Volume control
- ✅ Music playback control
- ✅ System shutdown/restart/lock
- ✅ Screenshot capture
- ✅ Persistent memory (ChromaDB)
- ✅ Conversation history
- ✅ Female voice (Microsoft Zira)
- ✅ JARVIS-style animated UI
- ✅ Text + Voice response simultaneously
- ✅ English + Hindi + Hinglish support
- ✅ 100% offline operation

---

## 9. TECH STACK SUMMARY (One Page)

```
┌─────────────────────────────────────────────────┐
│           NOVA AI VOICE ASSISTANT                │
├─────────────────────────────────────────────────┤
│  LANGUAGE      │  Python 3.11                   │
│  AI MODEL      │  LLaMA 3 (via Ollama)          │
│  WAKE WORD     │  OpenWakeWord (ONNX)            │
│  SPEECH-TO-TEXT│  faster-whisper (Whisper tiny) │
│  TEXT-TO-SPEECH│  pyttsx3 + Microsoft Zira      │
│  MEMORY        │  ChromaDB (Vector DB)           │
│  FALLBACK DB   │  SQLite                         │
│  UI            │  tkinter + Canvas Animation     │
│  AUDIO         │  PyAudio + sounddevice          │
│  AUTOMATION    │  PyAutoGUI + subprocess         │
│  VOLUME        │  pycaw (Windows Core Audio)     │
│  WEB SEARCH    │  DuckDuckGo Search API          │
│  HTTP CLIENT   │  requests                       │
│  SIGNAL PROC.  │  NumPy                          │
└─────────────────────────────────────────────────┘
```

---

## 10. INTERVIEW TIPS

1. **"Maine yeh project kyun banaya?"**
   → "Google Assistant aur Siri cloud pe depend karte hain. Maine ek aisa assistant banana tha jo bina internet ke kaam kare, data private rahe."

2. **"Sabse mushkil part kya tha?"**
   → "Multi-threading aur pyttsx3 ka issue tha. TTS engine background thread mein crash karta tha. Solution: har call mein fresh engine instance banana."

3. **"Isko scale kaise karoge?"**
   → "FastAPI backend add karke Android app se connect kar sakte hain. Docker container mein deploy ho sakta hai."

4. **"Koi improvement?"**
   → "GPU acceleration add karke Whisper large model use kar sakte hain for better accuracy. Streaming TTS add kar sakte hain for faster response."

---

*Document Version: 1.0 | Project: NOVA AI Assistant | Language: Python*
