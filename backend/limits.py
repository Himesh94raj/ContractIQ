"""Keep the public demo small enough to share one free web instance."""

import os

DEMO = os.getenv("PUBLIC_DEMO") == "1"
MAX_MB = 3 if DEMO else 20
MAX_PAGES = 20 if DEMO else 150
MAX_SCANS = 3 if DEMO else 25
MAX_CHUNKS = 200 if DEMO else 2200
MAX_VERSIONS = 10 if DEMO else 60
