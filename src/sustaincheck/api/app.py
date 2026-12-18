from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request

from sustaincheck import __version__
from sustaincheck.claims.draft import DraftError
from sustaincheck.config import get_settings
from sustaincheck.factory import (
    build_answerer,
    build_extractor,
    build_llm,
    build_retriever,
    build_verifier,
)
from sustaincheck.interfaces import LLMClient, LLMError
from sustaincheck.pipelines.check_draft import check_draft
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import (
    Answer,
    AskRequest,
    CheckRequest,
    CheckResult,
    HealthResponse,
    SearchRequest,
    SearchResult,
)


def create_app(retriever: Retriever | None = None, llm: LLMClient | None = None) -> FastAPI:
    # the model loads once at startup and stays in memory for every request
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        app.state.retriever = retriever or build_retriever(get_settings())
        yield

    app = FastAPI(title="SustainCheck", version=__version__, lifespan=lifespan)
    # under /api so the frontend can own / when both sit behind one domain
    router = APIRouter(prefix="/api")

    @router.get("/health")
    def health(request: Request) -> HealthResponse:
        store = request.app.state.retriever.store
        return HealthResponse(chunks=store.count(), sources=store.list_sources())

    @router.post("/search")
    def search(body: SearchRequest, request: Request) -> list[SearchResult]:
        try:
            return request.app.state.retriever.search(body.query, k=body.k, source=body.source)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    def llm_for(retriever: Retriever) -> LLMClient:
        if not retriever.store.count():
            # every claim would come back as "no source found"
            detail = "The report library is empty. Run `sustaincheck ingest` first."
            raise HTTPException(status_code=503, detail=detail)
        try:
            # built per request, so search works without an API key
            return llm or build_llm(get_settings())
        except ValueError as e:
            raise HTTPException(status_code=503, detail=str(e)) from e

    @router.post("/check")
    def check(body: CheckRequest, request: Request) -> CheckResult:
        settings, retriever = get_settings(), request.app.state.retriever
        client = llm_for(retriever)
        extractor = build_extractor(settings, client)
        verifier = build_verifier(settings, client, retriever)
        try:
            return check_draft(body.text, extractor, settings.checking.max_words, verifier)
        except DraftError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except LLMError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @router.post("/ask")
    def ask(body: AskRequest, request: Request) -> Answer:
        settings, retriever = get_settings(), request.app.state.retriever
        answerer = build_answerer(settings, llm_for(retriever), retriever)
        try:
            return answerer.answer(body.question)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except LLMError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    app.include_router(router)
    return app
