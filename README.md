# ContractIQ

[Open ContractIQ](https://contractiq-himesh.onrender.com) · [How it works](docs/architecture.md) · [Run locally](#run-locally)

How much notice do you have to give to end a contract? In the sample services agreement it’s **30 days**. In the software license it’s **60**.

ContractIQ lets you ask that question across PDFs, then open the paragraph behind each result. It keeps the page number, clause and document version together so you can check the wording yourself.

![ContractIQ showing clause 3.1 highlighted on page 3, next to the answer about 30 days of written notice](docs/termination.png)

## What you can do

- Extract parties, dates, fees, liability limits, notice periods and obligations with page citations.
- Screen a PDF for six risk topics and open the wording behind each flag.
- Search one agreement or up to 12 current contract versions at once.
- Open the cited page and highlight the original passage.
- Review key clauses, compare two contracts across nine topics, or compare revisions.
- Upload scanned English PDFs, edit document metadata and retry failed indexing.
- Save questions, reopen earlier reviews and export answers or comparisons as Markdown.
- Sign in on another device to access the same private workspace.

The public site uses React and TypeScript for the interface, FastAPI for the API, MiniLM for embeddings, and Neon PostgreSQL with pgvector for retrieval. Original PDFs are stored in a private object bucket. Render serves the frontend and backend together.

## Try it with the sample contracts

1. Open **Master Services Agreement** and ask *How much notice is required to terminate without cause?*
2. Follow the citation to **§3.1 on page 3**. The seven days in the next paragraph are for fixing a breach. That distinction is why the viewer shows the surrounding text.
3. In **Compare**, select **Software License Agreement** as the second PDF. Open **Termination for convenience** on each side to check the 30-day and 60-day terms.

You can search all six fictional agreements without signing up. If the free server is asleep, the first visit can take about a minute.

## Follow a question through the workspace

**Chat.** Open the Master Services Agreement and choose **Payment terms**. Ask *When is it due?* ContractIQ uses the previous clause heading to search the same PDF. The answer links to the invoice wording. Expand **Earlier messages** to revisit a turn or choose **New chat** to reset the context. The free site uses MiniLM retrieval and short answers assembled from quoted values. It does not run an open-ended generative chat model.

**Redline.** Under **Compare**, put the services agreement in A and the software license in B. Choose **Redline A → B**. In the termination clause, 30 days changes to 60. Filter by added, edited or removed passages, open either PDF, or export the visible changes as text. The documents stay untouched. The comparison covers indexed text, so check unmatched passages and scanned pages manually.

**Analytics.** After screening a contract, open **Analytics**. Switch between sample contracts and uploads to see expiry dates, review counts and the risk topics flagged in each file’s latest saved screen. The dashboard uses current indexed versions and the last 60 saved reviews. Clearing history removes those review metrics.

## Bring your own PDF

Choose **Upload contract** and create an account, or sign in with an existing one. Your PDFs, versions and latest 60 reviews stay available after restarts and across devices. Choose **Upload new version** in a file’s menu to compare a revision without losing the original citations.

The hosted workspace accepts non-confidential PDFs up to 5 MiB and 50 pages, including up to five scans. Each account holds 30 versions including the six samples. Use a unique password and keep it safe. There’s no email recovery yet.

## How search works

When you add a PDF, the indexer splits it at numbered headings and page breaks. It saves the text and its coordinates, so the viewer can highlight the passage even after you zoom. Scanned pages go through English OCR and link to the page without a precise highlight.

A question runs through two searches. MiniLM finds similar wording, such as *cancel* and *terminate*. Keyword search helps with exact terms. The server combines the rankings and returns excerpts from the selected versions. The hosted app returns the original wording and runs without a paid model API.

## What the tests caught

On 90 questions written against the six example contracts, MiniLM alone ranked the expected clause first **77 times**. Adding keyword search brought that to **90**. Those examples helped tune the search.

A separate [12-question check](evaluation/holdout-results.json) passed **10 cases**. For example, when asked about the tax rate on invoices, ContractIQ found the payment clause even though it gave no tax rate. That’s a useful reminder to read the paragraph before relying on a match.

[Full test results](docs/validation.md) · [Deployment guide](docs/deployment.md)

## Two deadlines in one contract

Open **Master Services Agreement** and choose **Extract contract information**. The agreement takes effect on **2026-02-01** and lists a **$12,000** monthly fee. Look for two different deadlines on page 3.

| Action | Deadline |
| --- | --- |
| End the agreement without cause | 30 days of prior written notice |
| Stop the next renewal | At least 45 days before expiry |

Choose **Screen contract risks** on the same PDF to see why the renewal clause matters. Open the citation to check who must send notice and when.

Extraction uses patterns in English text. Risk screening checks for uncapped liability, automatic renewal, penalties, non-competes, indemnity and unilateral changes. MiniLM ranks matching passages and can surface differently worded clauses as **Possible related passage**. Offline mode uses wording checks alone. Neither action needs a paid API.

Both views show up to two matches per field or topic. OCR errors, negations and exceptions can change the result. A missing flag does not mean a contract is safe. The search benchmarks above measure retrieval, not risk detection.

## Validation and limits

The hosted upload, citation and account persistence workflow was checked across a Render redeployment. The backend suite passed 23 tests on each of SQLite and PostgreSQL using the offline encoder. The semantic routing test uses synthetic vectors. See [validation notes](docs/validation.md) for earlier checks.

Generated answers are optional in self-hosted installations and disabled on the free public site.

This is a portfolio application, not a legal advice service. Use non-confidential documents; independent security review, account recovery and broader retrieval evaluation are still needed.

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

Built with React, TypeScript, PDF.js, FastAPI and PostgreSQL. [Dependency notices](docs/third-party.md)
