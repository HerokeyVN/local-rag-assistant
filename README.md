# Local RAG Assistant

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
  instead of guessing.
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
  services/   ingestion, chunking, auth, answering, evaluation, seed
  adapters/   PostgreSQL+pgvector, in-memory, Ollama, hashing fallback
  api/        FastAPI routes, schemas, JWT dependency, rate limit
  static/     minimal web UI (login, upload, ask, citations)
  main.py     application factory and wiring
  config.py   environment settings in one place
db/init.sql   schema: users, documents, chunks(vector 768), HNSW index
evaluation/   30 questions with expected sources and refusal cases
sample_data/  synthetic Vietnamese documents for two departments
scripts/      evaluation runner, backup and restore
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
docker compose exec ollama ollama pull llama3.2:3b
docker compose exec ollama ollama pull nomic-embed-text
# then set USE_OLLAMA=1 in .env and restart the api service
```

## Tests and evaluation

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_evaluation.py --compare
```

Measured on the development machine (Python 3.14, hashing embedder,
extractive answerer):

- Test suite: **21 passed** - chunking, ingestion, JWT, and the key
  permission-isolation tests (an HR user cannot retrieve engineering
  documents and vice versa, out-of-scope questions are refused).
- Evaluation, tuned configuration (chunk 700 chars, overlap 120, top-k 4,
  refusal threshold 0.30): **cited-source accuracy 25/25 (100%)**,
  **correct-refusal rate 5/5 (100%)** on out-of-scope and
  permission-trap questions.
- Baseline configuration (chunk 1200, no overlap, top-k 2, threshold
  0.08): cited-source accuracy 25/25, correct-refusal rate **0/5**.
  The threshold was calibrated from measured scores: answerable
  questions scored at least 0.359, refusal cases at most 0.224.
  Recalibrate it when switching to a real embedding model.

## Operations

- Backup: `scripts/backup.sh` (pg_dump into `backups/`)
- Restore: `scripts/restore.sh backups/rag-<timestamp>.dump`
- Structured logs never include passwords, tokens or document content.
- Basic per-IP rate limiting; upload validation for extension and size;
  JWT secret from environment; strict CORS allowlist; security headers;
  interactive API docs disabled in production mode.

## Hardware notes and honest limits

- The offline fallback runs on any laptop CPU. A 3B chat model through
  Ollama is usable on CPU without a discrete GPU but slow; measure on
  your own hardware before choosing a model.
- The Docker Compose stack and the Ollama path are wired and reviewed,
  but were not run end-to-end in the environment where this version was
  built; the verified path is the offline demo, the test suite and the
  evaluation above.
- Deliberately not included: fine-tuning, autonomous agents, MCP tools,
  cloud GPU, and support for every file format (Markdown, text and PDF
  only). Sample documents are synthetic; never test on real company data.
