# ContractIQ

Search a contract, open the exact PDF page supporting a result, and compare two versions side by side. ContractIQ uses local MiniLM embeddings and lexical matching. An optional OpenAI integration turns retrieved passages into short claims with citations.

**Try it in a minute after setup.** Open *Master Services Agreement* and ask “How much notice is required to terminate?” The extract should point to §3.1 on page 3. Compare the document with *Software License Agreement* to see the 30-day and 60-day notice periods. All six included agreements are fictional.

## Run locally

**Windows download** — Extract the ZIP and double-click `Start-ContractIQ.bat`. Install Python 3.12 with its Windows launcher first. The packaged build includes the frontend. A source checkout also needs Node.js 24. The initial run installs dependencies and downloads the embedding model. The server opens http://127.0.0.1:8000 in your browser. Press Ctrl+C in its terminal to stop it.

**Docker Compose** — From the repository root with Docker and Compose installed, run

```sh
docker compose up --build
```

Open http://127.0.0.1:8000 and use http://127.0.0.1:8000/docs for the interactive API. Run `docker compose down` to stop. Named volumes retain the database and PDFs. The default Compose configuration includes PostgreSQL with pgvector, Redis, Celery, English OCR and one web service.

**Source checkout** — Use Python 3.12 and Node.js 24. On macOS or Linux, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cd frontend
npm ci
npm run build
cd ..
python scripts/launch.py
```

The local process uses SQLite and an in-process indexing thread. Install the Tesseract executable with English language data on PATH for scanned documents. For UI development, run `python -m uvicorn backend.main:app --reload` at the repository root and `npm run dev` in `frontend`. Vite proxies API requests to port 8000.

## How to use it

1. Open the account menu and create an account to retain access across devices using the same server. A guest session uses its own browser cookie, which expires after seven days without a refresh.
2. Upload an English PDF. You can enter a counterparty and expiry date. The labels Active, Expiring soon and Expired reflect this editable date, with a 60-day window. Indexed means a searchable file has no expiry date recorded.
3. Ask a question about one version or all current versions. Click any passage to see its source. Native text usually has a highlighted area. OCR results link to a page. A follow-up question starts a fresh search in the displayed PDF.
4. Choose **Overview** for a selection of up to twelve passages. Use **Compare** to review nine topics. Choose **History** to reopen a previous answer. The export button saves Markdown.
5. Use the row menu to edit metadata, add a version, download the PDF or delete that version. Deleting a version removes every saved review that referenced it.

## Answer modes and data flow

- **Original passages** is the default. The web server processes files and search locally. MiniLM weights download from Hugging Face on the first run. No paid API is needed. Set `EMBEDDER=offline` before launch for deterministic term hashing without downloading weights. Use a fresh data directory if changing modes without an existing model cache.
- **AI answers** is optional. Copy `.env.example` to `.env`, set `OPENAI_API_KEY` on the server, restart and enable it under **Account → Answer settings**. Requests send the question, titles, headings, retrieved text and opaque source identifiers to the configured OpenAI model. API charges may apply. The toggle resets on reload. With an unavailable or unverifiable model response the app shows passages and a warning.
- Keep secrets out of Git. Use synthetic or approved documents. Have a person verify the source before relying on a result. A retrieved passage can mention a topic without answering the exact question. The quote validator does not establish legal meaning or detect all unsupported inferences.

## Test and measure

```sh
python -m pytest -q
python -m playwright install chromium
python scripts/browser_check.py
python scripts/browser_check.py --record walkthrough.webm
python -m evaluation.benchmark
python -m evaluation.holdout
```

The tests use a disposable local database by default. To test a separate PostgreSQL database set `TEST_DATABASE_URL` to its connection string. Use `TEST_ENCODER=minilm` to test model retrieval. Use disposable storage, a separate Redis queue and the same shared folder for worker tests. See [test results](docs/validation.md) for the configurations actually exercised.

| Synthetic retrieval check | MiniLM alone | Hybrid | Reranked |
| --- | ---: | ---: | ---: |
| Expected clause ranked first | 77/90 | 90/90 | 90/90 |
| Expected clause in first five | 82/90 | 90/90 | 90/90 |

These are development fixtures. A second synthetic amendment with different wording passed **10 of 12** checks, including all eight answerable questions. Two unsupported questions returned related excerpts. Results do not estimate accuracy on real contracts.

## Engineering notes

- [Requirements, architecture, data model and API](docs/architecture.md)
- [Validation, limitations and portfolio notes](docs/validation.md)
- [Deployment and operating guide](docs/deployment.md)
- [Reproducible development results](evaluation/results.json) and [second test](evaluation/holdout-results.json)

The React and TypeScript interface uses Tailwind CSS, Lucide, Inter and PDF.js. The server uses FastAPI, SQLAlchemy, PyMuPDF, FastEmbed and an optional OpenAI client. The default database schema is created on first startup. See [third-party notices](docs/third-party.md) before redistributing or deploying a modified application.

