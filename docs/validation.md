# Validation and interview notes

## Tests performed

| Test path | Observed result |
| --- | --- |
| FastAPI + SQLite + in-process worker, offline vectors | 12 tests passed |
| FastAPI + temporary PostgreSQL with pgvector + real Redis and Celery, MiniLM | Same 12 tests passed |
| Fresh Python 3.12 environment with development dependencies | 12 tests passed |
| TypeScript and Vite production build | Passed |
| Chromium with MiniLM and again with offline search | Passed desktop and mobile workflow |
| PDF fixture rendering | All 18 pages rendered for visual review |

The automated checks exercise PDF upload, changed versions, unsupported file types, malformed PDFs, retries, English OCR, authorization, sign-out invalidation, per-owner isolation, summaries, comparison, source references, deletion, unsupported questions, invalid model citations and simulated API failures. The browser test uploads a unique PDF and checks its payment period. It navigates to the source page, compares two versions, exports a review and checks layouts at four additional widths.

OpenAI requests were tested with a mocked SDK response and simulated failures. A live API key was not used. S3, actual cloud deployment, Docker image builds, the Windows launcher and hosted GitHub Actions still need checks in their target environments.

## Retrieval experiment

The development set has six agreements with a common template and 20 questions repeated per agreement. Each file has 15 questions labelled with one expected clause and five questions with no supporting clause. The first experiment compared vector ranking, hybrid ranking and heuristic reranking. Reranking tied hybrid on this small set. The ranking and abstention rules were refined using these examples.

| Mode | First result correct | Correct in first five | Median | p95 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM | 77/90 | 82/90 | 6.09 ms | 8.12 ms |
| Hybrid | 90/90 | 90/90 | 6.02 ms | 8.03 ms |
| Reranked | 90/90 | 90/90 | 6.03 ms | 7.86 ms |

The final local extract check returned the labelled clause for 90 of 90 answerable examples and declined 30 of 30 missing-evidence examples. The timings include embedding and local single-file candidate retrieval and ranking on a warm model. They exclude uploads, network, UI and generation. Each file has three pages. Reproduce with `python -m evaluation.benchmark` and compare against [the stored run](../evaluation/results.json).

A subsequent [separate test](../evaluation/holdout-results.json) uses one fictional illustration agreement with different headings, terms and layout. It passed 10 of 12 cases. All eight supported questions had their expected section in the returned set. Two of four unsupported questions triggered false matches. A question about competition retrieved intellectual property wording and a question about taxes returned the invoice clause. Those excerpts do not establish the requested terms.

These measurements only cover synthetic English text. They do not measure LLM correctness or legal accuracy. Before a business pilot, evaluate independently annotated, permitted agreements across new templates, cross-references, tables, multiple languages, amendments and missing terms. Track claim-level evidence, correct abstentions, retrieval recall and end-to-end latency separately.

## Résumé wording

Use these statements after running the project and reviewing the implementation.

**ContractIQ | Contract Intelligence Engine**  
React, TypeScript, Python, FastAPI, PostgreSQL, pgvector, Celery, Redis

- Built a contract review app that retrieves clauses, links evidence to highlighted PDF pages and compares contract versions across nine topics.
- Combined MiniLM embeddings and lexical search with reciprocal rank fusion, improving first-result retrieval from 77/90 to 90/90 on a synthetic development set.
- Tested background PDF processing, English OCR, account isolation and citation checks with 12 automated backend tests and a Chromium workflow.

## Interview demonstration

Open the master services agreement, ask about termination and follow the source to page 3. Compare with the software license and explain the difference between the two notice periods. Upload a new PDF, ask a question and reopen the result from history. Finish with an unsupported question and describe the false positives in the second evaluation.

