from pathlib import Path
from typing import List
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.rag_engine import answer_wine_rag_query, rag_store
from app.scenarios import SCENARIOS
from app.schemas import PdfUploadResponse, WineAgentRequest, WineAgentResponse

load_dotenv()

STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="WineSync RAG API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/scenarios")
def list_scenarios() -> dict:
    return {"scenarios": list(SCENARIOS.values())}


@app.post("/api/pdf/upload", response_model=PdfUploadResponse)
async def upload_pdf(file: UploadFile = File(...)) -> PdfUploadResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Upload a valid .pdf file.")

    raw = await file.read()
    doc_id, pages, chunks_indexed, emb_mode = await rag_store.ingest_pdf(file.filename, raw)
    (STORAGE_DIR / f"{doc_id}_{Path(file.filename).name}").write_bytes(raw)

    return PdfUploadResponse(
        document_id=doc_id,
        filename=file.filename,
        pages=pages,
        chunks_indexed=chunks_indexed,
        embedding_mode=emb_mode,
    )


@app.post("/api/agent/query", response_model=WineAgentResponse)
async def query_agent(req: WineAgentRequest) -> WineAgentResponse:
    history_dicts: List[dict] = [m.model_dump() for m in req.history]
    return await answer_wine_rag_query(
        question=req.question,
        role=req.role,
        scenario_id=req.scenario_id,
        document_id=req.document_id,
        history=history_dicts,
    )
