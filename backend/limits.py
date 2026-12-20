"""Bound peak memory on the single-worker host."""

import os

HOSTED = os.getenv("HOSTED_WORKSPACE") == "1"
DEMO = os.getenv("PUBLIC_DEMO") == "1"
SMALL = DEMO or HOSTED
MAX_MB = 3 if DEMO else 5 if HOSTED else 20
MAX_PAGES = 20 if DEMO else 50 if HOSTED else 150
MAX_SCANS = 3 if DEMO else 5 if HOSTED else 25
MAX_CHUNKS = 200 if DEMO else 500 if HOSTED else 2200
MAX_VERSIONS = 10 if DEMO else 30 if HOSTED else 60
