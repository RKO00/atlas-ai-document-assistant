import hashlib
import sqlite3
import uuid
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, File, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from app import config, models, rag
from app.diagnostics import diagnostics
from app.documents import extract, chunk_sections, MAX_UPLOAD
from app.store import Store

app = FastAPI(title="AI Document Assistant",version="1.0.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1","localhost","testserver"])
store = Store(config.DATA_DIR/"workspace.sqlite3")
WEB = Path(__file__).parent/"web"
app.mount("/assets", StaticFiles(directory=WEB), name="assets")

@app.middleware("http")
async def local_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail":"Cross-origin requests are not permitted."},status_code=403)
    return await call_next(request)

class Question(BaseModel):
    question: str = Field(min_length=1,max_length=2000)
    provider: Literal["ollama","openrouter","auto"] = "ollama"
    allow_cloud: bool = False
    top_k: int = Field(default=config.TOP_K, ge=1, le=5)
    document_ids: list[str] = Field(default_factory=list,max_length=100)

@app.get("/",include_in_schema=False)
def home():
    return FileResponse(WEB/"index.html")

@app.get("/api/status")
def status():
    return {"status":"online","embedding_model":config.EMBED_MODEL,
            "ollama_model":config.CHAT_MODEL,"top_k":config.TOP_K,"openrouter_configured":bool(config.OPENROUTER_KEY)}

@app.get("/api/documents")
def documents():
    return store.list()

@app.post("/api/documents",status_code=201)
async def upload(file: UploadFile = File(...)):
    name = (file.filename or "document").replace("\\","/").split("/")[-1][:180]
    try:
        blob = await file.read(MAX_UPLOAD+1)
    finally:
        await file.close()
    try:
        chunks = await run_in_threadpool(lambda:chunk_sections(extract(name,blob)))
        digest = hashlib.sha256(blob).hexdigest()
        vectors = await models.embed([c["text"] for c in chunks])
        doc_id = uuid.uuid4().hex
        await run_in_threadpool(store.add,doc_id,name,digest,config.EMBED_MODEL,chunks,vectors)
        return {"id":doc_id,"name":name,"chunks":len(chunks)}
    except models.ProviderError as exc:
        raise HTTPException(503,str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409,"This document is already indexed.") from exc
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    except Exception as exc:
        raise HTTPException(400,"Unable to read or index this document.") from exc

@app.delete("/api/documents/{doc_id}")
def delete(doc_id: str):
    if not store.delete(doc_id):
        raise HTTPException(404,"Document not found.")
    return {"deleted":True}

@app.post("/api/ask")
async def ask(request: Question):
    if not request.question.strip():
        raise HTTPException(400,"Question cannot be blank.")
    try:
        result = await rag.answer(store,request.question.strip(),request.provider,
                                  request.allow_cloud,request.document_ids,request.top_k)
        result["diagnostics"] = diagnostics(request.question.strip(), result["answer"], result["sources"])
        return result
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    except models.ProviderError as exc:
        raise HTTPException(503,str(exc)) from exc
