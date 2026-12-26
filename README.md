<img width="1910" height="908" alt="لقطة شاشة 2026-12-25 194456" src="https://github.com/user-attachments/assets/9cc9ff64-49d2-4840-84e8-2d749723e14e" />
# Atlas — AI Document Assistant

Atlas helps you find answers in business documents without searching through them manually. Upload a PDF, Word or text file, ask a question in Arabic or English, and see the source passages alongside the answer.

It runs locally by default using Ollama, with OpenRouter available as an optional cloud provider. I use this project to explore practical RAG, bilingual retrieval, evaluation and the trade-off between answer quality and response time.

**Author:** Rakan Ibrahim · [GitHub](https://github.com/RKO00)

## Results at a glance

- **97.5%** strict answer and citation match (39/40 answerable questions in the initial synthetic benchmark).
- **19.95% lower median response time** in an eight-question comparison of 3 vs 5 retrieved passages (5.649 s to 4.522 s).
- **27 automated tests** covering the API, retrieval, diagnostics and benchmark logic.

Both performance settings answered all four answerable questions correctly and abstained on all four unanswerable questions in manual review. These results come from a small local synthetic test suite, not a general accuracy claim.

## Features
- Upload text-based PDF, DOCX and UTF-8 TXT documents.
- Extract text, create overlapping chunks, and generate multilingual embeddings using Ollama (BGE-M3).
- Store embeddings and text in a persistent SQLite index and retrieve top passages by exact cosine similarity.
- Generate document-grounded answers with numbered evidence references using Ollama or OpenRouter.
- Explicit cloud consent, optional local-to-cloud fallback, document filters and deletion.
- Responsive Atlas workspace with drag-and-drop upload, document selection, answer copying, and a separate evidence panel.
- FastAPI OpenAPI documentation.
- Select fast (3 passages) or more context (5 passages) in the workspace; per-answer timing and citation/language diagnostics.

## Architecture

```mermaid
flowchart LR
    A[PDF / DOCX / TXT] --> B[Extract and chunk]
    B --> C[Ollama embeddings]
    C --> D[(SQLite vector index)]
    Q[Question] --> E[Ollama query embedding]
    E --> D
    D --> F[Top relevant passages]
    F --> G[Ollama or OpenRouter]
    G --> H[Answer and source evidence]
```

## Local setup (Windows)

Requires Python 3.11 or 3.12, Ollama and internet access for initial dependency/model downloads.

1. Start Ollama, then run in PowerShell:
   ```powershell
   ollama pull bge-m3
   ollama pull qwen2.5:3b
   ```
2. Open PowerShell inside the extracted project directory.
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\start.ps1
   ```
3. Open http://127.0.0.1:8001 (port 8001 avoids the automation agent's port 8000).
4. Upload `samples/company-policy.txt` and ask: "What is the travel reimbursement limit?"
   Expected evidence: SAR 500 per day. Ask in Arabic as well.

### Optional cloud generation
Edit the generated `.env` file locally. Set `OPENROUTER_API_KEY` and optionally choose an available model using `OPENROUTER_MODEL`. Restart the server. Select OpenRouter or fallback in the dashboard and explicitly allow cloud processing. Retrieval embeddings still run locally in Ollama. OpenRouter model availability and costs may vary; set a spending limit in your account.

### Run again
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

## API
| Endpoint | Purpose |
|---|---|
| GET /api/status | Configuration status (no keys) |
| GET /api/documents | List indexed documents |
| POST /api/documents | Upload multipart document |
| DELETE /api/documents/{id} | Remove document and chunks |
| POST /api/ask | Retrieve evidence and generate answer |
| GET /docs | Interactive API documentation |

## Demonstrated behavior

Using the fictional sample policy, the local Ollama run answered the Arabic travel reimbursement question with SAR 500 per day and source [1]. A separate OpenRouter run answered the Arabic annual leave question with 25 days and source [1]. Both answers displayed the retrieved passage in the interface.

The configured fallback path is covered by automated mocked-provider tests; live fallback is not claimed here.

## Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Tests use temporary databases and mocked AI providers; live model calls require local setup.

## Privacy and scope
This is a local, single-user portfolio application, not a production multi-tenant service. Run on loopback only. Extracted text and embeddings are persisted unencrypted in data/; do not use confidential files without appropriate controls. Cloud generation transmits the question and retrieved excerpts only after consent, and may incur fees. AI citations and answers can be incorrect: verify against the source evidence. Scanned PDFs require OCR beforehand. Changing the embedding model requires reindexing documents. SQLite exact search is intended for small collections, not large-scale enterprise retrieval. This project intentionally avoids heavyweight orchestration dependencies. No LangChain or ChromaDB is required.

## Project structure
```
app/
  config.py
  documents.py
  store.py
  models.py
  rag.py
  diagnostics.py
  main.py
  web/
samples/
evaluation/
tests/
.env.example
.gitignore
requirements.txt
start.ps1
START_HERE_AR.md
```

## Evaluation and performance

Atlas includes a reproducible synthetic bilingual evaluation of 20 fictional
business policies and 50 questions (40 answerable, 10 deliberately unanswerable;
Arabic and English equally represented). The evaluation uses the real FastAPI
routes with a temporary SQLite index and local Ollama only.

| Observed local result | Value |
|---|---:|
| Initial full run, numeric value and unit | 40/40 |
| Initial full run, retrieval hit@1 | 40/40 |
| Initial full run, strict numeric/retrieval/citation match | 39/40 (97.5%) |
| Initial full run, median successful response latency | 6.619 s |
| Initial full run, manually reviewed abstentions | 10/10 |
| V3 recovery smoke test, strict matches | 4/4 |
| V3 recovery smoke test, correct abstentions | 2/2 |

These are results on a small synthetic suite, not general model accuracy. The
initial run used BGE-M3 and Qwen2.5:3B. An overly restrictive generation
experiment regressed from 39/40 to 1/40 strict matches; it was rejected.
The recovery restored the original prompt and added non-blocking diagnostics
for missing or invalid citation identifiers and possible language mismatch.

Run the benchmark and paired performance experiment with local Ollama running:

```powershell
.\.venv\Scripts\python.exe -m evaluation.benchmark --output evaluation-full-report.json
.\.venv\Scripts\python.exe -m evaluation.performance
```

The performance experiment alternates between five and three retrieved passages
for each question, recording embedding, search, generation, context size,
median and P90 response time alongside answer and refusal scores. The default
remains five passages until a smaller setting is adequately validated.
### Paired performance experiment (8 questions per setting)

| Metric | 5 passages | 3 passages |
|---|---:|---:|
| Median response time | 5.649 s | 4.522 s |
| Median generation time | 5.194 s | 4.056 s |
| Median retrieved context size | 673 characters | 396 characters |
| Strict matches on answerable questions | 4/4 | 4/4 |
| Correct abstentions (manual review) | 4/4 | 4/4 |
| Answer language match (script heuristic) | 7/8 | 7/8 |

The observed median latency reduction was 19.95%. The original expanded
refusal detector missed one valid abstention with three passages; inspecting
the answer confirmed that it did not invent coverage details. One Arabic
question received an English refusal in both settings. We retain a five-passage
default for broader context and expose the three-passage fast mode for
simple questions. These eight paired synthetic cases do not establish
general accuracy or guarantee a speed improvement on other hardware.

The application exposes an optional `top_k` (1–5) in `POST /api/ask` and
records stage timings. The default can be configured with `ATLAS_TOP_K`, or changed per question in the UI.
The test suite uses mocked model calls for software behavior and does not
require Ollama; the real evaluation is separate.

**Limitations:** Numeric/unit checks and citation identifier checks do not
establish semantic correctness; the refusal and script-based language metrics
are heuristics. The synthetic corpus is not a production workload.

Arabic guides: [evaluation](EVALUATION_AR.md), [regression analysis](EVALUATION_V3_AR.md),
and [performance experiment](PERFORMANCE_AR.md).
