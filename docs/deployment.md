# Deployment and operations

## Public demo on Render

The [hosted workspace](https://contractiq-himesh.onrender.com) runs the root Dockerfile as a single free web service in Singapore. FastAPI serves the React build and API on one origin. The image includes the MiniLM weights and six sample PDFs. At runtime the model reads its local cache. No external model key is required.

The demo sets `PUBLIC_DEMO=1` and `SECURE_COOKIE=1`. With SQLite and no bucket, this selects guest-only sessions with a fresh signing key on each process start. Accounts are disabled. The indexer runs one job at a time. Each workspace holds ten versions including the six examples. Each upload is limited to 3 MiB, 20 pages, three OCR pages and 200 passages. Keep all uploads fictional.

The service has no persistent disk. Render can spin it down after 15 minutes of inactivity. The next visit can take a minute to start and will show a fresh workspace. Export reviews as Markdown before leaving. See [Render's free service limits](https://render.com/docs/free).

Deployments are manual. Select the tested commit on the main branch and check `/api/health`, then ask a question and open the cited page. The public service uses SQLite. The PostgreSQL, Redis and Celery configuration below is for local or private installations.

## Optional generated answers

For a private installation, copy `.env.example` to `.env` and supply `OPENAI_API_KEY` on the web server. Leave `PUBLIC_DEMO` unset. Restart, then enable generation in **Account → Answer settings**. Each enabled request sends the question, titles, headings, retrieved excerpts and opaque source identifiers to the configured OpenAI model. API charges may apply. If the response fails validation, the app shows excerpts with a warning.

## Local

The release ZIP has prebuilt browser assets, Git history and source. The same-origin FastAPI app serves the SPA from `frontend/dist` if it exists at startup. Rebuild with `cd frontend && npm ci && npm run build` after changing the client and restart FastAPI. For development use one Uvicorn process with a local data directory. SQLite and uploaded files stay in `data/`. Removing browser cookies does not delete server data.

## Self-hosted full stack

Copy the example environment. Choose a long, random alphanumeric PostgreSQL password before starting a new database volume. Set a separate random JWT secret. One way to generate each value is `python -c "import secrets; print(secrets.token_hex(32))"`. Keep the values private. Run `docker compose up --build -d` and inspect `docker compose ps` and `docker compose logs web worker`. The API and worker must share the same database URL and file volume or S3 bucket. The worker uses Celery's solo pool for predictable memory use. Scale worker processes independently when needed.

The compose file only publishes the web port to localhost. Default database credentials are for disposable local testing. The model download happens during image build. The database role needs permission to enable the vector extension, or an administrator can enable it in advance. Version one creates its schema on startup. Plan an explicit migration and backup before future schema changes.

## Deployment on a container host

1. Build the root Dockerfile. Run the image once as a web service with the default command. Expose its HTTP port through a TLS endpoint. Use the same origin for the UI and API.
2. Supply PostgreSQL with pgvector and a private Redis broker. Use `DATABASE_URL` and `REDIS_URL` on both services. Run the identical image with `celery -A backend.jobs:celery worker --pool=solo --loglevel=INFO` as the worker.
3. For hosts without shared persistent disks set `S3_BUCKET`, optional `S3_ENDPOINT`, and credentials and region on both processes. Keep objects private. Grant only required read, write and delete permissions. Restrict worker access to untrusted files. Set resource limits and isolate parsing jobs.
4. Set `SECURE_COOKIE=1` and a stable, randomly generated `JWT_SECRET` on the HTTPS web service. Configure a trusted proxy, request size limits, rate limits and monitoring. Set the optional OpenAI key only on the web process. Agree on document processing and retention with owners before enabling external synthesis.
5. Confirm the health endpoint, upload a synthetic fixture, wait for indexing, verify citation navigation, compare two contracts and verify cross-account isolation. Check deletion in file storage and the database. A process health response alone does not exercise these dependencies.

## Before accepting sensitive data

This release is designed for a portfolio demo. Add approved identities and guest controls, durable access auditing, distributed rate limits, file scanning, isolated parsing, backup and purge policies, account recovery and an independent review of permissions and model behavior. Cookies are marked HttpOnly and SameSite Strict. Modifying API calls require a custom request header. The application has no external tool execution path for model output. Generated claims can still be incorrect even when a cited passage exists.

Guest sessions expire after seven days without renewal. Server records persist until deletion or administrative cleanup. The application has no scheduled retention job. Externally hosted buckets with object versioning can retain prior versions under their own lifecycle policies.

## Troubleshooting

- If initial indexing cannot download MiniLM, check connectivity. For a new lightweight demo set `EMBEDDER=offline` before startup. Existing MiniLM vectors still need the matching query model.
- A scanned page needs the `tesseract` executable and English data installed. The container includes both. Native extraction can miss complex reading order in columns and tables. OCR provides page navigation without precise rectangles.
- Check the queue connection and worker logs for stuck indexing. Retry failed documents from the row menu. After ten minutes a stale job also becomes eligible for retry.
- Keep the signing secret stable across restarts. Files are intentionally unavailable if a session has no access to their owner.
- The search scope is limited to 12 document versions per question. Larger libraries can use the single-contract selector. A workspace stores at most 60 versions.

