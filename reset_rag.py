import os
import shutil
import subprocess
import time
import sys
sys.stdout.reconfigure(encoding='utf-8')
# -----------------------------
# CONFIG
# -----------------------------
PERSIST_DIR = "chroma_db"
DOCS_FOLDER = "docs"
OLLAMA_URL = "http://127.0.0.1:11434"

# -----------------------------
# 1. Kill stuck Ollama processes
# -----------------------------
print("Stopping Ollama processes...")
subprocess.run(["taskkill", "/F", "/IM", "ollama.exe"], capture_output=True)

time.sleep(2)

# -----------------------------
# 2. Clean Chroma DB
# -----------------------------
if os.path.exists(PERSIST_DIR):
    print("Deleting Chroma DB...")
    shutil.rmtree(PERSIST_DIR, ignore_errors=True)

# -----------------------------
# 3. Ensure docs folder exists
# -----------------------------
os.makedirs(DOCS_FOLDER, exist_ok=True)

# -----------------------------
# 4. Force clean env (important on Windows)
# -----------------------------
os.environ.pop("OLLAMA_HOST", None)
os.environ.pop("OLLAMA_BASE_URL", None)

# -----------------------------
# 5. Test Ollama server
# -----------------------------
print("Testing Ollama connection...")

try:
    import requests
    r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
    print("Ollama OK:", r.status_code)
except Exception as e:
    print("WARNING: Ollama not reachable:", e)

print("\nRESET COMPLETE")
print("Now run: streamlit run app.py")