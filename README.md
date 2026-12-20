<p align="center"><img src="frontend/public/mark.svg" width="64" alt=""></p>
<h1 align="center">ContractIQ</h1>
<p align="center">Ask a question, check the clause, and see what changed between PDFs.</p>
<p align="center">
  <a href="https://contractiq-himesh.onrender.com"><strong>Try the live workspace ↗</strong></a> &nbsp; · &nbsp;
  <a href="#run-locally">Run locally</a> &nbsp; · &nbsp;
  <a href="docs/architecture.md">Architecture</a> &nbsp; · &nbsp;
  <a href="docs/validation.md">Test results</a>
</p>

## One number doubles the notice period

Two agreements use almost identical wording for termination. The services agreement requires **30 days** of notice. The software license requires **60 days**.

![ContractIQ redline for clause 3.1, with 30 struck through and 60 inserted. Both citations point to page 3.](docs/redline.png)

[Try it with the samples](https://contractiq-himesh.onrender.com). Open **Compare**, choose **Master Services Agreement** for A and **Software License Agreement** for B, then select **Redline A → B**. Open either page reference to check the original, or export the changes as text.

All six sample contracts are fictional. You can explore them without signing up. The free server may take a minute to wake up. Use only non-confidential PDFs for your own tests.

## Which deadline do you mean?

Even within the **Master Services Agreement**, three different deadlines appear on the same page. Ask one of these questions and follow the citation.

| Ask ContractIQ | What to look for on page 3 |
| --- | --- |
| How much notice is required to terminate without cause? | **§3.1** · 30 days of prior written notice |
| How long does a party have to cure a material breach? | **§3.2** · 7 days after receiving a written demand |
| How do we stop automatic renewal? | **§3.3** · Written notice at least 45 days before expiry |

For a follow-up, choose **Payment terms** and ask *When is it due?* The previous clause gives “it” a meaning. The answer points to §1.4, where you can see that the 30-day clock starts on receipt of an undisputed invoice.

[![A follow-up question beside the highlighted payment clause in the PDF viewer](docs/chat.png)](https://contractiq-himesh.onrender.com)

## From one PDF to the whole workspace

- **Extract contract information** pulls out parties, dates, fees, liability limits, notice periods and obligations. Each value links to its source.
- **Screen contract risks** flags wording about automatic renewal, penalties, uncapped liability, indemnity, non-competes and unilateral changes. Open the passage to check exceptions.
- **Analytics** shows upcoming expirations and the topics flagged in the latest saved screen for each current file. Filter out the samples to focus on your uploads. Review counts use the latest 60 history entries.

<details>
<summary>See the dashboard after screening the services agreement</summary>

![Analytics for six sample agreements showing the expiry calendar and one automatic renewal flag](docs/analytics.png)

Expiry dates come from document metadata. Clearing history also clears the review metrics.

</details>

<details>
<summary>Upload a PDF, compare versions and keep citations</summary>

Sign in and select **Upload contract**. Use **Upload new version** in the file menu to preserve earlier citations. You can compare nine topics side by side, redline indexed text, or export saved answers and comparisons as Markdown. Scanned English pages use OCR and link to the page without a precise highlight.

The public workspace accepts PDFs up to 5 MiB and 50 pages, including up to five scanned pages. Each account can hold 30 versions including the six samples. Files and the latest 60 saved reviews persist across devices.

**Use non-confidential documents.** This portfolio project has no email recovery or independent security audit. Check the original before relying on a result. OCR can miss text, and a clean risk screen cannot establish that a contract is safe.

</details>

## How the search works

A keyword search can find an exact clause number. MiniLM can connect *cancel* with *terminate*. ContractIQ runs both searches across up to 12 current contracts, combines their rankings and links the result to the matching PDF version, page and text coordinates.

| Part | Implementation |
| --- | --- |
| PDF reader | React, TypeScript and PDF.js display the original beside each answer. |
| Indexing | FastAPI uses PyMuPDF to extract text and coordinates, with Tesseract for scanned pages. |
| Retrieval | MiniLM embeddings and keyword matches are combined with reciprocal rank fusion and reranking. |
| Redlining | Text and headings align matching passages. Mutual nearest neighbours help pair renamed clauses before a word-level diff. |
| Hosting | Render serves the app. Neon PostgreSQL with pgvector stores records and embeddings. A private object bucket holds PDFs. |

The free workspace handles follow-ups with the previous clause heading and builds short answers from source text. Extraction uses English patterns. Risk screening combines wording checks with MiniLM similarity and shows up to two passages per topic. Generative answers are optional when self-hosting.

[Architecture and API](docs/architecture.md) · [Deployment guide](docs/deployment.md) · [Dependency notices](docs/third-party.md)

## What the tests caught

On the six samples, adding keyword search moved **13 more questions** to the correct first result. Those questions also helped tune retrieval, so the separate check matters.

| Check | Result | What it measures |
| --- | ---: | --- |
| [MiniLM alone](evaluation/results.json) | 77 / 90 | Expected clause ranked first |
| [Hybrid search](evaluation/results.json) | 90 / 90 | Same questions with keyword search added |
| [Separate evaluation](evaluation/holdout-results.json) | 10 / 12 | Held-out cases passed |

One question exposed a useful failure mode. *What tax rate applies to invoices?* The search found a payment clause, but that clause gave **no tax rate**. This is why the reader keeps the original paragraph next to the answer.

These figures measure retrieval. Risk detection and extraction need separate evaluation. All 23 backend tests passed on both SQLite and PostgreSQL with the offline encoder. [Validation notes](docs/validation.md)

## Run locally

With Docker Compose installed, run these commands from a terminal.

```sh
git clone https://github.com/Himesh94raj/ContractIQ.git
cd ContractIQ
docker compose up --build
```

Open [ContractIQ](http://127.0.0.1:8000) or the [interactive API](http://127.0.0.1:8000/docs). The first build downloads the embedding model. Compose starts FastAPI, a Celery worker, Redis and PostgreSQL with pgvector. Run `docker compose down` to stop them. Named volumes keep your data.

<details>
<summary>Run from source with Python 3.12 and Node.js 24</summary>

The single-process setup uses SQLite and a background thread. On Windows, run `Start-ContractIQ.bat`. On macOS or Linux, start in the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
(cd frontend && npm ci && npm run build)
python scripts/launch.py
```

Install Tesseract with English data to read scans. For frontend development, run `npm run dev` inside `frontend` while the API is running. Vite proxies requests to port 8000.

For a fresh setup without model downloads, set `EMBEDDER=offline` in `.env`. This uses hashed terms in place of MiniLM. The optional OpenAI integration is off by default. See the [configuration notes](docs/deployment.md) before enabling external requests.

</details>

<details>
<summary>Run the tests and reproduce the retrieval checks</summary>

With the development dependencies installed and the frontend built, run the following from the project root.

```sh
python -m pytest -q
python -m playwright install chromium
python scripts/browser_check.py
python -m evaluation.benchmark
python -m evaluation.holdout
```

The backend tests use disposable SQLite storage by default. Set `TEST_DATABASE_URL` only for a disposable PostgreSQL database with pgvector. Set `TEST_ENCODER=minilm` to exercise the embedding model.

</details>
