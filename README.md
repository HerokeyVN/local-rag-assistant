# Local RAG Assistant

[![CI](https://github.com/HerokeyVN/local-rag-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/HerokeyVN/local-rag-assistant/actions/workflows/ci.yml)

A fully local document assistant: it answers questions from internal
documents with cited sources, enforces department-level access control
inside the vector query itself, and refuses to answer when the documents
do not contain the answer. No document content ever leaves the machine.

Built with Python, FastAPI, PostgreSQL + pgvector and Ollama, as a modular
monolith with layered ports and adapters.

## Why this design

- **Permission filter inside retrieval.** The SQL query filters
  `WHERE department = ANY(...)` before `ORDER BY embedding distance` and
  `LIMIT`, so unauthorized chunks never enter the candidate set. Filtering
  after top-k would leak through ranking and could return empty results
  for users whose documents ranked below other departments.
- **Refusal threshold.** If the best retrieved chunk scores below the
  similarity threshold, the assistant says it cannot find the answer
  instead of guessing. The threshold is calibrated per embedding model
  (see Evaluation); it is not a universal constant.
- **Hybrid ranking.** Candidates are re-ordered by cosine similarity
  plus a BM25 keyword score, which helps exact terms such as error
  codes. BM25 statistics are computed only over the permission-filtered
  candidate set, and the cosine score remains the refusal gate so
  keyword matches cannot inflate a weak result past the threshold.
- **Document management.** Users list and delete documents of their own
  department; admins manage every department. Deleting another
  department's document is rejected in the service layer, and chunk
  rows are removed with the document.
- **Offline fallback.** When Ollama is not running, a deterministic hashing
  embedder and an extractive answerer keep the demo, tests and evaluation
  runnable with zero downloads. The fallback captures word overlap, not
  meaning, so answer quality is lower - the engine used is reported in
  every response.
- **Measured, not claimed.** Retrieval quality is measured on a fixed
  30-question set (see Evaluation).

## Architecture

```
app/
  domain/     pure models and errors, no framework dependencies
  ports/      Repository / Embedder / ChatModel protocols
  services/   ingestion, chunking, auth, answering, hybrid ranking,
              document management, evaluation, seed
  adapters/   PostgreSQL+pgvector, in-memory, Ollama, hashing fallback
  api/        FastAPI routes, schemas, JWT dependency, rate limit
  static/     minimal web UI (login, upload, ask, citations)
  main.py     application factory and wiring
  config.py   environment settings in one place
db/init.sql   schema: users, documents, chunks(vector 768), HNSW index
evaluation/   30 questions with expected sources and refusal cases
sample_data/  synthetic Vietnamese documents for two departments
scripts/      evaluation runner, Ollama smoke test, backup and restore
.github/      CI workflow: pytest plus evaluation on Python 3.12
docs/explained.html  animated visual guide to the whole system (Vietnamese)
```

## Run it

Offline demo (no Docker, no model download):

```bash
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn pydantic httpx pypdf python-multipart pytest
.venv/bin/uvicorn app.main:app --port 8000
```

Open http://localhost:8000 and log in with a demo account:
`admin/admin123`, `hr.user/hr12345` or `eng.user/eng12345`.
Try asking `hr.user` about annual leave (answered with citations), then
about the P1 incident process (refused - that document belongs to
engineering).

Full stack with PostgreSQL + pgvector and Ollama:

```bash
cp .env.example .env   # set a real JWT_SECRET
docker compose up --build
docker compose exec ollama ollama pull qwen2:0.5b
docker compose exec ollama ollama pull nomic-embed-text
# then set USE_OLLAMA=1 and SIMILARITY_THRESHOLD=0.70 in .env
# and restart the api service
```

The default models are the lightest test models for weak laptops:
`qwen2:0.5b` for chat (about 352 MB) and `nomic-embed-text` for
embedding (about 274 MB). Answer quality is limited at this size; on
stronger hardware set `OLLAMA_CHAT_MODEL` to a bigger model such as
`qwen2.5:3b` and recalibrate the threshold. Verify the real Ollama path
without Docker:

```bash
.venv/bin/python scripts/smoke_ollama.py
```

## Tests and evaluation

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_evaluation.py --compare
```

Measured on the development machine (Python 3.14, hashing embedder,
extractive answerer):

- Test suite: **28 passed, 2 skipped** - chunking, ingestion, JWT,
  hybrid ranking, document deletion, and the key permission-isolation
  tests (an HR user cannot retrieve or delete engineering documents
  and vice versa, out-of-scope questions are refused). The 2 skipped
  tests are the real-database integration tests below.
- Real PostgreSQL + pgvector: the integration tests pass against the
  Compose `postgres` service (**2 passed**), including department
  filtering inside SQL. Backup and restore were verified end to end:
  `pg_dump` of the seeded database restored into a temporary database
  with all **24 chunks** present. Run them with
  `TEST_DATABASE_URL=postgresql://rag:<password>@127.0.0.1:55432/rag`
  after `docker compose up -d postgres`.
- CI on GitHub Actions (Python 3.12) runs the test suite and the
  evaluation on every push; the badge above is its live status.
- Evaluation, tuned configuration (chunk 700 chars, overlap 120, top-k 4,
  refusal threshold 0.30): **cited-source accuracy 25/25 (100%)**,
  **correct-refusal rate 5/5 (100%)** on out-of-scope and
  permission-trap questions.
- Baseline configuration (chunk 1200, no overlap, top-k 2, threshold
  0.08): cited-source accuracy 25/25, correct-refusal rate **0/5**.
  The threshold was calibrated from measured scores: answerable
  questions scored at least 0.359, refusal cases at most 0.224.
  Recalibrate it when switching to a real embedding model. Hybrid
  BM25 + vector ranking kept the tuned result at **25/25** cited-source
  and **5/5** correct refusal.
- Real embedding model (`nomic-embed-text`, same 30 questions):
  cited-source accuracy stays **25/25** at thresholds 0.30, 0.60 and
  0.70, but correct refusal is **0/5** at 0.30 and 0.60 and only
  **2/5** at 0.70; at 0.75 it reaches 3/5 while cited-source drops to
  23/25. Real embedding scores are compressed into a high range
  (answerable best score 0.820, permission trap 0.684, out-of-scope
  0.769 in the smoke test), so a single cosine threshold cannot
  separate them cleanly. Use `SIMILARITY_THRESHOLD=0.70` with this
  embedder as the least-bad setting and treat refusal quality as the
  known weak point of the real-model path.

## Operations

- Backup: `scripts/backup.sh` (pg_dump into `backups/`)
- Restore: `scripts/restore.sh backups/rag-<timestamp>.dump`
- Structured logs never include passwords, tokens or document content.
- Basic per-IP rate limiting; upload validation for extension and size;
  JWT secret from environment; strict CORS allowlist; security headers;
  interactive API docs disabled in production mode.

## Hardware notes and honest limits

- The offline fallback runs on any laptop CPU. The default Ollama
  models are the lightest test models for weak laptops
  (`qwen2:0.5b`, about 352 MB, plus `nomic-embed-text`, about
  274 MB). Measured on a Lenovo IdeaPad 3 (no discrete GPU): seeding
  24 chunks with real embeddings took 5.7s and one cited answer took
  4.7s. At 0.5B the chat model can still add unsupported details
  (it invented a person's name in one smoke answer while the cited
  fact was correct), so treat answers as drafts and check citations.
  Bigger models through `OLLAMA_CHAT_MODEL` improve quality when the
  hardware allows.
- Verified end to end on the development laptop: the Compose
  `postgres` service with pgvector, backup and restore, the host
  Ollama path with the light models, the offline demo, the test suite
  and both evaluations. Not yet verified: building and running the
  Compose `api` and `ollama` containers themselves.
- Deliberately not included: fine-tuning, autonomous agents, MCP tools,
  cloud GPU, and support for every file format (Markdown, text and PDF
  only). Sample documents are synthetic; never test on real company data.
