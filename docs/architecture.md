# Requirements and system design

The [hosted workspace](deployment.md#hosted-workspace) runs FastAPI with a single indexing thread, PostgreSQL with pgvector and a private object bucket. The limits below are for self-hosting.

## Who the application serves

A reviewer needs to answer a question about an agreement and show where the text appears. The reviewer may also compare two vendors or check how wording changed between versions. Each workspace has one owner. Shared team workspaces, electronic signatures, legal opinions and automatic contract approval are outside this release.

| Requirement | Acceptance check |
| --- | --- |
| Import documents | Accept PDF uploads up to 20 MiB, 150 pages and 25 OCR pages. Show progress and report unreadable or locked files. |
| Find evidence | Retrieve only authorized, ready versions. Preserve version, page, optional clause label and source text. |
| Answer with evidence | Display exact extracted passages, or reviewed model output with attached evidence. Explain an empty result. |
| Compare | Search each of two versions independently across nine topics and allow opening either source. |
| Revisit | Save each question with its document scope and the returned evidence. Reopen a result from history. |
| Delete | Drop the version, its index and every associated review. Other owners cannot read or delete it. |
| Accessibility | Use keyboard controls, native modal focus, mobile reader switching and reduced motion. |

## Data flow

```mermaid
flowchart TB
    UI[React workspace and PDF.js] --> API[FastAPI session and ownership checks]
    API -->|PDF bytes| Store[Private file storage or S3]
    API -->|Version ID| Queue[Local job or Redis]
    Queue --> Worker[Worker]
    Store --> Worker
    Worker --> Parse[PDF text or Tesseract OCR]
    Parse --> Split[Clause and page segments]
    Split --> Model[MiniLM embeddings]
    Model --> DB[(PostgreSQL with pgvector or SQLite)]
    API -->|Question and authorized IDs| Search[Semantic and keyword retrieval]
    Search <--> DB
    Search --> Rank[Rank fusion and evidence checks]
    Rank --> Extract[Original excerpts]
    Rank -->|Optional| AI[Structured generation]
    AI --> Check[Verify IDs and quotes]
    Check --> Review[Versioned review]
    Extract --> Review
    Review --> DB
    Review --> UI
    API -->|Authorized PDF| UI
```

## Processing a PDF

The upload endpoint validates the initial PDF signature and size, computes a SHA-256 file digest for duplicate detection, assigns a random storage key, and commits a queued version. The background task atomically claims it. PostgreSQL and SQLite follow the same state transitions.

```text
queued -> processing -> ready
                     -> failed -> retry -> queued
```

Only the document ID goes to the broker. The worker reads the object, checks its digest and extracts text blocks with page geometry. Pages with very little text and image or drawing content are candidates for English OCR. Numbered headings start logical sections. Long text is split with a preference for sentence boundaries. A page break creates a separate citation. A rectangle encloses contributing blocks, so it can cover adjacent text.

MiniLM produces a 384-dimensional embedding for each passage. The server records its encoder on the document. Local term hashing is an alternative for disconnected demos. The transaction writes chunks and changes the document to ready. Failed items and stale jobs older than ten minutes can be retried. Documents have independent IDs per version and a shared family ID.

## Redlines, chat and analytics

A redline pairs indexed passages one to one by normalized text, then heading. Remaining candidates must be mutual nearest neighbours above a cosine similarity threshold. Word and punctuation differences retain both PDF references. Unpaired passages appear as removed or added. This can miss layout changes and moves.

A single-document follow-up sends a parent review ID. The API verifies the owner and document version, then uses the previous top passage heading for context-dependent queries. Each turn stores its own evidence and a parent reference. History can reopen the retained chain. The dashboard groups the current files and up to 60 authorized reviews in the browser. Repeated screens count only once per current file in the risk chart.

## Answering a question

1. Verify the signed session and check the owner and ready state for every document. Limit the search to at most 12 versions. The UI chooses the most recent ready version per family for the all-contract scope.
2. Generate a query vector per encoder. PostgreSQL gathers vector and full-text candidates, with extra heading and exact clause matches. SQLite scores each selected document in memory.
3. Combine two ranked lists using reciprocal rank fusion. The final heuristic also considers similarity, term coverage, matching headings and explicit section numbers. Per-topic evidence checks reduce false matches for specific obligations.
4. In extract mode, display up to three passages for one file or one per file for a multi-file search. In AI mode, request a structured list of claims, identifiers and exact quotes. Validate the identifier against the retrieved set, normalize whitespace for quote matching, and reject claims with numbers absent from the verified quote. Use the stored page and coordinates for every accepted citation.
5. Save a review snapshot and links to the scoped versions. The client opens the corresponding page in PDF.js. The overview function samples passages across a single document. A comparison runs the same retrieval for each of nine topics and tests exact wording equality.

## Data model

```mermaid
erDiagram
    USERS ||--o{ CONTRACTS : owns
    CONTRACTS ||--o{ CHUNKS : contains
    USERS ||--o{ REVIEWS : creates
    CONTRACTS ||--o{ REVIEW_SOURCES : scopes
    REVIEWS ||--|{ REVIEW_SOURCES : includes
```

| Table | Important fields |
| --- | --- |
| users | id, email, scrypt password hash with salt, session nonce |
| contracts | owner, family, version, digest, title, counterparty, expiry, storage key via id, processing state, encoder |
| chunks | document, position, page, heading, clause, extracted text, normalized rectangle and vector |
| reviews | owner, question, answer and citation snapshot, elapsed time, timestamp |
| review_sources | review and document composite key used for deletion and provenance |

## HTTP interface

Open the live OpenAPI description at `/openapi.json`. Browser requests include the HttpOnly session cookie and use `X-ContractIQ: 1` on mutations. In Swagger UI, the custom header must be supplied via a client that supports it.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | /api/auth/session | Create or refresh the isolated guest or account session |
| POST | /api/auth/register, /api/auth/login, /api/auth/logout | Save an account, sign in, or invalidate issued sessions |
| GET | /api/contracts | List all owned versions and processing states |
| POST | /api/contracts | Upload multipart file with optional party, expiry and previous version ID |
| GET, PATCH, DELETE | /api/contracts/{key} | Read status, edit metadata, delete one version |
| GET | /api/contracts/{key}/file | Stream authorized source bytes to the viewer |
| POST | /api/contracts/{key}/retry | Requeue a failed or stale operation |
| POST | /api/ask | Retrieve evidence with optional synthesis or single-file overview |
| POST | /api/redline | Align two documents and return text edits with PDF references |
| POST | /api/compare | Compare two distinct document IDs |
| GET, DELETE | /api/history | Return the latest 60 reviews or clear all personal history |
| GET | /api/health | Check process availability and active adapters |

Example body for an extract request to `POST /api/ask`

```json
{"question":"What is the notice period for termination?","ids":["ID_FROM_CONTRACTS"],"ai":false,"summary":false}
```

