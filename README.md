# JARVIS: A Hotkey AI Assistant for Windows

> Press a shortcut, ask a question, and get an answer from an AI that can see your screen, search your files, and talk back.

**Status:** Planning / Phase 0
**Platform:** Windows 10/11
**Language:** Python 3.11+

---

## 1. What is this?

Jarvis is a desktop assistant that lives in the background and pops up when you press a global hotkey (for example `Ctrl + Space`). Instead of copy-pasting text into a chatbot, you just ask:

- "Why is this error happening in my code?" (it sees your screen)
- "Find my notes about operating systems from last semester." (it searches your files)
- "Check this document for mistakes." (by voice or text)

### Why build it?

- Removes the copy-paste loop when asking AI for help
- Searches local files by **meaning**, not just filename
- Works as one interface for voice, vision, memory, and files
- Strong learning project: desktop programming, LLM apps, RAG, speech, and system design

---

## 2. Features

| # | Feature | Phase | Status |
|---|---------|-------|--------|
| 1 | Global hotkey opens a floating search bar | 1 | Planned |
| 2 | Ask questions, get LLM answers (streaming) | 1 | Planned |
| 3 | Read clipboard / selected text as context | 2 | Planned |
| 4 | **File search: filename + semantic (by meaning)** | 3 | Planned |
| 5 | Screenshot of active window sent with question | 4 | Planned |
| 6 | Conversation memory across windows and files | 5 | Planned |
| 7 | Voice input (speech-to-text) | 6 | Planned |
| 8 | Voice output (text-to-speech) | 6 | Planned |
| 9 | Tools / actions with confirmation (open file, etc.) | 7 | Planned |

---

## 3. Architecture

```
                 +----------------------+
   Hotkey  --->  |      UI Overlay      |  <--- text / voice input
                 +----------+-----------+
                            |
                  +---------v----------+
                  |    Core Orchestrator|   (the "brain loop")
                  +--+----+----+----+--+
                     |    |    |    |
        +------------+  +-+--+ ++---+ +-------------+
        |               |    |      | |             |
   +----v----+   +------v-+ +v------v+ +---v------+ +v---------+
   |   LLM   |   | Screen | | Memory | |File Search| |  Voice   |
   |  Client |   | Capture| | (SQLite)| | (Index)  | | STT/TTS  |
   +---------+   +--------+ +--------+ +----------+ +----------+
```

**Design rule:** every box is a separate module with a simple interface, so you can swap the LLM provider, the speech engine, or the vector database without rewriting the rest.

### The core loop

1. User triggers hotkey and gives input (text, voice, or screen)
2. Orchestrator gathers context (clipboard, screenshot, memory, file search results)
3. Sends everything to the LLM
4. Streams the answer back to the UI (and optionally speaks it)
5. Saves the exchange to memory

---

## 4. Tech Stack (Windows)

| Purpose | Tool | Notes |
|---------|------|-------|
| Language | Python 3.11+ | |
| Global hotkey | `keyboard` or `pynput` | `keyboard` is simplest on Windows |
| UI overlay | `PySide6` (Qt) | Frameless, always-on-top window. `tkinter` is OK for Phase 1 |
| LLM | Anthropic / OpenAI / Gemini API | Keep behind a small `LLMClient` interface |
| Screen capture | `mss` + `pygetwindow` | Fast screenshots of the active window |
| OCR (optional) | `pytesseract` or `easyocr` | If you want text extraction instead of vision |
| File text extraction | `pypdf`, `python-docx`, plain read for code/text | |
| Embeddings | `sentence-transformers` (local, free) | e.g. `all-MiniLM-L6-v2` |
| Vector store | `ChromaDB` | Local, no server needed |
| Keyword search | SQLite FTS5 | Built into Python's `sqlite3` |
| File watching | `watchdog` | Re-index when files change |
| Memory | SQLite | Conversations and file context |
| Speech-to-text | `faster-whisper` (local) | Or a cloud API |
| Text-to-speech | `pyttsx3` (offline, uses Windows voices) | Upgrade later if wanted |
| Config / secrets | `python-dotenv` | API key stays in `.env` |
| Testing | `pytest` | |
| Packaging | `PyInstaller` | Turn it into a `.exe` at the end |

---

## 5. Project Structure

```
jarvis/
|-- README.md
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- main.py                  # entry point
|-- jarvis/
|   |-- __init__.py
|   |-- config.py            # loads settings and .env
|   |-- orchestrator.py      # the core loop
|   |-- hotkey.py            # global hotkey listener
|   |-- ui/
|   |   |-- overlay.py       # floating search bar window
|   |-- llm/
|   |   |-- base.py          # LLMClient interface
|   |   |-- provider.py      # actual API implementation
|   |-- vision/
|   |   |-- screen.py        # screenshot of active window
|   |-- memory/
|   |   |-- store.py         # SQLite conversation memory
|   |-- files/
|   |   |-- scanner.py       # walks folders, finds files
|   |   |-- extractor.py     # pulls text out of pdf/docx/code
|   |   |-- chunker.py       # splits text into chunks
|   |   |-- indexer.py       # embeddings + FTS index
|   |   |-- search.py        # hybrid search (keyword + semantic)
|   |   |-- watcher.py       # keeps index up to date
|   |-- voice/
|   |   |-- stt.py
|   |   |-- tts.py
|   |-- tools/
|       |-- registry.py      # actions the AI may request
|-- tests/
|-- docs/
    |-- architecture.png
    |-- demo.gif
```

---

## 6. Setup (Windows)

### Prerequisites

- Python 3.11 or newer ([python.org](https://www.python.org/downloads/)). Tick **"Add Python to PATH"** during install.
- Git ([git-scm.com](https://git-scm.com/))
- An LLM API key
- VS Code (recommended)

### Steps

```powershell
# 1. Clone and enter the project
git clone https://github.com/<your-username>/jarvis.git
cd jarvis

# 2. Create a virtual environment (keeps your system Python clean)
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up your API key
copy .env.example .env
# open .env and paste your key

# 5. Run
python main.py
```

### `.env.example`

```
LLM_API_KEY=your_key_here
LLM_MODEL=your_model_name
HOTKEY=ctrl+space
INDEXED_FOLDERS=C:\Users\YourName\Documents;C:\Users\YourName\Desktop\Notes
```

### Starter `requirements.txt`

```
python-dotenv
keyboard
PySide6
mss
pygetwindow
pypdf
python-docx
sentence-transformers
chromadb
watchdog
faster-whisper
pyttsx3
pytest
```

> Add the LLM provider's SDK (for example `anthropic` or `openai`) depending on which API you use. Install packages gradually as each phase needs them, not all on day one.

> **Windows note:** the `keyboard` library may need the program to run as Administrator for some global hotkeys. If the hotkey doesn't fire, try running the terminal as Administrator, or switch to `pynput`.

---

## 7. File Search Feature (the main reason for this project)

Normal Windows search only matches **filenames and exact words**. Jarvis will also search by **meaning**.

Example: searching *"notes about process scheduling"* finds `OS_unit3.pdf` even though the filename and text never use that exact phrase.

### How it works

**Indexing (runs in the background):**

1. `scanner.py` walks the folders you list in `INDEXED_FOLDERS` and skips junk (`node_modules`, `.git`, `venv`, system folders, huge files).
2. `extractor.py` pulls text from each supported file type (`.txt`, `.md`, `.pdf`, `.docx`, `.py`, `.cpp`, etc.).
3. `chunker.py` splits long text into overlapping pieces (about 300 to 500 words each).
4. `indexer.py` does two things for each chunk:
   - stores the text in **SQLite FTS5** (fast keyword search)
   - turns it into an **embedding** and stores it in **ChromaDB** (search by meaning)
5. A record of each file's path and last-modified time is kept so only **new or changed files** get re-processed.
6. `watcher.py` uses `watchdog` to update the index when files are created, edited, or deleted.

**Searching:**

1. Your query runs against **both** indexes (keyword and semantic).
2. Results are merged and ranked (a simple approach: reciprocal rank fusion).
3. The UI shows the top matches with filename, path, and the matching snippet.
4. Press Enter to open the file. Optionally, send the top chunks to the LLM and ask it to **answer from your files with citations** (this is RAG).

### Search modes

| Mode | Example | Powered by |
|------|---------|-----------|
| Filename | `resume pdf` | Path index |
| Keyword | `"mutex" "semaphore"` | SQLite FTS5 |
| Semantic | `where did I write about deadlocks` | Embeddings |
| Ask my files | `summarize my DBMS notes on normalization` | Retrieval + LLM |

### Things to handle carefully

- **Privacy:** only index folders the user chooses. Provide an exclude list. Never index password files or browser data.
- **Cloud vs local:** the index stays on your machine. Only the few chunks you send to the LLM leave it, and the UI should show what is being sent.
- **Speed:** first indexing can take minutes. Run it in a background thread and show progress.
- **Scanned PDFs:** these contain images, not text. Handle with OCR later, and skip them at first.

---

## 8. Roadmap and Time Estimate

Assuming roughly **2 to 3 hours per day** alongside college.

| Phase | Goal | Time |
|-------|------|------|
<!-- | **0** | Learn Python basics (coming from C++), set up Git, venv | 1 week |  -->
| **1** | Hotkey opens overlay, text question goes to LLM, answer streams back | 1 week |
| **2** | Clipboard and selected-text context | 3 to 4 days |
| **3** | **File search:** scanner, extractor, keyword search, then semantic search, then watcher | 2 to 3 weeks |
| **4** | Screenshot of active window sent with question | 1 week |
| **5** | Conversation memory across windows/files | 1 week |
| **6** | Voice input and output | 1 to 2 weeks |
| **7** | Tools/actions with confirmation | 1 to 2 weeks |
| **8** | Testing, bug fixing, packaging to `.exe`, README, demo video | 1 to 2 weeks |

**Totals:**
- **Strong MVP (Phases 0 to 4):** about **6 to 8 weeks**. This alone is a solid internship project.
- **Full version (all phases):** about **12 to 16 weeks**.

Because you have 5 to 6 months, this fits, but **don't wait for the full version**. Finish Phase 3 or 4, polish it, then add the rest.

---

## 9. Safety and Privacy Rules

- The AI may **read** by default. Anything that **changes** your system (open, move, delete, run) needs an explicit confirmation popup.
- Never give the AI shell or delete access in early versions.
- API keys live only in `.env`, and `.env` is listed in `.gitignore`.
- Show the user what is being sent to the cloud (screenshot, text chunks).
- Let the user exclude folders and apps from indexing and screenshots.
- Add an `Esc` key to close the overlay instantly, and a tray icon with "Quit".
- Test file-related features on a **dummy folder** first.

---

## 10. Testing and Evaluation

Companies like to see that you measured your work.

- **Unit tests:** extractor, chunker, and search ranking (`pytest`)
- **File search quality:** write about 30 test queries with the file you expect for each. Measure how often the right file appears in the top 1 / top 3 / top 5 (Recall@k). Compare keyword-only vs semantic vs hybrid.
- **Latency:** record how long a search takes and how long the first answer token takes.
- **Resource use:** check RAM and CPU while idle and while indexing (Task Manager).

Put the results table in this README. It will impress more than any feature list.

---

## 11. Known Limitations (fill in as you learn)

- [ ] Scanned PDFs are not indexed yet
- [ ] Hotkey may conflict with other apps
- [ ] Large folders take time to index the first time
- [ ] LLM can be wrong. Always check important answers.

---

## 12. Future Ideas

- Local LLM option (Ollama) for fully offline use
- Wake word ("Hey Jarvis")
- Hinglish / Hindi voice support
- Browser tab context
- Plugin system for custom tools

---

## 13. Resume Bullets (update with your real numbers)

- Built a modular Windows AI assistant in Python with global-hotkey overlay, screen understanding, and voice I/O
- Implemented hybrid file search (SQLite FTS5 + vector embeddings) over N documents, reaching X% Recall@5 with Y ms median latency
- Designed pluggable LLM, vision, memory, and speech components behind clean interfaces
- Added confirmation-based tool execution to keep AI actions safe

---

## 14. License

MIT (change if you prefer)

---

## 15. Acknowledgements

Built as a learning project. Libraries used: Qt/PySide6, ChromaDB, sentence-transformers, faster-whisper, watchdog, and others listed above.
