import math
import os
import uuid
from dataclasses import dataclass
from io import BytesIO
from typing import Dict, List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field
from pypdf import PdfReader

from app.market_feed import get_market_quotes
from app.schemas import RetrievedChunk, TradeRole, WineAgentResponse


@dataclass
class IndexedChunk:
    doc_id: str
    filename: str
    page: int
    text: str
    embedding: Optional[List[float]] = None


class RagSynthesis(BaseModel):
    answer: str = Field(description="Concise answer grounded strictly in PDF citations and market quotes.")
    warnings: List[str] = Field(default_factory=list, description="FX, excise, VAT, format, or coverage caveats.")


SYSTEM_PROMPT = """You are WineSync RAG, a pricing and catalog intelligence agent for wine wholesalers, resellers, and retailers.
Active trade role: {role}.
Rules:
1. Ground every PDF-derived claim (MOQs, warehouse locations, payment terms, SKU prices) in the provided PDF chunks.
2. Compare against the market quotes normalized to 750ml EUR.
3. Explicitly warn about excise duty, VAT, FX, bottle-format normalization, and data-coverage gaps.
4. If the PDF lacks an answer, say so explicitly instead of guessing."""


def _cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class WinePdfRagStore:
    def __init__(self) -> None:
        self._chunks: Dict[str, List[IndexedChunk]] = {}
        self._splitter = RecursiveCharacterTextSplitter(chunk_size=750, chunk_overlap=120)

    def _embeddings_client(self) -> Optional[OpenAIEmbeddings]:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return None
        model = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
        return OpenAIEmbeddings(model=model, api_key=api_key)

    async def ingest_pdf(self, filename: str, raw_bytes: bytes) -> Tuple[str, int, int, str]:
        reader = PdfReader(BytesIO(raw_bytes))
        doc_id = str(uuid.uuid4())[:8]
        docs: List[Document] = []

        for page_num, page in enumerate(reader.pages, start=1):
            text = " ".join((page.extract_text() or "").split())
            if text:
                docs.append(Document(page_content=text, metadata={"page": page_num}))

        split_docs = self._splitter.split_documents(docs) if docs else []
        texts = [d.page_content for d in split_docs]

        vectors: List[Optional[List[float]]] = [None] * len(texts)
        mode = "lexical_fallback"
        emb = self._embeddings_client()
        if emb and texts:
            try:
                vectors = await emb.aembed_documents(texts)
                mode = "openai_embeddings"
            except Exception:
                mode = "lexical_fallback"

        indexed = [
            IndexedChunk(
                doc_id=doc_id,
                filename=filename,
                page=int(d.metadata.get("page", 1)),
                text=d.page_content,
                embedding=vectors[i],
            )
            for i, d in enumerate(split_docs)
        ]
        self._chunks[doc_id] = indexed
        return doc_id, len(reader.pages), len(indexed), mode

    async def retrieve(
        self, query: str, document_id: Optional[str] = None, top_k: int = 4
    ) -> List[RetrievedChunk]:
        pool: List[IndexedChunk] = []
        if document_id and document_id in self._chunks:
            pool = self._chunks[document_id]
        else:
            for items in self._chunks.values():
                pool.extend(items)

        if not pool:
            return []

        query_vec: Optional[List[float]] = None
        emb = self._embeddings_client()
        if emb and any(c.embedding is not None for c in pool):
            try:
                query_vec = await emb.aembed_query(query)
            except Exception:
                query_vec = None

        terms = [t.lower() for t in query.split() if len(t) > 2]
        scored: List[Tuple[float, IndexedChunk]] = []

        for chunk in pool:
            if query_vec is not None and chunk.embedding is not None:
                score = _cosine(query_vec, chunk.embedding)
            else:
                low = chunk.text.lower()
                score = float(sum(low.count(t) for t in terms))
            scored.append((score, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            RetrievedChunk(
                document_id=c.doc_id,
                filename=c.filename,
                page=c.page,
                score=round(s, 4),
                text=c.text[:450],
            )
            for s, c in scored[:top_k]
        ]


rag_store = WinePdfRagStore()


async def answer_wine_rag_query(
    question: str,
    role: TradeRole,
    scenario_id: str,
    document_id: Optional[str],
    history: List[dict],
) -> WineAgentResponse:
    canonical_wine, lwin_ref, quotes = await get_market_quotes(question)
    citations = await rag_store.retrieve(question, document_id=document_id, top_k=4)

    prices = sorted(q.price_eur_750ml for q in quotes)
    pricing_summary = {
        "scenario_id": scenario_id,
        "min_eur_750ml": prices[0] if prices else None,
        "median_eur_750ml": prices[len(prices) // 2] if prices else None,
        "max_eur_750ml": prices[-1] if prices else None,
        "quote_count": len(quotes),
    }

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key:
        llm = ChatOpenAI(
            model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
            temperature=0.15,
            api_key=api_key,
        ).with_structured_output(RagSynthesis)

        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            (
                "human",
                "History: {history}\nQuotes: {quotes}\nPDF Chunks: {citations}\nQuestion: {question}",
            ),
        ])
        synthesis: RagSynthesis = await (prompt | llm).ainvoke({
            "role": role,
            "history": history[-6:],
            "quotes": [q.model_dump() for q in quotes],
            "citations": [c.model_dump() for c in citations],
            "question": question,
        })
        return WineAgentResponse(
            canonical_wine=canonical_wine,
            lwin_ref=lwin_ref,
            role=role,
            answer=synthesis.answer,
            pricing_summary=pricing_summary,
            quotes=quotes,
            citations=citations,
            warnings=synthesis.warnings,
            llm_mode="langchain_openai_rag",
        )

    spread_pct = round(((prices[-1] - prices[0]) / prices[0]) * 100, 1) if len(prices) >= 2 else 0.0
    answer = (
        f"[{role.upper()}] Normalized 750ml range for {canonical_wine}: "
        f"EUR {prices[0]:.2f}–{prices[-1]:.2f} (spread {spread_pct}%). "
        + (
            f"Retrieved {len(citations)} PDF chunk(s) for contract/term grounding."
            if citations
            else "No PDF uploaded yet; upload a price list or allocation PDF to ground document queries."
        )
    )
    return WineAgentResponse(
        canonical_wine=canonical_wine,
        lwin_ref=lwin_ref,
        role=role,
        answer=answer,
        pricing_summary=pricing_summary,
        quotes=quotes,
        citations=citations,
        warnings=[
            "Set OPENAI_API_KEY for live LangChain + OpenAI RAG synthesis.",
            "Confirm duty-paid vs. in-bond status, VAT, FX, and case format before ordering.",
        ],
        llm_mode="deterministic_fallback",
    )
