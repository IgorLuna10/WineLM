# WineLM Golden-Set Evaluation Harness (F24)

This harness evaluates extraction & identification accuracy, unidentified rate, cascade escalation rate, latency, and per-scan USD cost before any model or prompt change ships.

## Adding your private golden set (30–50 bottles)

Create `eval/cases.jsonl` (gitignored) and place your private bottle photos in `eval/images/` (gitignored). Each line is a JSON object:

```json
{"id": "san_ghjuva_2025", "images": ["eval/images/san_ghjuva_front.jpg", "eval/images/san_ghjuva_back.jpg"], "expected": {"producer": "San Ghjuvà", "vintage": 2025, "appellation": "Île de Beauté", "wine_type": "white", "grapes": ["Vermentinu"]}}
```

## Running

```bash
# Offline mock smoke run (CI / sanity check)
python eval/run_eval.py --cases eval/cases.sample.jsonl

# Live Gemini baseline against your private golden set
GEMINI_API_KEY=... python eval/run_eval.py --live --cases eval/cases.jsonl --out eval/baseline.json

# Test model cascade before enabling in production (F23)
GEMINI_API_KEY=... GEMINI_MODEL_CASCADE=gemini-3.1-flash-lite,gemini-3.5-flash \
  python eval/run_eval.py --live --cases eval/cases.jsonl --out eval/cascade.json
```
