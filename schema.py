from typing import List, Literal, Optional
from pydantic import BaseModel, Field

TradeRole = Literal["wholesaler", "reseller", "retailer"]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class PdfUploadResponse(BaseModel):
    document_id: str
    filename: str
    pages: int
    chunks_indexed: int
    embedding_mode: Literal["openai_embeddings", "lexical_fallback"]


class MarketQuote(BaseModel):
    channel: Literal["merchant", "auction", "exchange", "on_trade"]
    seller: str
    region: str
    vintage: int
    format_ml: int = 750
    price_eur_750ml: float
    availability: str


class RetrievedChunk(BaseModel):
    document_id: str
    filename: str
    page: int
    score: float
    text: str


class WineAgentRequest(BaseModel):
    question: str
    role: TradeRole = "wholesaler"
    scenario_id: str = "wholesale_arbitrage"
    document_id: Optional[str] = None
    history: List[ChatMessage] = Field(default_factory=list)


class WineAgentResponse(BaseModel):
    canonical_wine: str
    lwin_ref: str
    role: TradeRole
    answer: str
    pricing_summary: dict
    quotes: List[MarketQuote]
    citations: List[RetrievedChunk]
    warnings: List[str]
    llm_mode: Literal["langchain_openai_rag", "deterministic_fallback"]
