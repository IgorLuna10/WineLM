"""Netlify Serverless Function Adapter for WineLM FastAPI Backend."""

import os
import sys
from pathlib import Path

# Add project root to sys.path so app modules import cleanly
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Ensure fallback writable paths for serverless read-only filesystem (/tmp)
os.environ.setdefault("USER_DB_PATH", "/tmp/userdata.sqlite")

try:
    from mangum import Mangum
    from app.main import app

    # Adapt ASGI FastAPI app for Netlify AWS Lambda runtime
    handler = Mangum(app, lifespan="off")
except Exception as exc:  # Graceful error reporting if dependency missing
    def handler(event, context):
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": f'{{"detail": "Netlify function error: {str(exc)}"}}',
        }
