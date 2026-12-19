"""Start a local, single-user demo on the loopback interface."""
import os
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root))
if not (root / "frontend/dist/index.html").is_file():
    sys.exit("Build the frontend first with npm ci and npm run build inside frontend.")
from backend.search import ENCODER, embed  # noqa: E402

if ENCODER == "minilm":
    print("Preparing MiniLM. The first run downloads model weights.")
    try:
        embed(["contract"])
    except Exception:
        sys.exit("Model unavailable. Check the network or set EMBEDDER=offline in .env and start again.")
url = "http://127.0.0.1:8000"
print(f"ContractIQ will open at {url}. Close this window or press Ctrl+C to stop.")
threading.Timer(1.5, webbrowser.open, args=(url,)).start()
uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)

