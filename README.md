<img width="1910" height="908" alt="لقطة شاشة 2026-12-25 194456" src="https://github.com/user-attachments/assets/9cc9ff64-49d2-4840-84e8-2d749723e14e" />
# Atlas — AI Document Assistant

A local-first retrieval-augmented generation (RAG) workspace for asking questions about business documents in Arabic or English. Atlas combines local semantic retrieval, configurable AI providers, and a dedicated source-evidence panel.

**Author:** Rakan Ibrahim · [GitHub](https://github.com/RKO00)

## Features
- Upload text-based PDF, DOCX and UTF-8 TXT documents.
- Extract text, create overlapping chunks, and generate multilingual embeddings using Ollama (BGE-M3).
- Store embeddings and text in a persistent SQLite index and retrieve top passages by exact cosine similarity.
- Generate document-grounded answers with numbered evidence references using Ollama or OpenRouter.
- Explicit cloud consent, optional local-to-cloud fallback, document filters and deletion.
- Responsive Atlas workspace with drag-and-drop upload, document selection, answer copying, and a separate evidence panel.
- FastAPI OpenAPI documentation.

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
  main.py
  web/
samples/
tests/
.env.example
.gitignore
requirements.txt
start.ps1
START_HERE_AR.md
```
