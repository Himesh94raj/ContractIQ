# Project materials and dependencies

The sample agreements and evaluation amendment are original fictional examples. No customer documents, real credentials or third-party interface assets are included. Regenerate the six fixtures with the development dependencies and `python scripts/samples.py`.

The app uses React, Tailwind CSS, Vite, Lucide icons, Inter from Fontsource and Mozilla PDF.js. The prebuilt ZIP includes copies of their available package notices. Source builds resolve the frontend dependencies from the lockfile.

The backend uses PyMuPDF for PDF parsing, Tesseract for optional OCR, FastEmbed to load the all-MiniLM-L6-v2 ONNX model, SQLAlchemy, pgvector, FastAPI, Celery and other packages listed in the requirements files. Model weights are fetched on first use or during a container build. They are not included in this archive.

Review each dependency's terms for your distribution. In particular, check PyMuPDF's licensing options and any obligations for network use before releasing a hosted service. No project-wide license is selected here. The repository owner should choose one compatible with the dependencies before public redistribution.

