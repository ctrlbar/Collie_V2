import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

# app.py and gpa_scraper.py read data files by relative path and create an
# OpenAI client at import time, so tests run from the backend folder with a
# placeholder key. No test talks to a real outside service.
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
os.environ.pop("COLLIE_API_KEY", None)
os.environ["COLLIE_COLLEGES_PATH"] = str(BACKEND_DIR / "tests" / "fixtures" / "colleges.json")
