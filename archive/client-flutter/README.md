# WineLM Mobile & Web Client 🍷

A **single, unified Flutter codebase** targeting **iOS, Web, and Android** with Apple Human Interface Guidelines (Cupertino).

---

## Architecture Overview

```
                                [ Single Dart Codebase ]
                                           │
                  ┌────────────────────────┼────────────────────────┐
                  ▼                        ▼                        ▼
               iOS App                  Web App                Android App
         (Native Metal 120Hz)      (WASM / CanvasKit)          (Native ART)
                  │                        │                        │
                  └────────────────────────┬────────────────────────┘
                                           │  JSON REST (HTTP / Multipart)
                                           ▼
                       ┌───────────────────────────────────────┐
                       │   WineryVLM Python FastAPI Backend    │
                       │   (Holds all data & intelligence)     │
                       ├───────────────────────────────────────┤
                       │  • Master Wine Catalog (wines.sqlite) │
                       │  • Legal eAmbrosia Appellations Index │
                       │  • Persistent Scan History            │
                       │  • User Cellar Inventory              │
                       │  • Zero-Hallucination VLM Pipeline    │
                       └───────────────────────────────────────┘
```

---

## 1. Prerequisites & Free Installation

Flutter is 100% free under the BSD-3 Clause License. On macOS:

```bash
# Install Flutter via Homebrew (Free)
brew install --cask flutter

# Verify your environment
flutter doctor
```

---

## 2. Running the Client

### Step 1: Start the FastAPI Backend
From the repository root:
```bash
# In first terminal
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Step 2: Run on Web (Instant in Chrome)
```bash
cd client
flutter run -d chrome
```

### Step 3: Run on iOS Simulator / Physical iPhone
```bash
cd client
flutter run -d ios
# Or to target a specific iPhone simulator
flutter run -d "iPhone 16 Pro"
```

---

## 3. Features Implemented

* **Single Codebase**: Eliminates managing separate React and Swift apps. One UI codebase runs on both mobile and web.
* **Backend Holds Information**: The client is thin and fast. The Python backend stores scan history, master wine catalog, and cellar inventory in SQLite.
* **Cupertino Design**: Native iOS navigation bars, haptic feedback, tab bars, and Burgundy aesthetics.
* **Dual-Photo Ingestion**: Captures front and back labels to maximize confidence and avoid hallucinated facts.
* **Direct Cellar Sync**: One-tap saving from the scan explanation view into the backend cellar inventory.
